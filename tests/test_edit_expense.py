import pytest

from database.db import get_db
from database.queries import get_expense_by_id, insert_expense, update_expense
from tests.conftest import login


def edit_url(expense_id):
    return f"/expenses/{expense_id}/edit"


def valid_form(**overrides):
    data = {
        "amount": "899.50",
        "category": "Shopping",
        "date": "2026-12-10",
        "description": "Kurta",
    }
    data.update(overrides)
    return data


def fetch_row(expense_id):
    conn = get_db()
    try:
        return conn.execute(
            "SELECT * FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone()
    finally:
        conn.close()


@pytest.fixture
def own_expense(demo_user_id):
    """An expense owned by the demo user, with known values."""
    return insert_expense(demo_user_id, 450.0, "Food", "2026-12-01", "Groceries")


@pytest.fixture
def other_expense(empty_user_id):
    """An expense owned by a different user (Asha)."""
    return insert_expense(empty_user_id, 1200.0, "Bills", "2026-12-02", "Internet")


# ---------------------------------------------------------------- unit tests

def test_get_expense_by_id_own_expense(demo_user_id, own_expense):
    expense = get_expense_by_id(own_expense, demo_user_id)
    assert expense == {
        "id": own_expense,
        "amount": 450.0,
        "category": "Food",
        "date": "2026-12-01",
        "description": "Groceries",
    }


def test_get_expense_by_id_wrong_user(demo_user_id, other_expense):
    assert get_expense_by_id(other_expense, demo_user_id) is None


def test_get_expense_by_id_missing(demo_user_id):
    assert get_expense_by_id(999999, demo_user_id) is None


def test_update_expense_own_expense(demo_user_id, own_expense):
    created_before = fetch_row(own_expense)["created_at"]
    changed = update_expense(
        own_expense, demo_user_id, 99.0, "Transport", "2026-12-05", "Metro"
    )
    assert changed is True
    row = fetch_row(own_expense)
    assert row["amount"] == 99.0
    assert row["category"] == "Transport"
    assert row["date"] == "2026-12-05"
    assert row["description"] == "Metro"
    assert row["created_at"] == created_before


def test_update_expense_wrong_user_changes_nothing(demo_user_id, other_expense):
    before = dict(fetch_row(other_expense))
    changed = update_expense(
        other_expense, demo_user_id, 1.0, "Food", "2026-12-05", "Hacked"
    )
    assert changed is False
    assert dict(fetch_row(other_expense)) == before


def test_update_expense_description_none(demo_user_id, own_expense):
    update_expense(own_expense, demo_user_id, 450.0, "Food", "2026-12-01", None)
    assert fetch_row(own_expense)["description"] is None


# ---------------------------------------------------------------- route tests

def test_get_logged_out_redirects_to_login(client, own_expense):
    response = client.get(edit_url(own_expense))
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_post_logged_out_redirects_and_changes_nothing(client, own_expense):
    before = dict(fetch_row(own_expense))
    response = client.post(edit_url(own_expense), data=valid_form())
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")
    assert dict(fetch_row(own_expense)) == before


def test_get_own_expense_shows_prefilled_form(client, own_expense):
    login(client)
    response = client.get(edit_url(own_expense))
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'method="POST"' in html
    assert f'action="/expenses/{own_expense}/edit"' in html
    assert 'value="450.00"' in html
    assert '<option value="Food" selected>' in html
    assert 'value="2026-12-01"' in html
    assert 'value="Groceries"' in html
    assert "Save Changes" in html


def test_get_other_users_expense_is_404(client, other_expense):
    login(client)
    assert client.get(edit_url(other_expense)).status_code == 404


def test_get_missing_expense_is_404(client):
    login(client)
    assert client.get(edit_url(999999)).status_code == 404


def test_post_valid_updates_and_redirects(client, own_expense):
    login(client)
    response = client.post(edit_url(own_expense), data=valid_form())
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/profile")
    row = fetch_row(own_expense)
    assert row["amount"] == 899.5
    assert row["category"] == "Shopping"
    assert row["date"] == "2026-12-10"
    assert row["description"] == "Kurta"


def test_post_valid_shows_flash_on_profile(client, own_expense):
    login(client)
    response = client.post(
        edit_url(own_expense), data=valid_form(), follow_redirects=True
    )
    html = response.get_data(as_text=True)
    assert "Expense updated." in html
    assert "Kurta" in html


def test_post_other_users_expense_is_404_and_unchanged(client, other_expense):
    login(client)
    before = dict(fetch_row(other_expense))
    response = client.post(edit_url(other_expense), data=valid_form())
    assert response.status_code == 404
    assert dict(fetch_row(other_expense)) == before


@pytest.mark.parametrize(
    "overrides",
    [
        {"amount": ""},
        {"amount": "0"},
        {"amount": "-5"},
        {"amount": "abc"},
        {"amount": "inf"},
        {"category": "Crypto"},
        {"date": "2026-13-01"},
        {"date": "2026-1-5"},
        {"date": ""},
        {"description": "x" * 201},
    ],
)
def test_post_invalid_rerenders_with_error_and_changes_nothing(
    client, own_expense, overrides
):
    login(client)
    before = dict(fetch_row(own_expense))
    response = client.post(edit_url(own_expense), data=valid_form(**overrides))
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'class="auth-error"' in html
    assert dict(fetch_row(own_expense)) == before


def test_post_invalid_keeps_submitted_values(client, own_expense):
    login(client)
    response = client.post(
        edit_url(own_expense), data=valid_form(amount="0", description="Typed text")
    )
    html = response.get_data(as_text=True)
    assert 'value="Typed text"' in html
    assert '<option value="Shopping" selected>' in html
    assert 'value="Groceries"' not in html


def test_post_blank_description_stores_null(client, own_expense):
    login(client)
    response = client.post(edit_url(own_expense), data=valid_form(description="   "))
    assert response.status_code == 302
    assert fetch_row(own_expense)["description"] is None


def test_profile_rows_link_to_their_edit_page(client, demo_user_id):
    login(client)
    html = client.get("/profile").get_data(as_text=True)
    conn = get_db()
    try:
        ids = [
            row["id"]
            for row in conn.execute(
                "SELECT id FROM expenses WHERE user_id = ?", (demo_user_id,)
            )
        ]
    finally:
        conn.close()
    assert ids
    for expense_id in ids:
        assert f'href="/expenses/{expense_id}/edit"' in html
