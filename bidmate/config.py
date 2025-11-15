"""Application-wide configuration constants."""
from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
INSTANCE_DIR = BASE_DIR / "instance"
ARTIFACT_DIR = BASE_DIR / "artifacts"
UPLOAD_DIR = INSTANCE_DIR / "uploads"

EXCLUDED_CATEGORIES = {
    "습식",
    "방수",
    "도장",
    "철강",
    "구조물",
    "비계",
    "구조",
    "기계",
    "가스",
    "금속",
    "창호",
    "지붕",
    "석공",
    "지반",
    "조성",
}

class Config:
    """Default Flask configuration."""

    SECRET_KEY = os.environ.get("BIDMATE_SECRET_KEY", "dev-secret")
    DATABASE_PATH = Path(os.environ.get("BIDMATE_DB", INSTANCE_DIR / "bidmate.db"))
    MODEL_PATH = Path(os.environ.get("BIDMATE_MODEL", ARTIFACT_DIR / "model.joblib"))
    METRICS_PATH = Path(os.environ.get("BIDMATE_MODEL_METRICS", ARTIFACT_DIR / "model-metrics.json"))
    UPLOAD_FOLDER = Path(os.environ.get("BIDMATE_UPLOAD_DIR", UPLOAD_DIR))
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB per upload

    # Filter defaults
    DEFAULT_YEARS = 1

__all__ = [
    "BASE_DIR",
    "Config",
    "EXCLUDED_CATEGORIES",
    "INSTANCE_DIR",
    "ARTIFACT_DIR",
    "UPLOAD_DIR",
]
