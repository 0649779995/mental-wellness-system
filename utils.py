from models import db, Notification
from flask_mail import Message

def calculate_risk_score(mood, stress, sleep_hours):
    score = 0

    if mood <= 2:
        score += 4
    elif mood == 3:
        score += 2

    if stress >= 4:
        score += 4
    elif stress == 3:
        score += 2

    if sleep_hours < 5:
        score += 3
    elif sleep_hours < 7:
        score += 1

    if score >= 8:
        level = "High"
    elif score >= 4:
        level = "Medium"
    else:
        level = "Low"

    return score, level

def save_notification(subject, message):
    notification = Notification(subject=subject, message=message)
    db.session.add(notification)
    db.session.commit()

def send_email(mail, recipient, subject, body):
    if recipient:
        msg = Message(subject, recipients=[recipient])
        msg.body = body
        mail.send(msg)