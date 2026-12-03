"""Aşama 6.1–6.2 — Frontend sayfa yolları, kimlik doğrulama akışları ve RBAC testleri."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient
from werkzeug.security import generate_password_hash

from app.config import PROJECT_ROOT
from app.db import get_db

PUBLIC_PAGES = ("/", "/giris", "/kayit", "/harita")
ADMIN_PAGES = (
    "/yonetim",
    "/yonetim/bildirimler",
    "/yonetim/analiz",
    "/yonetim/oncelikler",
)
REQUIRED_STATIC_ASSETS = (
    "/assets/css/tokens.css",
    "/assets/css/base.css",
    "/assets/css/components.css",
    "/assets/css/layout.css",
    "/assets/css/map.css",
    "/assets/css/responsive.css",
    "/assets/js/core/constants.js",
    "/assets/js/core/api.js",
    "/assets/js/core/auth.js",
    "/assets/js/components/ui.js",
    "/assets/js/components/nav.js",
    "/assets/js/pages/shell.js",
    "/assets/js/pages/login.js",
    "/assets/js/pages/register.js",
    "/assets/icons/sprite.svg",
    "/assets/vendor/ol/ol.js",
    "/assets/vendor/ol/ol.css",
    "/assets/vendor/fonts/InterVariable.woff2",
)


@pytest.fixture()
def frontend_users(app: Flask) -> Generator[None, None, None]:
    """Yetkili/yetkisiz rota testleri için test DB'de geçici öğrenci ve yönetici kurar."""
    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM campuses WHERE code = 'sau_esentepe'")
            campus_id = int(cur.fetchone()["id"])
            cur.execute(
                """
                INSERT INTO users (campus_id, full_name, email, password_hash, role, is_active)
                VALUES
                    (%s, 'Frontend Öğrenci', 'fe_student@example.invalid', %s, 'student', TRUE),
                    (%s, 'Frontend Yönetici', 'fe_admin@example.invalid', %s, 'admin', TRUE)
                ON CONFLICT (email) DO UPDATE SET
                    password_hash = EXCLUDED.password_hash,
                    role = EXCLUDED.role,
                    is_active = TRUE
                """,
                (
                    campus_id,
                    generate_password_hash("StudentPass123", method="scrypt"),
                    campus_id,
                    generate_password_hash("AdminPass123!", method="scrypt"),
                ),
            )
            conn.commit()

    yield

    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute("DELETE FROM users WHERE email LIKE 'fe_%@example.invalid'")
            conn.commit()


def test_public_pages_accessible_with_security_headers(client: FlaskClient) -> None:
    """Herkese açık frontend sayfaları 200 OK, UTF-8 HTML ve güvenlik başlıklarıyla dönmelidir."""
    for path in PUBLIC_PAGES:
        resp = client.get(path)
        assert resp.status_code == 200, f"Beklenen 200: {path}"
        assert "text/html" in resp.content_type
        assert resp.headers.get("X-Content-Type-Options") == "nosniff"
        assert resp.headers.get("X-Frame-Options") == "SAMEORIGIN"
        body = resp.get_data(as_text=True)
        assert "Kampüs360" in body
        # Harici CDN bağımlılığı olmamalı
        assert "https://cdn." not in body
        assert "unpkg.com" not in body
        assert "fonts.googleapis.com" not in body


def test_anonymous_blocked_from_protected_and_admin_pages(client: FlaskClient) -> None:
    """Oturumsuz kullanıcı `/bildirimlerim` ve `/yonetim*` yollarından girişe yönlendirilmelidir."""
    for path in ("/bildirimlerim", *ADMIN_PAGES):
        resp = client.get(path)
        assert resp.status_code == 302, f"Anonim erişim yönlendirilmeli: {path}"
        assert "/giris" in resp.headers.get("Location", "")


