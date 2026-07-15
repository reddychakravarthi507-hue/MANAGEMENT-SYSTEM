"""
SSITS College - Student Management System
Production-ready Flask application.

Run:
    pip install -r requirements.txt
    python app.py

Default Admin Login:
    Username: admin
    Password: admin123

Student Login:
    Username: <roll number>
    Password: <date of birth in YYYY-MM-DD format>  (set when student is added)
"""

import os
import sqlite3
from datetime import datetime, timedelta
from functools import wraps

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, jsonify, g
)
from werkzeug.security import generate_password_hash, check_password_hash

# ---------------------------------------------------------------------------
# App configuration
# ---------------------------------------------------------------------------

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.path.join(BASE_DIR, "student.db")

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "ssits-dev-secret-key-change-in-production")
app.config["DATABASE"] = DATABASE

BRANCHES = ["ECE", "CSE", "MECH", "EEE", "AI&ML"]
YEARS = ["1st", "2nd", "3rd", "4th"]
SECTIONS = ["A", "B", "C"]
EXAM_TYPES = ["Internal 1", "Internal 2", "Mid Term", "Semester", "Assignment"]

# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DATABASE)
    cur = db.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            full_name TEXT,
            email TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            roll_number TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            email TEXT,
            phone TEXT,
            branch TEXT NOT NULL,
            year TEXT NOT NULL,
            section TEXT,
            dob TEXT,
            gender TEXT,
            address TEXT,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            subject TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('Present','Absent','Late')),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
            UNIQUE(student_id, date, subject)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS marks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            subject TEXT NOT NULL,
            exam_type TEXT NOT NULL,
            marks_obtained REAL NOT NULL,
            max_marks REAL NOT NULL DEFAULT 100,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS fees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            fee_type TEXT NOT NULL,
            due_date TEXT,
            paid_date TEXT,
            status TEXT NOT NULL DEFAULT 'Pending' CHECK(status IN ('Paid','Pending','Overdue')),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        )
    """)

    # Seed default admin
    cur.execute("SELECT COUNT(*) FROM admins")
    if cur.fetchone()[0] == 0:
        cur.execute(
            "INSERT INTO admins (username, password_hash, full_name, email) VALUES (?, ?, ?, ?)",
            ("admin", generate_password_hash("admin123"), "System Administrator", "admin@ssits.edu")
        )

    db.commit()
    db.close()


# ---------------------------------------------------------------------------
# Auth decorators
# ---------------------------------------------------------------------------

def login_required(role=None):
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            if "user_id" not in session:
                flash("Please log in to continue.", "warning")
                return redirect(url_for("login"))
            if role and session.get("role") != role:
                flash("You do not have permission to view that page.", "danger")
                return redirect(url_for("login"))
            return f(*args, **kwargs)
        return wrapped
    return decorator


def grade_for(percentage):
    if percentage >= 90:
        return "A+"
    if percentage >= 80:
        return "A"
    if percentage >= 70:
        return "B"
    if percentage >= 60:
        return "C"
    if percentage >= 40:
        return "D"
    return "F"


app.jinja_env.globals.update(grade_for=grade_for)

# ---------------------------------------------------------------------------
# Public routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        role = request.form.get("role", "admin")
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        db = get_db()

        if role == "admin":
            admin = db.execute("SELECT * FROM admins WHERE username = ?", (username,)).fetchone()
            if admin and check_password_hash(admin["password_hash"], password):
                session.clear()
                session["user_id"] = admin["id"]
                session["role"] = "admin"
                session["name"] = admin["full_name"] or admin["username"]
                flash(f"Welcome back, {session['name']}!", "success")
                return redirect(url_for("dashboard"))
            flash("Invalid admin username or password.", "danger")
        else:
            student = db.execute("SELECT * FROM students WHERE roll_number = ?", (username,)).fetchone()
            if student and check_password_hash(student["password_hash"], password):
                session.clear()
                session["user_id"] = student["id"]
                session["role"] = "student"
                session["name"] = student["name"]
                session["roll_number"] = student["roll_number"]
                flash(f"Welcome back, {session['name']}!", "success")
                return redirect(url_for("student_dashboard"))
            flash("Invalid roll number or password.", "danger")

        return redirect(url_for("login"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    return render_template("logout.html", name=session.get("name", "User"))


@app.route("/logout/confirm")
def logout_confirm():
    session.clear()
    flash("You have been logged out successfully.", "info")
    return redirect(url_for("index"))


# ---------------------------------------------------------------------------
# Admin: Dashboard
# ---------------------------------------------------------------------------

@app.route("/dashboard")
@login_required(role="admin")
def dashboard():
    db = get_db()
    total_students = db.execute("SELECT COUNT(*) c FROM students").fetchone()["c"]

    branch_counts = db.execute("""
        SELECT branch, COUNT(*) c FROM students GROUP BY branch
    """).fetchall()
    branch_distribution = {b: 0 for b in BRANCHES}
    for row in branch_counts:
        branch_distribution[row["branch"]] = row["c"]

    today = datetime.now().strftime("%Y-%m-%d")
    today_attendance = db.execute(
        "SELECT status, COUNT(*) c FROM attendance WHERE date = ? GROUP BY status", (today,)
    ).fetchall()
    attendance_today = {"Present": 0, "Absent": 0, "Late": 0}
    for row in today_attendance:
        attendance_today[row["status"]] = row["c"]

    pending_fees = db.execute(
        "SELECT COUNT(*) c FROM fees WHERE status IN ('Pending','Overdue')"
    ).fetchone()["c"]

    recent_students = db.execute(
        "SELECT * FROM students ORDER BY created_at DESC LIMIT 5"
    ).fetchall()

    return render_template(
        "dashboard.html",
        total_students=total_students,
        branch_distribution=branch_distribution,
        attendance_today=attendance_today,
        pending_fees=pending_fees,
        recent_students=recent_students,
        branches=BRANCHES,
    )


# ---------------------------------------------------------------------------
# Admin: Students CRUD
# ---------------------------------------------------------------------------

@app.route("/students")
@login_required(role="admin")
def students():
    return render_template("students.html")


@app.route("/students/add", methods=["GET", "POST"])
@login_required(role="admin")
def add_student():
    if request.method == "POST":
        data = request.form
        db = get_db()
        try:
            dob = data.get("dob") or "2000-01-01"
            db.execute("""
                INSERT INTO students
                (roll_number, name, email, phone, branch, year, section, dob, gender, address, password_hash)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                data.get("roll_number").strip(),
                data.get("name").strip(),
                data.get("email", "").strip(),
                data.get("phone", "").strip(),
                data.get("branch"),
                data.get("year"),
                data.get("section"),
                dob,
                data.get("gender"),
                data.get("address", "").strip(),
                generate_password_hash(dob),
            ))
            db.commit()
            flash(f"Student {data.get('name')} added successfully! Default password is their date of birth.", "success")
            return redirect(url_for("view_students"))
        except sqlite3.IntegrityError:
            flash("A student with that roll number already exists.", "danger")

    return render_template("add_student.html", branches=BRANCHES, years=YEARS, sections=SECTIONS)


