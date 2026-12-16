"""
Bhoomi Kavach - Configuration
All settings in one place. API keys are read from environment variables
(see .env.example). Never put real keys in this file.
"""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Flask session secret. In development we fall back to a fixed value.
SECRET_KEY = os.environ.get("SECRET_KEY", "bhoomi-kavach-dev-secret-change-me")


class Config:
    SECRET_KEY = SECRET_KEY
    DATABASE = os.path.join(BASE_DIR, "database", "bhoomi_kavach.db")
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # max upload size: 5 MB

    # Secure session cookies
    SESSION_COOKIE_HTTPONLY = True   # JavaScript cannot read the session cookie
    SESSION_COOKIE_SAMESITE = "Lax"  # CSRF defence-in-depth for cross-site posts
    SESSION_COOKIE_SECURE = os.environ.get("FLASK_ENV") == "production"

    # OTP settings
    OTP_LENGTH = 6
    OTP_EXPIRY_SECONDS = 300        # OTP valid for 5 minutes
    OTP_MAX_ATTEMPTS = 3            # after 3 wrong attempts a new OTP is needed

    # Weather: rain within 24h and wind above this speed block application.
    # This is a prototype threshold, NOT a universal agricultural standard.
    WIND_LIMIT_KMPH = float(os.environ.get("WIND_LIMIT_KMPH", 15))

    # AI keys (optional). If missing, the app runs in clearly-labelled demo mode.
    OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
    OPENWEATHER_API_KEY = os.environ.get("OPENWEATHER_API_KEY", "")
