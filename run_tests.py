"""
Bhoomi Kavach - automated test suite.
Run with:  python tests/run_tests.py
Uses Flask's test client against a temporary copy of the database.
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ["SECRET_KEY"] = "test-secret"
import app as app_module
from database.db import init_db


class BhoomiKavachTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        db_path = os.path.join(cls.tmp.name, "test.db")
        app_module.app.config["DATABASE"] = db_path
        app_module.app.config["WTF_CSRF_ENABLED"] = True
        init_db(app_module.app)
        app_module.app.config["TESTING"] = True
        cls.client = app_module.app.test_client()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _csrf(self, path):
        """Fetch a page and extract its CSRF token for form posts."""
        import re
        page = self.client.get(path).get_data(as_text=True)
        m = re.search(r'name="csrf_token" value="([^"]+)"', page)
        return m.group(1) if m else None

    def _register_and_login(self, phone="9876543210"):
        c = self.client
        c.post("/register", data={"name": "Test Farmer", "phone": phone,
                                "csrf_token": self._csrf("/register")},
               follow_redirects=True)
        c.post("/login", data={"phone": phone, "csrf_token": self._csrf("/login")},
               follow_redirects=True)
        # read the demo OTP from the OTP page
        page = c.get("/otp").get_data(as_text=True)
        import re
        m = re.search(r'demo-otp">(\d{6})<', page)
        self.assertIsNotNone(m, "OTP should be displayed in demo mode")
        otp = m.group(1)
        page = c.post("/otp", data={"otp": otp, "csrf_token": self._csrf("/otp")}, follow_redirects=True).get_data(as_text=True)
        self.assertIn("Welcome", page)
        return otp

    # ---------------- authentication ----------------
    def test_01_registration_and_login_with_otp(self):
        c = self.client
        r = c.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Bhoomi Kavach", r.get_data(as_text=True))

        # wrong OTP is rejected
        c.post("/register", data={"name": "Wrong OTP", "phone": "9876500000",
                                "csrf_token": self._csrf("/register")},
               follow_redirects=True)
        c.post("/login", data={"phone": "9876500000", "csrf_token": self._csrf("/login")},
               follow_redirects=True)
        page = c.post("/otp", data={"otp": "000000", "csrf_token": self._csrf("/otp")}, follow_redirects=True).get_data(as_text=True)
        self.assertIn("Incorrect OTP", page)
        # correct OTP works (fresh record)
        c.post("/login", data={"phone": "9876500000", "csrf_token": self._csrf("/login")},
               follow_redirects=True)
        page = c.get("/otp").get_data(as_text=True)
        import re
        otp = re.search(r'demo-otp">(\d{6})<', page).group(1)
        page = c.post("/otp", data={"otp": otp, "csrf_token": self._csrf("/otp")}, follow_redirects=True).get_data(as_text=True)
        self.assertIn("Welcome", page)
        c.get("/logout")

    def test_02_invalid_phone_rejected(self):
        c = self.client
        page = c.post("/login", data={"phone": "123", "csrf_token": self._csrf("/login")},
               follow_redirects=True).get_data(as_text=True)
        self.assertIn("valid 10-digit", page)

    def test_03_unauthorized_access_redirects(self):
        c = self.client
        c.get("/logout")
        r = c.get("/dashboard", follow_redirects=False)
        self.assertEqual(r.status_code, 302)  # redirected to login

    def test_04_otp_expired(self):
        from database.db import get_db  # sanity import; expiry logic uses timestamps
        c = self.client
        c.post("/register", data={"name": "Expiry", "phone": "9876511111",
                                "csrf_token": self._csrf("/register")},
               follow_redirects=True)
        c.post("/login", data={"phone": "9876511111", "csrf_token": self._csrf("/login")},
               follow_redirects=True)
        # force the latest OTP to be expired directly in the database
        import sqlite3
        conn = sqlite3.connect(app_module.app.config["DATABASE"])
        conn.execute("UPDATE otp_codes SET expires_at = '2000-01-01 00:00:00'")
        conn.commit(); conn.close()
        page = c.post("/otp", data={"otp": "123456", "csrf_token": self._csrf("/otp")}, follow_redirects=True).get_data(as_text=True)
        self.assertIn("OTP expired", page)

    def test_05_otp_attempt_limit(self):
        c = self.client
        c.post("/register", data={"name": "Attempts", "phone": "9876522222",
                                "csrf_token": self._csrf("/register")},
               follow_redirects=True)
        c.post("/login", data={"phone": "9876522222", "csrf_token": self._csrf("/login")},
               follow_redirects=True)
        page = ""
        for _ in range(4):
            page = c.post("/otp", data={"otp": "000000", "csrf_token": self._csrf("/otp")}, follow_redirects=True).get_data(as_text=True)
        self.assertIn("Too many wrong attempts", page)
        # even the CORRECT code is now rejected (attempts exhausted)
        import re
        page = c.get("/otp").get_data(as_text=True)
        otp = re.search(r'demo-otp">(\d{6})<', page).group(1)
        page = c.post("/otp", data={"otp": otp, "csrf_token": self._csrf("/otp")}, follow_redirects=True).get_data(as_text=True)
        self.assertIn("Too many wrong attempts", page)

    def test_05b_otp_correct_code_accepted(self):
        c = self.client
        c.post("/login", data={"phone": "9876522222", "csrf_token": self._csrf("/login")},
               follow_redirects=True)
        import re
        page = c.get("/otp").get_data(as_text=True)
        otp = re.search(r'demo-otp">(\d{6})<', page).group(1)
        page = c.post("/otp", data={"otp": otp, "csrf_token": self._csrf("/otp")}, follow_redirects=True).get_data(as_text=True)
        self.assertIn("Welcome", page)

    # ---------------- safety checker ----------------
    def test_06_rules_engine_classifications(self):
        from services import rules_engine as re_eng
        # GREEN: range rule (rice tillering urea 25-35), plan 30 kg/acre
        r = re_eng.check_input("rice", "tillering", "urea", 30, "kg", 1, "acre",
                               "top dressing")
        self.assertEqual(r["classification"], "GREEN")
        # YELLOW: below range
        r = re_eng.check_input("rice", "tillering", "urea", 20, "kg", 1, "acre",
                               "top dressing")
        self.assertEqual(r["classification"], "YELLOW")
        # RED: above range
        r = re_eng.check_input("rice", "tillering", "urea", 80, "kg", 1, "acre",
                               "top dressing")
        self.assertEqual(r["classification"], "RED")
        # Single-value rule (cotton sowing dap 40): below = YELLOW
        r = re_eng.check_input("cotton", "sowing", "dap", 30, "kg", 1, "acre", "basal")
        self.assertEqual(r["classification"], "YELLOW")
        # Single-value: exact = GREEN
        r = re_eng.check_input("cotton", "sowing", "dap", 40, "kg", 1, "acre", "basal")
        self.assertEqual(r["classification"], "GREEN")
        # Single-value: above = RED (no invented tolerance)
        r = re_eng.check_input("cotton", "sowing", "dap", 41, "kg", 1, "acre", "basal")
        self.assertEqual(r["classification"], "RED")
        # GREY: unknown combination
        r = re_eng.check_input("mango", "flowering", "urea", 10, "kg", 1, "acre", "basal")
        self.assertEqual(r["classification"], "GREY")

    def test_07_unit_conversion(self):
        from services import rules_engine as re_eng
        # 1 g = 0.001 kg, on 1 acre: rate 0.001 kg/acre -> below -> YELLOW
        r = re_eng.check_input("rice", "tillering", "urea", 1, "g", 1, "acre", "top dressing")
        self.assertEqual(r["classification"], "YELLOW")
        self.assertAlmostEqual(r["rate_per_acre"], 0.001, places=4)
        # hectare conversion: 60 kg on 1 ha = 24.28 kg/acre, just below the 25 minimum
        r = re_eng.check_input("rice", "tillering", "urea", 60, "kg", 1, "hectare",
                               "top dressing")
        self.assertEqual(r["classification"], "YELLOW")
        self.assertAlmostEqual(r["rate_per_acre"], 24.28, places=1)
        # 62 kg on 1 ha = 25.09 kg/acre -> inside the range -> GREEN
        r = re_eng.check_input("rice", "tillering", "urea", 62, "kg", 1, "hectare",
                               "top dressing")
        self.assertEqual(r["classification"], "GREEN")

    def test_08_nutrient_calculator(self):
        from services.nutrient_calculator import calculate_nutrients
        n = calculate_nutrients("urea", 100)
        self.assertAlmostEqual(n["N"], 46.0, places=1)
        n = calculate_nutrients("dap", 100)
        self.assertAlmostEqual(n["N"], 18.0, places=1)
        self.assertAlmostEqual(n["P2O5"], 46.0, places=1)
        n = calculate_nutrients("mop", 100)
        self.assertAlmostEqual(n["K2O"], 60.0, places=1)
        self.assertNotIn("P", n)  # P2O5 is not elemental P

    def test_09_demo_products_labels(self):
        from services import rules_engine as re_eng
        # Demo A range 20-30: three quantities give three colours
        r_green = re_eng.check_input("demo crop", "vegetative", "demo input a", 25, "kg",
                                     1, "acre", "", include_demo=True, demo_input="demo input a")
        r_yellow = re_eng.check_input("demo crop", "vegetative", "demo input a", 10, "kg",
                                      1, "acre", "", include_demo=True, demo_input="demo input a")
        r_red = re_eng.check_input("demo crop", "vegetative", "demo input a", 50, "kg",
                                   1, "acre", "", include_demo=True, demo_input="demo input a")
        self.assertEqual(r_green["classification"], "GREEN")
        self.assertEqual(r_yellow["classification"], "YELLOW")
        self.assertEqual(r_red["classification"], "RED")
        for r in (r_green, r_yellow, r_red):
            self.assertTrue(r["is_demo"])
            self.assertIn("DEMO", r["explanation"])
        # Demo B single value 25: exact green, below yellow, above red
        self.assertEqual(re_eng.check_input("demo crop", "vegetative", "demo input b",
                                            25, "kg", 1, "acre", "", include_demo=True,
                                            demo_input="demo input b")["classification"], "GREEN")
        self.assertEqual(re_eng.check_input("demo crop", "vegetative", "demo input b",
                                            10, "kg", 1, "acre", "", include_demo=True,
                                            demo_input="demo input b")["classification"], "YELLOW")
        self.assertEqual(re_eng.check_input("demo crop", "vegetative", "demo input b",
                                            40, "kg", 1, "acre", "", include_demo=True,
                                            demo_input="demo input b")["classification"], "RED")
        # Demo rules must never be found without include_demo
        r = re_eng.check_input("demo crop", "vegetative", "demo input a", 25, "kg",
                               1, "acre", "")
        self.assertEqual(r["classification"], "GREY")
        self.assertFalse(r["is_demo"])

    def test_10_checker_flow_via_web(self):
        self._register_and_login("9876533333")
        c = self.client
        page = c.post("/checker", data={
            "crop": "rice", "growth_stage": "tillering", "input_name": "urea",
            "planned_quantity": "80", "quantity_unit": "kg", "field_area": "2",
            "area_unit": "acre", "application_method": "top dressing",
            "csrf_token": self._csrf("/checker"),
        }, follow_redirects=True).get_data(as_text=True)
        self.assertIn("ABOVE RECOMMENDED RANGE", page)
        self.assertIn("VERIFIED", page)

    def test_11_demo_flow_via_web_shows_label(self):
        self._register_and_login("9876544444")
        c = self.client
        page = c.post("/checker", data={
            "crop": "demo crop", "growth_stage": "vegetative", "input_name": "demo input a",
            "planned_quantity": "50", "quantity_unit": "kg", "field_area": "1",
            "area_unit": "acre", "application_method": "",
            "demo_input": "demo input a",
            "csrf_token": self._csrf("/checker"),
        }, follow_redirects=True).get_data(as_text=True)
        self.assertIn("DEMO - NOT VERIFIED", page)

    def test_12_invalid_checker_inputs(self):
        self._register_and_login("9876555555")
        c = self.client
        page = c.post("/checker", data={
            "crop": "rice", "growth_stage": "tillering", "input_name": "urea",
            "planned_quantity": "abc", "quantity_unit": "kg", "field_area": "1",
            "area_unit": "acre",
            "csrf_token": self._csrf("/checker"),
        }, follow_redirects=True).get_data(as_text=True)
        self.assertIn("valid numbers", page)

    # ---------------- ai ----------------
    def test_13_ai_demo_fallback(self):
        from services.ai_service import ask_bhoomi_ai
        reply, is_demo = ask_bhoomi_ai("What is NPK?")
        self.assertTrue(is_demo)
        self.assertIn("DEMO", reply)
        self.assertNotIn("apply 50 kg", reply.lower())

    def test_14_ai_never_gives_doses(self):
        from services.ai_service import DEMO_RESPONSES
        for r in DEMO_RESPONSES:
            self.assertNotRegex(r.lower(), r"\bapply \d+ kg\b")

    # ---------------- profile / alternatives ----------------
    def test_15_profile_and_alternatives(self):
        self._register_and_login("9876566666")
        c = self.client
        c.post("/profile", data={
            "location": "Thanjavur", "preferred_language": "en",
            "farm_size": "2", "farm_size_unit": "acre", "crop": "rice",
            "soil_type": "red soil", "irrigation_type": "canal",
            "cattle_count": "3", "has_farmyard_manure": "on",
            "has_compost": "on", "budget_inr": "3000",
            "csrf_token": self._csrf("/profile"),
        }, follow_redirects=True)
        page = c.get("/alternatives").get_data(as_text=True)
        self.assertIn("Farmyard Manure (from your cattle)", page)
        self.assertIn("Low Budget", page)
        # a farmer with nothing gets the honest 'no inputs' suggestion
        self._register_and_login("9876577777")
        c2 = self.client
        c2.post("/profile", data={"cattle_count": "0", "budget_inr": "0",
                                  "csrf_token": self._csrf("/profile")},
                follow_redirects=True)
        page = c2.get("/alternatives").get_data(as_text=True)
        self.assertIn("No Organic Inputs Recorded Yet", page)

    # ---------------- weather ----------------
    def test_16_weather_warning_logic(self):
        import services.weather_service as ws
        from unittest.mock import patch
        import services.ai_service as ai_module
        import os as _os
        import requests
        _os.environ["OPENWEATHER_API_KEY"] = "test-key"
        fake = {"city": {"name": "Testville"},
            "list": [
                {"dt": 1700000000, "rain": {"3h": 2.5},
                 "main": {"temp": 28, "humidity": 70},
                 "wind": {"speed": 6},  # ~21.6 km/h
                 "weather": [{"description": "light rain"}]},
            ],
        }
        with patch.object(requests, "get") as mock_get:
            mock_get.return_value.status_code = 200
            mock_get.return_value.json.return_value = fake
            data = ws.get_weather("Testville")
        self.assertIsNotNone(data)
        self.assertTrue(data["rain_24h"])
        self.assertIn("Rain is forecast", data["warnings"][0])
        self.assertIn("Wind speed", data["warnings"][1])
        # no rain, low wind -> no warnings
        fake2 = dict(fake)
        fake2["list"] = [{"dt": 1700000000,
                          "main": {"temp": 30, "humidity": 50},
                          "wind": {"speed": 2},
                          "weather": [{"description": "clear sky"}]}]
        with patch.object(requests, "get") as mock_get:
            mock_get.return_value.status_code = 200
            mock_get.return_value.json.return_value = fake2
            data = ws.get_weather("Testville")
        self.assertEqual(data["warnings"], [])
        # API unavailable -> None (never treated as safe)
        with patch.object(requests, "get") as mock_get:
            mock_get.return_value.status_code = 500
            self.assertIsNone(ws.get_weather("Testville"))

    def test_17_weather_unavailable_page(self):
        self._register_and_login("9876588888")
        c = self.client
        # No OPENWEATHER_API_KEY in test env -> unavailable banner
        page = c.get("/weather?location=Chennai").get_data(as_text=True)
        self.assertIn("WEATHER DATA UNAVAILABLE", page)

    # ---------------- image upload ----------------
    def test_18_image_upload_validation(self):
        self._register_and_login("9876599999")
        c = self.client
        # invalid extension rejected
        from io import BytesIO
        page = c.post("/scan", data={
            "photo": (BytesIO(b"not an image"), "evil.txt"),
            "csrf_token": self._csrf("/scan")},
            follow_redirects=True).get_data(as_text=True)
        self.assertIn("Only JPG", page)
        # valid png accepted but vision API unavailable -> honest message
        png = bytes.fromhex(
            "89504e470d0a1a0a0000000d494844520000000100000001080600000"
            "01f15c4890000000d49444154789c626001000000ffff030000060005"
            "57bfabd40000000049454e44ae426082")
        page = c.post("/scan", data={
            "photo": (BytesIO(png), "crop.png"),
            "csrf_token": self._csrf("/scan")},
            follow_redirects=True).get_data(as_text=True)
        self.assertIn("currently unavailable", page)
        # the farmer cannot see another user's photo
        r = c.get("/uploads/1_123_fake.png")
        self.assertIn(r.status_code, (403, 404))

    # ---------------- diary / impact ----------------
    def test_19_diary_crud(self):
        self._register_and_login("9876600000")
        c = self.client
        c.post("/diary", data={
            "action": "add", "entry_type": "fertilizer", "input_name": "urea",
            "quantity": "45", "quantity_unit": "kg", "field_area": "1",
            "area_unit": "acre", "crop": "rice", "applied_on": "2026-12-01",
            "notes": "test", "csrf_token": self._csrf("/diary"),
        }, follow_redirects=True)
        page = c.get("/diary").get_data(as_text=True)
        self.assertIn("urea", page)
        # edit
        page = c.post("/diary", data={
            "action": "edit", "entry_id": "1", "entry_type": "fertilizer",
            "input_name": "urea", "quantity": "50", "quantity_unit": "kg",
            "field_area": "1", "area_unit": "acre", "crop": "rice",
            "applied_on": "2026-12-01", "notes": "edited",
            "csrf_token": self._csrf("/diary"),
        }, follow_redirects=True).get_data(as_text=True)
        self.assertIn("Diary entry updated", page)
        # delete
        page = c.post("/diary", data={"action": "delete", "entry_id": "1",
                                  "csrf_token": self._csrf("/diary")},
                      follow_redirects=True).get_data(as_text=True)
        self.assertIn("Diary entry deleted", page)

    def test_20_impact_score(self):
        from services import impact_service
        import sqlite3
        conn = sqlite3.connect(app_module.app.config["DATABASE"])
        conn.row_factory = sqlite3.Row
        db = conn
        # user 1 in this temp db has checks from earlier tests; compute for a fresh user
        conn.execute("INSERT INTO users (phone, name) VALUES ('9111100000', 'Score User')")
        uid = conn.execute("SELECT id FROM users WHERE phone='9111100000'").fetchone()["id"]
        conn.execute("INSERT INTO farmer_profiles (user_id, crop, soil_type, irrigation_type) "
                     "VALUES (?, 'rice', 'red soil', 'canal')", (uid,))
        conn.commit()
        score, factors = impact_service.calculate_impact_score(db, uid)
        self.assertGreaterEqual(score, 0)
        self.assertLessEqual(score, 100)
        self.assertTrue(len(factors) >= 3)
        # a RED check lowers the score vs a GREEN check
        conn.execute("INSERT INTO input_checks (user_id, crop, input_name, planned_quantity, "
                     "quantity_unit, field_area, area_unit, classification, is_demo, explanation) "
                     "VALUES (?, 'rice', 'urea', 80, 'kg', 1, 'acre', 'RED', 0, 'x')", (uid,))
        conn.commit()
        score_red, _ = impact_service.calculate_impact_score(db, uid)
        conn.execute("UPDATE input_checks SET classification='GREEN' WHERE user_id=?", (uid,))
        conn.commit()
        score_green, _ = impact_service.calculate_impact_score(db, uid)
        self.assertLess(score_red, score_green)
        conn.close()

    def test_21_user_data_isolation(self):
        # Farmer A cannot see farmer B's result page
        self._register_and_login("9876611111")
        c = self.client
        c.post("/checker", data={
            "crop": "rice", "growth_stage": "tillering", "input_name": "urea",
            "planned_quantity": "30", "quantity_unit": "kg", "field_area": "1",
            "area_unit": "acre", "application_method": "top dressing",
            "csrf_token": self._csrf("/checker"),
        }, follow_redirects=True)
        # find own result id, then log in as another user
        page = c.get("/dashboard").get_data(as_text=True)
        import re
        m = re.search(r'/result/(\d+)', page)
        self.assertIsNotNone(m)
        result_url = m.group(0)
        c.get("/logout")
        self._register_and_login("9876622222")
        page = c.get(result_url, follow_redirects=True).get_data(as_text=True)
        self.assertIn("not found", page)  # blocked access

    def test_20b_soil_card_note(self):
        from services import rules_engine as re_eng
        # Urea supplies N; a HIGH N card adds a caution note but keeps GREEN
        r = re_eng.check_input("rice", "tillering", "urea", 30, "kg", 1, "acre",
                               "top dressing", soil_card={"n": "600", "p": "", "k": ""})
        self.assertEqual(r["classification"], "GREEN")  # card never changes class
        self.assertIn("HIGH", r["soil_card_note"])
        self.assertIn("Nitrogen", r["soil_card_note"])
        # LOW N card: appropriate note
        r = re_eng.check_input("rice", "tillering", "urea", 30, "kg", 1, "acre",
                               "top dressing", soil_card={"n": "100", "p": "", "k": ""})
        self.assertIn("LOW", r["soil_card_note"])
        # DAP also maps to N (primary nutrient mapping, no guessing beyond it)
        r = re_eng.check_input("cotton", "sowing", "dap", 40, "kg", 1, "acre",
                               "basal", soil_card={"n": "300", "p": "", "k": ""})
        self.assertIn("MEDIUM", r["soil_card_note"])
        # Input with no nutrient mapping -> no note, no invented link
        r = re_eng.check_input("cotton", "vegetative", "neem oil", 750, "ml", 1,
                               "acre", "spray", soil_card={"n": "300", "p": "20", "k": "200"})
        self.assertIsNone(r["soil_card_note"])
        # Blank/unreadable card values -> no note
        r = re_eng.check_input("rice", "tillering", "urea", 30, "kg", 1, "acre",
                               "top dressing", soil_card={"n": "", "p": "", "k": ""})
        self.assertIsNone(r["soil_card_note"])

    def test_20c_previous_applications_note(self):
        from services import rules_engine as re_eng
        r = re_eng.check_input("rice", "tillering", "urea", 30, "kg", 1, "acre",
                               "top dressing", previous_applications="urea 10 days ago")
        self.assertIn("previous applications", r["previous_note"])
        self.assertIn("urea 10 days ago", r["previous_note"])
        # classification never changes because of the note
        self.assertEqual(r["classification"], "GREEN")

    def test_21b_csrf_rejected_without_token(self):
        self._register_and_login("9876633333")
        c = self.client
        # A POST without a CSRF token must be rejected with 400
        r = c.post("/profile", data={"location": "Evil"}, follow_redirects=False)
        self.assertEqual(r.status_code, 400)

    def test_22_theme_and_language(self):
        c = self.client
        page = c.get("/set_language/ta", follow_redirects=True).get_data(as_text=True)
        # Tamil translation renders on landing nav
        c.get("/set_language/ta")
        # language files are valid JSON with required keys
        import json
        for lang in ("en", "ta", "hi"):
            with open(os.path.join(os.path.dirname(app_module.__file__),
                                   "static", "i18n", f"{lang}.json"), encoding="utf-8") as f:
                data = json.load(f)
            self.assertIn("tagline", data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