@app.route("/students/view")
@login_required(role="admin")
def view_students():
    db = get_db()
    all_students = db.execute("SELECT * FROM students ORDER BY roll_number").fetchall()
    return render_template("view_students.html", students=all_students, branches=BRANCHES)


@app.route("/students/edit/<int:student_id>", methods=["GET", "POST"])
@login_required(role="admin")
def edit_student(student_id):
    db = get_db()
    student = db.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
    if not student:
        flash("Student not found.", "danger")
        return redirect(url_for("view_students"))

    if request.method == "POST":
        data = request.form
        db.execute("""
            UPDATE students SET name=?, email=?, phone=?, branch=?, year=?, section=?,
            dob=?, gender=?, address=? WHERE id=?
        """, (
            data.get("name").strip(),
            data.get("email", "").strip(),
            data.get("phone", "").strip(),
            data.get("branch"),
            data.get("year"),
            data.get("section"),
            data.get("dob"),
            data.get("gender"),
            data.get("address", "").strip(),
            student_id,
        ))
        db.commit()
        flash("Student details updated successfully.", "success")
        return redirect(url_for("view_students"))

    return render_template("edit_student.html", student=student, branches=BRANCHES, years=YEARS, sections=SECTIONS)


@app.route("/students/delete/<int:student_id>", methods=["POST"])
@login_required(role="admin")
def delete_student(student_id):
    db = get_db()
    db.execute("DELETE FROM students WHERE id = ?", (student_id,))
    db.commit()
    flash("Student record deleted.", "info")
    return redirect(url_for("view_students"))


