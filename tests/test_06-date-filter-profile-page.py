"""Tests for Step 6: date filter on the profile page.

Behaviour is taken from .claude/specs/06-date-filter-profile-page.md.

Expenses for the filter tests are inserted for a fresh user at offsets relative
to today, so the tests do not depend on the calendar date they run on:

    TODAY        in this month, in the 3-month and 6-month windows
    100 days ago outside this month and 3 months, inside 6 months
    250 days ago outside 6 months
    400 days ago outside 6 months
"""
import re
from datetime import date, timedelta

import pytest

import database.db as db
from database.queries import (
    get_category_breakdown,
    get_recent_transactions,
    get_summary_stats,
)
from tests.conftest import login

EMPTY_EMAIL = "asha@example.com"
EMPTY_PASSWORD = "password123"

TODAY = date.today()


def iso(days_ago):
    return (TODAY - timedelta(days=days_ago)).isoformat()


def add_expense(user_id, day_iso, amount, category, description):
    conn = db.get_db()
    try:
        with conn:
            conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date, description) "
                "VALUES (?, ?, ?, ?, ?)",
                (user_id, amount, category, day_iso, description),
            )
    finally:
        conn.close()


def all_expense_rows(user_id):
    conn = db.get_db()
    try:
        rows = conn.execute(
            "SELECT id, user_id, amount, category, date, description "
            "FROM expenses WHERE user_id = ? ORDER BY id",
            (user_id,),
        ).fetchall()
        return [tuple(r) for r in rows]
    finally:
        conn.close()


def page(response):
    return response.get_data(as_text=True)


def anchor_for(html, label):
    """The opening <a ...> tag of the filter link whose text is `label`."""
    match = re.search(r'<a\b([^>]*)>\s*' + re.escape(label) + r"\s*</a>", html, re.S)
    assert match, f"Expected a link labelled {label!r} on the profile page"
    return match.group(1)


@pytest.fixture
def spread_user(empty_user_id):
    """A user with four expenses spread over time (total ₹1,850.00)."""
    add_expense(empty_user_id, iso(0), 100.00, "Food", "Exp-Today")
    add_expense(empty_user_id, iso(100), 250.00, "Transport", "Exp-100d")
    add_expense(empty_user_id, iso(250), 500.00, "Shopping", "Exp-250d")
    add_expense(empty_user_id, iso(400), 1000.00, "Bills", "Exp-400d")
    return empty_user_id


@pytest.fixture
def spread_client(client, spread_user):
    login(client, EMPTY_EMAIL, EMPTY_PASSWORD)
    return client


def descriptions_shown(html):
    return {d for d in ("Exp-Today", "Exp-100d", "Exp-250d", "Exp-400d") if d in html}


# --------------------------------------------------------------------------
# Auth guard
# --------------------------------------------------------------------------
class TestAuthGuard:
    @pytest.mark.parametrize(
        "query",
        [
            "",
            "?date_from=2024-01-01&date_to=2024-12-31",
            "?date_from=not-a-date",
            "?date_from=2024-12-31&date_to=2024-01-01",
        ],
    )
    def test_profile_with_filter_params_when_logged_out_redirects_to_login(
        self, client, query
    ):
        response = client.get("/profile" + query)
        assert response.status_code == 302, "Expected redirect for anonymous user"
        assert "/login" in response.headers["Location"]


