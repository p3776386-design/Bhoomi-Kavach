"""
Bhoomi Kavach - SQLite database helpers
Simple connection helper + schema creation. Uses sqlite3 with foreign keys on.
"""
import sqlite3
from flask import g, current_app


def get_db():
    """Return one database connection per request."""
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    phone TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS farmer_profiles (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    location TEXT,
    preferred_language TEXT DEFAULT 'en',
    farm_size REAL,
    farm_size_unit TEXT DEFAULT 'acre',
    crop TEXT,
    soil_type TEXT,
    irrigation_type TEXT,
    cattle_count INTEGER DEFAULT 0,
    has_farmyard_manure INTEGER DEFAULT 0,
    has_compost INTEGER DEFAULT 0,
    has_vermicompost INTEGER DEFAULT 0,
    budget_inr REAL
);

CREATE TABLE IF NOT EXISTS otp_codes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    phone TEXT NOT NULL,
    code TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    expires_at TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS input_checks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    crop TEXT NOT NULL,
    growth_stage TEXT,
    input_name TEXT NOT NULL,
    planned_quantity REAL NOT NULL,
    quantity_unit TEXT NOT NULL,
    field_area REAL NOT NULL,
    area_unit TEXT NOT NULL,
    application_method TEXT,
    classification TEXT NOT NULL,          -- GREEN / YELLOW / RED / GREY
    is_demo INTEGER NOT NULL DEFAULT 0,    -- 1 = demo rule, never verified
    explanation TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS farming_diary (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    entry_type TEXT NOT NULL,              -- fertilizer / pesticide / other
    input_name TEXT NOT NULL,
    quantity REAL NOT NULL,
    quantity_unit TEXT NOT NULL,
    field_area REAL,
    area_unit TEXT,
    crop TEXT,
    applied_on TEXT NOT NULL,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS chat_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role TEXT NOT NULL,                    -- 'user' or 'assistant'
    message TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS photo_scans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    filename TEXT NOT NULL,
    ai_suggestion TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS impact_scores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    score INTEGER NOT NULL,
    calculated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def init_db(app):
    """Create all tables if they do not exist yet."""
    import os
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    conn = sqlite3.connect(app.config["DATABASE"])
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()

