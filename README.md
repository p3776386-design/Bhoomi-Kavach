# BHOOMI KAVACH — Check Before You Apply

A smart agricultural input safety assistant for farmers. Enter the fertilizer or
pesticide you plan to apply — Bhoomi Kavach compares your planned quantity with
verified recommendations and shows a clear GREEN / YELLOW / RED / GREY result
**before** you spend money or touch your soil.

---

## Features

| Feature | Status |
|---|---|
| Phone number + mock OTP login (DEMO MODE, shown on screen) | Working |
| Farmer profile (location, crop, soil, cattle, compost, budget) | Working |
| Agricultural input safety checker (core feature) | Working |
| Animated green/yellow/red/grey safety meter | Working |
| Verified rules engine (TNAU-sourced) | Working |
| Demo Input A / B / C with DEMO – NOT VERIFIED labels | Working |
| Nutrient calculator (N / P₂O₅ / K₂O) | Working |
| Soil Health Card N-P-K context notes | Working |
| Bhoomi AI chatbot (English/Tamil) | Working (live AI needs an API key) |
| Voice input (browser speech recognition) | Working (browser-dependent) |
| Natural & budget-friendly alternatives | Working |
| Farming diary (add / edit / delete) | Working |
| Weather forecast + DO NOT APPLY NOW warnings | Working (needs an API key) |
| Crop photo upload + optional vision AI | Working (vision needs an API key) |
| Land Impact Score (indicative, /100) | Working |
| Light/dark mode, English / Tamil / Hindi | Working |
| CSRF protection, session security, per-user data isolation | Working |

---

## Technology

- **Backend:** Python 3 + Flask
- **Database:** SQLite (created automatically at first run)
- **Frontend:** Server-rendered HTML templates, CSS, minimal JavaScript
- **Charts:** CSS-based history bars (no heavy libraries)
- **Icons:** Bootstrap Icons (loaded from CDN)

---

## Installation

### 1. Create and activate a virtual environment

**Linux / macOS:**

```bash
cd bhoomi_kavach
python3 -m venv venv
source venv/bin/activate
```

**Windows:**

```bash
cd bhoomi_kavach
python -m venv venv
venv\Scripts\activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment variables (optional)

Copy the example file and fill in keys if you want the live features:

```bash
cp .env.example .env      # Windows: copy .env.example .env
```

Then edit `.env` and set any of:

| Variable | What it enables | Without it |
|---|---|---|
| `SECRET_KEY` | Secure session signing — **set this for any real use** | Dev fallback (warning: not for production) |
| `OPENAI_API_KEY` | Bhoomi AI live answers + crop photo vision analysis | Clearly-labelled DEMO MODE answers |
| `OPENWEATHER_API_KEY` | Live weather forecast + application warnings | "WEATHER DATA UNAVAILABLE" banner |
| `WIND_LIMIT_KMPH` | Wind warning threshold (default 15) | 15 km/h prototype default |

A free OpenWeatherMap key can be obtained at openweathermap.org (free tier).
An OpenAI key enables the AI chat and photo analysis. **No feature pretends to
work without its key** — missing data is always labelled honestly.

### 4. Run the application

```bash
python app.py
```

Open **http://localhost:5000** in your browser. The SQLite database is created
automatically in `database/` on first run.

---

## How to use (farmer walkthrough)

1. **Register** with your name and a 10-digit Indian mobile number.
2. **Login** with the same number. A 6-digit OTP is shown on screen
   (DEMO MODE — no real SMS is sent). Enter it to continue.
3. **Complete your profile** — crop, soil type, farm size, cattle count,
   compost availability and budget. This powers the natural alternatives page.
4. **Run a safety check** — enter crop, growth stage, field area, the input
   name, planned quantity and units. Optionally add Soil Health Card N-P-K
   values and notes about previous applications.
5. **Read the result** — the animated meter shows GREEN (within the verified
   recommendation), YELLOW (below it), RED (above it) or GREY (unverified —
   no rule exists, so we never guess). Verified results show the source,
   source URL and verification date.
6. **Try the demo inputs** — on the checker form, pick Demo Input A, B or C.
   These fictional products demonstrate all three meter colours. Every demo
   result is labelled **DEMO – NOT VERIFIED**.
7. **Record applications** in the farming diary, check the weather before
   spraying, and track your Land Impact Score over time.

---

## Project structure

```
bhoomi_kavach/
├── app.py                  # Application entry point, CSRF, i18n wiring
├── config.py               # Configuration (keys read from environment)
├── requirements.txt
├── .env.example            # Template for API keys
├── database/
│   ├── db.py               # SQLite schema + connection helpers
│   └── bhoomi_kavach.db    # Created automatically at first run
├── routes/
│   ├── auth.py             # Register, login, OTP, logout
│   └── main.py             # Dashboard, checker, diary, weather, etc.
├── services/
│   ├── rules_engine.py     # Classification logic (the heart of the app)
│   ├── nutrient_calculator.py
│   ├── ai_service.py       # Bhoomi AI (OpenAI or demo fallback)
│   ├── weather_service.py  # OpenWeatherMap integration
│   ├── image_service.py    # Crop photo analysis (optional vision)
│   └── impact_service.py   # Land Impact Score
├── rules/
│   └── rules_data.json     # Verified rules + demo rules (editable)
├── templates/              # All HTML pages
├── static/
│   ├── css/style.css       # Village-inspired theme, light/dark
│   ├── js/app.js           # Theme toggle
│   └── i18n/               # en.json, ta.json, hi.json translations
├── uploads/                # Crop photos (per-user, owner-only access)
└── tests/
    └── run_tests.py        # 26 automated tests
```

---

## Running the tests

```bash
python tests/run_tests.py
```

All 26 tests should pass. See `TEST_RESULTS.md` for the full results of the
most recent run, including the manual walkthrough checklist.

---

## Safety and honesty rules built into the app

- Single-value recommendations classify **exactly** — no invented tolerance.
- Unknown crop/input combinations return GREY (unverified), never a guess.
- Demo rules are stored separately from verified rules and can never produce
  a "VERIFIED" label.
- The AI assistant never invents fertilizer or pesticide doses.
- Photo analysis never produces dose recommendations and is always labelled
  "AI SUGGESTION – UNCONFIRMED".
- Missing weather data shows "WEATHER DATA UNAVAILABLE" — it is never treated
  as safe conditions.
- The 15 km/h wind threshold is a prototype value, not a universal
  agricultural standard.

---

## Security notes

- Phone-number validation with regex; OTPs expire after 5 minutes with a
  3-attempt limit.
- CSRF tokens on every state-changing form, verified with constant-time
  comparison.
- Session cookie: HttpOnly + SameSite=Lax (Secure in production).
- All SQL uses parameterized queries — no string-built SQL anywhere.
- Uploaded photos are only served to the farmer who uploaded them.
- Each farmer sees only their own checks, diary, chat and scans.
- API keys live in environment variables, never in source code.