def test_student_can_access_my_issues_but_blocked_from_admin_pages(
    app: Flask, frontend_users: None
) -> None:
    """Öğrenci `/bildirimlerim` sayfasını açabilmeli ancak `/yonetim*` için 403 almalıdır."""
    student = app.test_client()
    login = student.post(
        "/api/auth/login",
        json={"email": "fe_student@example.invalid", "password": "StudentPass123"},
    )
    assert login.status_code == 200

    mine_page = student.get("/bildirimlerim")
    assert mine_page.status_code == 200
    assert "Bildirimlerim" in mine_page.get_data(as_text=True)
    assert "no-store" in mine_page.headers.get("Cache-Control", "")

    for path in ADMIN_PAGES:
        resp = student.get(path)
        assert resp.status_code == 403, f"Öğrenciye 403 dönmeli: {path}"
        assert "Yetkisiz Erişim" in resp.get_data(as_text=True)


def test_admin_can_access_all_admin_pages(app: Flask, frontend_users: None) -> None:
    """Yönetici tüm `/yonetim*` ve `/bildirimlerim` sayfalarına 200 OK ile erişebilmelidir."""
    admin = app.test_client()
    login = admin.post(
        "/api/auth/login",
        json={"email": "fe_admin@example.invalid", "password": "AdminPass123!"},
    )
    assert login.status_code == 200

    for path in ("/bildirimlerim", *ADMIN_PAGES):
        resp = admin.get(path)
        assert resp.status_code == 200, f"Yönetici erişebilmeli: {path}"
        assert "text/html" in resp.content_type
        assert "no-store" in resp.headers.get("Cache-Control", "")


def test_local_static_assets_and_path_traversal_protection(client: FlaskClient) -> None:
    """Tüm onaylı yerel statik varlıklar 200 OK dönmeli, traversal/gizli dosya reddedilmelidir."""
    for asset in REQUIRED_STATIC_ASSETS:
        resp = client.get(asset)
        assert resp.status_code == 200, f"Statik varlık yüklenemedi: {asset}"
        assert len(resp.data) > 0

    # Path traversal ve gizli dosya koruması
    assert client.get("/assets/../../.env").status_code == 404
    assert client.get("/assets/.gitkeep").status_code == 404

    # API 404 JSON, sayfa 404 HTML dönmeli
    api_404 = client.get("/api/olmayan-uc-nokta")
    assert api_404.status_code == 404
    assert api_404.is_json

    page_404 = client.get("/olmayan-sayfa")
    assert page_404.status_code == 404
    assert "text/html" in page_404.content_type


def test_auth_pages_active_forms_and_no_stage_placeholders(client: FlaskClient) -> None:
    """Giriş ve kayıt sayfaları etkin formlara sahip olmalı, geçici aşama uyarısı içermemelidir."""
    login_html = client.get("/giris").get_data(as_text=True)
    assert "/assets/js/pages/login.js" in login_html
    assert "data-password-toggle=\"login-password\"" in login_html
    assert "id=\"login-email-error\"" in login_html
    assert "disabled" not in login_html
    assert "Aşama 6.1" not in login_html
    assert "Aşama 6.2" not in login_html

    register_html = client.get("/kayit").get_data(as_text=True)
    assert "/assets/js/pages/register.js" in register_html
    assert "data-password-toggle=\"reg-password\"" in register_html
    assert "id=\"reg-password-error\"" in register_html
    assert "disabled" not in register_html
    assert "Aşama 6.1" not in register_html
    assert "Aşama 6.2" not in register_html


