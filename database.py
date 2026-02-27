"""
database.py – SQLite persistence for AgentPay balances
=======================================================
Tables:
    users     (id TEXT PK, name TEXT, balance REAL)
    companies (id TEXT PK, name TEXT, balance REAL)

Seeded once on first run with demo users and a company.
"""

import sqlite3
import threading
from pathlib import Path

DB_PATH = Path(__file__).parent / "agentpay.db"

# Thread-local connections so each thread gets its own sqlite3 connection
_local = threading.local()


def _get_conn() -> sqlite3.Connection:
    if not hasattr(_local, "conn"):
        conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        _local.conn = conn
    return _local.conn


def init_db() -> None:
    """Create tables and seed demo data (idempotent)."""
    conn = _get_conn()
    cur = conn.cursor()

    cur.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id      TEXT PRIMARY KEY,
            name    TEXT NOT NULL,
            balance REAL NOT NULL DEFAULT 0.0
        );

        CREATE TABLE IF NOT EXISTS companies (
            id      TEXT PRIMARY KEY,
            name    TEXT NOT NULL,
            balance REAL NOT NULL DEFAULT 0.0
        );
    """)
    conn.commit()

    # Seed demo users (INSERT OR IGNORE = safe to call multiple times)
    demo_users = [
        ("user_001", "Alice",   500.00),
        ("user_002", "Bob",    1000.00),
        ("user_003", "Charlie", 250.00),
    ]
    cur.executemany(
        "INSERT OR IGNORE INTO users (id, name, balance) VALUES (?, ?, ?)",
        demo_users,
    )

    # Seed demo company
    cur.execute(
        "INSERT OR IGNORE INTO companies (id, name, balance) VALUES (?, ?, ?)",
        ("agentpay_inc", "AgentPay Inc.", 0.0),
    )
    conn.commit()


# ---------------------------------------------------------------------------
# Read helpers
# ---------------------------------------------------------------------------

def get_user(user_id: str) -> dict | None:
    cur = _get_conn().cursor()
    row = cur.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return dict(row) if row else None


def get_company(company_id: str) -> dict | None:
    cur = _get_conn().cursor()
    row = cur.execute("SELECT * FROM companies WHERE id = ?", (company_id,)).fetchone()
    return dict(row) if row else None


def list_users() -> list[dict]:
    cur = _get_conn().cursor()
    rows = cur.execute("SELECT * FROM users ORDER BY id").fetchall()
    return [dict(r) for r in rows]


def list_companies() -> list[dict]:
    cur = _get_conn().cursor()
    rows = cur.execute("SELECT * FROM companies ORDER BY id").fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Write helpers
# ---------------------------------------------------------------------------

def debit_user(user_id: str, amount: float) -> bool:
    """
    Deduct `amount` from user balance.
    Returns True on success, False if insufficient funds or user not found.
    """
    conn = _get_conn()
    cur = conn.cursor()
    cur.execute(
        "UPDATE users SET balance = balance - ? WHERE id = ? AND balance >= ?",
        (amount, user_id, amount),
    )
    conn.commit()
    return cur.rowcount == 1


def credit_user(user_id: str, amount: float) -> bool:
    """Add `amount` to user balance (used for refunds)."""
    conn = _get_conn()
    cur = conn.cursor()
    cur.execute(
        "UPDATE users SET balance = balance + ? WHERE id = ?",
        (amount, user_id),
    )
    conn.commit()
    return cur.rowcount == 1


def credit_company(company_id: str, amount: float) -> bool:
    """Add `amount` to company balance."""
    conn = _get_conn()
    cur = conn.cursor()
    cur.execute(
        "UPDATE companies SET balance = balance + ? WHERE id = ?",
        (amount, company_id),
    )
    conn.commit()
    return cur.rowcount == 1
