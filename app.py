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
from database.queries import (
    get_category_breakdown,
    get_recent_transactions,
    get_summary_stats,
    get_user_by_id,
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

    stats = get_summary_stats(user_id)
    categories = get_category_breakdown(user_id)
    stats["top_category_amount"] = categories[0]["amount"] if categories else None

    return render_template(
        "profile.html",
        user=user,
        stats=stats,
        transactions=get_recent_transactions(user_id),
        categories=categories,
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
