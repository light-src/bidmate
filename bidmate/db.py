"""SQLite helpers for BidMate."""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Iterable

from flask import current_app, g

from .config import Config

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS bids (
    notice_id TEXT PRIMARY KEY,
    notice_name TEXT,
    ordering_org TEXT,
    category TEXT,
    region TEXT,
    planned_price INTEGER,
    base_price INTEGER,
    a_value INTEGER,
    net_cost INTEGER,
    net_cost_ratio TEXT,
    price_range TEXT,
    drop_rate REAL,
    briefing_at TEXT,
    apply_deadline TEXT,
    bid_deadline TEXT,
    open_at TEXT,
    input_at TEXT,
    min_bid_price INTEGER,
    plan_vs_base REAL,
    bid_ratio REAL,
    winner_ratio REAL,
    winner_name TEXT,
    participants REAL,
    my_rank REAL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
    is_valid INTEGER DEFAULT 1
);
"""


def get_db() -> sqlite3.Connection:
    """Return a SQLite connection bound to the current app context."""

    if "db" not in g:
        db_path = Path(current_app.config["DATABASE_PATH"])
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        g.db = conn
    return g.db


def close_db(_: Exception | None = None) -> None:
    """Close the SQLite connection if it exists."""

    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db() -> None:
    """Create the required tables if they do not exist."""

    conn = sqlite3.connect(Path(Config.DATABASE_PATH))
    conn.execute(SCHEMA_SQL)
    conn.commit()
    conn.close()


def fetch_distinct(column: str) -> Iterable[str]:
    """Return distinct values for a given column in bids."""

    db = get_db()
    cursor = db.execute(f"SELECT DISTINCT {column} FROM bids WHERE {column} IS NOT NULL AND {column} != '' ORDER BY {column}")
    return [row[0] for row in cursor.fetchall()]
