
"""
Bhoomi Kavach - Database connection helpers
SQLite for local testing and PostgreSQL for Supabase.
"""

import os
import sqlite3

from flask import g, current_app


class PostgreSQLConnection:
    """Adapter for existing SQLite-style queries using PostgreSQL."""

    def __init__(self, connection):
        self.connection = connection

    def execute(self, query, params=()):
        query = query.replace("?", "%s")
        return self.connection.execute(query, params)

    def commit(self):
        self.connection.commit()

    def close(self):
        self.connection.close()


def get_db():
    """Return one database connection per request."""

    if "db" not in g:
        database_url = current_app.config.get("DATABASE_URL")

        if database_url:
            import psycopg
            from psycopg.rows import dict_row

            connection = psycopg.connect(
                database_url,
                row_factory=dict_row,
                connect_timeout=10
            )

            g.db = PostgreSQLConnection(connection)

        else:
            # Never silently use temporary SQLite storage on Vercel.
            if os.environ.get("VERCEL"):
                raise RuntimeError(
                    "DATABASE_URL is missing. Configure Supabase "
                    "DATABASE_URL in Vercel environment variables."
                )

            database_path = current_app.config["DATABASE"]

            os.makedirs(
                os.path.dirname(database_path),
                exist_ok=True
            )

            connection = sqlite3.connect(database_path)
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")

            g.db = connection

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
    classification TEXT NOT NULL,
    is_demo INTEGER NOT NULL DEFAULT 0,
    explanation TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS farming_diary (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    entry_type TEXT NOT NULL,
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
    role TEXT NOT NULL,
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
    """Initialize SQLite locally. Supabase tables are created separately."""

    if app.config.get("DATABASE_URL"):
        return

    if os.environ.get("VERCEL"):
        raise RuntimeError(
            "DATABASE_URL is required on Vercel. "
            "Please configure the Supabase connection."
        )

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    database_path = app.config["DATABASE"]

    os.makedirs(os.path.dirname(database_path), exist_ok=True)

    connection = sqlite3.connect(database_path)
    connection.executescript(SCHEMA)
    connection.commit()
    connection.close()
