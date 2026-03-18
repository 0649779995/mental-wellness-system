class Config:
    SECRET_KEY = "change_this_secret_key"
    SQLALCHEMY_DATABASE_URI = "sqlite:///counsellor_system.db"
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    MAIL_SERVER = "smtp.gmail.com"
    MAIL_PORT = 587
    MAIL_USE_TLS = True
    MAIL_USERNAME = "your_email@gmail.com"
    MAIL_PASSWORD = "your_app_password"
    MAIL_DEFAULT_SENDER = "your_email@gmail.com"
