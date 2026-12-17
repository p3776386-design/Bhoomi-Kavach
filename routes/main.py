
"""
Bhoomi Kavach - Main application routes:
dashboard, checker, profile, chatbot, diary, weather, scan, impact, alternatives.
"""

import os
import time
from datetime import datetime

from flask import (
    Blueprint, render_template, request, redirect, session,
    flash, current_app
)
from werkzeug.utils import secure_filename

from database.db import get_db
from routes.auth import login_required, current_user
from services import rules_engine
from services.ai_service import ask_bhoomi_ai
from services.weather_service import get_weather
from services.image_service import allowed_file, analyze_crop_image
from services import impact_service

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    return render_template("index.html")


@main_bp.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    user = current_user()

    profile = db.execute(
        "SELECT * FROM farmer_profiles WHERE user_id = ?",
        (user["id"],)
    ).fetchone()

    checks = db.execute(
        "SELECT * FROM input_checks WHERE user_id = ? ORDER BY id DESC LIMIT 6",
        (user["id"],)
    ).fetchall()

    summary = db.execute(
        "SELECT classification, COUNT(*) as c FROM input_checks "
        "WHERE user_id = ? GROUP BY classification",
        (user["id"],)
    ).fetchall()

    summary_map = {r["classification"]: r["c"] for r in summary}

    diary_count = db.execute(
        "SELECT COUNT(*) as c FROM farming_diary WHERE user_id = ?",
        (user["id"],)
    ).fetchone()["c"]

    score, _ = impact_service.calculate_impact_score(db, user["id"])

    return render_template(
        "dashboard.html",
        user=user,
        profile=profile,
        checks=checks,
        summary=summary_map,
        diary_count=diary_count,
        score=score
    )


@main_bp.route("/checker", methods=["GET", "POST"])
@login_required
def checker():
    if request.method == "POST":
        try:
            crop = request.form.get("crop", "").strip()
            growth_stage = request.form.get("growth_stage", "").strip()
            input_name = request.form.get("input_name", "").strip()
            planned_quantity = float(request.form.get("planned_quantity", ""))
            quantity_unit = request.form.get("quantity_unit", "").strip().lower()
            field_area = float(request.form.get("field_area", ""))
            area_unit = request.form.get("area_unit", "").strip().lower()
            application_method = request.form.get("application_method", "").strip()
            demo_input = request.form.get("demo_input", "").strip()
            previous_applications = request.form.get(
                "previous_applications", ""
            ).strip()

            soil_card = {
                "n": request.form.get("soil_n", "").strip(),
                "p": request.form.get("soil_p", "").strip(),
                "k": request.form.get("soil_k", "").strip(),
            } if any([
                request.form.get("soil_n"),
                request.form.get("soil_p"),
                request.form.get("soil_k")
            ]) else None

        except ValueError:
            flash(
                "Please enter valid numbers for quantity and field area.",
                "error"
            )
            return render_template("checker.html")

        if not crop or not input_name or planned_quantity <= 0 or field_area <= 0:
            flash(
                "Please fill all required fields with valid values.",
                "error"
            )
            return render_template("checker.html")

        include_demo = bool(demo_input)

        result = rules_engine.check_input(
            crop,
            growth_stage,
            input_name,
            planned_quantity,
            quantity_unit,
            field_area,
            area_unit,
            application_method,
            include_demo=include_demo,
            demo_input=demo_input,
            soil_card=soil_card,
            previous_applications=previous_applications
        )

        if result["error"]:
            flash(result["explanation"], "error")
            return render_template("checker.html")

        db = get_db()
        user = current_user()

        cursor = db.execute(
            """
            INSERT INTO input_checks (
                user_id, crop, growth_stage, input_name,
                planned_quantity, quantity_unit, field_area,
                area_unit, application_method, classification,
                is_demo, explanation
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            RETURNING id
            """,
            (
                user["id"],
                crop,
                growth_stage,
                demo_input if include_demo else input_name,
                planned_quantity,
                quantity_unit,
                field_area,
                area_unit,
                application_method,
                result["classification"],
                int(result["is_demo"]),
                result["explanation"]
            )
        )

        check_id = cursor.fetchone()["id"]
        db.commit()

        return redirect(f"/result/{check_id}")

    return render_template("checker.html")


