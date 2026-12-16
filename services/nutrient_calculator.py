"""
Bhoomi Kavach - Fertilizer nutrient calculator
Converts fertilizer quantity into N / P2O5 / K2O contributions.
NOTE: P2O5 and K2O are fertilizer-industry oxide forms, NOT elemental
phosphorus or potassium. We keep the oxide form in all outputs.
All percentages are typical handbook values (educational use).
"""

# Typical nutrient content (% by weight)
NUTRIENT_CONTENT = {
    "urea": {"N": 46},
    "dap": {"N": 18, "P2O5": 46},
    "mop": {"K2O": 60},           # muriate of potash
    "ssp": {"P2O5": 16, "S": 11}, # single super phosphate
    "nh4sulphate": {"N": 20.6},   # ammonium sulphate
    "muriate of potash": {"K2O": 60},
    "single super phosphate": {"P2O5": 16, "S": 11},
    "ammonium sulphate": {"N": 20.6},
}


def calculate_nutrients(input_name, quantity_kg):
    """Return dict of N / P2O5 / K2O in kg for the given fertilizer quantity."""
    key = input_name.strip().lower().replace(" ", "")
    if key not in NUTRIENT_CONTENT:
        # try the original name too
        key = input_name.strip().lower()
    content = NUTRIENT_CONTENT.get(key, {})
    return {
        nutrient: round(quantity_kg * pct / 100.0, 2)
        for nutrient, pct in content.items()
    }
