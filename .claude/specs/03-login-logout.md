# Spec: Login and Logout

## Overview
Let a registered user sign in and out. The sign-in form in `templates/login.html` already posts `email` and `password` to `/login` and shows an `error` variable and flashed messages, but the route only accepts `GET`, so submitting returns 405. `/logout` is still a "coming in Step 3" placeholder. This step makes `/login` accept `POST`, checks the password against the stored werkzeug hash, and records the user in Flask's session. It also makes `/logout` clear the session, and updates the navbar to reflect whether someone is signed in. It builds on the `SECRET_KEY` and flash messages added in Step 2, and gives Step 4 (profile) a logged-in user to show.

## Depends on
- Step 1: Database setup (`users` table, `get_db()`).
- Step 2: Registration (`get_user_by_email()` in `database/db.py`, `app.secret_key`, flash-message rendering and `.auth-success` style in `login.html`).

## Routes
- `GET /login`: render the sign-in form (public). Already exists. If a user is already signed in, redirect to the home page (`/`) instead.
- `POST /login`: validate the credentials. On success, start a session and redirect to the home page `/` (public). On failure, re-render `login.html` with status 401, one generic error, and the submitted email filled back in (never the password).
- `GET /logout`: clear the session, flash "You have been signed out.", and redirect to `/login` (public; safe to call when not signed in). This replaces the Step 3 placeholder.
- `GET /register`: unchanged, except that a signed-in user is redirected to the home page (`/`). `POST /register` behaviour is unchanged.

No other new routes. `/profile` stays the Step 4 placeholder. Sign-in lands on the home page, which shows the signed-in navbar; Step 4 can switch the target to `/profile` once that page exists.

## Database changes
No database changes. `get_user_by_email(email)` in `database/db.py` already returns `id`, `name`, `email` and `password_hash`, which is everything login needs. No new db functions are required.

## Templates
- **Create:** none.
- **Modify:**
  - `templates/login.html`: fill the email input back in after an error (`value="{{ email or '' }}"`). The existing flash and `error` blocks stay as they are.
  - `templates/base.html`: make the navbar depend on `session.user_id`.
    - Signed in: show the user's name (`session.user_name`) and a "Sign out" link to `url_for('logout')` with the `nav-cta` style.
    - Signed out: keep the current "Sign in" and "Get started" links.

## Files to change
- `app.py`:
  - import `session` from flask and `check_password_hash` from `werkzeug.security`;
  - change `/login` to `methods=["GET", "POST"]` with credential checks;
  - add the signed-in redirect to `/login` and `/register`;
  - replace the `/logout` placeholder and move it out of the "Placeholder routes" banner.
- `templates/login.html`: fill the email back in.
- `templates/base.html`: navbar for signed-in and signed-out states.
- `static/css/style.css`: only if the navbar needs a style for the user's name, e.g. `.nav-user`, using existing CSS variables.

## Files to create
None.

## New dependencies
No new dependencies. `werkzeug.security.check_password_hash` and Flask's `session` are already available.

## Rules for implementation
- No SQLAlchemy or ORMs.
- Parameterised queries only. Reuse `get_user_by_email()`; don't add new SQL.
- Passwords hashed with werkzeug: verify with `check_password_hash(row["password_hash"], password)`, and never compare plain text.
- Use CSS variables; never hardcode hex values.
- All templates extend `base.html`.
- Normalise the email exactly as registration does (`.strip().lower()`); do not strip the password.
- Use one generic error for an unknown email and for a wrong password: "Invalid email or password." Never reveal which one was wrong. Respond 401 for bad credentials and 400 for an empty email or password ("Please enter your email and password.").
- On successful sign-in, call `session.clear()` before setting values (prevents session fixation). Then store only `session["user_id"]` and `session["user_name"]`; never store the password or its hash.
- Logout calls `session.clear()`, then flashes with category `"success"`, so `login.html`'s existing mapping renders it with the green `.auth-success` style.
- Do not implement `/profile` or a `login_required` decorator. Protecting pages belongs to Step 4.
- Leave the `SECRET_KEY` setup from Step 2 as it is.

## Definition of done
- [ ] `venv/bin/python app.py` starts without errors.
- [ ] Submitting `/login` no longer returns 405.
- [ ] Signing in as `demo@spendly.com` / `demo123` redirects to the home page (`/`). The navbar then shows "Demo User" and "Sign out" instead of "Sign in" and "Get started".
- [ ] Signing in with `DEMO@spendly.com` and surrounding spaces also works.
- [ ] A wrong password and an unknown email both show "Invalid email or password." with HTTP 401. The email stays filled in and the password field is empty.
- [ ] Submitting an empty email or password (bypassing the browser check, e.g. with curl) returns 400.
- [ ] While signed in, visiting `/login` or `/register` redirects to the home page (`/`).
- [ ] Clicking "Sign out" redirects to `/login` with a green "You have been signed out." message. The navbar is back to "Sign in" and "Get started", and reloading clears the message.
- [ ] Visiting `/logout` while signed out does not error.
- [ ] A user who registers through `/register` can then sign in with the same email and password.
- [ ] The session cookie does not contain the password or hash. Flask's session is signed, not encrypted, so check that only `user_id` and `user_name` are stored.
- [ ] `/logout` no longer appears under the "Placeholder routes" banner in `app.py`.