# --------------------------------------------------------------------------
# Unfiltered behaviour (Step 5 parity)
# --------------------------------------------------------------------------
class TestUnfiltered:
    def test_profile_without_params_shows_all_expenses(self, spread_client):
        response = spread_client.get("/profile")
        assert response.status_code == 200
        html = page(response)
        assert descriptions_shown(html) == {
            "Exp-Today", "Exp-100d", "Exp-250d", "Exp-400d"
        }
        assert "₹1,850.00" in html

    def test_demo_profile_without_params_shows_seed_totals(self, client):
        login(client)
        html = page(client.get("/profile"))
        assert "₹6,359.00" in html
        assert "₹2,199.00" in html
        assert "Shopping" in html

    def test_profile_without_params_shows_no_error_flash(self, spread_client):
        html = page(spread_client.get("/profile"))
        assert "Start date must be before end date." not in html

    def test_all_time_preset_link_is_clean_profile_url(self, spread_client):
        html = page(spread_client.get("/profile"))
        tag = anchor_for(html, "All Time")
        href = re.search(r'href="([^"]*)"', tag).group(1)
        assert href.rstrip("?") == "/profile", f"All Time href should be clean, got {href}"
        assert "date_from" not in href and "date_to" not in href

    def test_all_time_is_highlighted_when_unfiltered(self, spread_client):
        html = page(spread_client.get("/profile"))
        assert "active" in anchor_for(html, "All Time").lower()
        for label in ("This Month", "Last 3 Months", "Last 6 Months"):
            assert "active" not in anchor_for(html, label).lower(), (
                f"{label} should not be active when unfiltered"
            )


# --------------------------------------------------------------------------
# Presets
# --------------------------------------------------------------------------
class TestPresets:
    def test_filter_bar_has_four_presets_and_date_inputs(self, spread_client):
        html = page(spread_client.get("/profile"))
        for label in ("This Month", "Last 3 Months", "Last 6 Months", "All Time"):
            anchor_for(html, label)
        assert 'type="date"' in html
        assert 'name="date_from"' in html
        assert 'name="date_to"' in html
        assert "Apply" in html

    def test_preset_links_carry_date_params_except_all_time(self, spread_client):
        html = page(spread_client.get("/profile"))
        for label in ("This Month", "Last 3 Months", "Last 6 Months"):
            href = re.search(r'href="([^"]*)"', anchor_for(html, label)).group(1)
            assert "date_from=" in href and "date_to=" in href, (
                f"{label} link should carry both params, got {href}"
            )
            assert href.startswith("/profile")

    def test_this_month_preset_link_range_is_first_of_month_to_today(self, spread_client):
        html = page(spread_client.get("/profile"))
        href = re.search(
            r'href="([^"]*)"', anchor_for(html, "This Month")
        ).group(1).replace("&amp;", "&")
        assert f"date_from={TODAY.replace(day=1).isoformat()}" in href
        assert f"date_to={TODAY.isoformat()}" in href

    def test_this_month_preset_shows_only_current_month(self, spread_client):
        html = page(spread_client.get("/profile"))
        href = re.search(
            r'href="([^"]*)"', anchor_for(html, "This Month")
        ).group(1).replace("&amp;", "&")
        response = spread_client.get(href)
        assert response.status_code == 200
        html = page(response)
        assert descriptions_shown(html) == {"Exp-Today"}
        assert "₹100.00" in html
        assert "₹1,850.00" not in html

    def test_last_3_months_preset_excludes_older_expenses(self, spread_client):
        html = page(spread_client.get("/profile"))
        href = re.search(
            r'href="([^"]*)"', anchor_for(html, "Last 3 Months")
        ).group(1).replace("&amp;", "&")
        html = page(spread_client.get(href))
        assert descriptions_shown(html) == {"Exp-Today"}
        assert f"date_to={TODAY.isoformat()}" in href

    def test_last_6_months_preset_includes_100_days_but_not_250(self, spread_client):
        html = page(spread_client.get("/profile"))
        href = re.search(
            r'href="([^"]*)"', anchor_for(html, "Last 6 Months")
        ).group(1).replace("&amp;", "&")
        html = page(spread_client.get(href))
        assert descriptions_shown(html) == {"Exp-Today", "Exp-100d"}
        assert "₹350.00" in html, "Total for the 6-month window should be ₹350.00"

    def test_active_preset_is_highlighted_after_clicking_it(self, spread_client):
        html = page(spread_client.get("/profile"))
        href = re.search(
            r'href="([^"]*)"', anchor_for(html, "Last 6 Months")
        ).group(1).replace("&amp;", "&")
        html = page(spread_client.get(href))
        assert "active" in anchor_for(html, "Last 6 Months").lower()
        assert "active" not in anchor_for(html, "All Time").lower()
        assert "active" not in anchor_for(html, "This Month").lower()

    def test_all_time_after_filtering_restores_everything(self, spread_client):
        spread_client.get(f"/profile?date_from={iso(5)}&date_to={iso(0)}")
        html = page(spread_client.get("/profile"))
        assert len(descriptions_shown(html)) == 4


