from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from flask_mail import Mail
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta

from config import Config
from models import db, Counsellor, WellnessLog, EmergencyRequest, Appointment, Notification
from utils import calculate_risk_score, save_notification, send_email

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)
mail = Mail(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

@login_manager.user_loader
def load_user(user_id):
    return Counsellor.query.get(int(user_id))

@app.route("/")
def home():
    return redirect(url_for("login"))

@app.route("/setup")
def setup():
    db.create_all()

    existing = Counsellor.query.filter_by(work_email="counsellor@dut.ac.za").first()
    if not existing:
        counsellor = Counsellor(
            full_name="MR S Thompsons",
            work_email="counsellor@dut.ac.za",
            password_hash=generate_password_hash("12345")
        )
        db.session.add(counsellor)

        samples = [
            WellnessLog(student_name="Anele", student_email="anele@student.com", mood=2, stress=5, sleep_hours=4, notes="Exam stress"),
            WellnessLog(student_name="Thando", student_email="thando@student.com", mood=4, stress=2, sleep_hours=7, notes="Doing okay"),
            WellnessLog(student_name="Lebo", student_email="lebo@student.com", mood=1, stress=5, sleep_hours=3, notes="Very overwhelmed")
        ]

        for log in samples:
            score, level = calculate_risk_score(log.mood, log.stress, log.sleep_hours)
            log.risk_score = score
            log.risk_level = level
            db.session.add(log)

        db.session.add(EmergencyRequest(student_name="Lebo", student_email="lebo@student.com", message="I need urgent help"))
        db.session.add(EmergencyRequest(student_name="Anele", student_email="anele@student.com", message="I feel overwhelmed"))

        db.session.add(Appointment(student_name="Anele", student_email="anele@student.com", appointment_date=datetime.utcnow() + timedelta(days=1), status="Pending"))
        db.session.add(Appointment(student_name="Thando", student_email="thando@student.com", appointment_date=datetime.utcnow() + timedelta(days=2), status="Confirmed"))

        db.session.commit()

    return "Setup complete. Login with counsellor@dut.ac.za / 12345"

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        work_email = request.form["work_email"]
        password = request.form["password"]

        counsellor = Counsellor.query.filter_by(work_email=work_email).first()

        if counsellor and check_password_hash(counsellor.password_hash, password):
            login_user(counsellor)
            return redirect(url_for("counsellor_dashboard"))

        flash("Invalid work email or password.")

    return render_template("login.html")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Logged out successfully.")
    return redirect(url_for("login"))

@app.route("/counsellor")
@login_required
def counsellor_dashboard():
    print("LOADING NEW COUNSELLOR TEMPLATE")

    high_risk_logs = WellnessLog.query.filter_by(risk_level="High").order_by(WellnessLog.created_at.desc()).all()
    all_logs = WellnessLog.query.order_by(WellnessLog.created_at.desc()).all()
    emergency_requests = EmergencyRequest.query.order_by(EmergencyRequest.created_at.desc()).all()
    appointments = Appointment.query.order_by(Appointment.appointment_date.asc()).all()
    notifications = Notification.query.order_by(Notification.sent_at.desc()).all()

    low_count = WellnessLog.query.filter_by(risk_level="Low").count()
    medium_count = WellnessLog.query.filter_by(risk_level="Medium").count()
    high_count = WellnessLog.query.filter_by(risk_level="High").count()

    return render_template(
        "counsellor.html",
        counsellor_name=current_user.full_name,
        all_logs=all_logs,
        high_risk_logs=high_risk_logs,
        emergency_requests=emergency_requests,
        appointments=appointments,
        notifications=notifications,
        low_count=low_count,
        medium_count=medium_count,
        high_count=high_count,
        search=request.args.get("search", ""),
        risk_filter=request.args.get("risk", "")
    )
@app.route("/confirm_appointment/<int:appointment_id>")
@login_required
def confirm_appointment(appointment_id):
    appointment = Appointment.query.get_or_404(appointment_id)
    appointment.status = "Confirmed"
    db.session.commit()

    save_notification(
        "Appointment Confirmed",
        f"Appointment for {appointment.student_name} on {appointment.appointment_date} has been confirmed."
    )

    send_email(
        mail,
        appointment.student_email,
        "Appointment Confirmed",
        f"Hello {appointment.student_name}, your counselling appointment on {appointment.appointment_date} has been confirmed."
    )

    flash("Appointment confirmed and email sent.")
    return redirect(url_for("counsellor_dashboard"))

@app.route("/reschedule_appointment/<int:appointment_id>", methods=["POST"])
@login_required
def reschedule_appointment(appointment_id):
    appointment = Appointment.query.get_or_404(appointment_id)
    new_date = datetime.strptime(request.form["new_date"], "%Y-%m-%dT%H:%M")

    appointment.appointment_date = new_date
    appointment.status = "Rescheduled"
    db.session.commit()

    save_notification(
        "Appointment Rescheduled",
        f"Appointment for {appointment.student_name} has been moved to {new_date}."
    )

    send_email(
        mail,
        appointment.student_email,
        "Appointment Rescheduled",
        f"Hello {appointment.student_name}, your appointment has been moved to {new_date}."
    )

    flash("Appointment rescheduled and email sent.")
    return redirect(url_for("counsellor_dashboard"))

@app.route("/accept_emergency/<int:request_id>")
@login_required
def accept_emergency(request_id):
    emergency = EmergencyRequest.query.get_or_404(request_id)
    emergency.status = "Accepted"
    db.session.commit()

    save_notification(
        "Emergency Request Accepted",
        f"Emergency request from {emergency.student_name} has been accepted."
    )

    send_email(
        mail,
        emergency.student_email,
        "Emergency Request Accepted",
        f"Hello {emergency.student_name}, your emergency counselling request has been accepted."
    )

    flash("Emergency request accepted and email sent.")
    return redirect(url_for("counsellor_dashboard"))

@app.route("/run_reminders")
@login_required
def run_reminders():
    now = datetime.utcnow()
    next_day = now + timedelta(hours=24)

    appointments = Appointment.query.filter(
        Appointment.appointment_date >= now,
        Appointment.appointment_date <= next_day,
        Appointment.status == "Confirmed",
        Appointment.reminder_sent == False
    ).all()

    for appointment in appointments:
        save_notification(
            "Appointment Reminder",
            f"Reminder: {appointment.student_name} has an appointment on {appointment.appointment_date}."
        )

        send_email(
            mail,
            appointment.student_email,
            "Appointment Reminder",
            f"Reminder: Dear {appointment.student_name}, you have an appointment on {appointment.appointment_date}."
        )

        appointment.reminder_sent = True

    db.session.commit()
    flash("Reminders processed and emails sent.")
    return redirect(url_for("counsellor_dashboard"))

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)