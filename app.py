"""Library Management System - Flask + SQLite"""
import sqlite3
from datetime import date, timedelta
from flask import Flask, render_template, request, redirect, url_for, flash, g

app = Flask(__name__)
app.secret_key = "change-this-secret-key"
DATABASE = "library.db"
LOAN_DAYS = 14
FINE_PER_DAY = 5  # rupees


# ---------- Database helpers ----------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DATABASE)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS books (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        author TEXT NOT NULL,
        isbn TEXT UNIQUE,
        copies INTEGER NOT NULL DEFAULT 1
    );
    CREATE TABLE IF NOT EXISTS members (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        phone TEXT
    );
    CREATE TABLE IF NOT EXISTS issues (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        book_id INTEGER NOT NULL REFERENCES books(id),
        member_id INTEGER NOT NULL REFERENCES members(id),
        issue_date TEXT NOT NULL,
        due_date TEXT NOT NULL,
        return_date TEXT,
        fine INTEGER DEFAULT 0
    );
    """)
    if db.execute("SELECT COUNT(*) FROM books").fetchone()[0] == 0:
        db.executemany("INSERT INTO books(title, author, isbn, copies) VALUES (?,?,?,?)", [
            ("Clean Code", "Robert C. Martin", "9780132350884", 3),
            ("The Pragmatic Programmer", "Andrew Hunt", "9780201616224", 2),
            ("Wings of Fire", "A.P.J. Abdul Kalam", "9788173711466", 4),
            ("Python Crash Course", "Eric Matthes", "9781593279288", 2),
        ])
        db.executemany("INSERT INTO members(name, email, phone) VALUES (?,?,?)", [
            ("Rahul Patel", "rahul@example.com", "9876543210"),
            ("Neha Shah", "neha@example.com", "9123456780"),
        ])
    db.commit()
    db.close()


# ---------- Dashboard ----------
@app.route("/")
def index():
    db = get_db()
    stats = {
        "books": db.execute("SELECT COALESCE(SUM(copies),0) FROM books").fetchone()[0],
        "members": db.execute("SELECT COUNT(*) FROM members").fetchone()[0],
        "issued": db.execute("SELECT COUNT(*) FROM issues WHERE return_date IS NULL").fetchone()[0],
        "overdue": db.execute(
            "SELECT COUNT(*) FROM issues WHERE return_date IS NULL AND due_date < ?",
            (date.today().isoformat(),)).fetchone()[0],
    }
    return render_template("index.html", stats=stats)


# ---------- Books ----------
@app.route("/books")
def books():
    q = request.args.get("q", "").strip()
    db = get_db()
    sql = """SELECT b.*, b.copies - (SELECT COUNT(*) FROM issues i
             WHERE i.book_id = b.id AND i.return_date IS NULL) AS available
             FROM books b"""
    if q:
        rows = db.execute(sql + " WHERE title LIKE ? OR author LIKE ? ORDER BY title",
                          (f"%{q}%", f"%{q}%")).fetchall()
    else:
        rows = db.execute(sql + " ORDER BY title").fetchall()
    return render_template("books.html", books=rows, q=q)


@app.route("/books/add", methods=["POST"])
def add_book():
    f = request.form
    try:
        get_db().execute("INSERT INTO books(title, author, isbn, copies) VALUES (?,?,?,?)",
                         (f["title"], f["author"], f["isbn"] or None, int(f["copies"] or 1)))
        get_db().commit()
        flash("Book added successfully.", "success")
    except sqlite3.IntegrityError:
        flash("A book with this ISBN already exists.", "error")
    return redirect(url_for("books"))


@app.route("/books/delete/<int:book_id>", methods=["POST"])
def delete_book(book_id):
    db = get_db()
    active = db.execute("SELECT COUNT(*) FROM issues WHERE book_id=? AND return_date IS NULL",
                        (book_id,)).fetchone()[0]
    if active:
        flash("Cannot delete: copies of this book are currently issued.", "error")
    else:
        db.execute("DELETE FROM issues WHERE book_id=?", (book_id,))
        db.execute("DELETE FROM books WHERE id=?", (book_id,))
        db.commit()
        flash("Book deleted.", "success")
    return redirect(url_for("books"))


# ---------- Members ----------
@app.route("/members")
def members():
    rows = get_db().execute("SELECT * FROM members ORDER BY name").fetchall()
    return render_template("members.html", members=rows)


@app.route("/members/add", methods=["POST"])
def add_member():
    f = request.form
    try:
        get_db().execute("INSERT INTO members(name, email, phone) VALUES (?,?,?)",
                         (f["name"], f["email"], f["phone"]))
        get_db().commit()
        flash("Member added successfully.", "success")
    except sqlite3.IntegrityError:
        flash("A member with this email already exists.", "error")
    return redirect(url_for("members"))


# ---------- Issue / Return ----------
@app.route("/issues")
def issues():
    db = get_db()
    rows = db.execute("""SELECT i.*, b.title, m.name FROM issues i
                         JOIN books b ON b.id = i.book_id
                         JOIN members m ON m.id = i.member_id
                         ORDER BY i.return_date IS NOT NULL, i.due_date""").fetchall()
    books_ = db.execute("""SELECT b.id, b.title FROM books b
                           WHERE b.copies > (SELECT COUNT(*) FROM issues i
                           WHERE i.book_id = b.id AND i.return_date IS NULL)
                           ORDER BY b.title""").fetchall()
    members_ = db.execute("SELECT id, name FROM members ORDER BY name").fetchall()
    return render_template("issues.html", issues=rows, books=books_, members=members_,
                           today=date.today().isoformat(), fine_rate=FINE_PER_DAY)


@app.route("/issues/add", methods=["POST"])
def issue_book():
    book_id, member_id = int(request.form["book_id"]), int(request.form["member_id"])
    db = get_db()
    available = db.execute("""SELECT b.copies - COUNT(i.id) FROM books b
                              LEFT JOIN issues i ON i.book_id=b.id AND i.return_date IS NULL
                              WHERE b.id=?""", (book_id,)).fetchone()[0]
    if available is None or available <= 0:
        flash("No copies available.", "error")
    else:
        today = date.today()
        db.execute("INSERT INTO issues(book_id, member_id, issue_date, due_date) VALUES (?,?,?,?)",
                   (book_id, member_id, today.isoformat(),
                    (today + timedelta(days=LOAN_DAYS)).isoformat()))
        db.commit()
        flash(f"Book issued. Due in {LOAN_DAYS} days.", "success")
    return redirect(url_for("issues"))


@app.route("/issues/return/<int:issue_id>", methods=["POST"])
def return_book(issue_id):
    db = get_db()
    row = db.execute("SELECT * FROM issues WHERE id=? AND return_date IS NULL",
                     (issue_id,)).fetchone()
    if row:
        late_days = max(0, (date.today() - date.fromisoformat(row["due_date"])).days)
        fine = late_days * FINE_PER_DAY
        db.execute("UPDATE issues SET return_date=?, fine=? WHERE id=?",
                   (date.today().isoformat(), fine, issue_id))
        db.commit()
        flash(f"Book returned. Fine: Rs. {fine}" if fine else "Book returned. No fine.", "success")
    return redirect(url_for("issues"))


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