# --------------------------------------------------------------------------
# Custom range
# --------------------------------------------------------------------------
class TestCustomRange:
    def test_custom_range_filters_transactions(self, spread_client):
        html = page(
            spread_client.get(f"/profile?date_from={iso(120)}&date_to={iso(50)}")
        )
        assert descriptions_shown(html) == {"Exp-100d"}

    def test_custom_range_filters_summary_stats(self, spread_client):
        html = page(
            spread_client.get(f"/profile?date_from={iso(120)}&date_to={iso(50)}")
        )
        assert "₹250.00" in html
        assert "Transport" in html
        assert "₹1,850.00" not in html

    def test_custom_range_filters_category_breakdown(self, spread_client):
        html = page(
            spread_client.get(f"/profile?date_from={iso(300)}&date_to={iso(50)}")
        )
        assert "Transport" in html and "Shopping" in html
        assert "Food" not in html and "Bills" not in html
        assert "33%" in html and "67%" in html

    def test_custom_range_is_inclusive_on_both_bounds(self, spread_client):
        html = page(
            spread_client.get(f"/profile?date_from={iso(250)}&date_to={iso(100)}")
        )
        assert descriptions_shown(html) == {"Exp-100d", "Exp-250d"}
        assert "₹750.00" in html

    def test_single_day_range_where_from_equals_to_is_valid(self, spread_client):
        response = spread_client.get(f"/profile?date_from={iso(100)}&date_to={iso(100)}")
        html = page(response)
        assert response.status_code == 200
        assert descriptions_shown(html) == {"Exp-100d"}
        assert "Start date must be before end date." not in html

    def test_custom_range_is_reflected_in_date_inputs(self, spread_client):
        html = page(
            spread_client.get(f"/profile?date_from={iso(120)}&date_to={iso(50)}")
        )
        assert f'value="{iso(120)}"' in html
        assert f'value="{iso(50)}"' in html

    def test_custom_range_is_not_highlighted_as_a_preset(self, spread_client):
        html = page(
            spread_client.get(f"/profile?date_from={iso(120)}&date_to={iso(50)}")
        )
        for label in ("This Month", "Last 3 Months", "Last 6 Months", "All Time"):
            assert "active" not in anchor_for(html, label).lower(), (
                f"{label} must not be active for a custom range"
            )

    def test_range_with_no_matching_expenses_shows_zero_state(self, spread_client):
        response = spread_client.get(f"/profile?date_from={iso(200)}&date_to={iso(150)}")
        html = page(response)
        assert response.status_code == 200
        assert "₹0.00" in html, "Total spent should be ₹0.00"
        assert descriptions_shown(html) == set()
        assert "No expenses yet." in html
        assert "₹1,850.00" not in html

    def test_future_range_shows_zero_state_without_error(self, spread_client):
        start = (TODAY + timedelta(days=10)).isoformat()
        end = (TODAY + timedelta(days=20)).isoformat()
        response = spread_client.get(f"/profile?date_from={start}&date_to={end}")
        assert response.status_code == 200
        assert "₹0.00" in page(response)

    def test_user_with_no_expenses_at_all_gets_zero_state_for_any_range(
        self, client, empty_user_id
    ):
        login(client, EMPTY_EMAIL, EMPTY_PASSWORD)
        response = client.get(f"/profile?date_from={iso(30)}&date_to={iso(0)}")
        html = page(response)
        assert response.status_code == 200
        assert "₹0.00" in html
        assert "No expenses yet." in html

    def test_filter_never_shows_other_users_expenses(self, client, spread_user):
        login(client)  # demo user, whose seed expenses are all this month
        html = page(client.get(f"/profile?date_from={iso(120)}&date_to={iso(50)}"))
        assert "Exp-100d" not in html
        assert "₹0.00" in html

    def test_demo_user_this_month_range_matches_unfiltered_totals(self, client):
        login(client)
        start = TODAY.replace(day=1).isoformat()
        html = page(client.get(f"/profile?date_from={start}&date_to={TODAY.isoformat()}"))
        assert "₹6,359.00" in html
        assert "₹2,199.00" in html