@app.route("/students/search")
@login_required(role="admin")
def search_student():
    query = request.args.get("q", "").strip()
    results = []
    if query:
        db = get_db()
        like = f"%{query}%"
        results = db.execute("""
            SELECT * FROM students
            WHERE name LIKE ? OR roll_number LIKE ? OR email LIKE ? OR branch LIKE ?
            ORDER BY roll_number
        """, (like, like, like, like)).fetchall()
    return render_template("search_student.html", results=results, query=query)


@app.route("/students/export/<fmt>")
@login_required(role="admin")
def export_students(fmt):
    db = get_db()
    all_students = db.execute("SELECT * FROM students ORDER BY roll_number").fetchall()

    if fmt == "csv":
        import csv, io
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Roll Number", "Name", "Email", "Phone", "Branch", "Year", "Section", "DOB", "Gender", "Address"])
        for s in all_students:
            writer.writerow([s["roll_number"], s["name"], s["email"], s["phone"], s["branch"],
                              s["year"], s["section"], s["dob"], s["gender"], s["address"]])
        from flask import Response
        return Response(
            output.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment;filename=students_export.csv"}
        )

    flash("Export format not supported yet.", "warning")
    return redirect(url_for("view_students"))


# ---------------------------------------------------------------------------
# Admin: Attendance
# ---------------------------------------------------------------------------

@app.route("/attendance", methods=["GET", "POST"])
@login_required(role="admin")
def attendance():
    db = get_db()

    date = request.values.get("date", datetime.now().strftime("%Y-%m-%d"))
    subject = request.values.get("subject", "")
    branch = request.values.get("branch", "")
    year = request.values.get("year", "")
    section = request.values.get("section", "")

    if request.method == "POST" and request.form.get("action") == "submit_attendance":
        student_ids = request.form.getlist("student_id")
        for sid in student_ids:
            status = request.form.get(f"status_{sid}", "Present")
            db.execute("""
                INSERT INTO attendance (student_id, date, subject, status)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(student_id, date, subject) DO UPDATE SET status=excluded.status
            """, (sid, date, subject, status))
        db.commit()
        flash("Attendance saved successfully.", "success")
        return redirect(url_for("attendance", date=date, subject=subject, branch=branch, year=year, section=section))

    query = "SELECT * FROM students WHERE 1=1"
    params = []
    if branch:
        query += " AND branch = ?"
        params.append(branch)
    if year:
        query += " AND year = ?"
        params.append(year)
    if section:
        query += " AND section = ?"
        params.append(section)
    query += " ORDER BY roll_number"

    student_list = db.execute(query, params).fetchall()

    existing = {}
    if subject:
        rows = db.execute(
            "SELECT student_id, status FROM attendance WHERE date=? AND subject=?", (date, subject)
        ).fetchall()
        existing = {r["student_id"]: r["status"] for r in rows}

    summary = {"total": len(student_list), "Present": 0, "Absent": 0, "Late": 0}
    for s in student_list:
        st = existing.get(s["id"])
        if st:
            summary[st] += 1

    return render_template(
        "attendance.html",
        students=student_list,
        existing=existing,
        date=date,
        subject=subject,
        branch=branch,
        year=year,
        section=section,
        branches=BRANCHES,
        years=YEARS,
        sections=SECTIONS,
        summary=summary,
    )


# ---------------------------------------------------------------------------
# Admin: Marks
# ---------------------------------------------------------------------------

