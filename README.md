# Library Management System

A web-based library management system built with **Python (Flask)** and **SQLite**.

## Features
- Add, search and delete books (with multiple copies)
- Register members
- Issue and return books (14-day loan period)
- Automatic late fine calculation (Rs. 5 / day)
- Dashboard with live stats: books, members, issued, overdue
- Relational database with foreign keys (books, members, issues)

## Tech Stack
Python, Flask, SQLite, HTML/CSS (Jinja2 templates)

## Run Locally
```bash
git clone https://github.com/<your-username>/library-management.git
cd library-management
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Mac/Linux
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000 in your browser. The database is created automatically with sample data on first run.

## Project Structure
```
library-management/
├── app.py            # routes + database logic
├── requirements.txt
├── templates/        # HTML pages
└── README.md
```

## Future Improvements
- User login (admin / librarian)
- Email reminders for overdue books
- REST API and export to CSV
