"""Aşama 6.1–6.3.3 — Frontend sayfa yolları, harita, bildirim listesi, detay ve Bildirimlerim."""

from __future__ import annotations

import io
import math
import os
from collections.abc import Generator
from pathlib import Path
from urllib.parse import urlencode

import pytest
from flask import Flask
from flask.testing import FlaskClient
from PIL import Image
from werkzeug.security import generate_password_hash

from app.config import PROJECT_ROOT
from app.db import get_db
from app.uploads import delete_stored_photo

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
    "/assets/js/components/issue-detail.js",
    "/assets/js/map/campus-config.js",
    "/assets/js/map/geoserver-layers.js",
    "/assets/js/map/campus-map.js",
    "/assets/js/map/layer-panel.js",
    "/assets/js/map/location-picker.js",
    "/assets/js/map/issue-report.js",
    "/assets/js/map/issues-layer.js",
    "/assets/js/map/overlap-picker.js",
    "/assets/js/map/analysis-layers.js",
    "/assets/js/pages/shell.js",
    "/assets/js/pages/home.js",
    "/assets/js/pages/map.js",
    "/assets/js/pages/my-issues.js",
    "/assets/js/pages/admin-dashboard.js",
    "/assets/js/pages/admin-issues.js",
    "/assets/js/pages/admin-analysis.js",
    "/assets/js/pages/admin-priority.js",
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
    if os.getenv("KAMPUS360_SKIP_LIVE_GEOSERVER") == "1":
        pytest.skip("CI ortamında harici GeoServer süreci çalıştırılmıyor.")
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


def test_stage632_report_form_markup_and_metric_circle_invariants(client: FlaskClient) -> None:
    """Sorun bildirme formu etkin olmalı; 30 m çember jeodezik Polygon.circular ile çizilmelidir."""
    map_html = client.get("/harita").get_data(as_text=True)
    for marker in (
        'id="btn-sidebar-collapse"',
        'id="btn-map-locate"',
        'id="sidebar-report-view"',
        'id="issue-report-form"',
        'id="report-category"',
        'id="report-category-chips"',
        'id="report-title"',
        'id="report-description"',
        'id="report-photo"',
        'id="report-photo-dropzone"',
        'id="map-pick-banner"',
        'id="report-discard-confirm"',
        'id="report-result-box"',
    ):
        assert marker in map_html, f"Eksik form öğesi: {marker}"

    js_root = Path(PROJECT_ROOT) / "frontend" / "assets" / "js" / "map"
    picker_js = (js_root / "location-picker.js").read_text(encoding="utf-8")
    assert "Polygon.circular" in picker_js
    assert "new ol.geom.Circle" not in picker_js

    report_js = (js_root / "issue-report.js").read_text(encoding="utf-8")
    assert "AbortController" in report_js
    assert "/api/issues/nearby" in report_js
    assert "/api/issues" in report_js


def test_stage632_spatial_nearby_boundary_building_similar_and_synthetic_isolation(
    app: Flask, frontend_users: None
) -> None:
    """Kampüs içi/dışı, en yakın bina, 30 m benzer uyarı ve sentetik izolasyonu doğrulanır."""
    c = app.test_client()
    login = c.post(
        "/api/auth/login",
        json={"email": "fe_student@example.invalid", "password": "StudentPass123"},
    )
    assert login.status_code == 200
    csrf_token = login.get_json()["csrf_token"]

    cfg = c.get("/api/campus/config").get_json()
    cat_codes = [cat["code"] for cat in cfg["categories"]]
    assert len(cat_codes) >= 2
    cat_a, cat_b = cat_codes[0], cat_codes[1]

    # Kampüs içinde gerçek bir bina koordinatı al (kampus360_test)
    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT ST_X(ST_PointOnSurface(geom)) AS lon, ST_Y(ST_PointOnSurface(geom)) AS lat
                FROM campus_buildings
                WHERE name IS NOT NULL AND TRIM(name) <> ''
                ORDER BY id ASC
                LIMIT 1
                """
            )
            b_pt = cur.fetchone()
            assert b_pt is not None
            in_lon, in_lat = float(b_pt["lon"]), float(b_pt["lat"])

            cur.execute("SELECT id FROM campuses WHERE code = 'sau_esentepe'")
            campus_id = int(cur.fetchone()["id"])
            cur.execute("SELECT id FROM issue_categories WHERE code = %s", (cat_b,))
            cat_b_id = int(cur.fetchone()["id"])
            cur.execute("SELECT id FROM users WHERE email = 'fe_student@example.invalid'")
            user_id = int(cur.fetchone()["id"])

    created_ids: list[int] = []
    try:
        # 1) Kampüs dışı konum: nearby in_campus=False, POST 422
        out_lon, out_lat = 29.0, 41.0
        out_nearby = c.get(f"/api/issues/nearby?lon={out_lon}&lat={out_lat}&category_code={cat_a}")
        assert out_nearby.status_code == 200
        assert out_nearby.get_json()["in_campus"] is False

        out_post = c.post(
            "/api/issues",
            json={
                "category_code": cat_a,
                "title": "Kampüs dışı konum testi",
                "description": "Bu bildirim kampüs sınırları dışında olduğu için reddedilmelidir.",
                "lon": out_lon,
                "lat": out_lat,
            },
            headers={"X-CSRF-Token": csrf_token},
        )
        assert out_post.status_code == 422

        # 2) Kampüs içi konum: in_campus=True ve bina eşleşmesi
        in_nearby = c.get(f"/api/issues/nearby?lon={in_lon}&lat={in_lat}&category_code={cat_a}")
        assert in_nearby.status_code == 200
        in_data = in_nearby.get_json()
        assert in_data["in_campus"] is True
        assert in_data["nearest_building"] is not None
        assert in_data["nearest_building"]["building_id"] > 0

        # 3) Gerçek açık bildirim oluştur -> 30 m içinde aynı kategoride uyarı verir
        created = c.post(
            "/api/issues",
            json={
                "category_code": cat_a,
                "title": "Aşama 6.3.2 yakınlık referans bildirimi",
                "description": "30 metre benzer sorun uyarısı doğrulaması için test kaydı.",
                "lon": in_lon,
                "lat": in_lat,
            },
            headers={"X-CSRF-Token": csrf_token},
        )
        assert created.status_code == 201
        created_ids.append(int(created.get_json()["issue"]["id"]))

        # ~10 m offset: aynı kategori uyarı vermeli, farklı kategori vermemeli
        near_lon, near_lat = in_lon + 0.00008, in_lat + 0.00004
        same_cat = c.get(
            f"/api/issues/nearby?lon={near_lon}&lat={near_lat}&category_code={cat_a}&radius_m=30"
        )
        assert same_cat.status_code == 200
        same_json = same_cat.get_json()
        assert same_json["has_similar_warning"] is True
        assert any(it["issue_id"] == created_ids[0] for it in same_json["nearby_similar_issues"])

        diff_cat = c.get(
            f"/api/issues/nearby?lon={near_lon}&lat={near_lat}&category_code={cat_b}&radius_m=30"
        )
        assert diff_cat.status_code == 200
        assert diff_cat.get_json()["has_similar_warning"] is False

        # ~110 m uzakta aynı kategori uyarı vermemeli
        far_lon, far_lat = in_lon + 0.0011, in_lat + 0.0006
        far_resp = c.get(
            f"/api/issues/nearby?lon={far_lon}&lat={far_lat}&category_code={cat_a}&radius_m=30"
        )
        assert far_resp.status_code == 200
        assert not any(
            it["issue_id"] == created_ids[0]
            for it in far_resp.get_json()["nearby_similar_issues"]
        )

        # 4) Sentetik test kaydı varsayılan nearby uyarılarına karışmamalı
        with app.app_context():
            conn = get_db()
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO issues (
                        campus_id, user_id, category_id, title, description,
                        status, is_synthetic, geom
                    )
                    VALUES (
                        %s, %s, %s, 'Sentetik yakınlık testi', 'Sentetik izolasyon kontrolü',
                        'open', TRUE, ST_SetSRID(ST_MakePoint(%s, %s), 4326)
                    )
                    RETURNING id
                    """,
                    (campus_id, user_id, cat_b_id, in_lon, in_lat),
                )
                created_ids.append(int(cur.fetchone()["id"]))
                conn.commit()

        synth_check = c.get(
            f"/api/issues/nearby?lon={in_lon}&lat={in_lat}&category_code={cat_b}&radius_m=30"
        )
        assert synth_check.status_code == 200
        assert synth_check.get_json()["has_similar_warning"] is False
    finally:
        if created_ids:
            with app.app_context():
                conn = get_db()
                with conn.cursor() as cur:
                    cur.execute("DELETE FROM issues WHERE id = ANY(%s)", (created_ids,))
                    conn.commit()


