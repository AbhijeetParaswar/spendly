import re
from datetime import date

import pytest

import database.db as db
from app import _date_presets, _months_ago
from database.queries import (
    get_category_breakdown,
    get_recent_transactions,
    get_summary_stats,
)
from tests.conftest import login

LAST_YEAR = (f"{date.today().year - 1}-01-01", f"{date.today().year - 1}-12-31")


def _seeded_expenses(user_id):
    conn = db.get_db()
    try:
        return conn.execute(
            "SELECT date, amount, category FROM expenses WHERE user_id = ? "
            "ORDER BY date, id",
            (user_id,),
        ).fetchall()
    finally:
        conn.close()


# ---- query helpers ------------------------------------------------------- #

def test_no_dates_matches_unfiltered(demo_user_id):
    assert get_summary_stats(demo_user_id, None, None) == get_summary_stats(demo_user_id)
    assert get_category_breakdown(demo_user_id, None, None) == get_category_breakdown(demo_user_id)
    assert get_recent_transactions(demo_user_id, date_from=None, date_to=None) == (
        get_recent_transactions(demo_user_id)
    )


def test_one_bound_does_not_filter(demo_user_id):
    stats = get_summary_stats(demo_user_id, "2999-01-01", None)
    assert stats["transaction_count"] == 8


def test_single_day_range(demo_user_id):
    first = _seeded_expenses(demo_user_id)[0]
    day = first["date"]

    stats = get_summary_stats(demo_user_id, day, day)
    assert stats["transaction_count"] == 1
    assert stats["total_spent"] == first["amount"]
    assert stats["top_category"] == first["category"]

    rows = get_recent_transactions(demo_user_id, date_from=day, date_to=day)
    assert len(rows) == 1

    breakdown = get_category_breakdown(demo_user_id, day, day)
    assert breakdown == [
        {"name": first["category"], "amount": first["amount"], "pct": 100}
    ]


def test_range_is_inclusive(demo_user_id):
    expenses = _seeded_expenses(demo_user_id)
    start, end = expenses[1]["date"], expenses[3]["date"]
    expected = [e for e in expenses if start <= e["date"] <= end]

    stats = get_summary_stats(demo_user_id, start, end)
    assert stats["transaction_count"] == len(expected)
    assert stats["total_spent"] == pytest.approx(sum(e["amount"] for e in expected))


def test_empty_range(demo_user_id):
    stats = get_summary_stats(demo_user_id, *LAST_YEAR)
    assert stats == {"total_spent": 0, "transaction_count": 0, "top_category": "—"}
    assert get_recent_transactions(demo_user_id, date_from=LAST_YEAR[0], date_to=LAST_YEAR[1]) == []
    assert get_category_breakdown(demo_user_id, *LAST_YEAR) == []


def test_filtered_breakdown_sums_to_100(demo_user_id):
    expenses = _seeded_expenses(demo_user_id)
    breakdown = get_category_breakdown(
        demo_user_id, expenses[2]["date"], expenses[-1]["date"]
    )
    assert breakdown
    assert sum(item["pct"] for item in breakdown) == 100


def test_filter_is_per_user(empty_user_id):
    today = date.today().isoformat()
    assert get_summary_stats(empty_user_id, "2000-01-01", today)["transaction_count"] == 0


# ---- preset helpers ------------------------------------------------------ #

@pytest.mark.parametrize(
    "today, months, expected",
    [
        (date(2026, 12, 14), 3, date(2026, 9, 14)),
        (date(2026, 1, 14), 3, date(2025, 10, 14)),
        (date(2026, 5, 31), 3, date(2026, 2, 28)),
        (date(2028, 5, 31), 3, date(2028, 2, 29)),
        (date(2026, 8, 31), 6, date(2026, 2, 28)),
    ],
)
def test_months_ago(today, months, expected):
    assert _months_ago(today, months) == expected


def test_date_presets():
    presets = {p["key"]: p for p in _date_presets(date(2026, 12, 14))}
    assert presets["this-month"]["date_from"] == "2026-12-01"
    assert presets["this-month"]["date_to"] == "2026-12-14"
    assert presets["last-3-months"]["date_from"] == "2026-09-14"
    assert presets["last-6-months"]["date_from"] == "2026-06-14"
    assert presets["all-time"]["date_from"] is None
    assert presets["all-time"]["date_to"] is None


# ---- /profile route ------------------------------------------------------ #

def test_filter_params_still_require_login(client):
    response = client.get("/profile?date_from=2026-01-01&date_to=2026-12-31")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_unfiltered_profile(client):
    login(client)
    html = client.get("/profile").get_data(as_text=True)
    assert "₹6,359.00" in html
    assert 'class="filter-preset is-active"' in html
    # All Time is the active preset and links to a clean /profile.
    assert re.search(r'href="/profile"\s+aria-current="true">All Time', html)


def test_this_month_preset(client):
    login(client)
    this_month = _date_presets(date.today())[0]
    html = client.get(
        "/profile",
        query_string={"date_from": this_month["date_from"], "date_to": this_month["date_to"]},
    ).get_data(as_text=True)
    # Every seeded expense falls in the current month.
    assert "₹6,359.00" in html
    assert html.count('<td class="tx-date">') == 8
    assert 'aria-current="true">This Month' in html


def test_custom_range(client, demo_user_id):
    login(client)
    day = _seeded_expenses(demo_user_id)[0]
    response = client.get(
        "/profile", query_string={"date_from": day["date"], "date_to": day["date"]}
    )
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert html.count('<td class="tx-date">') == 1
    assert f'value="{day["date"]}"' in html
    assert 'class="filter-form is-active"' in html
    assert 'aria-current="true"' not in html


def test_empty_range_on_page(client):
    login(client)
    html = client.get(
        "/profile", query_string={"date_from": LAST_YEAR[0], "date_to": LAST_YEAR[1]}
    ).get_data(as_text=True)
    assert "₹0.00" in html
    assert "No expenses yet." in html
    assert '<td class="tx-date">' not in html


def test_reversed_range_flashes_and_shows_all(client):
    login(client)
    response = client.get(
        "/profile", query_string={"date_from": "2026-12-31", "date_to": "2026-01-01"}
    )
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Start date must be before end date." in html
    assert "₹6,359.00" in html


@pytest.mark.parametrize(
    "params",
    [
        {"date_from": "not-a-date", "date_to": "2026-12-31"},
        {"date_from": "2026-13-45", "date_to": "2026-12-31"},
        {"date_from": "2026-01-01"},
        {"date_from": "", "date_to": ""},
    ],
)
def test_bad_or_partial_params_fall_back_silently(client, params):
    login(client)
    response = client.get("/profile", query_string=params)
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "₹6,359.00" in html
    assert 'role="alert"' not in html
