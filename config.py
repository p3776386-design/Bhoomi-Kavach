
"""
Bhoomi Kavach - Configuration
All settings in one place.
API keys are read from environment variables.
Never put real API keys in this file.
"""

import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Flask session secret
SECRET_KEY = os.environ.get(
    "SECRET_KEY",
    "bhoomi-kavach-dev-secret-change-me"
)


class Config:

    SECRET_KEY = SECRET_KEY

    # Database storage
    DATABASE = (
        "/tmp/bhoomi_kavach.db"
        if os.environ.get("VERCEL")
        else os.path.join(
            BASE_DIR,
            "database",
            "bhoomi_kavach.db"
        )
    )

    # Upload storage
    UPLOAD_FOLDER = (
        "/tmp/bhoomi_kavach_uploads"
        if os.environ.get("VERCEL")
        else os.path.join(BASE_DIR, "uploads")
    )

    MAX_CONTENT_LENGTH = 5 * 1024 * 1024

    # Secure session cookies
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    SESSION_COOKIE_SECURE = (
        os.environ.get("VERCEL") == "1"
        or os.environ.get("FLASK_ENV") == "production"
    )

    # OTP settings
    OTP_LENGTH = 6
    OTP_EXPIRY_SECONDS = 300
    OTP_MAX_ATTEMPTS = 3

    # Weather settings
    WIND_LIMIT_KMPH = float(
        os.environ.get("WIND_LIMIT_KMPH", 15)
    )

    # API keys
    OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
    OPENWEATHER_API_KEY = os.environ.get(
        "OPENWEATHER_API_KEY", ""
    )
