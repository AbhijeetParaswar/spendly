import importlib

import pytest

import database.db as db


@pytest.fixture
def app(tmp_path, monkeypatch):
    """The Flask app, backed by a fresh seeded database in a temp folder.

    DB_PATH is patched before `app` is imported, because importing it runs
    init_db() and seed_db(); the real expense_tracker.db is never touched.
    """
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    flask_app = importlib.import_module("app").app
    db.init_db()
    db.seed_db()
    flask_app.config.update(TESTING=True)
    return flask_app


@pytest.fixture
def demo_user_id(app):
    return db.get_user_by_email("demo@spendly.com")["id"]


@pytest.fixture
def empty_user_id(app):
    return db.create_user("Asha Rao", "asha@example.com", "password123")


def login(client, email="demo@spendly.com", password="demo123"):
    return client.post("/login", data={"email": email, "password": password})
