"""Expense query helpers: the profile page reads, and expense insert, lookup, update and delete.

Every expense query is scoped to a user_id. No Flask imports.
"""

from datetime import datetime

from database.db import get_db


def _month_year(created_at):
    """Format a SQLite datetime ('YYYY-MM-DD HH:MM:SS') as 'December 2026'."""
    try:
        return datetime.strptime(created_at, "%Y-%m-%d %H:%M:%S").strftime("%B %Y")
    except (TypeError, ValueError):
        return "—"


def _day_month_year(iso_date):
    """Format an ISO date ('YYYY-MM-DD') as '14 Dec 2026'."""
    try:
        return datetime.strptime(iso_date, "%Y-%m-%d").strftime("%d %b %Y")
    except (TypeError, ValueError):
        return iso_date or "—"


def _date_clause(date_from, date_to):
    """Return an SQL fragment and its parameters for an inclusive date range.

    Filters only when both bounds are given; otherwise returns ("", ()).
    The SQL is a fixed string: the dates are always passed as parameters.
    """
    if date_from is None or date_to is None:
        return "", ()
    return " AND date BETWEEN ? AND ?", (date_from, date_to)


def get_user_by_id(user_id):
    """Return {name, email, member_since} for this user, or None."""
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT name, email, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    return {
        "name": row["name"],
        "email": row["email"],
        "member_since": _month_year(row["created_at"]),
    }


def get_summary_stats(user_id, date_from=None, date_to=None):
    """Return {total_spent, transaction_count, top_category} for this user.

    date_from and date_to are inclusive ISO dates; both are needed to filter.
    """
    clause, params = _date_clause(date_from, date_to)
    conn = get_db()
    try:
        totals = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) AS total, COUNT(*) AS n "
            "FROM expenses WHERE user_id = ?" + clause,
            (user_id, *params),
        ).fetchone()
        top = conn.execute(
            "SELECT category FROM expenses WHERE user_id = ?" + clause + " "
            "GROUP BY category ORDER BY SUM(amount) DESC, category ASC LIMIT 1",
            (user_id, *params),
        ).fetchone()
    finally:
        conn.close()
    return {
        "total_spent": totals["total"],
        "transaction_count": totals["n"],
        "top_category": top["category"] if top else "—",
    }


def get_recent_transactions(user_id, limit=10, date_from=None, date_to=None):
    """Return the newest expenses first, at most `limit` of them."""
    clause, params = _date_clause(date_from, date_to)
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT id, date, description, category, amount FROM expenses "
            "WHERE user_id = ?" + clause + " ORDER BY date DESC, id DESC LIMIT ?",
            (user_id, *params, limit),
        ).fetchall()
    finally:
        conn.close()
    return [
        {
            "id": row["id"],
            "date": _day_month_year(row["date"]),
            "description": row["description"] or "—",
            "category": row["category"],
            "amount": row["amount"],
        }
        for row in rows
    ]


def get_category_breakdown(user_id, date_from=None, date_to=None):
    """Return per-category totals, largest first, with integer percentages.

    The percentages sum to exactly 100: the largest category absorbs the
    rounding remainder.
    """
    clause, params = _date_clause(date_from, date_to)
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT category, SUM(amount) AS amount FROM expenses "
            "WHERE user_id = ?" + clause + " GROUP BY category "
            "ORDER BY amount DESC, category ASC",
            (user_id, *params),
        ).fetchall()
    finally:
        conn.close()

    total = sum(row["amount"] for row in rows)
    if not rows or total <= 0:
        return []

    breakdown = [
        {
            "name": row["category"],
            "amount": row["amount"],
            "pct": round(row["amount"] / total * 100),
        }
        for row in rows
    ]
    breakdown[0]["pct"] += 100 - sum(item["pct"] for item in breakdown)
    return breakdown


def insert_expense(user_id, amount, category, date, description):
    """Insert one expense for this user and return its id.

    `date` is an ISO 'YYYY-MM-DD' string; `description` may be None.
    """
    conn = get_db()
    try:
        with conn:
            return conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date, description) "
                "VALUES (?, ?, ?, ?, ?)",
                (user_id, amount, category, date, description),
            ).lastrowid
    finally:
        conn.close()


def get_expense_by_id(expense_id, user_id):
    """Return {id, amount, category, date, description} for this user's expense, or None.

    Returns None both when the id does not exist and when it belongs to
    another user. `date` is the raw ISO string; `description` may be None.
    """
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT id, amount, category, date, description FROM expenses "
            "WHERE id = ? AND user_id = ?",
            (expense_id, user_id),
        ).fetchone()
    finally:
        conn.close()
    return dict(row) if row is not None else None


def update_expense(expense_id, user_id, amount, category, date, description):
    """Update this user's expense; return True if a row changed, False otherwise.

    The WHERE clause matches on user_id too, so another user's expense is
    never changed. `created_at` is left as it was.
    """
    conn = get_db()
    try:
        with conn:
            cursor = conn.execute(
                "UPDATE expenses SET amount = ?, category = ?, date = ?, description = ? "
                "WHERE id = ? AND user_id = ?",
                (amount, category, date, description, expense_id, user_id),
            )
            return cursor.rowcount == 1
    finally:
        conn.close()


def delete_expense(expense_id, user_id):
    """Delete this user's expense; return True if a row was deleted, False otherwise.

    The WHERE clause matches on user_id too, so another user's expense is
    never deleted.
    """
    conn = get_db()
    try:
        with conn:
            cursor = conn.execute(
                "DELETE FROM expenses WHERE id = ? AND user_id = ?",
                (expense_id, user_id),
            )
            return cursor.rowcount == 1
    finally:
        conn.close()