# --------------------------------------------------------------------------
# Invalid input
# --------------------------------------------------------------------------
class TestInvalidInput:
    def test_reversed_range_flashes_error_message(self, spread_client):
        response = spread_client.get(f"/profile?date_from={iso(0)}&date_to={iso(100)}")
        assert response.status_code == 200
        assert "Start date must be before end date." in page(response)

    def test_reversed_range_falls_back_to_unfiltered_view(self, spread_client):
        html = page(
            spread_client.get(f"/profile?date_from={iso(0)}&date_to={iso(100)}")
        )
        assert len(descriptions_shown(html)) == 4
        assert "₹1,850.00" in html

    def test_reversed_range_highlights_all_time(self, spread_client):
        html = page(
            spread_client.get(f"/profile?date_from={iso(0)}&date_to={iso(100)}")
        )
        assert "active" in anchor_for(html, "All Time").lower()

    def test_reversed_range_message_does_not_persist_on_next_load(self, spread_client):
        spread_client.get(f"/profile?date_from={iso(0)}&date_to={iso(100)}")
        html = page(spread_client.get("/profile"))
        assert "Start date must be before end date." not in html

    @pytest.mark.parametrize(
        "query",
        [
            "date_from=not-a-date",
            "date_to=not-a-date",
            "date_from=not-a-date&date_to=also-bad",
            "date_from=2024-13-45&date_to=2024-14-01",
            "date_from=2024-02-30&date_to=2024-03-10",
            "date_from=01/02/2024&date_to=03/04/2024",
            "date_from=2024-1-5&date_to=2024-2-6",
            "date_from=&date_to=",
            "date_from=%20&date_to=%20",
            "date_from=" + "9" * 500,
            "date_from=2024-01-01'%20OR%201=1;--&date_to=2030-01-01",
            "date_from=1';DROP%20TABLE%20expenses;--&date_to=2030-01-01",
        ],
    )
    def test_malformed_dates_fall_back_to_unfiltered_without_crashing(
        self, spread_client, query
    ):
        response = spread_client.get("/profile?" + query)
        assert response.status_code == 200, f"Expected 200 for {query!r}"
        html = page(response)
        assert len(descriptions_shown(html)) == 4, "Expected unfiltered view"
        assert "₹1,850.00" in html

    def test_malformed_date_does_not_flash_reversed_range_error(self, spread_client):
        html = page(spread_client.get("/profile?date_from=not-a-date"))
        assert "Start date must be before end date." not in html

    @pytest.mark.parametrize("param", ["date_from", "date_to"])
    def test_only_one_valid_bound_falls_back_to_unfiltered(self, spread_client, param):
        response = spread_client.get(f"/profile?{param}={iso(120)}")
        html = page(response)
        assert response.status_code == 200
        assert len(descriptions_shown(html)) == 4

    def test_one_valid_and_one_malformed_bound_falls_back_to_unfiltered(
        self, spread_client
    ):
        html = page(spread_client.get(f"/profile?date_from={iso(120)}&date_to=oops"))
        assert len(descriptions_shown(html)) == 4

    def test_sql_injection_in_date_does_not_alter_stored_data(
        self, spread_client, spread_user
    ):
        before = all_expense_rows(spread_user)
        spread_client.get(
            "/profile?date_from=2000-01-01';DELETE%20FROM%20expenses;--&date_to=2030-01-01"
        )
        assert all_expense_rows(spread_user) == before
        assert len(before) == 4

    def test_unknown_extra_params_are_ignored(self, spread_client):
        response = spread_client.get("/profile?foo=bar&date_from=x")
        assert response.status_code == 200
        assert len(descriptions_shown(page(response))) == 4