def test_stage632_create_issue_json_photo_postgis_validation_and_security(
    app: Flask, frontend_users: None
) -> None:
    """Yetki, CSRF, alan/fotoğraf sınırları ve PostGIS koordinat kaydı uçtan uca doğrulanır."""
    anon = app.test_client()
    unauth = anon.post(
        "/api/issues",
        json={
            "category_code": "pavement",
            "title": "Oturumsuz deneme",
            "description": "Oturum açmadan gönderilen bildirim reddedilmelidir.",
            "lon": 30.331,
            "lat": 40.742,
        },
    )
    assert unauth.status_code == 401

    c = app.test_client()
    login = c.post(
        "/api/auth/login",
        json={"email": "fe_student@example.invalid", "password": "StudentPass123"},
    )
    assert login.status_code == 200
    csrf_token = login.get_json()["csrf_token"]

    cfg = c.get("/api/campus/config").get_json()
    cat_code = cfg["categories"][0]["code"]
    center_lon, center_lat = cfg["campus"]["center"]

    # CSRF başlığı olmadan reddedilmeli
    no_csrf = c.post(
        "/api/issues",
        json={
            "category_code": cat_code,
            "title": "CSRF eksik testi",
            "description": "CSRF anahtarı olmadan gönderim 403 dönmelidir.",
            "lon": center_lon,
            "lat": center_lat,
        },
    )
    assert no_csrf.status_code == 403

    # Eksik / kısa form alanları reddedilmeli
    for bad_payload in (
        {"category_code": cat_code, "title": "Kısa", "description": "Yeterli uzunlukta açıklama",
         "lon": center_lon, "lat": center_lat},
        {"category_code": cat_code, "title": "Geçerli Başlık", "description": "Kısa",
         "lon": center_lon, "lat": center_lat},
        {
            "category_code": "",
            "title": "Geçerli Başlık",
            "description": "Yeterli uzunlukta açıklama",
            "lon": center_lon,
            "lat": center_lat,
        },
    ):
        r = c.post("/api/issues", json=bad_payload, headers={"X-CSRF-Token": csrf_token})
        assert r.status_code == 400

    # Geçersiz dosya türü ve >5 MB dosya reddedilmeli
    bad_file = c.post(
        "/api/issues",
        data={
            "category_code": cat_code,
            "title": "Sahte fotoğraf denemesi",
            "description": "Metin içeriği JPG uzantısıyla gönderilince reddedilmelidir.",
            "lon": str(center_lon),
            "lat": str(center_lat),
            "photo": (io.BytesIO(b"bu bir goruntu degildir"), "sahte.jpg"),
        },
        content_type="multipart/form-data",
        headers={"X-CSRF-Token": csrf_token},
    )
    assert bad_file.status_code == 400

    too_big = c.post(
        "/api/issues",
        data={
            "category_code": cat_code,
            "title": "Büyük dosya denemesi",
            "description": "5 MB sınırını aşan fotoğraf reddedilmelidir.",
            "lon": str(center_lon),
            "lat": str(center_lat),
            "photo": (io.BytesIO(b"0" * (5 * 1024 * 1024 + 128)), "buyuk.png"),
        },
        content_type="multipart/form-data",
        headers={"X-CSRF-Token": csrf_token},
    )
    assert too_big.status_code == 413

    created_ids: list[int] = []
    stored_files: list[str] = []
    try:
        # Gerçek PNG fotoğraf ile multipart/form-data gönderim + PostGIS koordinat doğrulaması
        buf = io.BytesIO()
        Image.new("RGB", (64, 64), color=(37, 99, 235)).save(buf, format="PNG")
        buf.seek(0)

        target_lon = round(float(center_lon), 6)
        target_lat = round(float(center_lat), 6)
        ok_resp = c.post(
            "/api/issues",
            data={
                "category_code": cat_code,
                "title": "Aşama 6.3.2 fotoğraflı test bildirimi",
                "description": "Multipart fotoğraf yükleme ve PostGIS koordinat kaydı kontrolü.",
                "lon": str(target_lon),
                "lat": str(target_lat),
                "photo": (buf, "kanit.png"),
            },
            content_type="multipart/form-data",
            headers={"X-CSRF-Token": csrf_token},
        )
        assert ok_resp.status_code == 201
        issue = ok_resp.get_json()["issue"]
        created_ids.append(int(issue["id"]))
        assert issue["has_photo"] is True
        assert issue["photo_url"] == f"/api/issues/{issue['id']}/photo"
        assert c.get(issue["photo_url"]).status_code == 200

        with app.app_context():
            conn = get_db()
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT ST_X(geom) AS lon, ST_Y(geom) AS lat, photo_path, is_synthetic
                    FROM issues
                    WHERE id = %s
                    """,
                    (issue["id"],),
                )
                row = cur.fetchone()
                assert row is not None
                assert abs(float(row["lon"]) - target_lon) < 1e-6
                assert abs(float(row["lat"]) - target_lat) < 1e-6
                assert row["is_synthetic"] is False
                if row["photo_path"]:
                    stored_files.append(str(row["photo_path"]))
    finally:
        for fname in stored_files:
            delete_stored_photo(app.config["UPLOAD_DIR"], fname)
        if created_ids:
            with app.app_context():
                conn = get_db()
                with conn.cursor() as cur:
                    cur.execute("DELETE FROM issues WHERE id = ANY(%s)", (created_ids,))
                    conn.commit()


def test_stage633_map_and_my_issues_markup_no_stage_placeholders(
    app: Flask, frontend_users: None
) -> None:
    """Harita listesi/filtreleri ve Bildirimlerim ekranı etkin olmalı, geçici uyarı olmamalıdır."""
    c = app.test_client()
    map_html = c.get("/harita").get_data(as_text=True)
    for marker in (
        'id="map-filter-category"',
        'id="map-filter-status"',
        'id="map-filter-building"',
        'id="issues-list-container"',
        'id="issue-detail-drawer"',
        'id="issues-pagination"',
    ):
        assert marker in map_html
    assert 'id="map-filter-category" disabled' not in map_html
    assert 'id="map-filter-status" disabled' not in map_html
    assert "Aşama 6.3.3" not in map_html

    login = c.post(
        "/api/auth/login",
        json={"email": "fe_student@example.invalid", "password": "StudentPass123"},
    )
    assert login.status_code == 200
    my_html = c.get("/bildirimlerim").get_data(as_text=True)
    assert "/assets/js/pages/my-issues.js" in my_html
    assert 'id="my-issues-status"' in my_html
    assert 'id="my-issues-status" disabled' not in my_html
    assert 'id="my-issue-detail-drawer"' in my_html
    assert 'id="my-status-tabs"' in my_html
    assert 'id="my-sum-total"' in my_html
    assert "Aşama 6.3" not in my_html
    assert "/api/issues/mine" not in my_html


def test_stage633_list_filters_pagination_detail_support_and_my_issues_isolation(
    app: Flask, frontend_users: None
) -> None:
    """Liste/filtre/sayfalama, detay/geçmiş, fotoğraf yetkisi, destekleme ve Bildirimlerim."""
    s1 = app.test_client()
    s2 = app.test_client()
    adm = app.test_client()
    anon = app.test_client()

    # İkinci öğrenci oluştur (fe_ öneki fixture tarafından temizlenir)
    reg2 = s2.post(
        "/api/auth/register",
        json={
            "full_name": "Frontend İkinci Öğrenci",
            "email": "fe_student2@example.invalid",
            "password": "Student2Pass123",
        },
    )
    assert reg2.status_code == 201
    csrf2 = reg2.get_json()["csrf_token"]

    l1 = s1.post(
        "/api/auth/login",
        json={"email": "fe_student@example.invalid", "password": "StudentPass123"},
    )
    assert l1.status_code == 200
    csrf1 = l1.get_json()["csrf_token"]

    la = adm.post(
        "/api/auth/login",
        json={"email": "fe_admin@example.invalid", "password": "AdminPass123!"},
    )
    assert la.status_code == 200
    csrf_adm = la.get_json()["csrf_token"]

    cfg = s1.get("/api/campus/config").get_json()
    cat_a = cfg["categories"][0]["code"]
    cat_b = cfg["categories"][1]["code"]
    center_lon, center_lat = cfg["campus"]["center"]

    created_ids: list[int] = []
    stored_files: list[str] = []
    try:
        # 1. öğrenci: fotoğraflı bildirim (cat_a) + fotoğrafsız bildirim (cat_b)
        buf = io.BytesIO()
        Image.new("RGB", (48, 48), color=(16, 185, 129)).save(buf, format="PNG")
        buf.seek(0)
        r1 = s1.post(
            "/api/issues",
            data={
                "category_code": cat_a,
                "title": "Aşama 6.3.3 fotoğraflı bildirim",
                "description": "Detay, fotoğraf yetkisi ve destekleme doğrulaması.",
                "lon": str(center_lon),
                "lat": str(center_lat),
                "photo": (buf, "foto.png"),
            },
            content_type="multipart/form-data",
            headers={"X-CSRF-Token": csrf1},
        )
        assert r1.status_code == 201
        issue1_id = int(r1.get_json()["issue"]["id"])
        created_ids.append(issue1_id)

        r2 = s1.post(
            "/api/issues",
            json={
                "category_code": cat_b,
                "title": "Aşama 6.3.3 ikinci kategori bildirimi",
                "description": "Kategori filtresi ve sayfalama kontrolü için kayıt.",
                "lon": center_lon + 0.0002,
                "lat": center_lat + 0.0001,
            },
            headers={"X-CSRF-Token": csrf1},
        )
        assert r2.status_code == 201
        issue2_id = int(r2.get_json()["issue"]["id"])
        created_ids.append(issue2_id)

        # 2. öğrenci: kendi bildirimi (s1'in /mine listesinde GÖRÜNMEMELİ)
        r3 = s2.post(
            "/api/issues",
            json={
                "category_code": cat_a,
                "title": "Aşama 6.3.3 ikinci öğrencinin bildirimi",
                "description": "Bildirimlerim izolasyon kontrolü için ayrı kullanıcı kaydı.",
                "lon": center_lon - 0.0002,
                "lat": center_lat - 0.0001,
            },
            headers={"X-CSRF-Token": csrf2},
        )
        assert r3.status_code == 201
        issue3_id = int(r3.get_json()["issue"]["id"])
        created_ids.append(issue3_id)

        # Sentetik kayıt ekle (varsayılan /api/issues listesinde DİŞLANMALI)
        with app.app_context():
            conn = get_db()
            with conn.cursor() as cur:
                cur.execute("SELECT photo_path FROM issues WHERE id = %s", (issue1_id,))
                pp = cur.fetchone()["photo_path"]
                if pp:
                    stored_files.append(str(pp))
                cur.execute("SELECT id FROM campuses WHERE code = 'sau_esentepe'")
                cid = int(cur.fetchone()["id"])
                cur.execute("SELECT id FROM issue_categories WHERE code = %s", (cat_a,))
                cat_a_id = int(cur.fetchone()["id"])
                cur.execute("SELECT id FROM users WHERE email = 'fe_student@example.invalid'")
                uid1 = int(cur.fetchone()["id"])
                cur.execute(
                    """
                    INSERT INTO issues (
                        campus_id, user_id, category_id, title, description,
                        status, is_synthetic, geom
                    )
                    VALUES (
                        %s, %s, %s, 'Sentetik liste testi', 'Varsayılan listeden dışlanmalıdır.',
                        'open', TRUE, ST_SetSRID(ST_MakePoint(%s, %s), 4326)
                    )
                    RETURNING id
                    """,
                    (cid, uid1, cat_a_id, center_lon, center_lat),
                )
                synth_id = int(cur.fetchone()["id"])
                created_ids.append(synth_id)
                conn.commit()

        # Liste: sentetik hariç, kategori filtresi ve limit+1 sayfalama
        all_list = anon.get("/api/issues?limit=100&offset=0").get_json()
        all_ids = {int(it["id"]) for it in all_list["issues"]}
        assert {issue1_id, issue2_id, issue3_id}.issubset(all_ids)
        assert synth_id not in all_ids

        cat_b_list = anon.get(f"/api/issues?category_code={cat_b}").get_json()["issues"]
        assert any(int(it["id"]) == issue2_id for it in cat_b_list)
        assert all(it["category"]["code"] == cat_b for it in cat_b_list)

        page1 = anon.get("/api/issues?limit=3&offset=0").get_json()["issues"]
        assert len(page1) >= 2

        # Detay + kronolojik geçmiş + fotoğraf yetkisi
        anon_detail = anon.get(f"/api/issues/{issue1_id}").get_json()["issue"]
        assert anon_detail["has_photo"] is True
        assert anon_detail["photo_url"] is None
        assert len(anon_detail["status_history"]) >= 1
        assert anon.get(f"/api/issues/{issue1_id}/photo").status_code == 401

        auth_detail = s2.get(f"/api/issues/{issue1_id}").get_json()["issue"]
        assert auth_detail["photo_url"] == f"/api/issues/{issue1_id}/photo"
        assert s2.get(auth_detail["photo_url"]).status_code == 200

        # Destekleme: anonim 401, CSRF'siz 403, geçerli destek + tekrar + geri alma
        assert anon.post(f"/api/issues/{issue1_id}/support").status_code == 401
        assert s2.post(f"/api/issues/{issue1_id}/support").status_code == 403

        sup_ok = s2.post(
            f"/api/issues/{issue1_id}/support", headers={"X-CSRF-Token": csrf2}
        )
        assert sup_ok.status_code == 201
        assert sup_ok.get_json()["supported_by_me"] is True
        assert sup_ok.get_json()["support_count"] == 1

        sup_dup = s2.post(
            f"/api/issues/{issue1_id}/support", headers={"X-CSRF-Token": csrf2}
        )
        assert sup_dup.status_code == 200
        assert sup_dup.get_json()["already_supported"] is True
        assert sup_dup.get_json()["support_count"] == 1

        unsup = s2.delete(
            f"/api/issues/{issue1_id}/support", headers={"X-CSRF-Token": csrf2}
        )
        assert unsup.status_code == 200
        assert unsup.get_json()["supported_by_me"] is False
        assert unsup.get_json()["support_count"] == 0

        # Reddedilmiş bildirim: desteklenemez ve diğer öğrenci fotoğrafını göremez
        rej = adm.patch(
            f"/api/admin/issues/{issue1_id}/status",
            json={"status": "rejected", "note": "Test reddi"},
            headers={"X-CSRF-Token": csrf_adm},
        )
        assert rej.status_code == 200
        assert (
            s2.post(
                f"/api/issues/{issue1_id}/support", headers={"X-CSRF-Token": csrf2}
            ).status_code
            == 400
        )
        assert s2.get(f"/api/issues/{issue1_id}").get_json()["issue"]["photo_url"] is None
        assert s2.get(f"/api/issues/{issue1_id}/photo").status_code == 403
        assert s1.get(f"/api/issues/{issue1_id}/photo").status_code == 200

        # Bildirimlerim: s1 yalnız kendi kayıtlarını görür (issue3_id kesinlikle yok)
        mine1 = s1.get("/api/issues/mine").get_json()["issues"]
        mine1_ids = {int(it["id"]) for it in mine1}
        assert {issue1_id, issue2_id}.issubset(mine1_ids)
        assert issue3_id not in mine1_ids
    finally:
        for fname in stored_files:
            delete_stored_photo(app.config["UPLOAD_DIR"], fname)
        if created_ids:
            with app.app_context():
                conn = get_db()
                with conn.cursor() as cur:
                    cur.execute("DELETE FROM issues WHERE id = ANY(%s)", (created_ids,))
                    conn.commit()


def test_stage64_admin_pages_markup_no_placeholders_and_sld_colors(
    app: Flask, frontend_users: None
) -> None:
    """Yönetici genel bakış/bildirim yönetimi sayfaları ve issues_public.sld doğrulanır."""
    adm = app.test_client()
    login = adm.post(
        "/api/auth/login",
        json={"email": "fe_admin@example.invalid", "password": "AdminPass123!"},
    )
    assert login.status_code == 200

    dash_html = adm.get("/yonetim").get_data(as_text=True)
    for marker in (
        'id="admin-synthetic-toggle"',
        'id="kpi-total"',
        'id="admin-campus-map"',
        'id="dash-category-chart"',
        'id="dash-building-summary"',
        'id="dash-priority-tbody"',
        'id="dash-priority-all-link"',
        'id="dash-recent-tbody"',
        'id="admin-detail-drawer"',
        "/assets/js/pages/admin-dashboard.js",
    ):
        assert marker in dash_html, f"Eksik genel bakış öğesi: {marker}"
    assert "Aşama 6.1" not in dash_html
    assert "Aşama 6.4'te" not in dash_html
    assert "R-08) tamamlandığında" not in dash_html

    issues_html = adm.get("/yonetim/bildirimler").get_data(as_text=True)
    for marker in (
        'id="admin-synthetic-toggle"',
        'id="adm-f-status"',
        'id="adm-f-category"',
        'id="adm-f-building"',
        'id="adm-f-from"',
        'id="adm-f-to"',
        'id="adm-f-sort"',
        'id="adm-f-reset"',
        'id="admin-issues-pagination"',
        'id="admin-issues-detail-drawer"',
        "/assets/js/pages/admin-issues.js",
    ):
        assert marker in issues_html, f"Eksik bildirim yönetimi öğesi: {marker}"
    assert "Aşama 6.4'te" not in issues_html
    assert 'id="adm-f-status" name="status"' in issues_html

    # R-10: issues_public.sld durum renkleri §2.3 paletiyle birebir eşleşmeli
    sld_path = Path(PROJECT_ROOT) / "gis" / "styles" / "issues_public.sld"
    sld_text = sld_path.read_text(encoding="utf-8")
    for expected in (
        "#2563EB",
        "#F59E0B",
        "#8B5CF6",
        "#10B981",
        "#EF4444",
        "<ogc:Literal>rejected</ogc:Literal>",
    ):
        assert expected in sld_text, f"issues_public.sld eksik: {expected}"

    # Canlı GeoServer vw_issues_public WMS PNG doğrulaması
    if os.getenv("KAMPUS360_SKIP_LIVE_GEOSERVER") != "1":
        cfg = adm.get("/api/campus/config").get_json()["campus"]
        x1, y1 = _lonlat_to_epsg3857(cfg["bbox"][0], cfg["bbox"][1])
        x2, y2 = _lonlat_to_epsg3857(cfg["bbox"][2], cfg["bbox"][3])
        wms_qs = urlencode(
            {
                "SERVICE": "WMS",
                "VERSION": "1.3.0",
                "REQUEST": "GetMap",
                "LAYERS": "kampus360:vw_issues_public",
                "STYLES": "",
                "FORMAT": "image/png",
                "TRANSPARENT": "true",
                "CRS": "EPSG:3857",
                "BBOX": f"{x1:.2f},{y1:.2f},{x2:.2f},{y2:.2f}",
                "WIDTH": "256",
                "HEIGHT": "256",
            }
        )
        wms_resp = adm.get(f"/api/geoserver/wms?{wms_qs}")
        assert wms_resp.status_code == 200
        assert wms_resp.content_type.startswith("image/png")
        assert wms_resp.data[:8] == b"\x89PNG\r\n\x1a\n"


def test_stage652_admin_analysis_markup_no_placeholders_and_buffer_sld(
    app: Flask, frontend_users: None
) -> None:
    """Aşama 6.5.2 analiz merkezi işaretlemesi, R-10 tampon SLD ve canlı GeoServer kontrolü."""
    adm = app.test_client()
    login = adm.post(
        "/api/auth/login",
        json={"email": "fe_admin@example.invalid", "password": "AdminPass123!"},
    )
    assert login.status_code == 200

    html = adm.get("/yonetim/analiz").get_data(as_text=True)
    for marker in (
        'id="admin-synthetic-toggle"',
        'id="admin-synthetic-banner"',
        'value="heatmap"',
        'value="grid"',
        'value="buildings"',
        'value="buffer"',
        'value="clusters"',
        'value="priority"',
        'id="analysis-campus-map"',
        'id="analysis-layer-panel"',
        'id="analysis-legend"',
        'id="analysis-detail-drawer"',
        "/assets/vendor/ol/ol.js",
        "/assets/js/pages/admin-analysis.js",
    ):
        assert marker in html, f"Eksik analiz merkezi öğesi: {marker}"

    assert "Aşama 6.1" not in html
    assert "Aşama 6.5'te" not in html
    assert "disabled" not in html

    # Yeni JS modüllerinde sabit GeoServer URL / kimlik / koordinat sızması olmamalı
    for rel in (
        "frontend/assets/js/map/analysis-layers.js",
        "frontend/assets/js/pages/admin-analysis.js",
    ):
        src = (Path(PROJECT_ROOT) / rel).read_text(encoding="utf-8")
        assert "localhost:8080" not in src
        assert "geoserver/wms" not in src.lower()
        assert "30.32" not in src
        assert "40.74" not in src

    # R-10: issue_buffers_30m.sld yumuşak mavi palet ve cluster_size kurallarıyla uyumlu olmalı
    buf_sld = (Path(PROJECT_ROOT) / "gis" / "styles" / "issue_buffers_30m.sld").read_text(
        encoding="utf-8"
    )
    for expected in ("#60A5FA", "#2563EB", "cluster_size"):
        assert expected in buf_sld, f"issue_buffers_30m.sld eksik: {expected}"
    assert "#EF4444" not in buf_sld
    assert "#B91C1C" not in buf_sld

    # Canlı GeoServer vw_issue_buffers_30m WMS PNG doğrulaması
    if os.getenv("KAMPUS360_SKIP_LIVE_GEOSERVER") != "1":
        cfg = adm.get("/api/campus/config").get_json()["campus"]
        x1, y1 = _lonlat_to_epsg3857(cfg["bbox"][0], cfg["bbox"][1])
        x2, y2 = _lonlat_to_epsg3857(cfg["bbox"][2], cfg["bbox"][3])
        wms_qs = urlencode(
            {
                "SERVICE": "WMS",
                "VERSION": "1.3.0",
                "REQUEST": "GetMap",
                "LAYERS": "kampus360:vw_issue_buffers_30m",
                "STYLES": "",
                "FORMAT": "image/png",
                "TRANSPARENT": "true",
                "CRS": "EPSG:3857",
                "BBOX": f"{x1:.2f},{y1:.2f},{x2:.2f},{y2:.2f}",
                "WIDTH": "256",
                "HEIGHT": "256",
            }
        )
        wms_resp = adm.get(f"/api/geoserver/wms?{wms_qs}")
        assert wms_resp.status_code == 200
        assert wms_resp.content_type.startswith("image/png")
        assert wms_resp.data[:8] == b"\x89PNG\r\n\x1a\n"


def test_stage652_analysis_points_truncation_and_priority_medium_label(
    app: Flask, frontend_users: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Isı haritası 5000/truncated API sözleşmesi ve 65 ≤ skor < 110 etiketi doğrulanır."""
    from app.routes import admin as admin_routes

    assert admin_routes.MAX_ANALYSIS_POINTS == 5000

    # 65 ≤ skor < 110 ondalıklı skor kapsayıcı etiketi JS modüllerinde tutarlı olmalı
    for rel in (
        "frontend/assets/js/pages/admin-analysis.js",
        "frontend/assets/js/map/analysis-layers.js",
    ):
        src = (Path(PROJECT_ROOT) / rel).read_text(encoding="utf-8")
        assert "65 ≤ skor < 110" in src
        assert "65–109" not in src

    adm = app.test_client()
    login = adm.post(
        "/api/auth/login",
        json={"email": "fe_admin@example.invalid", "password": "AdminPass123!"},
    )
    assert login.status_code == 200

    created_ids: list[int] = []
    try:
        with app.app_context():
            conn = get_db()
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM campuses WHERE code = 'sau_esentepe'")
                cid = int(cur.fetchone()["id"])
                cur.execute("SELECT id FROM users WHERE email = 'fe_student@example.invalid'")
                uid = int(cur.fetchone()["id"])
                cur.execute("SELECT id FROM issue_categories ORDER BY id ASC LIMIT 1")
                cat_id = int(cur.fetchone()["id"])
                cur.execute(
                    """
                    SELECT
                        ST_X(ST_PointOnSurface(geom)) AS lon,
                        ST_Y(ST_PointOnSurface(geom)) AS lat
                    FROM campus_buildings ORDER BY id ASC LIMIT 1
                    """
                )
                pt = cur.fetchone()
                for idx in range(3):
                    cur.execute(
                        """
                        INSERT INTO issues (
                            campus_id, user_id, category_id, title, description,
                            status, is_synthetic, geom
                        )
                        VALUES (
                            %s, %s, %s, %s, 'Kırpılma sınır testi',
                            'open', FALSE, ST_SetSRID(ST_MakePoint(%s, %s), 4326)
                        )
                        RETURNING id
                        """,
                        (
                            cid,
                            uid,
                            cat_id,
                            f"Truncate test kaydı {idx + 1}",
                            float(pt["lon"]) + idx * 0.00005,
                            float(pt["lat"]),
                        ),
                    )
                    created_ids.append(int(cur.fetchone()["id"]))
                conn.commit()

        monkeypatch.setattr(admin_routes, "MAX_ANALYSIS_POINTS", 2)
        res = adm.get("/api/admin/analysis/points?include_synthetic=false&status=all")
        assert res.status_code == 200
        body = res.get_json()
        assert body["max_points"] == 2
        assert body["total_count"] >= 3
        assert body["returned_count"] == 2
        assert len(body["features"]) == 2
        assert body["truncated"] is True
    finally:
        if created_ids:
            with app.app_context():
                conn = get_db()
                with conn.cursor() as cur:
                    cur.execute("DELETE FROM issues WHERE id = ANY(%s)", (created_ids,))
                    conn.commit()


