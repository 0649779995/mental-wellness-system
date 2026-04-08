from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()

class User(db.Model, UserMixin):
    __tablename__ = "user"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # student, counsellor, admin
    phone = db.Column(db.String(15))
    popia_consent = db.Column(db.Boolean, default=False)
    popia_signed_name = db.Column(db.String(120), nullable=True)
    popia_signed_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships with explicit foreign keys to avoid ambiguity
    appointments_as_student = db.relationship(
        "Appointment", 
        foreign_keys="Appointment.student_id", 
        backref="student_ref", 
        lazy=True
    )
    appointments_as_counsellor = db.relationship(
        "Appointment", 
        foreign_keys="Appointment.counsellor_id", 
        backref="counsellor_ref", 
        lazy=True
    )
    
class Alert(db.Model):
    __tablename__ = "alerts"

    id = db.Column(db.Integer, primary_key=True)
    channel = db.Column(db.String(20), nullable=False)  # email / sms
    subject = db.Column(db.String(150), nullable=False)
    message = db.Column(db.Text, nullable=False)
    date_created = db.Column(db.DateTime, default=datetime.utcnow)

    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    appointment_id = db.Column(db.Integer, db.ForeignKey("appointments.id"), nullable=True)


class CounsellingNote(db.Model):
    __tablename__ = "counselling_notes"

    id = db.Column(db.Integer, primary_key=True)
    note = db.Column(db.Text, nullable=False)
    date_created = db.Column(db.DateTime, default=datetime.utcnow)

    student_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    counsellor_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)


class CounsellorAvailability(db.Model):
    __tablename__ = "counsellor_availability"

    id = db.Column(db.Integer, primary_key=True)
    day_of_week = db.Column(db.String(20), nullable=False)
    start_time = db.Column(db.String(20), nullable=False)
    end_time = db.Column(db.String(20), nullable=False)
    is_available = db.Column(db.Boolean, default=True)

    counsellor_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    counsellor = db.relationship("User", backref="availabilities")

    def __repr__(self):
        return f"<Availability {self.day_of_week} {self.start_time}-{self.end_time} (Counsellor {self.counsellor_id})>"

    def is_on_day(self, day_name):
        return self.day_of_week.lower() == day_name.lower()    

class MoodEntry(db.Model):
    __tablename__ = "mood_entries"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
# Core mood information
    mood = db.Column(db.String(50), nullable=False)
    stress = db.Column(db.Integer, nullable=False)
    sleep_hours = db.Column(db.Float, nullable=False)
    academic_pressure = db.Column(db.Integer, nullable=False)

    # Notes and system feedback
    notes = db.Column(db.Text)
    recommendation = db.Column(db.Text)

    # Risk analysis
    risk_score = db.Column(db.Float, default=0)
    risk_level = db.Column(db.String(20), default="Low")

    # Created timestamp
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class EmergencyRequest(db.Model):
    __tablename__ = "emergency_requests"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    student_name = db.Column(db.String(120), nullable=False)
    message = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(30), default="Pending")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Appointment(db.Model):
    __tablename__ = "appointments"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    counsellor_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    student_name = db.Column(db.String(100))
    appointment_date = db.Column(db.Date, nullable=False)
    appointment_time = db.Column(db.Time)
    status = db.Column(db.String(20), default="Pending")
    reminder_sent = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime)

    student_user = db.relationship("User", foreign_keys=[student_id])
    counsellor_user = db.relationship("User", foreign_keys=[counsellor_id])

    student_user = db.relationship(
        "User", 
        foreign_keys=[student_id], 
        overlaps="appointments_as_student,student_ref"
    )
    
    counsellor_user = db.relationship(
        "User", 
        foreign_keys=[counsellor_id], 
        overlaps="appointments_as_counsellor,counsellor_ref"
    )


class Notification(db.Model):
    __tablename__ = "notification"

    id = db.Column(db.Integer, primary_key=True)
    # Ensure this is 'user_id' to match the query in your dashboard
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    subject = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    sent_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_read = db.Column(db.Boolean, default=False)