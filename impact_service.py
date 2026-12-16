"""
Bhoomi Kavach - Land Impact Score (indicative prototype score out of 100).
Based only on the farmer's actual recorded data in SQLite. This is NOT an
official soil-health measurement.
"""
from datetime import datetime


def calculate_impact_score(db, user_id):
    """
    Score factors (transparent and simple):
    + 25 if profile field information is filled (soil, irrigation, crop)
    + 25 for doing at least 3 safety checks (planning before applying)
    + up to 20 deducted for RED (above-range) results
    + up to 20 deducted for unverified/grey applications still applied
    + 30 baseline for keeping a diary of applications
    """
    profile = db.execute(
        "SELECT crop, soil_type, irrigation_type FROM farmer_profiles WHERE user_id = ?",
        (user_id,)).fetchone()
    checks = db.execute(
        "SELECT classification, COUNT(*) as c FROM input_checks WHERE user_id = ? "
        "GROUP BY classification", (user_id,)).fetchall()
    diary_count = db.execute(
        "SELECT COUNT(*) as c FROM farming_diary WHERE user_id = ?",
        (user_id,)).fetchone()["c"]

    by_class = {r["classification"]: r["c"] for r in checks}
    total_checks = sum(by_class.values())

    score = 0
    factors = []

    if profile and profile["crop"] and profile["soil_type"] and profile["irrigation_type"]:
        score += 25
        factors.append(("good", "Your field information is complete, which makes checks more accurate."))
    else:
        factors.append(("warn", "Complete your profile (crop, soil, irrigation) to improve your score."))

    if total_checks >= 3:
        score += 25
        factors.append(("good", f"You have completed {total_checks} safety checks. Planning before applying protects your land."))
    elif total_checks > 0:
        score += total_checks * 8
        factors.append(("warn", f"Only {total_checks} safety check(s) so far. Check every application before applying."))
    else:
        factors.append(("warn", "No safety checks yet. Use the safety checker before your next application."))

    red = by_class.get("RED", 0)
    if red:
        score -= min(20, red * 10)
        factors.append(("bad", f"{red} check(s) were above the recommended range. Excess inputs can harm your soil."))

    grey = by_class.get("GREY", 0)
    if grey:
        score -= min(20, grey * 7)
        factors.append(("warn", f"{grey} check(s) were unverified. Consult your agriculture officer for these inputs."))

    if diary_count > 0:
        score += 30
        factors.append(("good", f"You keep a farming diary ({diary_count} entries). Records help you improve every season."))
    else:
        factors.append(("warn", "Start using the farming diary to record what you apply."))

    score = max(0, min(100, score))
    return score, factors


def save_score(db, user_id, score):
    db.execute("INSERT INTO impact_scores (user_id, score) VALUES (?, ?)",
               (user_id, score))
    db.commit()


def score_history(db, user_id, limit=10):
    rows = db.execute(
        "SELECT score, calculated_at FROM impact_scores WHERE user_id = ? "
        "ORDER BY calculated_at DESC LIMIT ?", (user_id, limit)).fetchall()
    return [{"score": r["score"], "at": r["calculated_at"]} for r in reversed(rows)]
