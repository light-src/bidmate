"""Data-access helpers for filtering bids."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Sequence

from .db import get_db


@dataclass
class FilterParams:
    regions: Sequence[str] | None = None
    orgs: Sequence[str] | None = None
    categories: Sequence[str] | None = None
    price_min: float | None = None
    price_max: float | None = None
    date_from: str | None = None
    date_to: str | None = None

    def to_where_clause(self) -> tuple[str, List[Any]]:
        clauses: List[str] = ["is_valid = 1"]
        params: List[Any] = []

        if self.regions:
            placeholders = ",".join(["?"] * len(self.regions))
            clauses.append(f"region IN ({placeholders})")
            params.extend(self.regions)

        if self.orgs:
            placeholders = ",".join(["?"] * len(self.orgs))
            clauses.append(f"ordering_org IN ({placeholders})")
            params.extend(self.orgs)

        if self.categories:
            placeholders = ",".join(["?"] * len(self.categories))
            clauses.append(f"category IN ({placeholders})")
            params.extend(self.categories)

        if self.price_min is not None:
            clauses.append("planned_price >= ?")
            params.append(self.price_min)

        if self.price_max is not None:
            clauses.append("planned_price <= ?")
            params.append(self.price_max)

        if self.date_from:
            clauses.append("DATE(input_at) >= DATE(?)")
            params.append(self.date_from)

        if self.date_to:
            clauses.append("DATE(input_at) <= DATE(?)")
            params.append(self.date_to)

        where = " AND ".join(clauses)
        return where, params


def fetch_notices(filters: FilterParams, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
    where, params = filters.to_where_clause()
    query = f"""
        SELECT * FROM bids
        WHERE {where}
        ORDER BY input_at DESC
        LIMIT ? OFFSET ?
    """
    params_with_paging = [*params, limit, offset]
    rows = get_db().execute(query, params_with_paging).fetchall()
    return [dict(row) for row in rows]


def fetch_records(filters: FilterParams) -> List[Dict[str, Any]]:
    where, params = filters.to_where_clause()
    query = f"SELECT * FROM bids WHERE {where}"
    rows = get_db().execute(query, params).fetchall()
    return [dict(row) for row in rows]


def fetch_stats(filters: FilterParams) -> Dict[str, Any]:
    where, params = filters.to_where_clause()
    query = f"""
        SELECT COUNT(*) as count,
               MIN(bid_ratio) as min_ratio,
               MAX(bid_ratio) as max_ratio,
               AVG(bid_ratio) as avg_ratio,
               AVG(participants) as participants_avg
        FROM bids
        WHERE {where}
    """
    row = get_db().execute(query, params).fetchone()
    return dict(row) if row else {}


def fetch_training_data() -> List[Dict[str, Any]]:
    query = "SELECT * FROM bids WHERE is_valid = 1 AND bid_ratio IS NOT NULL"
    rows = get_db().execute(query).fetchall()
    return [dict(row) for row in rows]
