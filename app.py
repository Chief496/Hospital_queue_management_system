from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3, os
from datetime import datetime, date
from sms_service import send_sms

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "development-secret-change-me")
DB_PATH = os.getenv("DB_PATH", os.path.join(os.path.dirname(__file__), "clinic.db"))

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with get_db() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS patients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER NOT NULL REFERENCES patients(id),
            appointment_date TEXT NOT NULL,
            appointment_time TEXT NOT NULL,
            reason TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Booked',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS queue_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            appointment_id INTEGER NOT NULL UNIQUE REFERENCES appointments(id),
            queue_number INTEGER NOT NULL,
            queue_date TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Waiting',
            checked_in_at TEXT
        );
        """)

@app.route("/")
def home():
    today = date.today().isoformat()
    with get_db() as db:
        appointments = db.execute("""
            SELECT a.*, p.full_name, p.phone,
                   q.queue_number, q.status AS queue_status
            FROM appointments a
            JOIN patients p ON p.id = a.patient_id
            LEFT JOIN queue_entries q ON q.appointment_id = a.id
            WHERE a.appointment_date >= ?
            ORDER BY a.appointment_date, a.appointment_time, a.id
        """, (today,)).fetchall()
        queue = db.execute("""
            SELECT q.queue_number, q.status, a.appointment_time, p.full_name
            FROM queue_entries q JOIN appointments a ON a.id=q.appointment_id
            JOIN patients p ON p.id=a.patient_id
            WHERE q.queue_date=? AND q.status IN ('Waiting','Serving')
            ORDER BY q.queue_number
        """, (today,)).fetchall()
    return render_template("index.html", appointments=appointments, queue=queue, today=today)

@app.route("/book", methods=["GET", "POST"])
def book():
    if request.method == "POST":
        name=request.form.get("full_name","").strip()
        phone=request.form.get("phone","").strip()
        appt_date=request.form.get("appointment_date","")
        appt_time=request.form.get("appointment_time","")
        reason=request.form.get("reason","").strip()
        if not all([name, phone, appt_date, appt_time, reason]):
            flash("Please complete every field.", "error")
            return redirect(url_for("book"))
        try:
            if appt_date < date.today().isoformat():
                raise ValueError("Appointment date cannot be in the past.")
        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(url_for("book"))
        with get_db() as db:
            cur=db.execute("INSERT INTO patients(full_name, phone) VALUES (?,?)",(name,phone))
            patient_id=cur.lastrowid
            cur=db.execute("""INSERT INTO appointments(patient_id, appointment_date,
                           appointment_time, reason) VALUES (?,?,?,?)""",
                           (patient_id,appt_date,appt_time,reason))
            appt_id=cur.lastrowid
        sms_result=send_sms(phone, f"Clinic appointment confirmed for {appt_date} at {appt_time}. Ref: A{appt_id}.")
        flash(f"Appointment booked. Reference A{appt_id}. SMS: {sms_result}", "success")
        return redirect(url_for("home"))
    return render_template("book.html", today=date.today().isoformat())

@app.route("/checkin/<int:appointment_id>", methods=["POST"])
def checkin(appointment_id):
    today=date.today().isoformat()
    with get_db() as db:
        appointment=db.execute("SELECT * FROM appointments WHERE id=?",(appointment_id,)).fetchone()
        if not appointment:
            flash("Appointment not found.", "error")
            return redirect(url_for("home"))
        if appointment["appointment_date"] != today:
            flash("Only today's appointments can be checked in.", "error")
            return redirect(url_for("home"))
        existing=db.execute("SELECT * FROM queue_entries WHERE appointment_id=?",(appointment_id,)).fetchone()
        if existing:
            flash("This appointment has already checked in.", "error")
            return redirect(url_for("home"))
        next_num=db.execute("SELECT COALESCE(MAX(queue_number),0)+1 FROM queue_entries WHERE queue_date=?",(today,)).fetchone()[0]
        db.execute("INSERT INTO queue_entries(appointment_id,queue_number,queue_date,checked_in_at) VALUES (?,?,?,?)",
                   (appointment_id,next_num,today,datetime.now().isoformat(timespec="minutes")))
        db.execute("UPDATE appointments SET status='Checked-in' WHERE id=?",(appointment_id,))
        patient=db.execute("SELECT p.phone,p.full_name FROM patients p WHERE p.id=?",(appointment["patient_id"],)).fetchone()
    sms_result=send_sms(patient["phone"], f"Hello {patient['full_name']}, you are checked in. Queue number: {next_num}.")
    flash(f"Checked in. Queue number Q{next_num}. SMS: {sms_result}", "success")
    return redirect(url_for("home"))

@app.route("/queue/<int:entry_id>/<action>", methods=["POST"])
def queue_action(entry_id, action):
    allowed={"serve":"Serving", "complete":"Completed", "skip":"Skipped"}
    if action not in allowed:
        flash("Invalid queue action.", "error")
        return redirect(url_for("home"))
    with get_db() as db:
        row=db.execute("""SELECT q.*,p.phone,p.full_name FROM queue_entries q
                          JOIN appointments a ON a.id=q.appointment_id
                          JOIN patients p ON p.id=a.patient_id WHERE q.id=?""",(entry_id,)).fetchone()
        if not row:
            flash("Queue entry not found.", "error")
            return redirect(url_for("home"))
        db.execute("UPDATE queue_entries SET status=? WHERE id=?",(allowed[action],entry_id))
    if action in ("serve","complete"):
        send_sms(row["phone"], f"Clinic queue update: your status is {allowed[action]}. Queue Q{row['queue_number']}.")
    flash(f"Queue Q{row['queue_number']} marked {allowed[action]}.", "success")
    return redirect(url_for("home"))

@app.route("/appointments")
def appointments():
    with get_db() as db:
        rows=db.execute("""SELECT a.*,p.full_name,p.phone,q.queue_number,q.status AS queue_status
        FROM appointments a JOIN patients p ON p.id=a.patient_id
        LEFT JOIN queue_entries q ON q.appointment_id=a.id
        ORDER BY a.appointment_date DESC,a.appointment_time""").fetchall()
    return render_template("appointments.html", rows=rows)

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
