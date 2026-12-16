"""
Bhoomi Kavach - Rules engine (the heart of the app)
Loads rules, converts units, and classifies a planned application as
GREEN / YELLOW / RED / GREY using verified rules only.
"""
import json
import os

# Units we accept, with conversion factors to a base unit.
# Weight base = kg, volume base = ml.
WEIGHT_TO_KG = {"kg": 1.0, "g": 0.001}
VOLUME_TO_ML = {"ml": 1.0, "l": 1000.0, "litre": 1000.0, "liter": 1000.0}
AREA_TO_ACRE = {"acre": 1.0, "hectare": 2.47105}

UNIT_FAMILIES = {
    "kg": WEIGHT_TO_KG, "g": WEIGHT_TO_KG,
    "ml": VOLUME_TO_ML, "l": VOLUME_TO_ML, "litre": VOLUME_TO_ML, "liter": VOLUME_TO_ML,
}

_rules_cache = None


def load_rules():
    """Load verified + demo rules from the JSON file (cached)."""
    global _rules_cache
    if _rules_cache is None:
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "rules", "rules_data.json")
        with open(path, "r", encoding="utf-8") as f:
            _rules_cache = json.load(f)
    return _rules_cache


def convert_to_base(quantity, unit):
    """Convert a quantity to base units (kg for weight, ml for volume).
    Returns (converted_value, family) or (None, None) for unknown units."""
    u = unit.strip().lower()
    if u in WEIGHT_TO_KG:
        return quantity * WEIGHT_TO_KG[u], "weight"
    if u in VOLUME_TO_ML:
        return quantity * VOLUME_TO_ML[u], "volume"
    return None, None


def rate_per_acre(quantity, quantity_unit, area, area_unit):
    """Return application rate in base unit per acre, or (None, error)."""
    base, family = convert_to_base(quantity, quantity_unit)
    if base is None:
        return None, "Unknown quantity unit"
    if area_unit.lower() not in AREA_TO_ACRE:
        return None, "Unknown area unit"
    acres = area * AREA_TO_ACRE[area_unit.lower()]
    if acres <= 0:
        return None, "Field area must be greater than zero"
    return base / acres, None


def rule_rate_base_value(rule):
    """Convert a rule's recommendation into base units for comparison."""
    if rule["unit"].lower().startswith("kg"):
        base, _ = convert_to_base(1, "kg")
        factor = 1.0  # rule is kg/acre, base is kg
    elif rule["unit"].lower().startswith("ml"):
        factor = 1.0  # rule is ml/acre, base is ml
    elif rule["unit"].lower().startswith("l"):
        factor = VOLUME_TO_ML["l"]  # litres -> ml
    else:
        factor = 1.0
    return factor


def classify(rule, rate_per_acre_value):
    """
    Compare a per-acre rate against a rule.
    Returns (classification, recommended_display, difference).
    Single-value rules use the exact value: below = YELLOW, above = RED.
    Range rules use min/max: within = GREEN.
    """
    factor = rule_rate_base_value(rule)
    recommended_display = format_recommendation(rule)

    values = []
    if rule.get("recommended_min") is not None:
        values.append(rule["recommended_min"] * factor)
    if rule.get("recommended_max") is not None:
        values.append(rule["recommended_max"] * factor)
    if rule.get("recommended_value") is not None:
        values.append(rule["recommended_value"] * factor)

    if not values:
        return "GREY", recommended_display, None

    if rule.get("recommended_value") is not None:
        exact = rule["recommended_value"] * factor
        diff = round(rate_per_acre_value - exact, 3)
        if rate_per_acre_value == exact:
            return "GREEN", recommended_display, diff
        if rate_per_acre_value < exact:
            return "YELLOW", recommended_display, diff
        return "RED", recommended_display, diff

    vmin = rule["recommended_min"] * factor if rule.get("recommended_min") is not None else None
    vmax = rule["recommended_max"] * factor if rule.get("recommended_max") is not None else None

    if vmin is not None and rate_per_acre_value < vmin:
        return "YELLOW", recommended_display, round(rate_per_acre_value - vmin, 3)
    if vmax is not None and rate_per_acre_value > vmax:
        return "RED", recommended_display, round(rate_per_acre_value - vmax, 3)
    return "GREEN", recommended_display, 0


# Fertilizer -> the Soil Health Card nutrient it mainly supplies.
# Only these three, well-established mappings are used; anything else is
# reported as "no nutrient link" rather than guessed.
RULE_NUTRIENT = {
    "urea": "N",
    "dap": "N",
    "mop": "K",
    "muriate of potash": "K",
    "nh4sulphate": "N",
    "ammonium sulphate": "N",
    "ssp": "P",
    "single super phosphate": "P",
}


