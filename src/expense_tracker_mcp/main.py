
from fastmcp import FastMCP
import sqlite3
import os
import shutil
from pathlib import Path
from contextlib import contextmanager

BASE_DIR = Path(__file__).resolve().parent

CATEGORIES_PATH = BASE_DIR / "categories.json"

DB_PATH = Path(
    os.getenv("EXPENSE_DB_PATH", str(BASE_DIR / "expenses.db"))
)

DB_PATH.parent.mkdir(parents=True, exist_ok=True)

if not DB_PATH.exists():
    packaged_db = BASE_DIR / "expenses.db"

    if packaged_db.exists() and packaged_db.resolve() != DB_PATH.resolve():
        shutil.copy2(packaged_db, DB_PATH)


mcp = FastMCP("ExpenseTracker")


@contextmanager
def database():
    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.row_factory = sqlite3.Row

    try:
        connection.execute("PRAGMA foreign_keys = ON")
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db():
    with database() as c:
        c.execute("""
            CREATE TABLE IF NOT EXISTS expenses(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                amount REAL NOT NULL,
                category TEXT NOT NULL,
                subcategory TEXT DEFAULT '',
                note TEXT DEFAULT ''
            )
        """)


init_db()


@mcp.tool()
def add_expense(date: str, amount: float, category: str, subcategory: str = "", note: str = ""):
    """Add a new expense entry to the database."""
    with database() as c:
        cur = c.execute(
            """
            INSERT INTO expenses(date, amount, category, subcategory, note)
            VALUES (?, ?, ?, ?, ?)
            """,
            (date, amount, category, subcategory, note)
        )

        return {"status": "ok", "id": cur.lastrowid}


@mcp.tool()
def list_expenses(start_date: str, end_date: str):
    """List expense entries within an inclusive date range."""
    with database() as c:
        cur = c.execute(
            """
            SELECT id, date, amount, category, subcategory, note
            FROM expenses
            WHERE date BETWEEN ? AND ?
            ORDER BY id ASC
            """,
            (start_date, end_date)
        )

        return [dict(row) for row in cur.fetchall()]


@mcp.tool()
def summarize(start_date: str, end_date: str, category: str = None):
    """Summarize expenses by category within an inclusive date range."""
    query = """
        SELECT category, SUM(amount) AS total_amount
        FROM expenses
        WHERE date BETWEEN ? AND ?
    """

    params = [start_date, end_date]

    if category:
        query += " AND category = ?"
        params.append(category)

    query += " GROUP BY category ORDER BY category ASC"

    with database() as c:
        cur = c.execute(query, params)
        return [dict(row) for row in cur.fetchall()]


@mcp.tool()
def delete_expense(expense_id: int):
    """Delete an expense entry using its unique ID."""
    with database() as c:
        cur = c.execute(
            "DELETE FROM expenses WHERE id = ?",
            (expense_id,)
        )

        if cur.rowcount == 0:
            return {"status": "error", "message": "Expense not found"}

        return {
            "status": "ok",
            "message": "Expense deleted successfully",
            "id": expense_id
        }


@mcp.tool()
def edit_expense(
    expense_id: int,
    date: str = None,
    amount: float = None,
    category: str = None,
    subcategory: str = None,
    note: str = None
):
    """Update the details of an existing expense entry."""

    updates = {}

    if date is not None:
        updates["date"] = date
    if amount is not None:
        updates["amount"] = amount
    if category is not None:
        updates["category"] = category
    if subcategory is not None:
        updates["subcategory"] = subcategory
    if note is not None:
        updates["note"] = note

    if not updates:
        return {
            "status": "error",
            "message": "No fields provided for update"
        }

    with database() as c:
        set_clause = ", ".join(
            f"{key} = ?" for key in updates
        )

        values = list(updates.values()) + [expense_id]

        cur = c.execute(
            f"UPDATE expenses SET {set_clause} WHERE id = ?",
            values
        )

        if cur.rowcount == 0:
            return {
                "status": "error",
                "message": "Expense not found"
            }

        return {
            "status": "ok",
            "message": "Expense updated successfully",
            "id": expense_id
        }


@mcp.resource("expense://categories", mime_type="application/json")
def categories():
    """Return available expense categories."""
    return CATEGORIES_PATH.read_text(encoding="utf-8")


if __name__ == "__main__":
    mcp.run(
        transport="http",
        host="0.0.0.0",
        port=8000
    )
