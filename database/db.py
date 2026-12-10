"""SQLite data layer for Spendly."""

import sqlite3
from datetime import date
from pathlib import Path

from werkzeug.security import generate_password_hash

DB_PATH = Path(__file__).resolve().parent.parent / "expense_tracker.db"

# (category, amount in INR, description)
SAMPLE_EXPENSES = [
    ("Food", 450.00, "Groceries"),
    ("Transport", 180.00, "Auto fare"),
    ("Bills", 1850.00, "Electricity bill"),
    ("Health", 620.00, "Pharmacy"),
    ("Entertainment", 500.00, "Movie tickets"),
    ("Shopping", 2199.00, "Shoes"),
    ("Other", 300.00, "Gift"),
    ("Food", 260.00, "Lunch"),
]


def get_db():
    """Return a new connection. The caller is responsible for closing it."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_user_by_email(email):
    """Return the user row for this (already normalised) email, or None."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT id, name, email, password_hash FROM users WHERE email = ?",
            (email,),
        ).fetchone()
    finally:
        conn.close()


def create_user(name, email, password):
    """Insert a user with a hashed password and return the new id.

    Raises sqlite3.IntegrityError if the email is already registered.
    """
    conn = get_db()
    try:
        with conn:
            return conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                (name, email, generate_password_hash(password)),
            ).lastrowid
    finally:
        conn.close()


def init_db():
    """Create the tables if they do not exist yet."""
    conn = get_db()
    try:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id            INTEGER PRIMARY KEY AUTOINCREMENT,
                    name          TEXT NOT NULL,
                    email         TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at    TEXT DEFAULT (datetime('now'))
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS expenses (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id     INTEGER NOT NULL REFERENCES users (id),
                    amount      REAL NOT NULL,
                    category    TEXT NOT NULL,
                    date        TEXT NOT NULL,
                    description TEXT,
                    created_at  TEXT DEFAULT (datetime('now'))
                )
                """
            )
    finally:
        conn.close()


def seed_db():
    """Insert a demo user and sample expenses, only into an empty database."""
    conn = get_db()
    try:
        # One transaction: a failure leaves no half-seeded data.
        with conn:
            if conn.execute("SELECT 1 FROM users LIMIT 1").fetchone():
                return

            user_id = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                ("Demo User", "demo@spendly.com", generate_password_hash("demo123")),
            ).lastrowid

            # Spread the dates from the 1st of this month up to today.
            today = date.today()
            last = len(SAMPLE_EXPENSES) - 1
            rows = [
                (
                    user_id,
                    amount,
                    category,
                    today.replace(day=1 + i * (today.day - 1) // last).isoformat(),
                    description,
                )
                for i, (category, amount, description) in enumerate(SAMPLE_EXPENSES)
            ]
            conn.executemany(
                "INSERT INTO expenses (user_id, amount, category, date, description) "
                "VALUES (?, ?, ?, ?, ?)",
                rows,
            )
    finally:
        conn.close()
