# Spec: Registration

## Overview
Let a visitor create a Spendly account. The register form in `templates/register.html` already posts `name`, `email` and `password` to `/register` and shows an `error` variable, but the route only accepts `GET`, so submitting returns 405. This step makes `/register` accept `POST`, checks the input, stores the new user with a hashed password, and sends them to the sign-in page with a success message. It also sets the app's `SECRET_KEY`, because flash messages need sessions; Step 3 (login and logout) will depend on that key too. Login itself is out of scope: after registering, the user signs in through the existing `/login` page, which Step 3 makes work.

## Depends on
- Step 1: Database setup (`users` table with `UNIQUE` email, `get_db()`, werkzeug hashing in `database/db.py`).

## Routes
- `GET /register`: render the empty registration form (public). Already exists; keep it.
- `POST /register`: validate the form, create the user, flash a success message, and redirect to `/login` (public). If validation fails, re-render `register.html` with status 400, an `error` message, and the submitted name and email filled back in (never the password).

No other new routes.

## Database changes
No database changes. The `users` table (`id`, `name`, `email UNIQUE NOT NULL`, `password_hash`, `created_at`) already supports registration.

Add two helper functions to `database/db.py`:
- `get_user_by_email(email)`: returns the `sqlite3.Row` or `None`.
- `create_user(name, email, password)`: hashes the password with `generate_password_hash`, inserts the row, and returns the new user id. It raises `sqlite3.IntegrityError` on a duplicate email; the route catches that as a safety net in case two sign-ups race past the lookup.

Both open their own connection with `get_db()` and close it in `finally`, matching `init_db()` and `seed_db()`.

## Templates
- **Create:** none.
- **Modify:**
  - `templates/register.html`: fill the name and email inputs back in from template variables (`value="{{ name or '' }}"`, `value="{{ email or '' }}"`). Add `minlength="8"` to the password input.
  - `templates/login.html`: render flashed messages (`get_flashed_messages(with_categories=true)`) at the top of `.auth-card`, so the "Account created" message appears after the redirect.

## Files to change
- `app.py`: set `app.secret_key`; change `/register` to `methods=["GET", "POST"]` with validation and user creation; import `flash`, `redirect`, `request` and `url_for`, plus the new db helpers.
- `database/db.py`: add `get_user_by_email()` and `create_user()`.
- `templates/register.html`: fill fields back in, add `minlength`.
- `templates/login.html`: show flashed messages.
- `static/css/style.css`: add an `.auth-success` style next to `.auth-error`, using `--accent` and `--accent-light`.

## Files to create
None.

## New dependencies
No new dependencies. `werkzeug.security` and `flask` are already installed.

## Rules for implementation
- No SQLAlchemy or ORMs.
- Parameterised queries only; never build SQL with string formatting.
- Passwords hashed with werkzeug (`generate_password_hash`); never store or log a plain-text password.
- Use CSS variables; never hardcode hex values (including the new `.auth-success` border).
- All templates extend `base.html`.
- `SECRET_KEY` comes from the `SECRET_KEY` environment variable, with a clearly marked development-only fallback: `os.environ.get("SECRET_KEY", "dev-only-change-me")`.
- Validation, all server-side (do not rely on HTML `required`):
  - Strip whitespace from name and email; lowercase the email before the lookup and the insert.
  - Name is required.
  - Email is required and contains `@`.
  - Password is at least 8 characters.
  - Email must not already be registered. Error text: "An account with this email already exists."
- On any validation error, return status 400 and show exactly one clear message in `.auth-error`.
- Do not log the user in or touch `/login`, `/logout` or `/profile`; those belong to later steps.
- Close every connection `get_db()` opens.
- Any amounts in examples are in ₹ (INR).

## Definition of done
- [ ] `venv/bin/python app.py` starts without errors.
- [ ] `GET /register` shows the form; submitting it no longer returns 405.
- [ ] Registering a new name, email and 8+ character password redirects to `/login`, which shows an "Account created" style success message.
- [ ] The new row is in `users`, and its `password_hash` is a werkzeug hash (e.g. starts with `scrypt:`), not the plain password.
- [ ] Registering `demo@spendly.com` (or `DEMO@spendly.com`) shows "An account with this email already exists." and creates no row.
- [ ] A password shorter than 8 characters, a blank name, or an email without `@` shows an error. The name and email stay filled in; the password field is empty.
- [ ] Error responses return HTTP 400.
- [ ] Reloading `/login` after the success message does not show the message again.
- [ ] `style.css` contains no new hardcoded hex values.
