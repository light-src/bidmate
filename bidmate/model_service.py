"""ML model training and prediction utilities."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from .config import ARTIFACT_DIR, Config

CATEGORICAL_FEATURES = [
    "ordering_org",
    "category",
    "region",
    "notice_year",
    "notice_month",
]

NUMERIC_FEATURES = [
    "planned_price",
    "base_price",
    "a_value",
    "net_cost",
    "drop_rate",
    "participants",
]

TARGET_COLUMN = "bid_ratio"


class ModelService:
    def __init__(self, model_path: Path | None = None, metrics_path: Path | None = None) -> None:
        self.model_path = model_path or Path(Config.MODEL_PATH)
        self.metrics_path = metrics_path or Path(Config.METRICS_PATH)
        self.pipeline: Pipeline | None = None
        self.metrics: Dict[str, Any] | None = None
        self.model_path.parent.mkdir(parents=True, exist_ok=True)

    def build_pipeline(self) -> Pipeline:
        numeric = Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="median")),
            ]
        )
        categorical = Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="most_frequent")),
                (
                    "onehot",
                    OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                ),
            ]
        )
        preprocessor = ColumnTransformer(
            transformers=[
                ("num", numeric, NUMERIC_FEATURES),
                ("cat", categorical, CATEGORICAL_FEATURES),
            ]
        )
        model = RandomForestRegressor(n_estimators=200, random_state=42)
        return Pipeline(steps=[("preprocessor", preprocessor), ("model", model)])

    def load(self) -> None:
        if self.model_path.exists():
            self.pipeline = joblib.load(self.model_path)
        if self.metrics_path.exists():
            self.metrics = json.loads(self.metrics_path.read_text(encoding="utf-8"))

    def save(self) -> None:
        if self.pipeline is None:
            return
        joblib.dump(self.pipeline, self.model_path)
        if self.metrics:
            self.metrics_path.write_text(json.dumps(self.metrics, indent=2), encoding="utf-8")

    @staticmethod
    def _prepare_frame(records: Iterable[Dict[str, Any]]) -> pd.DataFrame:
        frame = pd.DataFrame(records)
        if frame.empty:
            return frame
        frame["input_at"] = pd.to_datetime(frame["input_at"], errors="coerce")
        frame["notice_year"] = frame["input_at"].dt.year
        frame["notice_month"] = frame["input_at"].dt.month
        for column in NUMERIC_FEATURES + [TARGET_COLUMN]:
            if column in frame.columns:
                frame[column] = pd.to_numeric(frame[column], errors="coerce")
        for column in CATEGORICAL_FEATURES:
            if column in frame.columns:
                frame[column] = frame[column].fillna("").astype(str)
        return frame

    @staticmethod
    def _recency_weights(dates: pd.Series) -> np.ndarray:
        if dates.isna().all():
            return np.ones(len(dates))
        max_date = dates.max()
        min_date = dates.min()
        span_days = max(1, (max_date - min_date).days)
        weights = np.ones(len(dates))
        valid_mask = dates.notna()
        if not valid_mask.any():
            return weights
        days_from_latest = (max_date - dates[valid_mask]).dt.days
        scaled = 1 - (days_from_latest / span_days)
        weights[valid_mask] = 1.0 + 0.5 * np.clip(scaled, 0, 1)
        return weights

    def train(self, records: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
        frame = self._prepare_frame(records)
        if frame.empty:
            raise ValueError("학습 가능한 데이터가 없습니다.")

        feature_cols = CATEGORICAL_FEATURES + NUMERIC_FEATURES
        missing_cols = [col for col in feature_cols + [TARGET_COLUMN] if col not in frame.columns]
        if missing_cols:
            raise ValueError(f"데이터에 필요한 컬럼이 없습니다: {missing_cols}")

        frame = frame.dropna(subset=[TARGET_COLUMN])
        if len(frame) < 20:
            raise ValueError("학습을 위한 최소 20건 이상의 데이터가 필요합니다.")

        X = frame[feature_cols]
        y = frame[TARGET_COLUMN]
        weights = self._recency_weights(frame["input_at"])

        X_train, X_test, y_train, y_test, w_train, _ = train_test_split(
            X, y, weights, test_size=0.2, random_state=42
        )
        pipeline = self.build_pipeline()
        pipeline.fit(X_train, y_train, model__sample_weight=w_train)
        preds = pipeline.predict(X_test)

        mae = float(mean_absolute_error(y_test, preds))
        rmse = float(np.sqrt(mean_squared_error(y_test, preds)))
        self.pipeline = pipeline
        self.metrics = {
            "samples": len(frame),
            "mae": mae,
            "rmse": rmse,
        }
        self.save()
        return self.metrics

    def ensure_model(self, records: Iterable[Dict[str, Any]]) -> Dict[str, Any] | None:
        if self.pipeline is None:
            try:
                return self.train(records)
            except ValueError:
                return None
        return self.metrics

    def predict(self, records: Iterable[Dict[str, Any]]) -> Dict[str, Any] | None:
        if self.pipeline is None:
            if not self.model_path.exists():
                return None
            self.load()
        if self.pipeline is None:
            return None
        frame = self._prepare_frame(records)
        if frame.empty:
            return None
        feature_cols = CATEGORICAL_FEATURES + NUMERIC_FEATURES
        missing = [col for col in feature_cols if col not in frame.columns]
        if missing:
            return None
        preds = self.pipeline.predict(frame[feature_cols])
        return {
            "mean": float(np.mean(preds)),
            "std": float(np.std(preds)) if len(preds) > 1 else 0.0,
            "count": int(len(preds)),
        }

MODEL_SERVICE = ModelService()
