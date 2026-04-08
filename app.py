from datetime import datetime, UTC
datetime.now(UTC)
from functools import wraps
from flask_login import UserMixin
from models import db, User, MoodEntry, EmergencyRequest, Appointment, Notification, Alert, CounsellingNote, CounsellorAvailability
from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_login import LoginManager, current_user, login_user, logout_user, login_required
from flask_mail import Mail, Message
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import logout_user

from models import (
    db,
    User,
    MoodEntry,
    EmergencyRequest,
    Notification,
    Alert,
    CounsellingNote,
    CounsellorAvailability,
    Appointment,
)


app = Flask(__name__)
app.secret_key = "secret123"

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///wellness.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

app.config["MAIL_SERVER"] = "smtp.gmail.com"
app.config["MAIL_PORT"] = 587
app.config["MAIL_USE_TLS"] = True
app.config["MAIL_USERNAME"] = "anele9638@gmail.com"
app.config["MAIL_PASSWORD"] = "zged ntrb zfhx dgos"
app.config["MAIL_DEFAULT_SENDER"] = "anele9638@gmail.com"

db.init_app(app)
mail = Mail(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# =========================
# helpers
# =========================

def get_day_name(date_string):
    return datetime.strptime(date_string, "%Y-%m-%d").strftime("%A")

def create_notification(user_id, subject, message): # Changed 'title' to 'subject'
    db.session.add(
        Notification(
            user_id=user_id,
            subject=subject,     # CHANGED FROM title=title
            message=message
        )
    )
    db.session.commit()


def simulate_alert(user, subject, message, appointment_id=None, channel="email"):
    db.session.add(
        Alert(
            channel=channel,
            subject=subject,
            message=message,
            user_id=user.id,
            appointment_id=appointment_id
        )
    )

    print("\n" + "=" * 50)
    print(f"SIMULATED {channel.upper()} SENT")
    print(f"To: {user.name} | {user.email if channel == 'email' else user.phone}")
    print(f"Subject: {subject}")
    print(f"Message: {message}")
    print("=" * 50 + "\n")

def calculate_risk(mood, stress_level, sleep_hours, academic_pressure):
    score = 0
    mood = (mood or "").strip().lower()

    if mood in ["anxious", "sad"]:
        score += 3
    elif mood in ["stressed", "overwhelmed", "angry"]:
        score += 2
    elif mood in ["okay", "tired"]:
        score += 1
    elif mood in ["happy", "calm", "good"]:
        score += 0

    if stress_level >= 9:
        score += 4
    elif stress_level >= 7:
        score += 3
    elif stress_level >= 5:
        score += 2
    elif stress_level >= 3:
        score += 1

    if sleep_hours < 3:
        score += 4
    elif sleep_hours < 5:
        score += 3
    elif sleep_hours < 6.5:
        score += 2
    elif sleep_hours < 8:
        score += 1

    if academic_pressure >= 9:
        score += 4
    elif academic_pressure >= 7:
        score += 3
    elif academic_pressure >= 5:
        score += 2
    elif academic_pressure >= 3:
        score += 1

    if mood in ["sad", "anxious"] and stress_level >= 8:
        score += 2

    if sleep_hours < 5 and academic_pressure >= 7:
        score += 2

    if stress_level >= 8 and academic_pressure >= 8:
        score += 2

    if score >= 11:
        risk_level = "High"
        recommendation = "Your responses suggest you may need immediate support. Please contact a counsellor or use the emergency help option as soon as possible."
    elif score >= 6:
        risk_level = "Medium"
        recommendation = "You may be experiencing some challenges. Consider booking a counselling appointment, getting rest, and using wellness resources."
    else:
        risk_level = "Low"
        recommendation = "You seem to be coping fairly well right now. Keep maintaining healthy habits and continue checking in regularly."

    return score, risk_level, recommendation
    
def check_repeated_low_moods(student_id):
    recent_entries = (
        # CHANGED: user_id -> student_id
        MoodEntry.query.filter_by(student_id=student_id)
        .order_by(MoodEntry.created_at.desc())
        .limit(3)
        .all()
    )

    if len(recent_entries) < 3:
        return False

    low_moods = ["Sad", "Anxious", "Stressed"]
    return all(entry.mood in low_moods for entry in recent_entries)


def login_required(f=None, role=None):
    def decorator(func):
        @wraps(func)
        def decorated_function(*args, **kwargs):
            if "user_id" not in session:
                flash("Please log in first.", "danger")
                return redirect(url_for("login"))

            if role and session.get("role") != role:
                flash("Access denied.", "danger")
                return redirect(url_for("login"))

            return func(*args, **kwargs)
        return decorated_function

    if callable(f):
        return decorator(f)

    return decorator

def send_registration_email(user):
    try:
        msg = Message(
            subject="Welcome to Mind Pulse",
            recipients=[user.email]
        )
        msg.body = f"""
Hello {user.name},

Welcome to Mind Pulse.

Your registration was successful, and your student account has now been created.

You can now log in and begin your journey with Mind Pulse by using your username:
{user.username}

We are glad to support you on your wellness journey.

Kind regards,
Mind Pulse Team
"""
        mail.send(msg)
        print(f"Welcome email sent to {user.email}")
    except Exception as e:
        print("Email sending failed:", e)
# =========================
# AUTH
# =========================

@app.route("/")
def home():
    return redirect(url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        selected_role = request.form.get("role")

        print("Username entered:", username)
        print("Role selected:", selected_role)

        if not username or not password or not selected_role:
            flash("Please fill in all fields.", "danger")
            return redirect(url_for("login"))

        user = User.query.filter_by(username=username).first()
        print("User found:", user)

        if user:
            print("Stored role:", user.role)
            print("Password hash in DB:", user.password)
            print("Password check:", check_password_hash(user.password, password))

        if user and check_password_hash(user.password, password):
            if user.role != selected_role:
                flash("Selected role does not match this account.", "danger")
                return redirect(url_for("login"))

            login_user(user)
            session["user_id"] = user.id
            session["role"] = user.role
            session["name"] = user.name

            print("Login successful")

            if user.role == "student":
                return redirect(url_for("student_dashboard"))
            elif user.role == "counsellor":
                return redirect(url_for("counsellor_dashboard"))
            elif user.role == "admin":
                return redirect(url_for("admin_dashboard"))

        flash("Invalid username or password.", "danger")

    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name")
        username = request.form.get("username")
        email = request.form.get("email")
        phone = request.form.get("phone")
        password = request.form.get("password")
        confirm_password = request.form.get("confirm_password")
        popia_consent = "popia_consent" in request.form
        popia_signed_name = request.form.get("popia_signed_name")

        if not name or not username or not email or not password or not confirm_password:
            flash("Please complete all required fields.", "danger")
            return redirect(url_for("register"))

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return redirect(url_for("register"))

        if not popia_consent:
            flash("You must accept the POPIA consent before registering.", "danger")
            return redirect(url_for("register"))

        if not popia_signed_name:
            flash("Please sign the POPIA consent with your full name.", "danger")
            return redirect(url_for("register"))

        existing_username = User.query.filter_by(username=username).first()
        if existing_username:
            flash("That username is already taken.", "danger")
            return redirect(url_for("register"))

        existing_email = User.query.filter_by(email=email).first()
        if existing_email:
            flash("That email is already registered.", "danger")
            return redirect(url_for("register"))

        new_user = User(
            name=name,
            username=username,
            email=email,
            phone=phone,
            password=generate_password_hash(password),
            role="student",
            popia_consent=popia_consent
        )

        db.session.add(new_user)
        db.session.commit()

        send_registration_email(new_user)

        flash("Registration successful. You can now log in and begin your Mind Pulse journey.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/logout")
def logout():
    logout_user()
    session.clear()
    flash("Logged out successfully.", "info")
    return redirect(url_for("login"))
# =========================
# STUDENT
# =========================

@app.route("/student_dashboard")
@login_required(role="student")
def student_dashboard():
    user = current_user

    moods = (
    MoodEntry.query.filter_by(student_id=user.id)
    .order_by(MoodEntry.created_at.desc())
    .all()
)
    appointments = (
        Appointment.query.filter_by(student_id=user.id)
        .order_by(Appointment.id.desc())
        .all()
    )

    return render_template(
        "student_dashboard.html",
        name=user.name,
        moods=moods,
        appointments=appointments
    )

@app.route("/mood", methods=["GET", "POST"])
@login_required(role="student") # Fixed: Use keyword 'role'
def mood():
    if request.method == "POST":
        # 1. Get and parse the data correctly
        selected_mood = request.form.get("mood")
        
        # Use .get() with parentheses and provide a default value to avoid errors
        try:
            stress_level = int(request.form.get("stress_level", 0))
            sleep_hours = float(request.form.get("sleep_hours", 0))
            academic_pressure = int(request.form.get("academic_pressure", 0))
        except ValueError:
            flash("Please enter valid numbers for stress, sleep, and pressure.", "danger")
            return redirect(url_for("mood"))

        note = request.form.get("note")
        anonymous = True if request.form.get("anonymous") else False

        if not selected_mood:
            flash("Please select a mood.", "danger")
            return redirect(url_for("mood"))

        # 2. Call the risk calculation (Defined above the route)
        risk_score, risk_level, recommendation = calculate_risk(
            selected_mood,
            stress_level,
            sleep_hours,
            academic_pressure
        )

        # 3. Create the Database Entry
        new_mood = MoodEntry(
            student_id=current_user.id,
            # ensure your MoodEntry model has these column names
            mood=selected_mood, 
            stress=stress_level,
            sleep_hours=sleep_hours,
            academic_pressure=academic_pressure,
            notes=note,
            recommendation=recommendation,
            risk_score=risk_score,
            risk_level=risk_level
        )

        db.session.add(new_mood)
        
        # 4. Handle Notifications for High Risk
        if risk_level == "High":
            counsellors = User.query.filter_by(role="counsellor").all()
            for counsellor in counsellors:
                create_notification(
                    counsellor.id,
                    "High Risk Alert",
                    f"A high-risk log has been submitted by {current_user.name}."
                )

        db.session.commit()
        flash(f"Wellness log submitted. Risk level: {risk_level}.", "success")
        return redirect(url_for("student_dashboard"))

    # If GET, just show the page
    return render_template("mood.html")

@app.route("/book_appointment", methods=["GET", "POST"])
def book_appointment():
    if not login_required("student"):
        return redirect(url_for("login"))

    counsellors = User.query.filter_by(role="counsellor").all()

    availability_map = {}
    for counsellor in counsellors:
        slots = CounsellorAvailability.query.filter_by(
            counsellor_id=counsellor.id,
            is_available=True
        ).all()
        availability_map[counsellor.id] = slots

    if request.method == "POST":
        appointment_date = request.form.get("appointment_date")
        appointment_time = request.form.get("appointment_time")
        reason = request.form.get("reason")
        counsellor_id = request.form.get("counsellor_id")
        meeting_type = request.form.get("meeting_type")
        meeting_location = request.form.get("meeting_location")
        meeting_link = request.form.get("meeting_link")

        if not appointment_date or not appointment_time or not reason or not counsellor_id or not meeting_type:
            flash("Please fill in all required fields.", "danger")
            return redirect(url_for("book_appointment"))

        day_name = get_day_name(appointment_date)
        
        available_slot = CounsellorAvailability.query.filter_by(
    counsellor_id=int(counsellor_id),
    day_of_week=day_name,
    is_available=True
).first()

        if not available_slot:
            flash("This counsellor is not available on that date.", "danger")
            return redirect(url_for("book_appointment"))

        room_name = None
        if meeting_type == "Online":
            room_name = f"wellness-{session['user_id']}-{counsellor_id}-{appointment_date.replace('-', '')}-{appointment_time.replace(':', '')}"
            meeting_link = url_for("online_meeting", room_name=room_name, _external=True)

        new_appointment = Appointment(
            appointment_date=appointment_date,
            appointment_time=appointment_time,
            reason=reason,
            meeting_type=meeting_type,
            meeting_location=meeting_location if meeting_type == "Physical" else None,
            meeting_link=meeting_link if meeting_type == "Online" else None,
            student_id=session["user_id"],
            counsellor_id=int(counsellor_id),
            status="Pending"
        )

        db.session.add(new_appointment)
        db.session.commit()

        student = User.query.get(session["user_id"])
        counsellor = User.query.get(int(counsellor_id))

        simulate_alert(
            student,
            "Appointment Booking Confirmation",
            f"Your {meeting_type.lower()} appointment for {appointment_date} at {appointment_time} has been booked.",
            new_appointment.id,
            "email"
        )

        simulate_alert(
            counsellor,
            "New Appointment Assigned",
            f"You have a new {meeting_type.lower()} appointment with {student.name} on {appointment_date} at {appointment_time}.",
            new_appointment.id,
            "email"
        )

        db.session.commit()

        flash("Appointment booked successfully.", "success")
        return redirect(url_for("student_dashboard"))

    return render_template(
        "book_appointment.html",
        counsellors=counsellors,
        availability_map=availability_map
    )

@app.route("/emergency", methods=["GET", "POST"])
@login_required("student")
def emergency():
    if request.method == "POST":
        message = request.form.get("message")
        anonymous = True if request.form.get("anonymous") else False

        if not message:
            flash("Please enter your emergency message.", "danger")
            return redirect(url_for("emergency"))

        emergency_request = EmergencyRequest(
            student_id=current_user.id,
            student_name=current_user.name,
            message=message,
            status="Pending"
            # is_anonymous=anonymous   # only include this if your model has this field
        )

        db.session.add(emergency_request)
        db.session.commit()

        counsellors = User.query.filter_by(role="counsellor").all()
        for counsellor in counsellors:
            create_notification(
                counsellor.id,
                "Emergency Request",
                "A new emergency request has been submitted."
            )

        db.session.commit()

        flash("Emergency request sent successfully.", "danger")
        return redirect(url_for("student_dashboard"))

    return render_template("emergency.html")

@app.route("/online_meeting/<room_name>")
def online_meeting(room_name):
    if "user_id" not in session:
        flash("Please log in first.", "warning")
        return redirect(url_for("login"))

    display_name = session.get("name", "Guest")
    return render_template("online_meeting.html", room_name=room_name, display_name=display_name)


# =========================
# COUNSELLOR
# =========================

@app.route("/counsellor_dashboard")
@login_required(role="counsellor")
def counsellor_dashboard():
    appointments = Appointment.query.filter_by(
        counsellor_id=current_user.id
    ).all()

    students = User.query.filter_by(role="student").all()

    unread_notifications = Notification.query.filter_by(
        user_id=current_user.id, 
        is_read=False
    ).all()

    low_risk_count = MoodEntry.query.filter_by(risk_level="Low").count()
    medium_risk_count = MoodEntry.query.filter_by(risk_level="Medium").count()
    high_risk_count = MoodEntry.query.filter_by(risk_level="High").count()

    for student in students:
        latest_mood = (
            # CHANGED: user_id -> student_id
            MoodEntry.query.filter_by(student_id=student.id) 
            # CHANGED: date_created -> created_at
            .order_by(MoodEntry.created_at.desc()) 
            .first()
        )

        student.latest_risk = latest_mood.risk_level if latest_mood else "None"
        student.repeated_low_mood = check_repeated_low_moods(student.id)
        student.missed_sessions = Appointment.query.filter_by(
            student_id=student.id,
            status="Missed"
        ).count()

    return render_template(
        "counsellor_dashboard.html",
        name=session["name"],
        appointments=appointments,
        students=students,
        unread_notifications=unread_notifications,
        low_risk_count=low_risk_count,
        medium_risk_count=medium_risk_count,
        high_risk_count=high_risk_count
    )


@app.route("/view_student_moods/<int:student_id>")
def view_student_moods(student_id):
    if not login_required("counsellor"):
        return redirect(url_for("login"))

    student = User.query.get_or_404(student_id)
    moods = (
        MoodEntry.query.filter_by(user_id=student_id)
        .order_by(MoodEntry.date_created.desc())
        .all()
    )

    return render_template(
        "view_student_moods.html",
        student=student,
        moods=moods
    )


@app.route("/add_note/<int:student_id>", methods=["GET", "POST"])
def add_note(student_id):
    if not login_required("counsellor"):
        return redirect(url_for("login"))

    student = User.query.get_or_404(student_id)

    if request.method == "POST":
        note_text = request.form.get("note")

        if not note_text:
            flash("Note cannot be empty.", "danger")
            return redirect(url_for("add_note", student_id=student.id))

        new_note = CounsellingNote(
            note=note_text,
            student_id=student.id,
            counsellor_id=session["user_id"]
        )

        db.session.add(new_note)
        db.session.commit()

        flash("Counselling note added successfully.", "success")
        return redirect(url_for("view_student_moods", student_id=student.id))

    return render_template("add_note.html", student=student)


@app.route("/update_appointment/<int:appointment_id>/<string:status>")
def update_appointment(appointment_id, status):
    if not login_required("counsellor"):
        return redirect(url_for("login"))

    appointment = Appointment.query.get_or_404(appointment_id)

    allowed = ["Approved", "Declined", "Rescheduled"]
    if status not in allowed:
        flash("Invalid appointment status.", "danger")
        return redirect(url_for("counsellor_dashboard"))

    appointment.status = status

    student = User.query.get(appointment.student_id)
    if student:
        create_notification(
            student.id,
            "Appointment Update",
            f"Your appointment on {appointment.appointment_date} at {appointment.appointment_time} has been {status.lower()}."
        )
        simulate_alert(
            student,
            "Appointment Update",
            f"Your appointment on {appointment.appointment_date} at {appointment.appointment_time} has been {status.lower()}.",
            appointment.id,
            "email"
        )

    db.session.commit()
    flash(f"Appointment {status.lower()} successfully.", "success")
    return redirect(url_for("counsellor_dashboard"))


@app.route("/mark_missed/<int:appointment_id>")
def mark_missed(appointment_id):
    if not login_required("counsellor"):
        return redirect(url_for("login"))

    appointment = Appointment.query.get_or_404(appointment_id)
    appointment.status = "Missed"

    student = User.query.get(appointment.student_id)
    if student:
        create_notification(
            student.id,
            "Missed Session",
            f"Your appointment on {appointment.appointment_date} at {appointment.appointment_time} was marked as missed."
        )

    db.session.commit()
    flash("Missed session recorded.", "warning")
    return redirect(url_for("counsellor_dashboard"))


@app.route("/run_reminders")
def run_reminders():
    if not login_required("counsellor"):
        return redirect(url_for("login"))

    appointments = Appointment.query.filter_by(status="Approved").all()
    reminders_sent = 0

    for appointment in appointments:
        student = User.query.get(appointment.student_id)
        counsellor = User.query.get(appointment.counsellor_id) if appointment.counsellor_id else None

        if student:
            msg = (
                f"Reminder: You have an appointment on "
                f"{appointment.appointment_date} at {appointment.appointment_time}."
            )
            simulate_alert(student, "Upcoming Appointment Reminder", msg, appointment.id, "email")
            create_notification(student.id, "Reminder", msg)
            reminders_sent += 1

        if counsellor:
            msg = (
                f"Reminder: You have a counselling session with {student.name if student else 'a student'} "
                f"on {appointment.appointment_date} at {appointment.appointment_time}."
            )
            simulate_alert(counsellor, "Upcoming Session Reminder", msg, appointment.id, "email")
            create_notification(counsellor.id, "Reminder", msg)
            reminders_sent += 1

    db.session.commit()
    flash(f"{reminders_sent} reminder alerts sent successfully.", "success")
    return redirect(url_for("counsellor_dashboard"))


@app.route("/notifications")
def notifications():
    if "user_id" not in session:
        flash("Please log in first.", "warning")
        return redirect(url_for("login"))

    notes = (
        Notification.query.filter_by(user_id=current_user.id)
        .order_by(Notification.sent_at.desc()) # CHANGED FROM date_created
        .all()
    )

    return render_template("notifications.html", notifications=notes)

@app.route("/alerts")
def alerts():
    if "user_id" not in session:
        flash("Please log in first.", "warning")
        return redirect(url_for("login"))

    user_alerts = (
        Alert.query.filter_by(user_id=session["user_id"])
        .order_by(Alert.date_created.desc())
        .all()
    )

    return render_template("alerts.html", alerts=user_alerts)


@app.route("/emergency_requests")
def emergency_requests():
    if not login_required("counsellor"):
        return redirect(url_for("login"))

    requests = EmergencyRequest.query.order_by(EmergencyRequest.created_at.desc()).all()
    return render_template("emergency_requests.html", requests=requests)


@app.route("/update_emergency_status/<int:request_id>/<string:new_status>")
def update_emergency_status(request_id, new_status):
    if not login_required("counsellor"):
        return redirect(url_for("login"))

    emergency_request = EmergencyRequest.query.get_or_404(request_id)
    allowed_statuses = ["New", "In Progress", "Resolved"]

    if new_status not in allowed_statuses:
        flash("Invalid status.", "danger")
        return redirect(url_for("emergency_requests"))

    emergency_request.status = new_status
    db.session.commit()

    flash(f"Emergency request marked as {new_status}.", "success")
    return redirect(url_for("emergency_requests"))

@app.route("/set_availability", methods=["GET", "POST"])
@login_required("counsellor")
def set_availability():
    if request.method == "POST":
        day_of_week = request.form.get("day_of_week")
        start_time = request.form.get("start_time")
        end_time = request.form.get("end_time")

        if not day_of_week or not start_time or not end_time:
            flash("Please fill in day, start time, and end time.", "danger")
            return redirect(url_for("set_availability"))

        new_availability = CounsellorAvailability(
            day_of_week=day_of_week,
            start_time=start_time,
            end_time=end_time,
            is_available=True,
            counsellor_id=session["user_id"]
        )

        db.session.add(new_availability)
        db.session.commit()
        flash("Availability added successfully.", "success")
        return redirect(url_for("set_availability"))

    availabilities = CounsellorAvailability.query.filter_by(
        counsellor_id=session["user_id"]
    ).all()

    day_order = {
        "Monday": 1,
        "Tuesday": 2,
        "Wednesday": 3,
        "Thursday": 4,
        "Friday": 5,
        "Saturday": 6,
        "Sunday": 7
    }

    availabilities = sorted(
        availabilities,
        key=lambda a: (day_order.get(a.day_of_week, 99), a.start_time)
    )

    return render_template("set_availability.html", availabilities=availabilities)

@app.route("/reschedule_appointment/<int:appointment_id>", methods=["GET", "POST"])
def reschedule_appointment(appointment_id):
    if not login_required("counsellor"):
        return redirect(url_for("login"))

    appointment = Appointment.query.get_or_404(appointment_id)

    if request.method == "POST":
        new_date = request.form.get("appointment_date")
        new_time = request.form.get("appointment_time")

        if not new_date or not new_time:
            flash("Please enter the new date and time.", "danger")
            return redirect(url_for("reschedule_appointment", appointment_id=appointment.id))

        day_name = get_day_name(new_date)
        availability = CounsellorAvailability.query.filter_by(
            counsellor_id=session["user_id"],
            day_of_week=day_name,
            is_available=True
        ).first()

        if not availability:
            flash("You are not available on that day.", "danger")
            return redirect(url_for("reschedule_appointment", appointment_id=appointment.id))

        appointment.appointment_date = new_date
        appointment.appointment_time = new_time
        appointment.status = "Rescheduled"

        student = User.query.get(appointment.student_id)
        if student:
            create_notification(
                student.id,
                "Appointment Rescheduled",
                f"Your appointment has been moved to {new_date} at {new_time}."
            )
            simulate_alert(
                student,
                "Appointment Rescheduled",
                f"Your appointment has been moved to {new_date} at {new_time}.",
                appointment.id,
                "email"
            )

        db.session.commit()
        flash("Appointment rescheduled successfully.", "success")
        return redirect(url_for("counsellor_dashboard"))

    return render_template("reschedule_appointment.html", appointment=appointment)

# =========================
# ADMIN
# =========================
@app.route("/admin_dashboard")
@login_required(role="admin")
def admin_dashboard():
    users = User.query.all()
    total_students = User.query.filter_by(role="student").count()
    total_counsellors = User.query.filter_by(role="counsellor").count()
    total_admins = User.query.filter_by(role="admin").count()
    total_moods = MoodEntry.query.count()
    total_appointments = Appointment.query.count()

    return render_template(
        "admin_dashboard.html",
        name=session["name"],
        users=users,
        total_students=total_students,
        total_counsellors=total_counsellors,
        total_admins=total_admins,
        total_moods=total_moods,
        total_appointments=total_appointments
    )

@app.route("/create_staff", methods=["POST"])
@login_required("admin")
def create_staff():
    name = request.form.get("name")
    username = request.form.get("username")
    password = request.form.get("password")
    role = request.form.get("role")

    if not name or not username or not password or not role:
        flash("Please fill in all staff account fields.", "danger")
        return redirect(url_for("admin_dashboard"))

    if role not in ["counsellor", "admin"]:
        flash("Invalid staff role selected.", "danger")
        return redirect(url_for("admin_dashboard"))

    existing_user = User.query.filter_by(username=username).first()
    if existing_user:
        flash("Username already exists.", "danger")
        return redirect(url_for("admin_dashboard"))

    new_user = User(
        name=name,
        username=username,
        password=generate_password_hash(password),
        role=role
    )

    db.session.add(new_user)
    db.session.commit()

    flash(f"{role.capitalize()} account created successfully.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/delete_user/<int:user_id>")
@login_required("admin")
def delete_user(user_id):
    user = User.query.get_or_404(user_id)

    if user.id == session["user_id"]:
        flash("You cannot delete your own account.", "danger")
        return redirect(url_for("admin_dashboard"))

    db.session.delete(user)
    db.session.commit()

    flash("User deleted successfully.", "success")
    return redirect(url_for("admin_dashboard"))

# =========================
# INIT DB
# =========================
@app.route("/force_create_users")
def force_create_users():
    db.drop_all() # Delete everything
    db.create_all() # Create fresh tables with NEW column names
    
    # Create test users
    c1 = User(
        username="counsellor1", 
        password=generate_password_hash("12345"), 
        role="counsellor",
        name="Dr. Smith"
    )
    s1 = User(
        username="anele", 
        password=generate_password_hash("12345"), 
        role="student",
        name="Anele"
    )
    
    db.session.add(c1)
    db.session.add(s1)
    db.session.commit()
    return "Users 'counsellor1' and 'anele' created with password '12345'!"

@app.route("/init_db")
def init_db():
    db.drop_all()
    db.create_all()

    student = User(
        username="anele",
        name="Anele",
        email="anele@student.com",
        phone="0711111111",
        password=generate_password_hash("1234"),
        role="student"
    )

    counsellor = User(
        username="counsellor1",
        name="Dr Khumalo",
        email="khumalo@wellness.com",
        phone="0722222222",
        password=generate_password_hash("1234"),
        role="counsellor"
    )

    admin = User(
        username="admin1",
        name="Admin",
        email="admin@mail.com",
        phone="0733333333",
        password=generate_password_hash("1234"),
        role="admin"
    )

    db.session.add(student)
    db.session.add(counsellor)
    db.session.add(admin)
    db.session.commit()

    return "Database initialized successfully!"


if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)
