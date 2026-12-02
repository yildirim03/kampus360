"""Uygulama ve veritabanı sağlık kontrolü uç noktası."""

from __future__ import annotations

import psycopg
from flask import Blueprint, current_app, jsonify

from app.db import check_database_health

health_bp = Blueprint("health", __name__, url_prefix="/api")


@health_bp.get("/health")
def health_check():
    """Uygulama, PostgreSQL bağlantısı ve PostGIS eklenti durumunu döndürür."""
    try:
        db_status = check_database_health()
    except psycopg.Error:
        return (
            jsonify(
                {
                    "status": "degraded",
                    "app": current_app.config.get("APP_NAME", "Kampüs360"),
                    "database": {"connected": False},
                }
            ),
            503,
        )

    return (
        jsonify(
            {
                "status": "ok",
                "app": current_app.config.get("APP_NAME", "Kampüs360"),
                "campus_code": current_app.config.get("DEFAULT_CAMPUS_CODE"),
                "database": db_status,
            }
        ),
        200,
    )