@main_bp.route("/result/<int:check_id>")
@login_required
def result(check_id):
    db = get_db()
    user = current_user()

    check = db.execute(
        "SELECT * FROM input_checks WHERE id = ? AND user_id = ?",
        (check_id, user["id"])
    ).fetchone()

    if not check:
        flash("Check not found.", "error")
        return redirect("/dashboard")

    result = rules_engine.check_input(
        check["crop"],
        check["growth_stage"],
        check["input_name"] if not check["is_demo"] else "unused",
        check["planned_quantity"],
        check["quantity_unit"],
        check["field_area"],
        check["area_unit"],
        check["application_method"],
        include_demo=bool(check["is_demo"]),
        demo_input=check["input_name"] if check["is_demo"] else None
    )

    return render_template(
        "result.html",
        check=check,
        result=result
    )


@main_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    db = get_db()
    user = current_user()

    profile_row = db.execute(
        "SELECT * FROM farmer_profiles WHERE user_id = ?",
        (user["id"],)
    ).fetchone()

    if request.method == "POST":

        def fnum(key):
            value = request.form.get(key, "").strip()
            try:
                return float(value) if value else None
            except ValueError:
                return None

        def fint(key):
            value = request.form.get(key, "").strip()
            try:
                return int(value) if value else 0
            except ValueError:
                return 0

        db.execute(
            """
            UPDATE farmer_profiles SET
                location = ?,
                preferred_language = ?,
                farm_size = ?,
                farm_size_unit = ?,
                crop = ?,
                soil_type = ?,
                irrigation_type = ?,
                cattle_count = ?,
                has_farmyard_manure = ?,
                has_compost = ?,
                has_vermicompost = ?,
                budget_inr = ?
            WHERE user_id = ?
            """,
            (
                request.form.get("location", "").strip(),
                request.form.get("preferred_language", "en"),
                fnum("farm_size"),
                request.form.get("farm_size_unit", "acre"),
                request.form.get("crop", "").strip(),
                request.form.get("soil_type", "").strip(),
                request.form.get("irrigation_type", "").strip(),
                fint("cattle_count"),
                1 if request.form.get("has_farmyard_manure") else 0,
                1 if request.form.get("has_compost") else 0,
                1 if request.form.get("has_vermicompost") else 0,
                fnum("budget_inr"),
                user["id"]
            )
        )

        db.commit()
        flash("Profile saved successfully.", "success")
        return redirect("/profile")

    return render_template(
        "profile.html",
        user=user,
        profile=profile_row
    )


@main_bp.route("/chat", methods=["GET", "POST"])
@login_required
def chat():
    db = get_db()
    user = current_user()

    if request.method == "POST":
        question = request.form.get("message", "").strip()

        if question:
            history = [
                dict(r) for r in db.execute(
                    "SELECT role, message FROM chat_messages "
                    "WHERE user_id = ? ORDER BY id DESC LIMIT 6",
                    (user["id"],)
                ).fetchall()
            ]

            history.reverse()

            reply, is_demo = ask_bhoomi_ai(question, history)

            db.execute(
                "INSERT INTO chat_messages (user_id, role, message) "
                "VALUES (?, ?, ?)",
                (user["id"], "user", question)
            )

            db.execute(
                "INSERT INTO chat_messages (user_id, role, message) "
                "VALUES (?, ?, ?)",
                (user["id"], "assistant", reply)
            )

            db.commit()

        return redirect("/chat")

    messages = db.execute(
        "SELECT * FROM chat_messages WHERE user_id = ? ORDER BY id",
        (user["id"],)
    ).fetchall()

    ai_configured = bool(
        current_app.config.get("GEMINI_API_KEY")
        or current_app.config.get("OPENAI_API_KEY")
    )

    return render_template(
        "chatbot.html",
        messages=messages,
        ai_configured=ai_configured
    )


@main_bp.route("/chat/clear", methods=["POST"])
@login_required
def chat_clear():
    db = get_db()

    db.execute(
        "DELETE FROM chat_messages WHERE user_id = ?",
        (session["user_id"],)
    )

    db.commit()
    return redirect("/chat")


