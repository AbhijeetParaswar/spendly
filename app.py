import calendar
import math
import os
import sqlite3
from datetime import date, datetime

from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

from database.db import create_user, get_db, get_user_by_email, init_db, seed_db
from database.queries import delete_expense as remove_expense
from database.queries import (
    get_category_breakdown,
    get_expense_by_id,
    get_recent_transactions,
    get_summary_stats,
    get_user_by_id,
    insert_expense,
    update_expense,
)

app = Flask(__name__)
# The fallback key is for local development only; set SECRET_KEY in production.
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-me")

with app.app_context():
    init_db()
    seed_db()


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    return render_template("landing.html")


DUPLICATE_EMAIL = "An account with this email already exists."


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("profile"))
    if request.method == "GET":
        return render_template("register.html")

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    def error(message):
        # Echo name and email back, never the password.
        return render_template(
            "register.html", error=message, name=name, email=email
        ), 400

    if not name:
        return error("Please enter your name.")
    if not email or "@" not in email:
        return error("Please enter a valid email address.")
    if len(password) < 8:
        return error("Password must be at least 8 characters.")
    if get_user_by_email(email) is not None:
        return error(DUPLICATE_EMAIL)

    try:
        create_user(name, email, password)
    except sqlite3.IntegrityError:
        # Another sign-up took this email between the check and the insert.
        return error(DUPLICATE_EMAIL)

    flash("Account created. Please sign in.", "success")
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("profile"))
    if request.method == "GET":
        return render_template("login.html")

    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    def error(message, status):
        # Echo the email back, never the password.
        return render_template("login.html", error=message, email=email), status

    if not email or not password:
        return error("Please enter your email and password.", 400)

    user = get_user_by_email(email)
    # One message for both cases, so the form does not reveal which emails exist.
    if user is None or not check_password_hash(user["password_hash"], password):
        return error("Invalid email or password.", 401)

    # Start a fresh session to prevent session fixation.
    session.clear()
    session["user_id"] = user["id"]
    session["user_name"] = user["name"]
    return redirect(url_for("profile"))


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("login"))


@app.template_filter("inr")
def inr(value):
    """Format an amount as rupees, e.g. ₹6,359.00.

    Uses Western grouping; switch to Indian lakh grouping (₹1,23,456)
    once amounts can reach ₹1,00,000.
    """
    return f"₹{value:,.2f}"


def _initials(name):
    """First letter of up to two words, upper-cased: "Demo User" -> "DU"."""
    letters = [word[0] for word in (name or "").split()[:2]]
    return "".join(letters).upper() or "?"


def _parse_date(value):
    """Return a date for a strict 'YYYY-MM-DD' string, or None if missing or malformed."""
    try:
        parsed = datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None
    # strptime also accepts unpadded values such as '2024-1-5'; reject those.
    return parsed if parsed.isoformat() == value else None


def _months_ago(today, months):
    """The same day `months` months earlier, clamped to that month's last day."""
    total = today.year * 12 + (today.month - 1) - months
    year, month = divmod(total, 12)
    month += 1
    day = min(today.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def _date_presets(today):
    """Quick-select ranges for the profile filter, as ISO strings (None = no bound)."""
    end = today.isoformat()
    return [
        {"key": "this-month", "label": "This Month",
         "date_from": today.replace(day=1).isoformat(), "date_to": end},
        {"key": "last-3-months", "label": "Last 3 Months",
         "date_from": _months_ago(today, 3).isoformat(), "date_to": end},
        {"key": "last-6-months", "label": "Last 6 Months",
         "date_from": _months_ago(today, 6).isoformat(), "date_to": end},
        {"key": "all-time", "label": "All Time", "date_from": None, "date_to": None},
    ]


@app.route("/profile")
def profile():
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("login"))

    user = get_user_by_id(user_id)
    if user is None:
        # The account no longer exists (deleted, or the database was recreated).
        session.clear()
        return redirect(url_for("login"))
    user["initials"] = _initials(user["name"])

    # Filter only when both dates are valid; anything else shows all time.
    start = _parse_date(request.args.get("date_from"))
    end = _parse_date(request.args.get("date_to"))
    if start is None or end is None:
        start = end = None
    elif start > end:
        flash("Start date must be before end date.", "error")
        start = end = None
    date_from = start.isoformat() if start else None
    date_to = end.isoformat() if end else None

    presets = _date_presets(date.today())
    active_preset = next(
        (p["key"] for p in presets
         if (p["date_from"], p["date_to"]) == (date_from, date_to)),
        None,  # a custom range
    )

    stats = get_summary_stats(user_id, date_from, date_to)
    categories = get_category_breakdown(user_id, date_from, date_to)
    stats["top_category_amount"] = categories[0]["amount"] if categories else None

    return render_template(
        "profile.html",
        user=user,
        stats=stats,
        transactions=get_recent_transactions(
            user_id, date_from=date_from, date_to=date_to
        ),
        categories=categories,
        date_from=date_from,
        date_to=date_to,
        presets=presets,
        active_preset=active_preset,
    )


