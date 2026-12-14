"""Read-only query helpers for the profile page. No Flask imports."""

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


def get_summary_stats(user_id):
    """Return {total_spent, transaction_count, top_category} for this user."""
    conn = get_db()
    try:
        totals = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) AS total, COUNT(*) AS n "
            "FROM expenses WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        top = conn.execute(
            "SELECT category FROM expenses WHERE user_id = ? "
            "GROUP BY category ORDER BY SUM(amount) DESC, category ASC LIMIT 1",
            (user_id,),
        ).fetchone()
    finally:
        conn.close()
    return {
        "total_spent": totals["total"],
        "transaction_count": totals["n"],
        "top_category": top["category"] if top else "—",
    }


def get_recent_transactions(user_id, limit=10):
    """Return the newest expenses first, at most `limit` of them."""
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT date, description, category, amount FROM expenses "
            "WHERE user_id = ? ORDER BY date DESC, id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    finally:
        conn.close()
    return [
        {
            "date": _day_month_year(row["date"]),
            "description": row["description"] or "—",
            "category": row["category"],
            "amount": row["amount"],
        }
        for row in rows
    ]


def get_category_breakdown(user_id):
    """Return per-category totals, largest first, with integer percentages.

    The percentages sum to exactly 100: the largest category absorbs the
    rounding remainder.
    """
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT category, SUM(amount) AS amount FROM expenses "
            "WHERE user_id = ? GROUP BY category "
            "ORDER BY amount DESC, category ASC",
            (user_id,),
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