@main_bp.route("/diary", methods=["GET", "POST"])
@login_required
def diary():
    db = get_db()
    user = current_user()

    if request.method == "POST":
        action = request.form.get("action", "add")

        if action == "delete":
            db.execute(
                "DELETE FROM farming_diary WHERE id = ? AND user_id = ?",
                (request.form.get("entry_id", 0), user["id"])
            )
            db.commit()
            flash("Diary entry deleted.", "success")

        elif action == "edit":
            try:
                db.execute(
                    """
                    UPDATE farming_diary SET
                        entry_type = ?, input_name = ?, quantity = ?,
                        quantity_unit = ?, field_area = ?, area_unit = ?,
                        crop = ?, applied_on = ?, notes = ?
                    WHERE id = ? AND user_id = ?
                    """,
                    (
                        request.form.get("entry_type", "fertilizer"),
                        request.form.get("input_name", ""),
                        float(request.form.get("quantity", 0)),
                        request.form.get("quantity_unit", "kg"),
                        float(request.form.get("field_area", 0) or 0),
                        request.form.get("area_unit", "acre"),
                        request.form.get("crop", ""),
                        request.form.get("applied_on", ""),
                        request.form.get("notes", ""),
                        request.form.get("entry_id", 0),
                        user["id"]
                    )
                )

                db.commit()
                flash("Diary entry updated.", "success")

            except ValueError:
                flash("Please enter valid numbers.", "error")

        else:
            try:
                db.execute(
                    """
                    INSERT INTO farming_diary (
                        user_id, entry_type, input_name, quantity,
                        quantity_unit, field_area, area_unit, crop,
                        applied_on, notes
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        user["id"],
                        request.form.get("entry_type", "fertilizer"),
                        request.form.get("input_name", ""),
                        float(request.form.get("quantity", 0)),
                        request.form.get("quantity_unit", "kg"),
                        float(request.form.get("field_area", 0) or 0),
                        request.form.get("area_unit", "acre"),
                        request.form.get("crop", ""),
                        request.form.get("applied_on", ""),
                        request.form.get("notes", "")
                    )
                )

                db.commit()
                flash("Diary entry added.", "success")

            except ValueError:
                flash("Please enter valid numbers.", "error")

    entries = db.execute(
        "SELECT * FROM farming_diary WHERE user_id = ? "
        "ORDER BY applied_on DESC, id DESC",
        (user["id"],)
    ).fetchall()

    return render_template(
        "diary.html",
        entries=entries,
        today=datetime.now().strftime("%Y-%m-%d")
    )


@main_bp.route("/weather")
@login_required
def weather():
    db = get_db()
    user = current_user()

    profile_row = db.execute(
        "SELECT location FROM farmer_profiles WHERE user_id = ?",
        (user["id"],)
    ).fetchone()

    location = request.args.get("location", "").strip() or (
        profile_row["location"] if profile_row else ""
    )

    data = get_weather(location) if location else None

    return render_template(
        "weather.html",
        weather=data,
        location=location
    )


@main_bp.route("/scan", methods=["GET", "POST"])
@login_required
def scan():
    db = get_db()
    user = current_user()

    if request.method == "POST":

        if "photo" not in request.files:
            flash("Please choose a photo.", "error")
            return redirect("/scan")

        file = request.files["photo"]

        if not file or not file.filename:
            flash("Please choose a photo.", "error")
            return redirect("/scan")

        if not allowed_file(file.filename):
            flash(
                "Only JPG, JPEG, PNG and WEBP images are allowed.",
                "error"
            )
            return redirect("/scan")

        filename = (
            f"{user['id']}_{int(time.time())}_"
            + secure_filename(file.filename)
        )

        filepath = os.path.join(
            current_app.config["UPLOAD_FOLDER"],
            filename
        )

        file.save(filepath)

        suggestion, is_ai = analyze_crop_image(filepath)

        cursor = db.execute(
            """
            INSERT INTO photo_scans (user_id, filename, ai_suggestion)
            VALUES (?, ?, ?)
            RETURNING id
            """,
            (user["id"], filename, suggestion)
        )

        scan_id = cursor.fetchone()["id"]
        db.commit()

        if not is_ai:
            flash(
                "Image analysis is currently unavailable. Please describe "
                "the crop issue manually (Bhoomi AI can still help).",
                "error"
            )

        return redirect(f"/scan_result/{scan_id}")

    return render_template("scan.html")


@main_bp.route("/scan_result/<int:scan_id>")
@login_required
def scan_result(scan_id):
    db = get_db()
    user = current_user()

    scan_row = db.execute(
        "SELECT * FROM photo_scans WHERE id = ? AND user_id = ?",
        (scan_id, user["id"])
    ).fetchone()

    if not scan_row:
        return redirect("/scan")

    return render_template(
        "scan_result.html",
        scan=scan_row
    )


@main_bp.route("/impact")
@login_required
def impact():
    db = get_db()
    user = current_user()

    score, factors = impact_service.calculate_impact_score(
        db, user["id"]
    )

    impact_service.save_score(db, user["id"], score)

    history = impact_service.score_history(db, user["id"])

    return render_template(
        "impact.html",
        score=score,
        factors=factors,
        history=history
    )


@main_bp.route("/alternatives")
@login_required
def alternatives():
    db = get_db()
    user = current_user()

    profile_row = db.execute(
        "SELECT * FROM farmer_profiles WHERE user_id = ?",
        (user["id"],)
    ).fetchone()

    suggestions = build_alternatives(profile_row)

    return render_template(
        "alternatives.html",
        profile=profile_row,
        suggestions=suggestions
    )


def build_alternatives(profile_row):
    """General, honest educational suggestions based on farmer information."""

    suggestions = []

    if profile_row is None:
        return suggestions

    if profile_row["cattle_count"] and profile_row["cattle_count"] > 0:
        suggestions.append({
            "title": "Farmyard Manure (from your cattle)",
            "text": (
                f"You have {profile_row['cattle_count']} cattle. Their dung "
                "and urine can be composted into farmyard manure, a gentle "
                "source of organic matter and nutrients for your soil. "
                "Exact replacement quantities need a nutrient analysis, "
                "so treat this as a general practice, not a verified dose."
            )
        })

    if profile_row["has_farmyard_manure"]:
        suggestions.append({
            "title": "Use Your Stored Farmyard Manure",
            "text": (
                "You already have farmyard manure available. Applying "
                "well-decomposed manure before sowing improves soil structure "
                "and water holding. General suggestion only - confirm "
                "quantities with your agriculture officer."
            )
        })

    if profile_row["has_compost"]:
        suggestions.append({
            "title": "Use Your Compost",
            "text": (
                "Your available compost can be applied around the base of "
                "plants to slowly feed the soil. General suggestion only."
            )
        })

    if profile_row["has_vermicompost"]:
        suggestions.append({
            "title": "Use Your Vermicompost",
            "text": (
                "Vermicompost is rich in fine, plant-available nutrients. "
                "You already have it available, so consider using it at "
                "sowing or as top dressing. General suggestion only."
            )
        })

    budget = profile_row["budget_inr"]

    if budget is not None:
        if budget < 5000:
            suggestions.append({
                "title": "Low Budget - Compost First",
                "text": (
                    "With a limited budget, compost and farmyard manure "
                    "made on the farm are usually the most affordable soil "
                    "builders. Buy only the small quantities of fertilizer "
                    "you actually need - run every purchase through the "
                    "safety checker first. General suggestion only."
                )
            })
        else:
            suggestions.append({
                "title": "Budget Planning",
                "text": (
                    "Plan your input spending before the season: check "
                    "every fertilizer with the safety checker, then buy "
                    "only what the verified recommendation requires. "
                    "Avoid excess that wastes money. General suggestion only."
                )
            })

    suggestions.append({
        "title": "Green Manure (grown on your own field)",
        "text": (
            "Green manure crops like sunn hemp (sannai) or daincha are "
            "grown and mixed into the soil before flowering. They add "
            "organic matter and nitrogen naturally. General suggestion "
            "only - not a verified dose."
        )
    })

    suggestions.append({
        "title": "Neem-Based Products",
        "text": (
            "Where pest pressure is low, neem-based products are a gentler "
            "first step than stronger chemicals. Always confirm the right "
            "product and quantity with verified recommendations or your "
            "agriculture officer."
        )
    })

    if (
        not profile_row["cattle_count"]
        and not profile_row["has_farmyard_manure"]
        and not profile_row["has_compost"]
        and not profile_row["has_vermicompost"]
    ):
        suggestions.append({
            "title": "No Organic Inputs Recorded Yet",
            "text": (
                "Your profile shows no cattle, manure or compost yet. "
                "If that changes, update your profile and this page will "
                "suggest ways to use them. You can also ask your local "
                "agriculture society about community compost availability."
            )
        })

    return suggestions
