"""Flask routes for BidMate."""
from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from flask import (
    Blueprint,
    Response,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from werkzeug.utils import secure_filename

from .db import fetch_distinct
from .model_service import MODEL_SERVICE
from .pipeline import run_pipeline
from .repository import (
    FilterParams,
    fetch_notices,
    fetch_records,
    fetch_stats,
    fetch_training_data,
)

bp = Blueprint("main", __name__)


def _split_multi(values: list[str]) -> list[str]:
    flattened: list[str] = []
    for value in values:
        if "," in value:
            flattened.extend([v.strip() for v in value.split(",") if v.strip()])
        elif value:
            flattened.append(value)
    return [v for v in flattened if v]


def _parse_filters(args) -> FilterParams:
    regions = _split_multi(args.getlist("regions"))
    orgs = _split_multi(args.getlist("orgs"))
    categories = _split_multi(args.getlist("categories"))

    def _parse_float(key: str):
        value = args.get(key)
        if not value:
            return None
        try:
            return float(value)
        except ValueError:
            return None

    price_min = _parse_float("price_min")
    price_max = _parse_float("price_max")
    date_from = args.get("date_from")
    date_to = args.get("date_to")
    if not date_from and not date_to:
        date_from, date_to = _default_date_range()

    return FilterParams(
        regions=regions or None,
        orgs=orgs or None,
        categories=categories or None,
        price_min=price_min,
        price_max=price_max,
        date_from=date_from,
        date_to=date_to,
    )


def _default_date_range() -> tuple[str, str]:
    today = datetime.utcnow().date()
    one_year_ago = today - timedelta(days=365)
    return one_year_ago.isoformat(), today.isoformat()


def _filter_options() -> dict:
    return {
        "regions": fetch_distinct("region"),
        "orgs": fetch_distinct("ordering_org"),
        "categories": fetch_distinct("category"),
    }


@bp.route("/")
def dashboard() -> Response:
    date_from, date_to = _default_date_range()
    default_filters = {
        "date_from": date_from,
        "date_to": date_to,
        "regions": [],
        "orgs": [],
        "categories": [],
    }
    return render_template(
        "dashboard.html",
        filter_options=_filter_options(),
        default_filters=default_filters,
        model_metrics=MODEL_SERVICE.metrics,
    )


@bp.route("/upload", methods=["GET", "POST"])
def upload() -> Response:
    summary = None
    metrics = None
    error = None
    if request.method == "POST":
        file = request.files.get("file")
        if not file or not file.filename:
            flash("업로드할 파일을 선택해주세요.", "error")
            return redirect(url_for("main.upload"))
        filename = secure_filename(file.filename)
        upload_dir = Path(current_app.config["UPLOAD_FOLDER"])
        upload_dir.mkdir(parents=True, exist_ok=True)
        destination = upload_dir / filename
        file.save(destination)
        try:
            summary = run_pipeline(destination)
            records = fetch_training_data()
            metrics = MODEL_SERVICE.train(records)
            flash("데이터 업로드 및 모델 재학습이 완료되었습니다.", "success")
        except ValueError as exc:
            summary = summary or {}
            error = str(exc)
            flash(error, "error")
        except Exception as exc:  # pragma: no cover
            error = f"업로드 처리 중 오류가 발생했습니다: {exc}"
            flash(error, "error")
    return render_template("upload.html", summary=summary, metrics=metrics, error=error)


@bp.route("/api/notices")
def api_notices() -> Response:
    filters = _parse_filters(request.args)
    limit = int(request.args.get("limit", 50))
    offset = int(request.args.get("offset", 0))
    notices = fetch_notices(filters, limit=limit, offset=offset)
    return jsonify({"data": notices})


@bp.route("/api/predict")
def api_predict() -> Response:
    filters = _parse_filters(request.args)
    records = fetch_records(filters)
    prediction = MODEL_SERVICE.predict(records)
    stats = fetch_stats(filters)
    return jsonify(
        {
            "filters": filters.__dict__,
            "prediction": prediction,
            "stats": stats,
        }
    )