def test_stage653_admin_priority_markup_dashboard_and_deterministic_api(
    app: Flask, frontend_users: None
) -> None:
    """Aşama 6.5.3 öncelik sayfası, genel bakış entegrasyonu ve deterministik API sırası."""
    adm = app.test_client()
    login = adm.post(
        "/api/auth/login",
        json={"email": "fe_admin@example.invalid", "password": "AdminPass123!"},
    )
    assert login.status_code == 200
    csrf_adm = login.get_json()["csrf_token"]

    # 1. /yonetim/oncelikler işaretleme doğrulaması (yer tutucu yok, tüm bileşenler var)
    prio_html = adm.get("/yonetim/oncelikler").get_data(as_text=True)
    for marker in (
        'id="admin-synthetic-toggle"',
        'id="admin-synthetic-banner"',
        'id="prio-kpi-total"',
        'id="prio-kpi-high"',
        'id="prio-kpi-medium"',
        'id="prio-kpi-low"',
        'id="priority-formula-details"',
        'id="prio-filter-toggle-btn"',
        'id="prio-f-category"',
        'id="prio-f-status"',
        'id="prio-f-building"',
        'id="prio-f-search"',
        'id="prio-f-sort"',
        'id="prio-f-reset"',
        'id="priority-tbody"',
        'id="priority-detail-drawer"',
        "Akademik karar destek göstergesi; resmî bakım önceliği değildir.",
        "65 ≤ skor &lt; 110",
        "/assets/js/pages/admin-priority.js",
    ):
        assert marker in prio_html, f"Eksik bakım öncelikleri öğesi: {marker}"
    assert "Aşama 6.5'te" not in prio_html

    # 2. JS modülleri bileşen renkleri, teorik maks 245 ve issue_id desteği kontrolü
    prio_js = (
        Path(PROJECT_ROOT) / "frontend" / "assets" / "js" / "pages" / "admin-priority.js"
    ).read_text(encoding="utf-8")
    for expected in ("#2563EB", "#0D9488", "#8B5CF6", "#D97706", "245", "65 ≤ skor < 110"):
        assert expected in prio_js, f"admin-priority.js eksik: {expected}"

    analysis_js = (
        Path(PROJECT_ROOT) / "frontend" / "assets" / "js" / "pages" / "admin-analysis.js"
    ).read_text(encoding="utf-8")
    assert 'params.get("analysis")' in analysis_js
    assert 'params.get("issue_id")' in analysis_js

    # 3. API deterministik sıralama, eşit skor sırası, çözülen hariç tutma ve durum güncelleme
    created_ids: list[int] = []
    try:
        with app.app_context():
            conn = get_db()
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM campuses WHERE code = 'sau_esentepe'")
                cid = int(cur.fetchone()["id"])
                cur.execute("SELECT id FROM users WHERE email = 'fe_student@example.invalid'")
                stu_uid = int(cur.fetchone()["id"])
                cur.execute("SELECT id FROM users WHERE email = 'fe_admin@example.invalid'")
                adm_uid = int(cur.fetchone()["id"])
                cur.execute(
                    "SELECT id FROM issue_categories ORDER BY priority_weight DESC, id ASC LIMIT 2"
                )
                cats = cur.fetchall()
                cat_hi = int(cats[0]["id"])
                cat_lo = int(cats[1]["id"])
                cur.execute(
                    """
                    SELECT
                        id,
                        ST_X(ST_PointOnSurface(geom)) AS lon,
                        ST_Y(ST_PointOnSurface(geom)) AS lat
                    FROM campus_buildings
                    WHERE name IS NOT NULL
                    ORDER BY id ASC
                    LIMIT 2
                    """
                )
                bldgs = cur.fetchall()
                b0, b1 = bldgs[0], bldgs[1]

                # İki aynı skorlu gerçek aktif kayıt (b1 üzerinde, aynı timestamp ve kategori)
                cur.execute(
                    """
                    INSERT INTO issues (
                        campus_id, user_id, category_id, building_id, title, description,
                        status, is_synthetic, geom, created_at
                    )
                    VALUES
                        (
                            %s, %s, %s, %s, 'Eşit skor A', 'Deterministik sıra A',
                            'open', FALSE, ST_SetSRID(ST_MakePoint(%s, %s), 4326),
                            '2026-12-01T10:00:00+00:00'
                        ),
                        (
                            %s, %s, %s, %s, 'Eşit skor B', 'Deterministik sıra B',
                            'open', FALSE, ST_SetSRID(ST_MakePoint(%s, %s), 4326),
                            '2026-12-01T10:00:00+00:00'
                        )
                    RETURNING id
                    """,
                    (
                        cid,
                        stu_uid,
                        cat_lo,
                        int(b1["id"]),
                        float(b1["lon"]),
                        float(b1["lat"]),
                        cid,
                        stu_uid,
                        cat_lo,
                        int(b1["id"]),
                        float(b1["lon"]) + 0.0020,
                        float(b1["lat"]),
                    ),
                )
                tie_ids = [int(r["id"]) for r in cur.fetchall()]
                created_ids.extend(tie_ids)

                # Daha yüksek skorlu 2 yakın aktif gerçek kayıt (<=12m -> nearby_repeat_score = 8)
                cur.execute(
                    """
                    INSERT INTO issues (
                        campus_id, user_id, category_id, building_id, title, description,
                        status, is_synthetic, geom
                    )
                    VALUES
                        (
                            %s, %s, %s, %s, 'Yakın yüksek A', 'Komşuluk testi A',
                            'open', FALSE, ST_SetSRID(ST_MakePoint(%s, %s), 4326)
                        ),
                        (
                            %s, %s, %s, %s, 'Yakın yüksek B', 'Komşuluk testi B',
                            'in_review', FALSE, ST_SetSRID(ST_MakePoint(%s, %s), 4326)
                        )
                    RETURNING id
                    """,
                    (
                        cid,
                        stu_uid,
                        cat_hi,
                        int(b0["id"]),
                        float(b0["lon"]),
                        float(b0["lat"]),
                        cid,
                        stu_uid,
                        cat_hi,
                        int(b0["id"]),
                        float(b0["lon"]) + 0.00008,
                        float(b0["lat"]),
                    ),
                )
                near_ids = [int(r["id"]) for r in cur.fetchall()]
                created_ids.extend(near_ids)

                # Yakın yüksek A'ya destek ekle
                cur.execute(
                    "INSERT INTO issue_supports (issue_id, user_id) VALUES (%s, %s)",
                    (near_ids[0], adm_uid),
                )

                # Çözülmüş gerçek ve aktif sentetik kayıt
                cur.execute(
                    """
                    INSERT INTO issues (
                        campus_id, user_id, category_id, title, description,
                        status, is_synthetic, geom
                    )
                    VALUES
                        (
                            %s, %s, %s, 'Çözülmüş kayıt', 'Öncelikte görünmemeli',
                            'resolved', FALSE, ST_SetSRID(ST_MakePoint(%s, %s), 4326)
                        ),
                        (
                            %s, %s, %s, 'Sentetik aktif kayıt', 'Kapsam testi',
                            'open', TRUE, ST_SetSRID(ST_MakePoint(%s, %s), 4326)
                        )
                    RETURNING id
                    """,
                    (
                        cid,
                        stu_uid,
                        cat_hi,
                        float(b0["lon"]),
                        float(b0["lat"]),
                        cid,
                        stu_uid,
                        cat_hi,
                        float(b1["lon"]),
                        float(b1["lat"]),
                    ),
                )
                extra_ids = [int(r["id"]) for r in cur.fetchall()]
                resolved_id, synth_id = extra_ids[0], extra_ids[1]
                created_ids.extend(extra_ids)
                conn.commit()

        real_res = adm.get("/api/admin/priority?include_synthetic=false")
        assert real_res.status_code == 200
        real_items = real_res.get_json()["items"]
        real_ids = [int(it["issue_id"]) for it in real_items]
        assert resolved_id not in real_ids
        assert synth_id not in real_ids
        assert near_ids[0] in real_ids and near_ids[1] in real_ids
        # Deterministik eşit skor sırası: issue_id küçük olan önce gelmeli
        assert real_ids.index(tie_ids[0]) < real_ids.index(tie_ids[1])

        near_a = next(it for it in real_items if int(it["issue_id"]) == near_ids[0])
        sb = near_a["score_breakdown"]
        part_sum = (
            sb["category_score"]
            + sb["support_score"]
            + sb["nearby_repeat_score"]
            + sb["age_score"]
        )
        assert abs(part_sum - near_a["priority_score"]) < 0.02
        assert sb["nearby_repeat_score"] >= 8.0

        # Sentetik kapsamda sentetik kayıt dahil edilmeli
        synth_res = adm.get("/api/admin/priority?include_synthetic=true")
        assert synth_res.status_code == 200
        synth_ids = [int(it["issue_id"]) for it in synth_res.get_json()["items"]]
        assert synth_id in synth_ids

        # Yakın yüksek B çözülünce listeden çıkmalı ve Yakın yüksek A'nın yakın tekrar skoru düşmeli
        patch_res = adm.patch(
            f"/api/admin/issues/{near_ids[1]}/status",
            json={"status": "resolved", "note": "Aşama 6.5.3 komşuluk yenileme testi"},
            headers={"X-CSRF-Token": csrf_adm},
        )
        assert patch_res.status_code == 200
        after_items = adm.get("/api/admin/priority?include_synthetic=false").get_json()["items"]
        after_ids = [int(it["issue_id"]) for it in after_items]
        assert near_ids[1] not in after_ids
        near_a_after = next(it for it in after_items if int(it["issue_id"]) == near_ids[0])
        assert near_a_after["score_breakdown"]["nearby_repeat_score"] < sb["nearby_repeat_score"]
    finally:
        if created_ids:
            with app.app_context():
                conn = get_db()
                with conn.cursor() as cur:
                    cur.execute("DELETE FROM issues WHERE id = ANY(%s)", (created_ids,))
                    conn.commit()


