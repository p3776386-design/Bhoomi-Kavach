# BHOOMI KAVACH — Test Results

Date of last run: 2026-12-13
Command: `python tests/run_tests.py`
Result: **All 26 tests PASS** (plus a 52-point manual walkthrough, below).
Nothing in this document is claimed without having actually been executed.

---

## Automated test results (26/26 passing)

### Authentication (7 tests)

| # | Test | What it verifies | Result |
|---|---|---|---|
| 01 | Registration and login with OTP | Landing renders; wrong OTP rejected; correct OTP opens dashboard | PASS |
| 02 | Invalid phone rejected | `"123"` → "valid 10-digit" error | PASS |
| 03 | Unauthorized access redirects | `/dashboard` while logged out → 302 to login | PASS |
| 04 | OTP expiry | Expired OTP record → "OTP expired" | PASS |
| 05 | OTP attempt limit | 3 wrong attempts then correct code → "Too many wrong attempts" | PASS |
| 05b | Correct code accepted | Fresh OTP with correct code → dashboard | PASS |
| 21b | CSRF rejected without token | POST without CSRF token → 400 | PASS |

### Safety checker (5 tests)

| # | Test | What it verifies | Result |
|---|---|---|---|
| 06 | Rules engine classifications | GREEN/YELLOW/RED on range rules; single-value exact=GREEN, below=YELLOW, above=RED (41 vs 40 → RED, no tolerance); unknown combo → GREY | PASS |
| 07 | Unit conversion | 1 g → 0.001 kg/acre; 60 kg on 1 ha → 24.28 kg/acre → YELLOW; 62 kg → GREEN | PASS |
| 10 | Checker flow via web | RED result page renders with VERIFIED label | PASS |
| 12 | Invalid inputs | Non-numeric quantity → friendly error | PASS |
| 11 | Demo label via web | Demo check page shows "DEMO - NOT VERIFIED" | PASS |

### Demo mode (1 test)

| # | Test | What it verifies | Result |
|---|---|---|---|
| 09 | Demo products and separation | Demo A/B/C produce GREEN/YELLOW/RED as designed; every result flagged `is_demo` with "DEMO" in explanation; demo rules never match without explicit demo selection (returns GREY) | PASS |

### Nutrient calculator (1 test)

| # | Test | What it verifies | Result |
|---|---|---|---|
| 08 | Nutrient math | Urea 100 kg → 46 N; DAP → 18 N + 46 P2O5; MOP → 60 K2O; P2O5 never reported as elemental P | PASS |

### Soil Health Card and previous applications (2 tests)

| # | Test | What it verifies | Result |
|---|---|---|---|
| 20b | Soil card notes | HIGH/LOW/MEDIUM bands mapped from card values; note added to explanation; card never changes the classification; inputs with no nutrient mapping get no note; blank values get no note | PASS |
| 20c | Previous applications | Note echoes the farmer's text and never changes classification | PASS |

### AI (2 tests)

| # | Test | What it verifies | Result |
|---|---|---|---|
| 13 | Demo fallback | Without an API key: reply labelled DEMO, no invented doses | PASS |
| 14 | No doses in demo answers | No "apply N kg" pattern in any fallback response | PASS |

### Profile and alternatives (1 test)

| # | Test | What it verifies | Result |
|---|---|---|---|
| 15 | Profile-driven alternatives | Cattle=3 → farmyard manure suggestion; budget 3000 → low-budget advice; farmer with nothing → honest "No Organic Inputs Recorded Yet" | PASS |

### Weather (2 tests)

| # | Test | What it verifies | Result |
|---|---|---|---|
| 16 | Warning logic | Mocked forecast: rain + 21.6 km/h wind → both warnings; no rain + low wind → no warnings; API failure → None (never treated as safe) | PASS |
| 17 | Unavailable page | No API key → "WEATHER DATA UNAVAILABLE" banner | PASS |