def soil_card_note(rule, soil_card):
    """
    Build an honest note comparing the rule's nutrient with Soil Health Card
    values. Card values follow the standard SHC bands:
      N (kg/ha): Low <280, Medium 280-560, High >560
      P (kg/ha): Low <14, Medium 14-28, High >28   (as P2O5)
      K (kg/ha): Low <108, Medium 108-280, High >280 (as K2O)
    We never change the verified recommendation based on the card.
    """
    nutrient = RULE_NUTRIENT.get(rule["input_name"].strip().lower())
    if nutrient is None:
        return None
    try:
        value = float(soil_card.get(nutrient.lower(), ""))
    except (TypeError, ValueError):
        return None

    bands = {
        "N": (280, 560), "P": (14, 28), "K": (108, 280),
    }
    lo, hi = bands[nutrient]
    if value < lo:
        level = "LOW"
        hint = "so the recommended amount is appropriate for your field"
    elif value <= hi:
        level = "MEDIUM"
        hint = "so the recommended amount is a reasonable general guide"
    else:
        level = "HIGH"
        hint = ("which often means the crop needs less of this nutrient. Ask your "
                "local agriculture officer whether the full recommended amount is "
                "needed - we do not reduce the verified recommendation ourselves")
    nutrient_name = {"N": "Nitrogen (N)", "P": "Phosphate (P2O5)", "K": "Potash (K2O)"}[nutrient]
    return (f"Soil Health Card: your {nutrient_name} level is {level} "
            f"({value:g} kg/ha), {hint}.")


def format_recommendation(rule):
    if rule.get("recommended_value") is not None:
        return f"{rule['recommended_value']} {rule['unit']} (single recommended value)"
    if rule.get("recommended_min") is not None and rule.get("recommended_max") is not None:
        return f"{rule['recommended_min']} - {rule['recommended_max']} {rule['unit']}"
    return "Not specified"


def find_rule(crop, growth_stage, input_name, application_method, include_demo=False,
              demo_input=None):
    """
    Find the applicable rule. Verified rules are matched first.
    Demo rules only match the special demo product names.
    Returns (rule, is_demo) or (None, None).
    """
    name = input_name.strip().lower()
    crop_l = crop.strip().lower()
    stage_l = (growth_stage or "").strip().lower()
    method_l = (application_method or "").strip().lower()

    rules = load_rules()

    if include_demo and demo_input:
        for r in rules["demo_rules"]:
            if r["input_name"].lower() == demo_input.strip().lower():
                return r, True

    for r in rules["verified_rules"]:
        if (r["input_name"].lower() == name
                and r["crop"].lower() == crop_l
                and r["growth_stage"].lower() == stage_l
                and (r["application_method"].lower() in ("any", method_l, "")
                     or method_l == "")):
            return r, False

    return None, None


def check_input(crop, growth_stage, input_name, planned_quantity, quantity_unit,
                field_area, area_unit, application_method, include_demo=False,
                demo_input=None, soil_card=None, previous_applications=""):
    """
    Full safety check. Returns a dict with classification, rate, rule info
    and a farmer-friendly explanation.

    soil_card: optional dict with N/P/K values from a Soil Health Card.
    previous_applications: free-text note about recent applications.
    """
    result = {
        "classification": "GREY",
        "rate_per_acre": None,
        "recommended": None,
        "difference": None,
        "rule": None,
        "is_demo": False,
        "explanation": "",
        "nutrients": None,
        "error": None,
        "soil_card_note": None,
        "previous_note": None,
    }

    rate, err = rate_per_acre(planned_quantity, quantity_unit, field_area, area_unit)
    if err:
        result["error"] = err
        result["explanation"] = "We could not understand the quantity or area. Please check the values."
        return result
    result["rate_per_acre"] = round(rate, 3)

    rule, is_demo = find_rule(crop, growth_stage, input_name, application_method,
                              include_demo=include_demo, demo_input=demo_input)
    if rule is None:
        result["explanation"] = ("We do not have a verified recommendation for this crop, "
                                 "stage and input combination. Please consult your local "
                                 "agriculture officer before applying.")
        return result

    result["rule"] = rule
    result["is_demo"] = is_demo
    result["recommended"] = format_recommendation(rule)
    classification, _, diff = classify(rule, rate)
    result["classification"] = classification
    result["difference"] = diff

    if is_demo:
        result["explanation"] = ("This is a DEMO demonstration rule with fictional numbers. "
                                 "It exists only to show how the safety meter works. "
                                 "DEMO - NOT VERIFIED. Not real agricultural advice.")
    elif classification == "GREEN":
        result["explanation"] = ("The planned quantity is within the recommended range from "
                                 "the verified source. You may proceed, but always follow "
                                 "the product label too.")
    elif classification == "YELLOW":
        result["explanation"] = ("The planned quantity is BELOW the recommended amount. "
                                 "The crop may not get enough nutrition or protection. "
                                 "Consider checking the recommendation again.")
    else:
        result["explanation"] = ("The planned quantity is ABOVE the recommended amount. "
                                 "Applying too much can waste money, harm the soil and "
                                 "pollute water. Please reduce the quantity.")

    # Soil Health Card context: the planned nutrient supply is compared with the
    # card values. We never change the verified recommendation - we only add an
    # honest note about what the card says.
    if soil_card and not is_demo:
        result["soil_card_note"] = soil_card_note(rule, soil_card)
        if result["soil_card_note"]:
            result["explanation"] += " " + result["soil_card_note"]

    # Recent-application context: pure information, never changes classification.
    if previous_applications.strip():
        result["previous_note"] = (
            "You noted previous applications: \"" + previous_applications.strip() +
            "\". Repeated applications of the same input count towards the total for "
            "the season - keep this in mind.")
        result["explanation"] += " " + result["previous_note"]

    # nutrient breakdown for weight-based fertilizers only
    _, family = convert_to_base(planned_quantity, quantity_unit)
    if family == "weight":
        from services.nutrient_calculator import calculate_nutrients
        base, _ = convert_to_base(planned_quantity, quantity_unit)
        result["nutrients"] = calculate_nutrients(input_name, base)

    return result
