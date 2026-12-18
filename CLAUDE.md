# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Spendly: a Flask expense tracker (SQLite, Jinja2, plain CSS/JS, no build step), built step by step as a course project. All money is in Indian rupees (INR, ₹), never USD: use ₹ in UI text, seed data, tests and examples.

## Commands

The venv uses `venv/bin/`, not `venv/Scripts/` (MinGW Python on Windows). Activation does not persist between tool calls, so call the venv interpreter directly:

```bash
venv/bin/python -m pip install -r requirements.txt
venv/bin/python app.py                                      # http://127.0.0.1:5001, debug + auto-reload
venv/bin/python -m pytest                                   # all tests
venv/bin/python -m pytest tests/test_file.py::test_name     # single test
```

No linter or formatter is configured. Tests live in `tests/`. The `app` fixture in `tests/conftest.py` points `database.db.DB_PATH` at a fresh seeded database in a temp folder before importing `app`, so tests never touch `expense_tracker.db`; `pytest-flask` builds its `client` fixture from it. Running pytest as `python -m pytest` puts the project root on the import path.

## Architecture

- `app.py` holds the app object and every route (no blueprints).
- Features are built one course step at a time: implement only the step that was asked for. Step specs live in `.claude/specs/` (01–09 are done). `/analytics` is still a "coming soon" page.
- Expense routes (`/expenses/add`, `/expenses/<id>/edit`, `/expenses/<id>/delete`, POST only) share `_expense_form_values()` and `_validate_expense()` and the `CATEGORIES` list in `app.py`. Edit and delete look the expense up scoped to the signed-in user and return 404 for someone else's, so it looks the same as a missing one.
- The data layer is raw `sqlite3` (no ORM, parameterized queries only), and `app.py` holds no SQL. `database/db.py` has the schema, seeding, `get_db()` and the user lookups and inserts for auth; `database/queries.py` has the profile queries and the expense insert, lookup, update and delete, each filtered by `user_id`. Tables: `users` and `expenses` in `expense_tracker.db` (gitignored). `app.py` runs `init_db()` and `seed_db()` at import, so importing `app` creates and seeds the real database. `get_db()` returns a new connection that the caller must close; `with conn:` commits but does not close. Demo login: `demo@spendly.com` / `demo123`.
- Auth uses Flask's signed session, which stores only `user_id` and `user_name`. `app.secret_key` comes from the `SECRET_KEY` environment variable and falls back to a development-only key. `/profile` redirects to `/login` when no one is signed in, or when the session's user no longer exists.
- `templates/privacy.html` and `terms.html` make promises that features must keep: hashed passwords, deletion of account and expense data on request, no third-party sharing of expense data.

## Deployment

Railway runs `gunicorn app:app --bind 0.0.0.0:$PORT --workers 1` (from `railway.json`); `gunicorn` is in `requirements.txt`. Set `SECRET_KEY` there. `DB_PATH` is fixed to the project folder, which Railway does not persist, so the database is recreated and reseeded on each deploy unless a volume is attached.

## Frontend conventions

- Every page extends `templates/base.html` (blocks: `title`, `head`, `content`, `scripts`).
- `static/css/style.css` is global and defines the design tokens (colours, fonts, radii) as CSS variables in `:root`. Page-specific styles go in their own file loaded through the `head` block, as `landing.html` does with `landing.css`.
- The landing hero uses the `home-*` classes in `landing.css`. The older `.hero*` and `.mock-*` rules in `style.css` are mostly leftovers, but `.hero-badge` is still used by the legal pages.
- Page-specific JavaScript currently lives inline in the `scripts` block (see the video modal in `landing.html`); `static/js/main.js` is empty. The video ID there is a placeholder.

## Git

Commit subjects are prefixed with the area, e.g. `landing: add privacy policy page and route`.

## Project memory

@MEMORY.md
