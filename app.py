"""
BHOOMI KAVACH - Smart Agricultural Input Safety Assistant
CHECK BEFORE YOU APPLY.

Run with:  python app.py
"""
import hashlib
import hmac
import json
import os
import secrets 
from dotenv import load_dotenv
load_dotenv()
from flask import Flask, session, request, abort
from markupsafe import Markup

from config import Config
from database.db import init_db, get_db, close_db
from routes.auth import auth_bp
from routes.main import main_bp

app = Flask(__name__)
app.config.from_object(Config)

init_db(app)
app.teardown_appcontext(close_db)

# ---------------- CSRF protection ----------------
# Every state-changing form carries a hidden token bound to the user's session.
# POST requests without a matching token are rejected.
@app.context_processor
def csrf_context():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)
    field = Markup(
        '<input type="hidden" name="csrf_token" value="{}">'.format(
            session["csrf_token"]))
    return dict(csrf_field=field)


@app.before_request
def csrf_protect():
    if request.method == "POST":
        session_token = session.get("csrf_token")
        form_token = request.form.get("csrf_token", "")
        if not session_token or not form_token or \
                not hmac.compare_digest(session_token, form_token):
            abort(400, description="Invalid or missing CSRF token. Please reload the page.")


# ---------------- i18n helper (simple JSON translation files) ----------------
I18N_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "i18n")


@app.context_processor
def inject_translations():
    lang = session.get("lang", "en")
    path = os.path.join(I18N_DIR, f"{lang}.json")
    translations = {}
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            translations = json.load(f)

    def t(key):
        return translations.get(key, key)

    return dict(t=t, current_lang=lang)


@app.template_filter("titlecase")
def titlecase(s):
    return (s or "").title()


# ---------------- blueprints ----------------
app.register_blueprint(auth_bp)
app.register_blueprint(main_bp)


@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    # Serve uploaded crop photos only to the logged-in owner.
    from flask import send_from_directory
    if "user_id" not in session:
        abort(403)
    import sqlite3
    conn = sqlite3.connect(app.config["DATABASE"])
    row = conn.execute(
        "SELECT user_id FROM photo_scans WHERE filename = ?", (filename,)).fetchone()
    conn.close()
    if row is None or row[0] != session["user_id"]:
        abort(403)
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)


@app.route("/set_language/<lang>")
def set_language(lang):
    if lang in ("en", "ta", "hi"):
        session["lang"] = lang
    return request.referrer or "/"


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