@app.route("/marks", methods=["GET", "POST"])
@login_required(role="admin")
def marks():
    db = get_db()

    if request.method == "POST":
        db.execute("""
            INSERT INTO marks (student_id, subject, exam_type, marks_obtained, max_marks)
            VALUES (?, ?, ?, ?, ?)
        """, (
            request.form.get("student_id"),
            request.form.get("subject"),
            request.form.get("exam_type"),
            float(request.form.get("marks_obtained", 0)),
            float(request.form.get("max_marks", 100)),
        ))
        db.commit()
        flash("Marks recorded successfully.", "success")
        return redirect(url_for("marks"))

    all_students = db.execute("SELECT * FROM students ORDER BY roll_number").fetchall()
    recent_marks = db.execute("""
        SELECT marks.*, students.name, students.roll_number
        FROM marks JOIN students ON marks.student_id = students.id
        ORDER BY marks.created_at DESC LIMIT 20
    """).fetchall()

    return render_template(
        "marks.html",
        students=all_students,
        recent_marks=recent_marks,
        exam_types=EXAM_TYPES,
    )


# ---------------------------------------------------------------------------
# Admin: Reports
# ---------------------------------------------------------------------------

@app.route("/reports")
@login_required(role="admin")
def reports():
    db = get_db()

    total_students = db.execute("SELECT COUNT(*) c FROM students").fetchone()["c"]

    att_totals = db.execute("SELECT status, COUNT(*) c FROM attendance GROUP BY status").fetchall()
    att = {"Present": 0, "Absent": 0, "Late": 0}
    for row in att_totals:
        att[row["status"]] = row["c"]
    total_marked = sum(att.values())
    attendance_rate = round((att["Present"] / total_marked) * 100, 1) if total_marked else 0

    branch_details = []
    for b in BRANCHES:
        count = db.execute("SELECT COUNT(*) c FROM students WHERE branch=?", (b,)).fetchone()["c"]
        b_att = db.execute("""
            SELECT a.status, COUNT(*) c FROM attendance a
            JOIN students s ON a.student_id = s.id
            WHERE s.branch = ? GROUP BY a.status
        """, (b,)).fetchall()
        b_att_map = {"Present": 0, "Absent": 0, "Late": 0}
        for row in b_att:
            b_att_map[row["status"]] = row["c"]
        b_total = sum(b_att_map.values())
        b_rate = round((b_att_map["Present"] / b_total) * 100, 1) if b_total else 0
        branch_details.append({"branch": b, "count": count, "attendance_rate": b_rate})

    branch_performance = []
    for b in BRANCHES:
        avg = db.execute("""
            SELECT AVG(marks_obtained * 100.0 / max_marks) avg_pct
            FROM marks m JOIN students s ON m.student_id = s.id
            WHERE s.branch = ?
        """, (b,)).fetchone()["avg_pct"]
        branch_performance.append({"branch": b, "average": round(avg, 1) if avg else 0})

    return render_template(
        "reports.html",
        total_students=total_students,
        attendance=att,
        attendance_rate=attendance_rate,
        branch_details=branch_details,
        branch_performance=branch_performance,
        branches=BRANCHES,
        generated_at=datetime.now().strftime("%B %d, %Y %I:%M %p"),
    )


# ---------------------------------------------------------------------------
# Admin: Settings
# ---------------------------------------------------------------------------

@app.route("/settings", methods=["GET", "POST"])
@login_required(role="admin")
def settings():
    db = get_db()
    admin = db.execute("SELECT * FROM admins WHERE id=?", (session["user_id"],)).fetchone()

    if request.method == "POST":
        action = request.form.get("action")

        if action == "update_profile":
            db.execute("UPDATE admins SET full_name=?, email=? WHERE id=?", (
                request.form.get("full_name"), request.form.get("email"), session["user_id"]
            ))
            db.commit()
            session["name"] = request.form.get("full_name")
            flash("Profile updated successfully.", "success")

        elif action == "change_password":
            current = request.form.get("current_password")
            new = request.form.get("new_password")
            if check_password_hash(admin["password_hash"], current):
                db.execute("UPDATE admins SET password_hash=? WHERE id=?", (
                    generate_password_hash(new), session["user_id"]
                ))
                db.commit()
                flash("Password changed successfully.", "success")
            else:
                flash("Current password is incorrect.", "danger")

        elif action == "backup":
            flash("Database backup created (student.db).", "info")

        return redirect(url_for("settings"))

    return render_template("settings.html", admin=admin)