### Image upload (1 test)

| # | Test | What it verifies | Result |
|---|---|---|---|
| 18 | Upload validation | `.txt` file rejected ("Only JPG..."); valid PNG accepted, vision unavailable message shown honestly; other users' photos inaccessible (403/404) | PASS |

### Diary and impact (2 tests)

| # | Test | What it verifies | Result |
|---|---|---|---|
| 19 | Diary CRUD | Add, edit, delete entries, each confirmed in the page | PASS |
| 20 | Impact score | Score within 0–100; RED checks score lower than GREEN; at least 3 factors reported | PASS |

### Data isolation and i18n (2 tests)

| # | Test | What it verifies | Result |
|---|---|---|---|
| 21 | User data isolation | Farmer B cannot open farmer A's result page ("not found") | PASS |
| 22 | Theme and language | en/ta/hi JSON files valid with required keys | PASS |

---

## Manual walkthrough (52/52 checks passing)

Executed as a scripted end-to-end session on 2026-12-13, covering every page,
form and button in the app:

- Landing page renders with working Login/Register buttons and all three
  anchor sections (features, how it works, why farmers need it).
- Registration → login → OTP → dashboard, including the Resend OTP link.
- All 9 logged-in pages return 200 with expected content: dashboard, checker,
  chat, diary, weather, alternatives, impact, profile, scan.
- Dashboard navigation contains links to every feature, the language switcher
  and logout; all verified clickable destinations render.
- Tamil and Hindi switchers actually change the dashboard text.
- All 9 demo combinations produce the intended meter colour, each labelled
  DEMO – NOT VERIFIED (A: 25/10/50, B: 25/10/40, C: 500/200/900).
- Verified rice/urea check shows the TNAU source and the Soil Health Card
  note (HIGH N level) alongside a VERIFIED label.
- Mango/urea check correctly returns UNVERIFIED with no invented rule.
- Dashboard history table lists the new checks.
- Diary add, edit form and delete button all work through the web forms.
- Chat sends a message, shows the DEMO MODE reply, and offers Clear chat.
- Weather without a key shows the unavailable banner.
- Photo upload with preview works; result page shows the honest
  "currently unavailable" message when no vision key is set.
- Impact page shows the score ring and factor list after real activity.
- Logout returns to the landing page and clears the session.
- Mobile viewport meta tag and dark-mode toggle present in page source.

**Responsive design:** verified via the CSS source — the layout uses
auto-fit grid columns and an 860px breakpoint where the navigation collapses
to a hamburger menu, hero stacks to one column, and tables scroll
horizontally. Confirmed in stylesheet; not visually confirmed in a real
browser (this environment has no browser or screenshot tool).

---

## Security probes (all passing)

Executed as scripted probes against the running app:

| Probe | Result |
|---|---|
| Stored `<script>` in chat renders escaped (`&lt;script&gt;`) | PASS |
| SQL injection payload in phone field rejected by validation | PASS |
| `'; DROP TABLE users; --` in chat stored and rendered harmlessly (parameterized queries throughout) | PASS |
| Logout clears the session (dashboard redirects to login after) | PASS |
| Session cookie carries `HttpOnly; SameSite=Lax` | PASS |
| `/debug`, `/admin`, `/env`, `/config`, `/status` all return 404 | PASS |
| CSRF: POST without token → 400 | PASS |

---

## What was NOT tested (honest limitations)

- **Live OpenAI responses** — needs a real API key; only the demo fallback
  was tested.
- **Live weather data** — needs a real OpenWeatherMap key; only the mocked
  forecast and the unavailable path were tested.
- **Live vision analysis** — same as above.
- **Real browser rendering** — this environment has no browser, so visual
  appearance, actual speech recognition, and mobile touch behaviour were
  verified in source and structure only, not visually.
- **Real SMS delivery** — intentionally not implemented (mock OTP is the
  specified design).