# --------------------------------------------------------------------------
# Currency
# --------------------------------------------------------------------------
class TestCurrency:
    @pytest.mark.parametrize(
        "query_factory",
        [
            lambda: "",
            lambda: f"?date_from={iso(120)}&date_to={iso(50)}",
            lambda: f"?date_from={iso(0)}&date_to={iso(100)}",
            lambda: f"?date_from={iso(200)}&date_to={iso(150)}",
        ],
    )
    def test_amounts_use_rupee_symbol_never_dollar(self, spread_client, query_factory):
        html = page(spread_client.get("/profile" + query_factory()))
        assert "₹" in html
        assert not re.search(r"\$\s*\d", html), "Dollar amounts must not appear"


# --------------------------------------------------------------------------
# Ordering / limit inside a filter
# --------------------------------------------------------------------------
class TestOrderingAndLimit:
    def test_filtered_transactions_are_newest_first(self, empty_user_id):
        add_expense(empty_user_id, iso(3), 10.0, "Food", "Older")
        add_expense(empty_user_id, iso(1), 20.0, "Food", "Newer")
        add_expense(empty_user_id, iso(2), 30.0, "Food", "Middle")
        rows = get_recent_transactions(
            empty_user_id, date_from=iso(5), date_to=iso(0)
        )
        assert [r["description"] for r in rows] == ["Newer", "Middle", "Older"]

    def test_filtered_transactions_still_capped_at_limit(self, empty_user_id):
        for i in range(12):
            add_expense(empty_user_id, iso(1), 10.0, "Food", f"Bulk-{i}")
        rows = get_recent_transactions(
            empty_user_id, date_from=iso(5), date_to=iso(0)
        )
        assert len(rows) == 10
        explicit = get_recent_transactions(
            empty_user_id, limit=4, date_from=iso(5), date_to=iso(0)
        )
        assert len(explicit) == 4
        stats = get_summary_stats(empty_user_id, iso(5), iso(0))
        assert stats["transaction_count"] == 12, "Stats count all, not just the list"
        assert stats["total_spent"] == pytest.approx(120.0)


