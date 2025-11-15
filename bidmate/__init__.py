"""BidMate Flask application factory."""
from __future__ import annotations

from pathlib import Path

from flask import Flask

from . import config
from .config import Config
from .db import close_db, init_db
from .model_service import MODEL_SERVICE


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)

    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    config.ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)

    init_db()
    MODEL_SERVICE.load()

    from . import routes

    app.register_blueprint(routes.bp)
    app.teardown_appcontext(close_db)

    @app.cli.command("init-db")
    def init_db_command() -> None:
        """Initialize the database."""
        init_db()
        print("Initialized the database.")

    return app


__all__ = ["create_app"]