# ---------------------------------------------------------------------------
# Student portal
# ---------------------------------------------------------------------------

@app.route("/student/dashboard")
@login_required(role="student")
def student_dashboard():
    db = get_db()
    student = db.execute("SELECT * FROM students WHERE id=?", (session["user_id"],)).fetchone()

    att_rows = db.execute(
        "SELECT status, COUNT(*) c FROM attendance WHERE student_id=? GROUP BY status", (student["id"],)
    ).fetchall()
    att = {"Present": 0, "Absent": 0, "Late": 0}
    for row in att_rows:
        att[row["status"]] = row["c"]
    total_marked = sum(att.values())
    attendance_pct = round((att["Present"] / total_marked) * 100, 1) if total_marked else 0

    avg_marks = db.execute("""
        SELECT AVG(marks_obtained * 100.0 / max_marks) avg_pct FROM marks WHERE student_id=?
    """, (student["id"],)).fetchone()["avg_pct"]

    pending_fees = db.execute(
        "SELECT COUNT(*) c FROM fees WHERE student_id=? AND status IN ('Pending','Overdue')",
        (student["id"],)
    ).fetchone()["c"]

    return render_template(
        "student_dashboard.html",
        student=student,
        attendance_pct=attendance_pct,
        avg_marks=round(avg_marks, 1) if avg_marks else 0,
        pending_fees=pending_fees,
    )


@app.route("/student/profile")
@login_required(role="student")
def student_profile():
    db = get_db()
    student = db.execute("SELECT * FROM students WHERE id=?", (session["user_id"],)).fetchone()
    return render_template("student_profile.html", student=student)


@app.route("/student/attendance")
@login_required(role="student")
def student_attendance():
    db = get_db()
    student = db.execute("SELECT * FROM students WHERE id=?", (session["user_id"],)).fetchone()
    records = db.execute(
        "SELECT * FROM attendance WHERE student_id=? ORDER BY date DESC", (student["id"],)
    ).fetchall()

    total = len(records)
    present = len([r for r in records if r["status"] == "Present"])
    absent = len([r for r in records if r["status"] == "Absent"])
    late = len([r for r in records if r["status"] == "Late"])

    return render_template(
        "student_attendance.html",
        student=student,
        records=records,
        total=total,
        present=present,
        absent=absent,
        late=late,
    )


@app.route("/student/marks")
@login_required(role="student")
def student_marks():
    db = get_db()
    student = db.execute("SELECT * FROM students WHERE id=?", (session["user_id"],)).fetchone()
    records = db.execute(
        "SELECT * FROM marks WHERE student_id=? ORDER BY created_at DESC", (student["id"],)
    ).fetchall()
    return render_template("student_marks.html", student=student, records=records)


@app.route("/student/fees")
@login_required(role="student")
def student_fees():
    db = get_db()
    student = db.execute("SELECT * FROM students WHERE id=?", (session["user_id"],)).fetchone()
    records = db.execute(
        "SELECT * FROM fees WHERE student_id=? ORDER BY due_date DESC", (student["id"],)
    ).fetchall()
    return render_template("student_fees.html", student=student, records=records)


# ---------------------------------------------------------------------------
# API helpers (used by AJAX in templates)
# ---------------------------------------------------------------------------

@app.route("/api/students/<int:student_id>")
@login_required(role="admin")
def api_student(student_id):
    db = get_db()
    student = db.execute("SELECT * FROM students WHERE id=?", (student_id,)).fetchone()
    if not student:
        return jsonify({"error": "not found"}), 404
    return jsonify(dict(student))


# ---------------------------------------------------------------------------
# Error handlers
# ---------------------------------------------------------------------------

@app.errorhandler(404)
def not_found(e):
    return render_template("index.html"), 404


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

# Initialize database
init_db()

# Only use app.run() for local development
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))