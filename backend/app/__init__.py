"""Kampüs360 Flask uygulama fabrikası."""

from __future__ import annotations

from typing import Any

from flask import Flask, Response, jsonify, request

from app.config import BaseConfig, TestingConfig
from app.db import close_db
from app.routes.admin import admin_bp
from app.routes.auth import auth_bp
from app.routes.campus import campus_bp
from app.routes.frontend import _send_html_page, frontend_bp
from app.routes.geoserver_proxy import geoserver_proxy_bp
from app.routes.health import health_bp
from app.routes.issues import issues_bp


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
    app.register_blueprint(auth_bp)
    app.register_blueprint(campus_bp)
    app.register_blueprint(issues_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(geoserver_proxy_bp)
    app.register_blueprint(frontend_bp)

    @app.errorhandler(413)
    def _handle_payload_too_large(_err):
        max_mb = int(app.config.get("MAX_CONTENT_LENGTH", 5 * 1024 * 1024)) // (1024 * 1024)
        return jsonify({"error": f"Yüklenen dosya boyutu en fazla {max_mb} MB olabilir."}), 413

    @app.errorhandler(404)
    def _handle_not_found(_err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "İstenen uç nokta bulunamadı."}), 404
        return _send_html_page("not-found.html", status_code=404)

    @app.errorhandler(405)
    def _handle_method_not_allowed(_err):
        return jsonify({"error": "Bu uç nokta için kullanılan HTTP yöntemi desteklenmiyor."}), 405

    @app.after_request
    def _apply_security_headers(response: Response) -> Response:
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    return app
