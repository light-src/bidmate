"""Data ingestion pipeline for XLSX uploads."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd

from .config import EXCLUDED_CATEGORIES
from .db import get_db

COLUMN_MAP = {
    "공고번호": "notice_id",
    "공고명": "notice_name",
    "발주기관": "ordering_org",
    "업종": "category",
    "지역": "region",
    "예정가격": "planned_price",
    "기초금액": "base_price",
    "A값": "a_value",
    "순공사원가": "net_cost",
    "순공사대비율": "net_cost_ratio",
    "예가폭": "price_range",
    "낙하율": "drop_rate",
    "현설": "briefing_at",
    "참가마감": "apply_deadline",
    "투찰마감": "bid_deadline",
    "개찰일시": "open_at",
    "입력일": "input_at",
    "낙찰하한가": "min_bid_price",
    "예가/기초": "plan_vs_base",
    "낙찰사정율": "bid_ratio",
    "1순위 사정율": "winner_ratio",
    "1순위 업체": "winner_name",
    "참여업체수": "participants",
    "내순위": "my_rank",
}

DATE_FIELDS = [
    "briefing_at",
    "apply_deadline",
    "bid_deadline",
    "open_at",
    "input_at",
]

NUMERIC_FIELDS = [
    "planned_price",
    "base_price",
    "a_value",
    "net_cost",
    "drop_rate",
    "min_bid_price",
    "plan_vs_base",
    "bid_ratio",
    "winner_ratio",
    "participants",
    "my_rank",
]

UPSERT_SQL = """
INSERT INTO bids (
    notice_id,
    notice_name,
    ordering_org,
    category,
    region,
    planned_price,
    base_price,
    a_value,
    net_cost,
    net_cost_ratio,
    price_range,
    drop_rate,
    briefing_at,
    apply_deadline,
    bid_deadline,
    open_at,
    input_at,
    min_bid_price,
    plan_vs_base,
    bid_ratio,
    winner_ratio,
    winner_name,
    participants,
    my_rank,
    is_valid,
    updated_at
) VALUES (
    :notice_id,
    :notice_name,
    :ordering_org,
    :category,
    :region,
    :planned_price,
    :base_price,
    :a_value,
    :net_cost,
    :net_cost_ratio,
    :price_range,
    :drop_rate,
    :briefing_at,
    :apply_deadline,
    :bid_deadline,
    :open_at,
    :input_at,
    :min_bid_price,
    :plan_vs_base,
    :bid_ratio,
    :winner_ratio,
    :winner_name,
    :participants,
    :my_rank,
    :is_valid,
    CURRENT_TIMESTAMP
)
ON CONFLICT(notice_id) DO UPDATE SET
    notice_name=excluded.notice_name,
    ordering_org=excluded.ordering_org,
    category=excluded.category,
    region=excluded.region,
    planned_price=excluded.planned_price,
    base_price=excluded.base_price,
    a_value=excluded.a_value,
    net_cost=excluded.net_cost,
    net_cost_ratio=excluded.net_cost_ratio,
    price_range=excluded.price_range,
    drop_rate=excluded.drop_rate,
    briefing_at=excluded.briefing_at,
    apply_deadline=excluded.apply_deadline,
    bid_deadline=excluded.bid_deadline,
    open_at=excluded.open_at,
    input_at=excluded.input_at,
    min_bid_price=excluded.min_bid_price,
    plan_vs_base=excluded.plan_vs_base,
    bid_ratio=excluded.bid_ratio,
    winner_ratio=excluded.winner_ratio,
    winner_name=excluded.winner_name,
    participants=excluded.participants,
    my_rank=excluded.my_rank,
    is_valid=excluded.is_valid,
    updated_at=CURRENT_TIMESTAMP;
"""

UPSERT_COLUMNS = [
    "notice_id",
    "notice_name",
    "ordering_org",
    "category",
    "region",
    "planned_price",
    "base_price",
    "a_value",
    "net_cost",
    "net_cost_ratio",
    "price_range",
    "drop_rate",
    "briefing_at",
    "apply_deadline",
    "bid_deadline",
    "open_at",
    "input_at",
    "min_bid_price",
    "plan_vs_base",
    "bid_ratio",
    "winner_ratio",
    "winner_name",
    "participants",
    "my_rank",
    "is_valid",
]


class PipelineResult(Dict[str, int]):
    """Simple typed alias for pipeline summary."""


def parse_date(value: object) -> str | None:
    if pd.isna(value):
        return None
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M")
    text = str(value).strip()
    if not text:
        return None
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d", "%m-%d %H:%M"):
        try:
            dt = datetime.strptime(text, fmt)
            if fmt == "%m-%d %H:%M":
                dt = dt.replace(year=datetime.now().year)
            return dt.strftime("%Y-%m-%d %H:%M")
        except ValueError:
            continue
    return text  # fallback to raw string


def normalize_numeric(value: object) -> float | None:
    if pd.isna(value):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(",", "")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def should_exclude(category: str | None) -> bool:
    if not category:
        return False
    normalized = category.replace(" ", "")
    return any(excluded in normalized for excluded in EXCLUDED_CATEGORIES)


def load_xlsx(path: Path) -> pd.DataFrame:
    return pd.read_excel(path)


def transform_frame(df: pd.DataFrame) -> Tuple[pd.DataFrame, PipelineResult]:
    renamed = df.rename(columns=COLUMN_MAP)
    available = [c for c in COLUMN_MAP.values() if c in renamed.columns]
    trimmed = renamed[available].copy()

    for column in UPSERT_COLUMNS:
        if column not in trimmed.columns:
            trimmed[column] = None
    trimmed.dropna(subset=["notice_id"], inplace=True)

    trimmed["category"] = trimmed.get("category", pd.Series(dtype=str)).fillna("").astype(str).str.strip()
    trimmed["region"] = trimmed.get("region", pd.Series(dtype=str)).fillna("").astype(str).str.strip()

    mask = trimmed["category"].apply(should_exclude)
    filtered = trimmed.loc[~mask].copy()

    for field in NUMERIC_FIELDS:
        if field in filtered.columns:
            filtered[field] = filtered[field].apply(normalize_numeric)

    for field in DATE_FIELDS:
        if field in filtered.columns:
            filtered[field] = filtered[field].apply(parse_date)

    filtered["is_valid"] = filtered["bid_ratio"].apply(
        lambda v: 1 if (v is not None and 60.0 <= float(v) <= 120.0) else 0
    )

    summary: PipelineResult = PipelineResult(
        total_rows=int(len(df)),
        processed=int(len(filtered)),
        excluded_by_category=int(mask.sum()),
        invalid=int((filtered["is_valid"] == 0).sum()),
    )
    return filtered, summary


def upsert_records(df: pd.DataFrame) -> int:
    records: List[Dict[str, object]] = df.to_dict(orient="records")
    conn = get_db()
    with conn:
        conn.executemany(UPSERT_SQL, records)
    return len(records)


def run_pipeline(file_path: Path) -> PipelineResult:
    frame = load_xlsx(file_path)
    transformed, summary = transform_frame(frame)
    inserted = upsert_records(transformed)
    summary["upserted"] = inserted
    return summary
