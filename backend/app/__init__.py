"""Kampüs360 Flask uygulama fabrikası."""

from __future__ import annotations

from typing import Any

from flask import Flask, Response

from app.config import BaseConfig, TestingConfig
from app.db import close_db
from app.routes.health import health_bp


def create_app(
    config_override: dict[str, Any] | None = None,
    *,
    testing: bool = False,
) -> Flask:
    """Kampüs360 Flask uygulamasını yapılandırarak oluşturur."""
    app = Flask(__name__)

    cfg_obj = TestingConfig() if testing else BaseConfig()
    app.config.from_object(cfg_obj)
    app.config["DB_CONNINFO"] = cfg_obj.DB_CONNINFO

    if config_override:
        app.config.update(config_override)

    # Flask 3.x Türkçe karakterlerin JSON yanıtlarında okunaklı dönmesi için
    app.json.ensure_ascii = False

    app.teardown_appcontext(close_db)
    app.register_blueprint(health_bp)

    @app.after_request
    def _apply_security_headers(response: Response) -> Response:
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    return app
