"""Sunucu tarafı oturum hareketsizlik (30 dk) ve mutlak (8 saat) zaman aşımı testleri."""

from __future__ import annotations

import time
from collections.abc import Generator
from pathlib import Path

import pytest
from flask import Flask
from werkzeug.security import generate_password_hash

from app import create_app
from app.config import PROJECT_ROOT
from app.db import get_db


@pytest.fixture()
def timeout_env() -> Generator[Flask, None, None]:
    """İzole `kampus360_test` üzerinde oturum zaman aşımı test kullanıcısı oluşturur."""
    flask_app = create_app(testing=True)
    assert flask_app.config["DB_CONNINFO"]["dbname"] == "kampus360_test"

    with flask_app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM campuses WHERE code = 'sau_esentepe'")
            campus_id = int(cur.fetchone()["id"])
            cur.execute(
                """
                INSERT INTO users (campus_id, full_name, email, password_hash, role, is_active)
                VALUES (%s, 'Zaman Aşımı Test', 'timeout_stu@example.invalid', %s, 'student', TRUE)
                ON CONFLICT (email) DO UPDATE SET
                    password_hash = EXCLUDED.password_hash,
                    is_active = TRUE
                """,
                (campus_id, generate_password_hash("StudentPass123", method="scrypt")),
            )
            conn.commit()

    yield flask_app

    with flask_app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute("DELETE FROM users WHERE email = 'timeout_stu@example.invalid'")
            conn.commit()


def _login_student(flask_app: Flask):
    client = flask_app.test_client()
    res = client.post(
        "/api/auth/login",
        json={"email": "timeout_stu@example.invalid", "password": "StudentPass123"},
    )
    assert res.status_code == 200
    return client


def test_session_idle_timeout_clears_session(timeout_env: Flask) -> None:
    """30 dakikayı aşan hareketsizlikte korumalı uç nokta 401 ve session_expired döner."""
    assert timeout_env.config["SESSION_IDLE_TIMEOUT_SECONDS"] == 1800
    assert timeout_env.config["SESSION_ABSOLUTE_TIMEOUT_SECONDS"] == 28800

    client = _login_student(timeout_env)
    with client.session_transaction() as sess:
        assert isinstance(sess.get("login_at"), int)
        assert isinstance(sess.get("last_active_at"), int)
        sess["last_active_at"] = int(time.time()) - 1805

    res = client.get("/api/issues/mine")
    assert res.status_code == 401
    payload = res.get_json()
    assert payload["session_expired"] is True
    assert "Oturum süreniz doldu" in payload["error"]

    with client.session_transaction() as sess:
        assert "user_id" not in sess


def test_session_absolute_timeout_clears_session(timeout_env: Flask) -> None:
    """Son etkinlik taze olsa bile 8 saatlik mutlak süre dolunca oturum sonlanır."""
    client = _login_student(timeout_env)
    now = int(time.time())
    with client.session_transaction() as sess:
        sess["login_at"] = now - 28805
        sess["last_active_at"] = now - 5

    me_res = client.get("/api/auth/me")
    assert me_res.status_code == 200
    me_payload = me_res.get_json()
    assert me_payload == {"authenticated": False, "user": None, "session_expired": True}

    mine_res = client.get("/api/issues/mine")
    assert mine_res.status_code == 401


def test_session_sliding_idle_refresh_within_limits(timeout_env: Flask) -> None:
    """30 dakika içindeki isteklerde oturum geçerli kalır ve last_active_at yenilenir."""
    client = _login_student(timeout_env)
    stale_activity = int(time.time()) - 600
    with client.session_transaction() as sess:
        sess["last_active_at"] = stale_activity

    me_res = client.get("/api/auth/me")
    assert me_res.status_code == 200
    assert me_res.get_json()["authenticated"] is True

    with client.session_transaction() as sess:
        assert int(sess["last_active_at"]) > stale_activity


def test_legacy_cookie_without_timestamps_is_rejected(timeout_env: Flask) -> None:
    """Zaman damgası olmayan eski oturum çerezleri geçersiz sayılarak temizlenir."""
    client = _login_student(timeout_env)
    with client.session_transaction() as sess:
        sess.pop("login_at", None)
        sess.pop("last_active_at", None)

    res = client.get("/api/issues/mine")
    assert res.status_code == 401
    assert res.get_json()["session_expired"] is True


def test_frontend_session_timeout_markers() -> None:
    """Ön yüz modüllerinde süre dolumu yönlendirme ve mesaj akışı bulunmalıdır."""
    js_root = Path(PROJECT_ROOT) / "frontend" / "assets" / "js"
    api_js = (js_root / "core" / "api.js").read_text(encoding="utf-8")
    shell_js = (js_root / "pages" / "shell.js").read_text(encoding="utf-8")
    login_js = (js_root / "pages" / "login.js").read_text(encoding="utf-8")

    assert "kampus360:session-expired" in api_js
    assert "kampus360:session-expired" in shell_js
    assert "visibilitychange" in shell_js
    assert "Oturum süreniz doldu. Lütfen tekrar giriş yapın." in login_js
