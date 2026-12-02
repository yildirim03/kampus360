"""Sağlık kontrolü (/api/health) ve güvenlik başlığı testleri."""

from __future__ import annotations

import psycopg
from flask.testing import FlaskClient

from app import create_app


def test_health_endpoint_ok(client: FlaskClient) -> None:
    """Sağlık uç noktası 200 OK, PostGIS sürümü ve test DB bilgisini döndürmelidir."""
    response = client.get("/api/health")
    assert response.status_code == 200

    payload = response.get_json()
    assert payload is not None
    assert payload["status"] == "ok"
    assert payload["app"] == "Kampüs360"
    assert payload["campus_code"] == "sau_esentepe"

    db_info = payload["database"]
    assert db_info["connected"] is True
    assert db_info["database"] == "kampus360_test"
    assert db_info["postgis_version"] is not None
    assert db_info["applied_migrations"] >= 2


def test_health_security_headers(client: FlaskClient) -> None:
    """Temel HTTP güvenlik başlıkları yanıtta bulunmalıdır."""
    response = client.get("/api/health")
    assert response.headers.get("X-Content-Type-Options") == "nosniff"
    assert response.headers.get("X-Frame-Options") == "SAMEORIGIN"
    assert response.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"


def test_health_endpoint_degraded_on_db_error(monkeypatch) -> None:
    """Veritabanı erişilemediğinde hassas bilgi sızdırmadan 503 döndürmelidir."""
    flask_app = create_app(testing=True)

    def _raise_db_error():
        raise psycopg.OperationalError("simulated failure")

    monkeypatch.setattr("app.routes.health.check_database_health", _raise_db_error)
    response = flask_app.test_client().get("/api/health")

    assert response.status_code == 503
    payload = response.get_json()
    assert payload is not None
    assert payload["status"] == "degraded"
    assert payload["database"]["connected"] is False
    assert "simulated failure" not in str(payload)
