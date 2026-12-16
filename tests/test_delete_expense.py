import pytest

from database.db import get_db
from database.queries import delete_expense, insert_expense
from tests.conftest import login


def delete_url(expense_id):
    return f"/expenses/{expense_id}/delete"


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

def test_delete_expense_own_expense(demo_user_id, own_expense):
    assert delete_expense(own_expense, demo_user_id) is True
    assert fetch_row(own_expense) is None


def test_delete_expense_wrong_user(demo_user_id, other_expense):
    assert delete_expense(other_expense, demo_user_id) is False
    assert fetch_row(other_expense) is not None


def test_delete_expense_missing_id(demo_user_id):
    assert delete_expense(999999, demo_user_id) is False


# ---------------------------------------------------------------- route tests

def test_delete_logged_out_redirects_to_login(client, own_expense):
    response = client.post(delete_url(own_expense))
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")
    assert fetch_row(own_expense) is not None


def test_delete_own_expense_redirects_to_profile(client, own_expense):
    login(client)
    response = client.post(delete_url(own_expense))
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/profile")
    assert fetch_row(own_expense) is None


def test_delete_shows_flash_and_removes_from_profile(client, own_expense):
    login(client)
    response = client.post(delete_url(own_expense), follow_redirects=True)
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Expense deleted." in html
    assert delete_url(own_expense) not in html


def test_delete_other_users_expense_returns_404(client, other_expense):
    login(client)
    response = client.post(delete_url(other_expense))
    assert response.status_code == 404
    assert fetch_row(other_expense) is not None


def test_delete_missing_expense_returns_404(client):
    login(client)
    assert client.post(delete_url(999999)).status_code == 404


def test_delete_twice_returns_404_second_time(client, own_expense):
    login(client)
    assert client.post(delete_url(own_expense)).status_code == 302
    assert client.post(delete_url(own_expense)).status_code == 404


def test_get_delete_returns_405(client, own_expense):
    login(client)
    assert client.get(delete_url(own_expense)).status_code == 405
    assert fetch_row(own_expense) is not None


def test_get_delete_logged_out_returns_405(client, own_expense):
    assert client.get(delete_url(own_expense)).status_code == 405


def test_profile_rows_have_delete_form(client, own_expense):
    login(client)
    html = client.get("/profile").get_data(as_text=True)
    assert f'action="{delete_url(own_expense)}"' in html
    assert 'class="btn-delete"' in html
    assert "confirm(" in html
