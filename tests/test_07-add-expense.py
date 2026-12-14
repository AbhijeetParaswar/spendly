import re

import pytest

from database.db import get_db
from database.queries import insert_expense
from tests.conftest import login

CATEGORIES = [
    "Food",
    "Transport",
    "Bills",
    "Health",
    "Entertainment",
    "Shopping",
    "Other",
]

ADD_URL = "/expenses/add"


def valid_form(**overrides):
    data = {
        "amount": "50.0",
        "category": "Food",
        "date": "2026-03-20",
        "description": "Lunch",
    }
    data.update(overrides)
    return data


def fetch_expenses(user_id):
    conn = get_db()
    try:
        return conn.execute(
            "SELECT * FROM expenses WHERE user_id = ? ORDER BY id", (user_id,)
        ).fetchall()
    finally:
        conn.close()


def count_all_expenses():
    conn = get_db()
    try:
        return conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0]
    finally:
        conn.close()


# ---------------------------------------------------------------- unit tests

def test_insert_expense_valid_row_is_stored(empty_user_id):
    insert_expense(empty_user_id, 50.0, "Food", "2026-03-20", "Lunch")
    rows = fetch_expenses(empty_user_id)
    assert len(rows) == 1, "Expected exactly one row to be inserted"
    row = rows[0]
    assert row["user_id"] == empty_user_id
    assert row["amount"] == 50.0
    assert row["category"] == "Food"
    assert row["date"] == "2026-03-20"
    assert row["description"] == "Lunch"


def test_insert_expense_none_description_stored_as_null(empty_user_id):
    insert_expense(empty_user_id, 120.5, "Bills", "2026-03-20", None)
    rows = fetch_expenses(empty_user_id)
    assert len(rows) == 1
    assert rows[0]["description"] is None, "Expected description to be NULL"


def test_insert_expense_only_affects_given_user(demo_user_id, empty_user_id):
    before = len(fetch_expenses(demo_user_id))
    insert_expense(empty_user_id, 10.0, "Other", "2026-03-20", "x")
    assert len(fetch_expenses(demo_user_id)) == before
    assert len(fetch_expenses(empty_user_id)) == 1


def test_insert_expense_sql_injection_in_description_is_stored_literally(empty_user_id):
    payload = "'); DROP TABLE expenses; --"
    insert_expense(empty_user_id, 10.0, "Other", "2026-03-20", payload)
    rows = fetch_expenses(empty_user_id)
    assert len(rows) == 1
    assert rows[0]["description"] == payload


# --------------------------------------------------------------- auth guards

class TestAuthGuard:
    def test_get_signed_out_redirects_to_login(self, client):
        response = client.get(ADD_URL)
        assert response.status_code == 302
        assert "/login" in response.headers["Location"]

    def test_post_signed_out_redirects_to_login(self, client):
        response = client.post(ADD_URL, data=valid_form())
        assert response.status_code == 302
        assert "/login" in response.headers["Location"]

    def test_post_signed_out_inserts_nothing(self, client):
        before = count_all_expenses()
        client.post(ADD_URL, data=valid_form())
        assert count_all_expenses() == before, "Signed-out POST must not insert"


# ------------------------------------------------------------------ GET form

class TestGetForm:
    def test_get_signed_in_returns_200(self, client, demo_user_id):
        login(client)
        response = client.get(ADD_URL)
        assert response.status_code == 200

    def test_get_contains_post_form(self, client, demo_user_id):
        login(client)
        html = client.get(ADD_URL).get_data(as_text=True).lower()
        assert "<form" in html
        assert "post" in html

    @pytest.mark.parametrize("category", CATEGORIES)
    def test_get_select_contains_each_category(self, client, demo_user_id, category):
        login(client)
        html = client.get(ADD_URL).get_data(as_text=True)
        assert "<select" in html
        assert category in html, f"Expected category option {category}"

    def test_get_select_has_exactly_seven_options(self, client, demo_user_id):
        login(client)
        html = client.get(ADD_URL).get_data(as_text=True)
        start = html.index("<select")
        end = html.index("</select>", start)
        # Count only selectable categories: a placeholder option with an
        # empty value (e.g. "Choose a category") is allowed by the spec.
        values = re.findall(r'<option[^>]*\bvalue="([^"]*)"', html[start:end])
        assert sorted(v for v in values if v) == sorted(CATEGORIES)

    @pytest.mark.parametrize("field", ["amount", "category", "date", "description"])
    def test_get_contains_all_fields(self, client, demo_user_id, field):
        login(client)
        html = client.get(ADD_URL).get_data(as_text=True)
        assert f'name="{field}"' in html, f"Expected a field named {field}"

    def test_get_has_save_button_and_cancel_link_to_profile(self, client, demo_user_id):
        login(client)
        html = client.get(ADD_URL).get_data(as_text=True)
        assert "Save Expense" in html
        assert "/profile" in html