def test_stage66_overlap_picker_accessibility_and_ui_consistency(
    app: Flask, frontend_users: None
) -> None:
    """Aşama 6.6: 9 sayfa erişilebilirlik/başlık/ikon bütünlüğü, örtüşme seçici ve kontrast."""
    import re

    sprite_text = (
        Path(PROJECT_ROOT) / "frontend" / "assets" / "icons" / "sprite.svg"
    ).read_text(encoding="utf-8")
    defined_icons = set(re.findall(r'id="(icon-[a-z0-9-]+)"', sprite_text))
    assert len(defined_icons) >= 20

    adm = app.test_client()
    assert (
        adm.post(
            "/api/auth/login",
            json={"email": "fe_admin@example.invalid", "password": "AdminPass123!"},
        ).status_code
        == 200
    )

    all_pages = (*PUBLIC_PAGES, "/bildirimlerim", *ADMIN_PAGES)
    for path in all_pages:
        resp = adm.get(path)
        assert resp.status_code == 200, f"Sayfa yüklenemedi: {path}"
        html = resp.get_data(as_text=True)
        assert '<html lang="tr">' in html, f"lang=tr eksik: {path}"
        assert 'href="#main-content"' in html, f"skip-link eksik: {path}"
        assert 'id="main-content"' in html, f"main-content hedefi eksik: {path}"
        assert "Aşama 6." not in html, f"Eski aşama yer tutucusu kaldı: {path}"

        # H1 tek olmalı ve H2'den önce gelmeli
        h1_matches = list(re.finditer(r"<h1\b", html))
        assert len(h1_matches) == 1, f"H1 sayısı 1 olmalı ({path}): {len(h1_matches)}"
        h2_match = re.search(r"<h2\b", html)
        if h2_match:
            assert h1_matches[0].start() < h2_match.start(), f"H1, H2'den önce gelmeli: {path}"

        # Tüm SVG sprite ikon referansları sprite.svg içinde mevcut olmalı
        used_icons = set(re.findall(r"sprite\.svg#(icon-[a-z0-9-]+)", html))
        missing_icons = used_icons - defined_icons
        assert not missing_icons, f"Eksik SVG sprite ikonu ({path}): {missing_icons}"

    # Örtüşen işaretçi seçicisi ve harita entegrasyonları
    picker_js = (
        Path(PROJECT_ROOT) / "frontend" / "assets" / "js" / "map" / "overlap-picker.js"
    ).read_text(encoding="utf-8")
    for token in ('role: "dialog"', "ArrowDown", "ArrowUp", "Escape", "map-overlap-picker"):
        assert token in picker_js

    issues_js = (
        Path(PROJECT_ROOT) / "frontend" / "assets" / "js" / "map" / "issues-layer.js"
    ).read_text(encoding="utf-8")
    assert "createOverlapPicker" in issues_js
    assert "prefers-reduced-motion" in issues_js

    analysis_js = (
        Path(PROJECT_ROOT) / "frontend" / "assets" / "js" / "map" / "analysis-layers.js"
    ).read_text(encoding="utf-8")
    assert "createOverlapPicker" in analysis_js
    assert "declutter: true" in analysis_js

    # WCAG AA kontrast tokenları ve reduced-motion desteği
    tokens_css = (
        Path(PROJECT_ROOT) / "frontend" / "assets" / "css" / "tokens.css"
    ).read_text(encoding="utf-8")
    assert "--color-muted: #526277;" in tokens_css
    assert "--color-control-border: #8292A7;" in tokens_css
    assert "--radius-pill: 999px;" in tokens_css

    base_css = (
        Path(PROJECT_ROOT) / "frontend" / "assets" / "css" / "base.css"
    ).read_text(encoding="utf-8")
    assert "prefers-reduced-motion: reduce" in base_css

    prio_html = adm.get("/yonetim/oncelikler").get_data(as_text=True)
    assert "priority-sort-group" in prio_html
