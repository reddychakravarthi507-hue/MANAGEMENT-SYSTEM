# SSITS College - Student Management System

A production-ready Flask web application for managing students, attendance,
marks, fees, and reports, with separate Admin and Student portals.

## Features

- **Admin Dashboard** – live statistics, branch distribution, quick actions
- **Student Management** – add, view, search, edit, delete, export (CSV)
- **Attendance** – filter by branch/year/section, bulk mark present/absent/late,
  live summary
- **Marks** – record marks by subject/exam type with automatic grading (A+ to F)
- **Reports & Analytics** – attendance rate, branch performance charts, exports
- **Student Portal** – personal dashboard, profile, attendance history, marks,
  and fee status
- **Settings** – admin profile, password change, database backup

## Tech Stack

- **Backend:** Flask (Python)
- **Database:** SQLite (auto-created on first run)
- **Frontend:** Bootstrap 5, Chart.js, vanilla JavaScript

## Getting Started

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Run the app

```bash
python app.py
```

The app will be available at `http://localhost:5000`. The SQLite database
(`student.db`) is created automatically on first run.

### 3. Log in

**Admin**
- Username: `admin`
- Password: `admin123`

**Student**
- Username: student's roll number
- Password: student's date of birth in `YYYY-MM-DD` format (set when the
  student is added by an admin)

> Change the default admin password immediately after first login via
> **Settings**.

## Project Structure

```
Student_Management_System/
├── app.py                     # Main Flask application
├── student.db                 # SQLite database (auto-created)
├── requirements.txt
├── templates/                 # Jinja2 HTML templates
└── static/
    ├── css/style.css
    ├── js/script.js
    └── images/
```

## Database Schema

- `admins` – admin login accounts
- `students` – student records (roll number, branch, year, section, etc.)
- `attendance` – per-subject, per-date attendance records
- `marks` – exam marks per subject
- `fees` – fee records and payment status

## Deploying

A `.python-version` file is included for platforms such as Render. Set the
`SECRET_KEY` environment variable in production instead of using the default
development key.

## License

MIT License — see `LICENSE`.
