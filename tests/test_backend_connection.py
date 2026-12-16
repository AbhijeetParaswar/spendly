from datetime import datetime, timezone

from database.queries import (
    get_category_breakdown,
    get_recent_transactions,
    get_summary_stats,
    get_user_by_id,
)
from tests.conftest import login

SEED_TOTAL = 6359.00


# ---------------------------------------------------------------- unit tests

def test_get_user_by_id(demo_user_id):
    user = get_user_by_id(demo_user_id)
    assert user["name"] == "Demo User"
    assert user["email"] == "demo@spendly.com"
    # Seeded just now, so "Month YYYY" of the current UTC time.
    assert user["member_since"] == datetime.now(timezone.utc).strftime("%B %Y")
    assert "password_hash" not in user


def test_get_user_by_id_unknown(app):
    assert get_user_by_id(99999) is None


def test_get_summary_stats(demo_user_id):
    stats = get_summary_stats(demo_user_id)
    assert stats["total_spent"] == SEED_TOTAL
    assert stats["transaction_count"] == 8
    assert stats["top_category"] == "Shopping"


def test_get_summary_stats_empty(empty_user_id):
    assert get_summary_stats(empty_user_id) == {
        "total_spent": 0,
        "transaction_count": 0,
        "top_category": "—",
    }


def test_get_recent_transactions(demo_user_id):
    rows = get_recent_transactions(demo_user_id)
    assert len(rows) == 8
    for row in rows:
        assert set(row) == {"id", "date", "description", "category", "amount"}
    dates = [datetime.strptime(r["date"], "%d %b %Y") for r in rows]
    assert dates == sorted(dates, reverse=True)
    assert rows[0]["description"] == "Lunch"


def test_get_recent_transactions_limit(demo_user_id):
    assert len(get_recent_transactions(demo_user_id, limit=3)) == 3


def test_get_recent_transactions_empty(empty_user_id):
    assert get_recent_transactions(empty_user_id) == []


def test_get_category_breakdown(demo_user_id):
    cats = get_category_breakdown(demo_user_id)
    assert len(cats) == 7
    amounts = [c["amount"] for c in cats]
    assert amounts == sorted(amounts, reverse=True)
    assert cats[0]["name"] == "Shopping"
    assert {c["name"]: c["amount"] for c in cats}["Food"] == 710.00
    assert all(isinstance(c["pct"], int) for c in cats)
    assert sum(c["pct"] for c in cats) == 100


def test_get_category_breakdown_empty(empty_user_id):
    assert get_category_breakdown(empty_user_id) == []


# --------------------------------------------------------------- route tests

def test_profile_requires_login(client):
    response = client.get("/profile")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_profile_shows_seed_user(client):
    login(client)
    response = client.get("/profile")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Demo User" in html
    assert "demo@spendly.com" in html
    assert "₹6,359.00" in html  # total spent
    assert "₹2,199.00" in html  # top category amount
    assert "Shopping" in html
    assert "$" not in html
    # Newest first: Lunch (last seeded) before Groceries (first seeded).
    assert html.index("Lunch") < html.index("Groceries")
    for name in ("Shopping", "Bills", "Food", "Health",
                 "Entertainment", "Other", "Transport"):
        assert f"badge-{name.lower()}" in html


def test_profile_new_user_has_no_expenses(client, empty_user_id):
    login(client, "asha@example.com", "password123")
    response = client.get("/profile")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Asha Rao" in html
    assert "₹0.00" in html
    assert "No expenses yet." in html
    assert "Demo User</h2>" not in html
    assert "Groceries" not in html


def test_profile_stale_session_redirects(client):
    with client.session_transaction() as sess:
        sess["user_id"] = 99999
        sess["user_name"] = "Ghost"
    response = client.get("/profile")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")
    with client.session_transaction() as sess:
        assert "user_id" not in sess