# ---------------------------------------------------------- valid POST paths

class TestValidPost:
    def test_valid_post_redirects_to_profile(self, client, demo_user_id):
        login(client)
        response = client.post(ADD_URL, data=valid_form())
        assert response.status_code == 302
        assert response.headers["Location"].endswith("/profile")

    def test_valid_post_inserts_exactly_one_row_for_user(self, client, empty_user_id):
        login(client, "asha@example.com", "password123")
        before = count_all_expenses()
        client.post(ADD_URL, data=valid_form())
        assert count_all_expenses() == before + 1
        rows = fetch_expenses(empty_user_id)
        assert len(rows) == 1
        row = rows[0]
        assert row["amount"] == 50.0
        assert row["category"] == "Food"
        assert row["date"] == "2026-03-20"
        assert row["description"] == "Lunch"

    def test_valid_post_does_not_add_row_to_other_user(self, client, demo_user_id, empty_user_id):
        login(client, "asha@example.com", "password123")
        before = len(fetch_expenses(demo_user_id))
        client.post(ADD_URL, data=valid_form())
        assert len(fetch_expenses(demo_user_id)) == before

    def test_valid_post_new_expense_appears_on_profile(self, client, empty_user_id):
        login(client, "asha@example.com", "password123")
        client.post(ADD_URL, data=valid_form(description="Unique chai stall"))
        response = client.get("/profile")
        assert response.status_code == 200
        assert "Unique chai stall" in response.get_data(as_text=True)

    @pytest.mark.parametrize("category", CATEGORIES)
    def test_every_fixed_category_is_accepted(self, client, empty_user_id, category):
        login(client, "asha@example.com", "password123")
        response = client.post(ADD_URL, data=valid_form(category=category))
        assert response.status_code == 302
        assert fetch_expenses(empty_user_id)[0]["category"] == category

    def test_decimal_amount_is_stored(self, client, empty_user_id):
        login(client, "asha@example.com", "password123")
        client.post(ADD_URL, data=valid_form(amount="250.50"))
        assert fetch_expenses(empty_user_id)[0]["amount"] == 250.50

    def test_smallest_amount_is_accepted(self, client, empty_user_id):
        login(client, "asha@example.com", "password123")
        response = client.post(ADD_URL, data=valid_form(amount="0.01"))
        assert response.status_code == 302
        assert fetch_expenses(empty_user_id)[0]["amount"] == 0.01

    @pytest.mark.parametrize("blank", ["", "   "])
    def test_blank_description_stored_as_null(self, client, empty_user_id, blank):
        login(client, "asha@example.com", "password123")
        response = client.post(ADD_URL, data=valid_form(description=blank))
        assert response.status_code == 302
        assert response.headers["Location"].endswith("/profile")
        rows = fetch_expenses(empty_user_id)
        assert len(rows) == 1
        assert rows[0]["description"] is None

    def test_omitted_description_field_stored_as_null(self, client, empty_user_id):
        login(client, "asha@example.com", "password123")
        data = valid_form()
        del data["description"]
        response = client.post(ADD_URL, data=data)
        assert response.status_code == 302
        assert fetch_expenses(empty_user_id)[0]["description"] is None

    def test_description_whitespace_is_stripped(self, client, empty_user_id):
        login(client, "asha@example.com", "password123")
        client.post(ADD_URL, data=valid_form(description="  Lunch  "))
        assert fetch_expenses(empty_user_id)[0]["description"] == "Lunch"

    def test_sql_injection_in_description_is_stored_literally(self, client, empty_user_id):
        login(client, "asha@example.com", "password123")
        payload = "x'); DROP TABLE expenses; --"
        response = client.post(ADD_URL, data=valid_form(description=payload))
        assert response.status_code == 302
        rows = fetch_expenses(empty_user_id)
        assert len(rows) == 1
        assert rows[0]["description"] == payload


# ------------------------------------------------------- validation failures

INVALID_CASES = [
    pytest.param({"amount": ""}, id="empty-amount"),
    pytest.param({"amount": "0"}, id="zero-amount"),
    pytest.param({"amount": "0.00"}, id="zero-decimal-amount"),
    pytest.param({"amount": "-5"}, id="negative-amount"),
    pytest.param({"amount": "-0.01"}, id="negative-decimal-amount"),
    pytest.param({"amount": "abc"}, id="non-numeric-amount"),
    pytest.param({"amount": "12abc"}, id="partly-numeric-amount"),
    pytest.param({"category": "Groceries"}, id="unknown-category"),
    pytest.param({"category": ""}, id="empty-category"),
    pytest.param({"category": "food"}, id="wrong-case-category"),
    pytest.param({"date": "not-a-date"}, id="garbage-date"),
    pytest.param({"date": "2026-02-30"}, id="impossible-date"),
    pytest.param({"date": "20-03-2026"}, id="wrong-format-date"),
    pytest.param({"date": ""}, id="empty-date"),
]


