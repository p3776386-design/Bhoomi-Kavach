
"""
Bhoomi Kavach - Authentication routes
Phone number + mock OTP login.
No real SMS is sent. OTP is displayed in DEMO MODE.
"""

import random
import re
from datetime import datetime, timedelta
from functools import wraps

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    session,
    flash,
    current_app
)

from database.db import get_db

auth_bp = Blueprint("auth", __name__)

PHONE_RE = re.compile(r"^[6-9]\d{9}$")


def current_user():
    """Return the logged-in user, or None if the user no longer exists."""
    user_id = session.get("user_id")

    if not user_id:
        return None

    db = get_db()

    return db.execute(
        "SELECT * FROM users WHERE id = ?",
        (user_id,)
    ).fetchone()


def login_required(f):
    """Protect routes that require a valid logged-in user."""
    @wraps(f)
    def wrapper(*args, **kwargs):
        user = current_user()

        if user is None:
            session.clear()
            return redirect("/login")

        return f(*args, **kwargs)

    return wrapper


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()

        if not name or len(name) > 80:
            flash("Please enter your name.", "error")
            return render_template("register.html")

        if not PHONE_RE.match(phone):
            flash(
                "Please enter a valid 10-digit Indian mobile number.",
                "error"
            )
            return render_template("register.html")

        db = get_db()

        existing = db.execute(
            "SELECT id FROM users WHERE phone = ?",
            (phone,)
        ).fetchone()

        if existing:
            flash(
                "This number is already registered. Please login.",
                "error"
            )
            return redirect("/login")

        cursor = db.execute(
            "INSERT INTO users (phone, name) VALUES (?, ?)",
            (phone, name)
        )

        user_id = cursor.lastrowid

        db.execute(
            "INSERT INTO farmer_profiles (user_id) VALUES (?)",
            (user_id,)
        )

        db.commit()

        flash(
            "Account created. Please login with your phone number.",
            "success"
        )

        return redirect("/login")

    return render_template("register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        phone = request.form.get("phone", "").strip()

        if not PHONE_RE.match(phone):
            flash(
                "Please enter a valid 10-digit Indian mobile number.",
                "error"
            )
            return render_template("login.html")

        db = get_db()

        user = db.execute(
            "SELECT id FROM users WHERE phone = ?",
            (phone,)
        ).fetchone()

        if not user:
            flash(
                "No account found for this number. Please register first.",
                "error"
            )
            return render_template("login.html")

        otp = f"{random.randint(0, 999999):06d}"
        now = datetime.utcnow()

        db.execute(
            """
            INSERT INTO otp_codes (phone, code, expires_at)
            VALUES (?, ?, ?)
            """,
            (
                phone,
                otp,
                (
                    now + timedelta(
                        seconds=current_app.config["OTP_EXPIRY_SECONDS"]
                    )
                ).strftime("%Y-%m-%d %H:%M:%S")
            )
        )

        db.commit()

        session["otp_phone"] = phone
        session["demo_otp_display"] = otp

        return redirect("/otp")

    return render_template("login.html")


@auth_bp.route("/otp", methods=["GET", "POST"])
def verify_otp():
    phone = session.get("otp_phone")

    if not phone:
        return redirect("/login")

    if request.method == "POST":
        entered = request.form.get("otp", "").strip()

        db = get_db()

        record = db.execute(
            """
            SELECT * FROM otp_codes
            WHERE phone = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (phone,)
        ).fetchone()

        if record is None:
            flash("Please request a new OTP.", "error")
            return redirect("/login")

        if record["attempts"] >= current_app.config["OTP_MAX_ATTEMPTS"]:
            flash(
                "Too many wrong attempts. Please request a new OTP.",
                "error"
            )
            return redirect("/login")

        expiry = datetime.strptime(
            record["expires_at"],
            "%Y-%m-%d %H:%M:%S"
        )

        if datetime.utcnow() > expiry:
            flash("OTP expired. Please request a new one.", "error")
            return redirect("/login")

        if entered != record["code"]:
            db.execute(
                "UPDATE otp_codes SET attempts = attempts + 1 WHERE id = ?",
                (record["id"],)
            )
            db.commit()

            flash("Incorrect OTP. Please try again.", "error")
            return render_template("otp.html")

        user = db.execute(
            "SELECT * FROM users WHERE phone = ?",
            (phone,)
        ).fetchone()

        if user is None:
            session.clear()
            flash(
                "Your account could not be found. Please register again.",
                "error"
            )
            return redirect("/register")

        session.clear()
        session["user_id"] = user["id"]
        session["user_name"] = user["name"]

        return redirect("/dashboard")

    return render_template("otp.html")


@auth_bp.route("/resend_otp")
def resend_otp():
    phone = session.get("otp_phone")

    if not phone:
        return redirect("/login")

    db = get_db()

    otp = f"{random.randint(0, 999999):06d}"
    now = datetime.utcnow()

    db.execute(
        """
        INSERT INTO otp_codes (phone, code, expires_at)
        VALUES (?, ?, ?)
        """,
        (
            phone,
            otp,
            (
                now + timedelta(
                    seconds=current_app.config["OTP_EXPIRY_SECONDS"]
                )
            ).strftime("%Y-%m-%d %H:%M:%S")
        )
    )

    db.commit()

    session["demo_otp_display"] = otp

    return redirect("/otp")


@auth_bp.route("/logout")
def logout():
    session.clear()
    return redirect("/")