@app.route("/analytics")
def analytics():
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("login"))
    if get_user_by_id(user_id) is None:
        # The account no longer exists (deleted, or the database was recreated).
        session.clear()
        return redirect(url_for("login"))
    return render_template("analytics.html")


CATEGORIES = [
    "Food", "Transport", "Bills", "Health", "Entertainment", "Shopping", "Other",
]
DESCRIPTION_MAX = 200


def _expense_form_values(form):
    """The four expense fields as submitted, stripped, for re-filling the form."""
    return {
        field: form.get(field, "").strip()
        for field in ("amount", "category", "date", "description")
    }


def _validate_expense(values):
    """Check submitted expense fields. Shared by the add and edit forms.

    Returns (error_message, None) when invalid, or (None, cleaned) where
    cleaned holds amount (float, 2 dp), category, date (ISO) and
    description (None when blank).
    """
    try:
        amount = float(values["amount"])
    except ValueError:
        return "Please enter the amount as a number, e.g. 250.50.", None
    # isfinite rejects "inf"; "nan" fails the > 0 test.
    if not math.isfinite(amount) or not amount > 0:
        return "Amount must be greater than ₹0.", None
    if values["category"] not in CATEGORIES:
        return "Please choose a category from the list.", None
    if _parse_date(values["date"]) is None:
        return "Please enter a valid date.", None
    if len(values["description"]) > DESCRIPTION_MAX:
        return f"Description must be {DESCRIPTION_MAX} characters or fewer.", None
    return None, {
        "amount": round(amount, 2),
        "category": values["category"],
        "date": values["date"],
        "description": values["description"] or None,
    }


@app.route("/expenses/add", methods=["GET", "POST"])
def add_expense():
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("login"))
    if get_user_by_id(user_id) is None:
        # The account no longer exists (deleted, or the database was recreated).
        session.clear()
        return redirect(url_for("login"))

    if request.method == "GET":
        return render_template(
            "add_expense.html",
            categories=CATEGORIES,
            date=date.today().isoformat(),
        )

    values = _expense_form_values(request.form)
    message, cleaned = _validate_expense(values)
    if message:
        # Re-render the form with what the user typed.
        return render_template(
            "add_expense.html", categories=CATEGORIES, error=message, **values
        )

    insert_expense(user_id, **cleaned)
    flash("Expense added.", "success")
    return redirect(url_for("profile"))


@app.route("/expenses/<int:id>/edit", methods=["GET", "POST"])
def edit_expense(id):
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("login"))
    if get_user_by_id(user_id) is None:
        # The account no longer exists (deleted, or the database was recreated).
        session.clear()
        return redirect(url_for("login"))

    # Scoped to this user: someone else's expense looks the same as a missing one.
    expense = get_expense_by_id(id, user_id)
    if expense is None:
        abort(404)

    if request.method == "GET":
        return render_template(
            "edit_expense.html",
            categories=CATEGORIES,
            expense_id=expense["id"],
            amount=f"{expense['amount']:.2f}",
            category=expense["category"],
            date=expense["date"],
            description=expense["description"] or "",
        )

    values = _expense_form_values(request.form)
    message, cleaned = _validate_expense(values)
    if message:
        # Re-render the form with what the user typed, not the stored values.
        return render_template(
            "edit_expense.html",
            categories=CATEGORIES,
            expense_id=expense["id"],
            error=message,
            **values,
        )

    update_expense(id, user_id, **cleaned)
    flash("Expense updated.", "success")
    return redirect(url_for("profile"))


@app.route("/expenses/<int:id>/delete", methods=["POST"])
def delete_expense(id):
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("login"))
    if get_user_by_id(user_id) is None:
        # The account no longer exists (deleted, or the database was recreated).
        session.clear()
        return redirect(url_for("login"))

    # Scoped to this user: someone else's expense looks the same as a missing one.
    if get_expense_by_id(id, user_id) is None:
        abort(404)

    remove_expense(id, user_id)
    flash("Expense deleted.", "success")
    return redirect(url_for("profile"))


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


if __name__ == "__main__":
    app.run(debug=True, port=5001)