def test_stage62_register_session_persistence_rbac_and_csrf_logout(
    app: Flask, frontend_users: None
) -> None:
    """Kayıt doğrulamaları, oturum sürekliliği, rol kısıtı ve CSRF korumalı çıkış uçtan uca."""
    c = app.test_client()
    email = "fe_new_student@example.invalid"

    # Geçersiz e-posta ve zayıf parolalar reddedilmeli
    bad_email = c.post(
        "/api/auth/register",
        json={"full_name": "Test Öğrenci", "email": "gecersiz", "password": "Password1"},
    )
    assert bad_email.status_code == 400

    for weak_pw in ("Kisa1", "sadeceharfler", "12345678"):
        weak = c.post(
            "/api/auth/register",
            json={"full_name": "Test Öğrenci", "email": email, "password": weak_pw},
        )
        assert weak.status_code == 400

    # Geçerli kayıt: yalnız student rolüyle açılır ve oturum başlar
    reg = c.post(
        "/api/auth/register",
        json={
            "full_name": "Aşama 6.2 Test Öğrencisi",
            "email": email,
            "password": "GucluParola123",
            "role": "admin",
        },
    )
    assert reg.status_code == 201
    reg_data = reg.get_json()
    assert reg_data["user"]["role"] == "student"
    assert reg_data["user"]["account_verified_university"] is False
    csrf_token = reg_data["csrf_token"]
    assert isinstance(csrf_token, str) and len(csrf_token) >= 16

    # Mükerrer e-posta reddedilmeli
    dup = c.post(
        "/api/auth/register",
        json={
            "full_name": "İkinci Deneme",
            "email": email,
            "password": "GucluParola123",
        },
    )
    assert dup.status_code == 409

    # Sayfa yenileme simülasyonu: oturum çereziyle /api/auth/me ve sayfalar korunur
    me = c.get("/api/auth/me")
    assert me.status_code == 200
    assert me.get_json()["authenticated"] is True
    assert me.get_json()["user"]["email"] == email

    assert c.get("/harita").status_code == 200
    assert c.get("/bildirimlerim").status_code == 200
    assert c.get("/yonetim").status_code == 403

    # CSRF olmadan çıkış reddedilmeli
    no_csrf_logout = c.post("/api/auth/logout")
    assert no_csrf_logout.status_code == 403

    # Geçerli CSRF ile çıkış başarılı olmalı ve oturum tamamen kapanmalı
    logout = c.post("/api/auth/logout", headers={"X-CSRF-Token": csrf_token})
    assert logout.status_code == 200

    me_after = c.get("/api/auth/me")
    assert me_after.status_code == 200
    assert me_after.get_json()["authenticated"] is False

    blocked = c.get("/bildirimlerim")
    assert blocked.status_code == 302
    assert "/giris" in blocked.headers.get("Location", "")


def test_stage62_login_failures_admin_flow_and_logout(
    app: Flask, frontend_users: None
) -> None:
    """Başarısız giriş 401 dönmeli; yönetici girişi, panel erişimi ve CSRF çıkışı çalışmalıdır."""
    c = app.test_client()

    wrong = c.post(
        "/api/auth/login",
        json={"email": "fe_admin@example.invalid", "password": "YanlisParola99"},
    )
    assert wrong.status_code == 401

    login = c.post(
        "/api/auth/login",
        json={"email": "fe_admin@example.invalid", "password": "AdminPass123!"},
    )
    assert login.status_code == 200
    payload = login.get_json()
    assert payload["user"]["role"] == "admin"
    csrf_token = payload["csrf_token"]

    for path in ADMIN_PAGES:
        assert c.get(path).status_code == 200

    logout = c.post("/api/auth/logout", headers={"X-CSRF-Token": csrf_token})
    assert logout.status_code == 200

    after_logout = c.get("/yonetim")
    assert after_logout.status_code == 302
    assert "/giris?next=/yonetim" in after_logout.headers.get("Location", "")


def test_frontend_js_security_invariants() -> None:
    """Frontend JS dosyalarında storage tabanlı oturum saklama veya güvensiz DOM kullanımı olmaz."""
    js_root = Path(PROJECT_ROOT) / "frontend" / "assets" / "js"
    js_files = sorted(js_root.rglob("*.js"))
    assert len(js_files) >= 7

    forbidden_tokens = ("localStorage", "sessionStorage", ".innerHTML", "outerHTML", "eval(")
    for path in js_files:
        text = path.read_text(encoding="utf-8")
        # Yorum satırlarını dışlayarak gerçek kod satırlarını kontrol et
        code_lines = [
            line
            for line in text.splitlines()
            if not line.lstrip().startswith(("//", "*", "/*"))
        ]
        code_only = "\n".join(code_lines)
        for token in forbidden_tokens:
            assert token not in code_only, f"Yasaklı kullanım ({token}): {path.name}"