# --------------------------------------------------------------------------
# Query helpers
# --------------------------------------------------------------------------
class TestQueryHelpers:
    def test_summary_stats_without_dates_covers_everything(self, spread_user):
        stats = get_summary_stats(spread_user)
        assert stats["total_spent"] == pytest.approx(1850.00)
        assert stats["transaction_count"] == 4
        assert stats["top_category"] == "Bills"

    def test_summary_stats_with_range_is_restricted(self, spread_user):
        stats = get_summary_stats(spread_user, iso(300), iso(50))
        assert stats["total_spent"] == pytest.approx(750.00)
        assert stats["transaction_count"] == 2
        assert stats["top_category"] == "Shopping"

    def test_summary_stats_with_dates_keyword_arguments(self, spread_user):
        stats = get_summary_stats(spread_user, date_from=iso(0), date_to=iso(0))
        assert stats["total_spent"] == pytest.approx(100.00)
        assert stats["transaction_count"] == 1

    def test_summary_stats_empty_range_returns_zeros(self, spread_user):
        stats = get_summary_stats(spread_user, iso(200), iso(150))
        assert stats["total_spent"] == 0
        assert stats["transaction_count"] == 0

    def test_summary_stats_range_bounds_are_inclusive(self, spread_user):
        stats = get_summary_stats(spread_user, iso(250), iso(100))
        assert stats["transaction_count"] == 2

    def test_recent_transactions_without_dates_returns_all(self, spread_user):
        rows = get_recent_transactions(spread_user)
        assert len(rows) == 4

    def test_recent_transactions_with_range_returns_only_matches(self, spread_user):
        rows = get_recent_transactions(spread_user, date_from=iso(120), date_to=iso(50))
        assert [r["description"] for r in rows] == ["Exp-100d"]
        assert rows[0]["amount"] == pytest.approx(250.00)
        assert rows[0]["category"] == "Transport"

    def test_recent_transactions_empty_range_returns_empty_list(self, spread_user):
        assert get_recent_transactions(
            spread_user, date_from=iso(200), date_to=iso(150)
        ) == []

    def test_category_breakdown_without_dates_covers_all_categories(self, spread_user):
        cats = get_category_breakdown(spread_user)
        assert {c["name"] for c in cats} == {"Food", "Transport", "Shopping", "Bills"}
        assert sum(c["pct"] for c in cats) == 100

    def test_category_breakdown_with_range_recalculates_percentages(self, spread_user):
        cats = get_category_breakdown(spread_user, iso(300), iso(50))
        assert [c["name"] for c in cats] == ["Shopping", "Transport"]
        assert [c["amount"] for c in cats] == [pytest.approx(500.0), pytest.approx(250.0)]
        assert sum(c["pct"] for c in cats) == 100
        assert cats[0]["pct"] == 67 and cats[1]["pct"] == 33

    def test_category_breakdown_single_category_is_100_percent(self, spread_user):
        cats = get_category_breakdown(spread_user, iso(0), iso(0))
        assert len(cats) == 1
        assert cats[0]["name"] == "Food"
        assert cats[0]["pct"] == 100

    def test_category_breakdown_empty_range_is_empty_list(self, spread_user):
        assert get_category_breakdown(spread_user, iso(200), iso(150)) == []

    def test_helpers_only_see_the_given_users_expenses(self, spread_user, demo_user_id):
        demo_stats = get_summary_stats(demo_user_id, iso(120), iso(50))
        assert demo_stats["transaction_count"] == 0
        assert get_category_breakdown(demo_user_id, iso(120), iso(50)) == []
        assert get_recent_transactions(
            demo_user_id, date_from=iso(120), date_to=iso(50)
        ) == []

    def test_helpers_treat_injection_strings_as_data(self, spread_user):
        evil = "2000-01-01' OR '1'='1"
        stats = get_summary_stats(spread_user, evil, "2030-01-01")
        assert stats["transaction_count"] in (0, 4)  # never an error
        assert len(all_expense_rows(spread_user)) == 4


# --------------------------------------------------------------------------
# Filtering must not mutate stored data
# --------------------------------------------------------------------------
class TestFilteringDoesNotChangeData:
    @pytest.mark.parametrize(
        "query_factory",
        [
            lambda: "",
            lambda: f"?date_from={iso(120)}&date_to={iso(50)}",
            lambda: f"?date_from={iso(0)}&date_to={iso(100)}",
            lambda: "?date_from=garbage&date_to=garbage",
            lambda: f"?date_from={iso(200)}&date_to={iso(150)}",
        ],
    )
    def test_profile_requests_leave_expenses_untouched(
        self, spread_client, spread_user, demo_user_id, query_factory
    ):
        before_user = all_expense_rows(spread_user)
        before_demo = all_expense_rows(demo_user_id)
        spread_client.get("/profile" + query_factory())
        assert all_expense_rows(spread_user) == before_user
        assert all_expense_rows(demo_user_id) == before_demo
        assert len(before_demo) == 8

    def test_query_helpers_with_filters_leave_expenses_untouched(self, spread_user):
        before = all_expense_rows(spread_user)
        get_summary_stats(spread_user, iso(300), iso(50))
        get_recent_transactions(spread_user, date_from=iso(300), date_to=iso(50))
        get_category_breakdown(spread_user, iso(300), iso(50))
        assert all_expense_rows(spread_user) == before

    def test_filtering_then_unfiltering_returns_same_page_content(self, spread_client):
        first = descriptions_shown(page(spread_client.get("/profile")))
        spread_client.get(f"/profile?date_from={iso(5)}&date_to={iso(0)}")
        second = descriptions_shown(page(spread_client.get("/profile")))
        assert first == second
        assert len(first) == 4
