"""Aşama 6.1–6.3.1 — Frontend sayfa yolları, kimlik doğrulama, RBAC ve canlı harita testleri."""

from __future__ import annotations

import math
from collections.abc import Generator
from pathlib import Path
from urllib.parse import urlencode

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
    "/assets/js/map/campus-config.js",
    "/assets/js/map/geoserver-layers.js",
    "/assets/js/map/campus-map.js",
    "/assets/js/map/layer-panel.js",
    "/assets/js/pages/shell.js",
    "/assets/js/pages/home.js",
    "/assets/js/pages/map.js",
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


def test_stage631_map_and_home_pages_live_assets_and_no_fake_svg(client: FlaskClient) -> None:
    """Ana sayfa gerçek harita önizlemesine, /harita canlı OpenLayers kontrollerine sahip olmalı."""
    home_html = client.get("/").get_data(as_text=True)
    assert 'id="home-campus-preview"' in home_html
    assert "/assets/vendor/ol/ol.js" in home_html
    assert "/assets/js/pages/home.js" in home_html
    assert "Temsili Kartografik Önizleme" not in home_html
    assert "<polygon" not in home_html

    map_html = client.get("/harita").get_data(as_text=True)
    for marker in (
        'id="campus-map"',
        'id="map-layer-panel"',
        'id="btn-map-layers"',
        'id="btn-map-zoom-in"',
        'id="btn-map-zoom-out"',
        'id="btn-map-reset"',
        'id="map-scale-target"',
        'id="map-legend"',
        "/assets/js/pages/map.js",
        "© OpenStreetMap contributors",
    ):
        assert marker in map_html, f"Eksik harita öğesi: {marker}"
    assert "Aşama 6.1" not in map_html
    # Harita araç butonları etkin olmalı
    assert 'id="btn-map-layers" class="map-ctrl-btn" title="Katmanlar"' in map_html
    assert 'id="btn-map-reset" class="map-ctrl-btn" title="Kampüse Odaklan"' in map_html

    # Harita JS dosyalarında GeoServer adresi/parolası veya sabit SAÜ koordinatı olmamalı
    js_root = Path(PROJECT_ROOT) / "frontend" / "assets" / "js"
    for rel in (
        "map/campus-config.js",
        "map/geoserver-layers.js",
        "map/campus-map.js",
        "map/layer-panel.js",
        "pages/map.js",
        "pages/home.js",
    ):
        text = (js_root / rel).read_text(encoding="utf-8")
        assert ":8080" not in text
        assert "GEOSERVER_ADMIN" not in text
        assert "40.742" not in text
        assert "30.331" not in text


def _lonlat_to_epsg3857(lon: float, lat: float) -> tuple[float, float]:
    r = 6378137.0
    x = math.radians(lon) * r
    y = math.log(math.tan(math.pi / 4.0 + math.radians(lat) / 2.0)) * r
    return x, y


def _iter_coords(geom: dict) -> Generator[tuple[float, float], None, None]:
    coords = geom.get("coordinates")

    def walk(node: object) -> Generator[tuple[float, float], None, None]:
        if isinstance(node, list) and len(node) >= 2 and isinstance(node[0], (int, float)):
            yield float(node[0]), float(node[1])
        elif isinstance(node, list):
            for child in node:
                yield from walk(child)

    yield from walk(coords)


def test_stage631_live_geoserver_layers_cql_and_geographic_alignment(
    client: FlaskClient,
) -> None:
    """Canlı GeoServer WMS/WFS katmanları, araç/yaya CQL ayrımı ve coğrafi örtüşme doğrulaması."""
    cfg_resp = client.get("/api/campus/config")
    assert cfg_resp.status_code == 200
    campus = cfg_resp.get_json()["campus"]
    min_lon, min_lat, max_lon, max_lat = campus["bbox"]
    assert 30.0 < min_lon < max_lon < 31.0
    assert 40.0 < min_lat < max_lat < 41.0

    # 1) WFS katmanları gerçek geometri döndürmeli ve kampüs sınırıyla coğrafi örtüşmeli
    expected_counts = {
        "vw_campus_boundary": (1, 1),
        "campus_buildings": (180, 190),
        "campus_roads": (160, 170),
    }
    for layer, (lo, hi) in expected_counts.items():
        qs = urlencode(
            {
                "service": "WFS",
                "version": "1.0.0",
                "request": "GetFeature",
                "typeName": f"kampus360:{layer}",
                "outputFormat": "application/json",
                "srsName": "EPSG:4326",
            }
        )
        resp = client.get(f"/api/geoserver/wfs?{qs}")
        assert resp.status_code == 200, f"WFS başarısız: {layer}"
        fc = resp.get_json()
        assert fc["type"] == "FeatureCollection"
        feats = fc["features"]
        assert lo <= len(feats) <= hi, f"Beklenmeyen özellik sayısı ({layer}): {len(feats)}"

        # Tüm koordinatların Esentepe kampüs çerçevesi etrafında olduğunu doğrula (eksen sırası!)
        tol = 0.015
        for feat in feats[:25]:
            for lon, lat in _iter_coords(feat["geometry"]):
                assert (min_lon - tol) <= lon <= (max_lon + tol), f"Bozuk boylam: {lon}"
                assert (min_lat - tol) <= lat <= (max_lat + tol), f"Bozuk enlem: {lat}"

    # 2) WMS 1.3.0 (CRS=EPSG:3857) + araç/yaya CQL filtreli katmanlar geçerli PNG dönmeli
    x1, y1 = _lonlat_to_epsg3857(min_lon, min_lat)
    x2, y2 = _lonlat_to_epsg3857(max_lon, max_lat)
    bbox_3857 = f"{x1:.2f},{y1:.2f},{x2:.2f},{y2:.2f}"

    ped_cql = "highway_type IN ('footway','pedestrian','path','steps','cycleway')"
    veh_cql = "highway_type NOT IN ('footway','pedestrian','path','steps','cycleway')"

    for layers, cql in (
        ("kampus360:vw_campus_boundary", None),
        ("kampus360:campus_buildings", None),
        ("kampus360:campus_roads", veh_cql),
        ("kampus360:campus_roads", ped_cql),
    ):
        params = {
            "SERVICE": "WMS",
            "VERSION": "1.3.0",
            "REQUEST": "GetMap",
            "LAYERS": layers,
            "STYLES": "",
            "FORMAT": "image/png",
            "TRANSPARENT": "true",
            "CRS": "EPSG:3857",
            "BBOX": bbox_3857,
            "WIDTH": "512",
            "HEIGHT": "384",
        }
        if cql:
            params["CQL_FILTER"] = cql
        resp = client.get(f"/api/geoserver/wms?{urlencode(params)}")
        assert resp.status_code == 200, f"WMS 1.3.0 başarısız: {layers} ({cql})"
        assert resp.content_type.startswith("image/png")
        assert resp.data[:8] == b"\x89PNG\r\n\x1a\n"
        assert len(resp.data) > 500
