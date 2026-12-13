import os
import sqlite3

from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

from database.db import create_user, get_db, get_user_by_email, init_db, seed_db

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


# Hardcoded profile data for the Step 4 design. It mirrors the demo seed
# in database/db.py; Step 5 replaces it with real queries.
PROFILE_USER = {
    "name": "Demo User",
    "email": "demo@spendly.com",
    "initials": "DU",
    "member_since": "December 2026",
}

PROFILE_STATS = {
    "total_spent": 6359.00,
    "transaction_count": 8,
    "top_category": "Shopping",
    "top_category_amount": 2199.00,
}

# Newest first.
PROFILE_TRANSACTIONS = [
    {"date": "13 Dec 2026", "description": "Lunch", "category": "Food", "amount": 260.00},
    {"date": "11 Dec 2026", "description": "Gift", "category": "Other", "amount": 300.00},
    {"date": "09 Dec 2026", "description": "Shoes", "category": "Shopping", "amount": 2199.00},
    {"date": "07 Dec 2026", "description": "Movie tickets", "category": "Entertainment", "amount": 500.00},
    {"date": "06 Dec 2026", "description": "Pharmacy", "category": "Health", "amount": 620.00},
    {"date": "04 Dec 2026", "description": "Electricity bill", "category": "Bills", "amount": 1850.00},
    {"date": "02 Dec 2026", "description": "Auto fare", "category": "Transport", "amount": 180.00},
    {"date": "01 Dec 2026", "description": "Groceries", "category": "Food", "amount": 450.00},
]

# Largest first; percent is the share of total_spent, to 1 decimal place.
PROFILE_CATEGORIES = [
    {"name": "Shopping", "amount": 2199.00, "percent": 34.6},
    {"name": "Bills", "amount": 1850.00, "percent": 29.1},
    {"name": "Food", "amount": 710.00, "percent": 11.2},
    {"name": "Health", "amount": 620.00, "percent": 9.7},
    {"name": "Entertainment", "amount": 500.00, "percent": 7.9},
    {"name": "Other", "amount": 300.00, "percent": 4.7},
    {"name": "Transport", "amount": 180.00, "percent": 2.8},
]


@app.route("/profile")
def profile():
    if not session.get("user_id"):
        return redirect(url_for("login"))
    return render_template(
        "profile.html",
        user=PROFILE_USER,
        stats=PROFILE_STATS,
        transactions=PROFILE_TRANSACTIONS,
        categories=PROFILE_CATEGORIES,
    )


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #

@app.route("/expenses/add")
def add_expense():
    return "Add expense — coming in Step 7"


@app.route("/expenses/<int:id>/edit")
def edit_expense(id):
    return "Edit expense — coming in Step 8"


@app.route("/expenses/<int:id>/delete")
def delete_expense(id):
    return "Delete expense — coming in Step 9"


if __name__ == "__main__":
    app.run(debug=True, port=5001)
