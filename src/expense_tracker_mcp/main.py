
from fastmcp import FastMCP
import os
import sqlite3
import aiosqlite
import tempfile
import json

TEMP_DIR = tempfile.gettempdir()
DB_PATH = os.path.join(TEMP_DIR, "expenses.db")
CATEGORIES_PATH = os.path.join(os.path.dirname(__file__), "categories.json")

print(f"Database path: {DB_PATH}")

mcp = FastMCP("ExpenseTracker")


def init_db():
    try:
        with sqlite3.connect(DB_PATH) as c:
            c.execute("PRAGMA journal_mode=WAL")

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

            c.execute("""
                INSERT OR IGNORE INTO expenses(date, amount, category)
                VALUES ('2000-01-01', 0, 'test')
            """)

            c.execute("DELETE FROM expenses WHERE category = 'test'")

            print("Database initialized successfully with write access")

    except Exception as e:
        print(f"Database initialization error: {e}")
        raise


init_db()


@mcp.tool()
async def add_expense(
    date: str,
    amount: float,
    category: str,
    subcategory: str = "",
    note: str = ""
):
    """Add a new expense entry to the database."""

    try:
        async with aiosqlite.connect(DB_PATH) as c:
            cur = await c.execute(
                """
                INSERT INTO expenses(date, amount, category, subcategory, note)
                VALUES (?, ?, ?, ?, ?)
                """,
                (date, amount, category, subcategory, note)
            )

            expense_id = cur.lastrowid
            await c.commit()

            return {
                "status": "success",
                "id": expense_id,
                "message": "Expense added successfully"
            }

    except Exception as e:
        return {
            "status": "error",
            "message": f"Database error: {str(e)}"
        }


@mcp.tool()
async def list_expenses(start_date: str, end_date: str):
    """List expense entries within an inclusive date range."""

    try:
        async with aiosqlite.connect(DB_PATH) as c:
            c.row_factory = aiosqlite.Row

            cur = await c.execute(
                """
                SELECT id, date, amount, category, subcategory, note
                FROM expenses
                WHERE date BETWEEN ? AND ?
                ORDER BY date DESC, id DESC
                """,
                (start_date, end_date)
            )

            rows = await cur.fetchall()

            return [dict(row) for row in rows]

    except Exception as e:
        return {
            "status": "error",
            "message": f"Error listing expenses: {str(e)}"
        }


@mcp.tool()
async def summarize(
    start_date: str,
    end_date: str,
    category: str = None
):
    """Summarize expenses by category within an inclusive date range."""

    try:
        async with aiosqlite.connect(DB_PATH) as c:
            query = """
                SELECT
                    category,
                    SUM(amount) AS total_amount,
                    COUNT(*) AS count
                FROM expenses
                WHERE date BETWEEN ? AND ?
            """

            params = [start_date, end_date]

            if category:
                query += " AND category = ?"
                params.append(category)

            query += " GROUP BY category ORDER BY total_amount DESC"

            cur = await c.execute(query, params)
            rows = await cur.fetchall()

            return [
                {
                    "category": row[0],
                    "total_amount": row[1],
                    "count": row[2]
                }
                for row in rows
            ]

    except Exception as e:
        return {
            "status": "error",
            "message": f"Error summarizing expenses: {str(e)}"
        }


@mcp.tool()
async def delete_expense(expense_id: int):
    """Delete an expense entry using its unique ID."""

    try:
        async with aiosqlite.connect(DB_PATH) as c:
            cur = await c.execute(
                "DELETE FROM expenses WHERE id = ?",
                (expense_id,)
            )

            await c.commit()

            if cur.rowcount == 0:
                return {
                    "status": "error",
                    "message": f"No expense found with ID {expense_id}"
                }

            return {
                "status": "success",
                "id": expense_id,
                "message": "Expense deleted successfully"
            }

    except Exception as e:
        return {
            "status": "error",
            "message": f"Error deleting expense: {str(e)}"
        }


@mcp.tool()
async def edit_expense(
    expense_id: int,
    date: str = None,
    amount: float = None,
    category: str = None,
    subcategory: str = None,
    note: str = None
):
    """Update one or multiple fields of an existing expense entry."""

    try:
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

        async with aiosqlite.connect(DB_PATH) as c:
            set_clause = ", ".join(
                f"{column} = ?" for column in updates
            )

            values = list(updates.values()) + [expense_id]

            cur = await c.execute(
                f"UPDATE expenses SET {set_clause} WHERE id = ?",
                values
            )

            await c.commit()

            if cur.rowcount == 0:
                return {
                    "status": "error",
                    "message": f"No expense found with ID {expense_id}"
                }

            return {
                "status": "success",
                "id": expense_id,
                "updated_fields": list(updates.keys()),
                "message": "Expense updated successfully"
            }

    except Exception as e:
        return {
            "status": "error",
            "message": f"Error updating expense: {str(e)}"
        }


@mcp.resource("expense://categories", mime_type="application/json")
def categories():
    """Return available expense categories."""

    try:
        default_categories = {
            "categories": [
                "Food & Dining",
                "Transportation",
                "Shopping",
                "Entertainment",
                "Bills & Utilities",
                "Healthcare",
                "Travel",
                "Education",
                "Business",
                "Other"
            ]
        }

        if os.path.exists(CATEGORIES_PATH):
            with open(CATEGORIES_PATH, "r", encoding="utf-8") as f:
                return f.read()

        return json.dumps(default_categories, indent=2)

    except Exception as e:
        return json.dumps({
            "error": f"Could not load categories: {str(e)}"
        })


if __name__ == "__main__":
    mcp.run(
        transport="http",
        host="0.0.0.0",
        port=8000
    )