class TestInvalidPost:
    @pytest.mark.parametrize("overrides", INVALID_CASES)
    def test_invalid_post_rerenders_form_with_200(self, client, empty_user_id, overrides):
        login(client, "asha@example.com", "password123")
        response = client.post(ADD_URL, data=valid_form(**overrides))
        assert response.status_code == 200, "Invalid input must re-render the form"
        assert "<form" in response.get_data(as_text=True)

    @pytest.mark.parametrize("overrides", INVALID_CASES)
    def test_invalid_post_shows_error_message(self, client, empty_user_id, overrides):
        login(client, "asha@example.com", "password123")
        response = client.post(ADD_URL, data=valid_form(**overrides))
        html = response.get_data(as_text=True)
        assert 'role="alert"' in html or "error" in html.lower(), (
            "Expected an error message in the response"
        )

    @pytest.mark.parametrize("overrides", INVALID_CASES)
    def test_invalid_post_inserts_no_row(self, client, empty_user_id, overrides):
        login(client, "asha@example.com", "password123")
        before = count_all_expenses()
        client.post(ADD_URL, data=valid_form(**overrides))
        assert count_all_expenses() == before, "Invalid POST must not insert"
        assert fetch_expenses(empty_user_id) == []

    def test_missing_amount_field_entirely_rerenders_with_error(self, client, empty_user_id):
        login(client, "asha@example.com", "password123")
        data = valid_form()
        del data["amount"]
        response = client.post(ADD_URL, data=data)
        assert response.status_code == 200
        assert 'role="alert"' in response.get_data(as_text=True)
        assert fetch_expenses(empty_user_id) == []

    def test_invalid_amount_keeps_other_submitted_values(self, client, empty_user_id):
        login(client, "asha@example.com", "password123")
        response = client.post(
            ADD_URL,
            data=valid_form(amount="0", description="Kept description", date="2026-03-21"),
        )
        html = response.get_data(as_text=True)
        assert response.status_code == 200
        assert "Kept description" in html, "Description should be re-populated"
        assert "2026-03-21" in html, "Date should be re-populated"

    def test_invalid_category_keeps_submitted_amount_and_description(self, client, empty_user_id):
        login(client, "asha@example.com", "password123")
        response = client.post(
            ADD_URL,
            data=valid_form(category="Nope", amount="321.75", description="Keep me"),
        )
        html = response.get_data(as_text=True)
        assert response.status_code == 200
        assert "321.75" in html, "Amount should be re-populated"
        assert "Keep me" in html

    def test_invalid_date_keeps_submitted_amount_and_description(self, client, empty_user_id):
        login(client, "asha@example.com", "password123")
        response = client.post(
            ADD_URL,
            data=valid_form(date="bogus", amount="99.5", description="Keep this too"),
        )
        html = response.get_data(as_text=True)
        assert response.status_code == 200
        assert "99.5" in html
        assert "Keep this too" in html

    def test_invalid_post_keeps_selected_category(self, client, empty_user_id):
        login(client, "asha@example.com", "password123")
        response = client.post(ADD_URL, data=valid_form(amount="abc", category="Health"))
        html = response.get_data(as_text=True)
        assert response.status_code == 200
        assert "selected" in html, "Expected the submitted category to stay selected"


# ------------------------------------------------------------- navigation

class TestAddExpenseLinks:
    def test_profile_has_add_expense_link(self, client, demo_user_id):
        login(client)
        html = client.get("/profile").get_data(as_text=True)
        assert "Add Expense" in html
        assert 'href="/expenses/add"' in html

    def test_navbar_shows_add_expense_when_signed_in(self, client, demo_user_id):
        login(client)
        # Use a page other than /profile so the link must come from the navbar.
        html = client.get(ADD_URL).get_data(as_text=True)
        nav_start = html.index("<nav")
        nav_end = html.index("</nav>", nav_start)
        nav = html[nav_start:nav_end]
        assert "Add Expense" in nav
        assert "/expenses/add" in nav

    def test_navbar_hides_add_expense_when_signed_out(self, client):
        html = client.get("/login").get_data(as_text=True)
        assert "Add Expense" not in html
        assert "/expenses/add" not in html

    def test_navbar_hides_add_expense_on_landing_when_signed_out(self, client):
        html = client.get("/").get_data(as_text=True)
        assert "Add Expense" not in html
