"""Aşama 7 — Hız sınırlandırma (IOG-05), dışa aktarma API (IG-01), CBS cilası ve CI testleri."""

from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Generator
from pathlib import Path
from urllib.parse import urlencode

import pytest
from flask import Flask
from werkzeug.security import generate_password_hash

from app.config import PROJECT_ROOT
from app.db import get_db
from app.rate_limit import reset_rate_limiter


@pytest.fixture()
def stage7_users(app: Flask) -> Generator[dict[str, object], None, None]:
    """Aşama 7 testleri için yalıtılmış öğrenci, yönetici ve karışık bildirimler kurar."""
    created_issue_ids: list[int] = []
    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM campuses WHERE code = 'sau_esentepe'")
            campus_id = int(cur.fetchone()["id"])

            cur.execute(
                """
                SELECT
                    id,
                    ST_X(ST_PointOnSurface(geom)) AS lon,
                    ST_Y(ST_PointOnSurface(geom)) AS lat
                FROM campus_buildings
                WHERE name IS NOT NULL
                ORDER BY id
                LIMIT 1
                """
            )
            building = cur.fetchone()
            lon = float(building["lon"])
            lat = float(building["lat"])
            building_id = int(building["id"])

            cur.execute("SELECT id FROM issue_categories WHERE code = 'lighting'")
            cat_id = int(cur.fetchone()["id"])

            cur.execute(
                """
                INSERT INTO users (campus_id, full_name, email, password_hash, role, is_active)
                VALUES
                    (%s, 'Stage7 Öğrenci', 's7_student@example.invalid', %s, 'student', TRUE),
                    (%s, 'Stage7 Yönetici', 's7_admin@example.invalid', %s, 'admin', TRUE)
                ON CONFLICT (email) DO UPDATE SET
                    role = EXCLUDED.role,
                    password_hash = EXCLUDED.password_hash,
                    is_active = TRUE
                RETURNING id, email
                """,
                (
                    campus_id,
                    generate_password_hash("StudentPass123", method="scrypt"),
                    campus_id,
                    generate_password_hash("AdminPass123!", method="scrypt"),
                ),
            )
            users_map = {r["email"]: int(r["id"]) for r in cur.fetchall()}

            for title, is_synth in (
                ("=SUM(A1:A2) Formül Test Başlığı", False),
                ("Sentetik Dışa Aktarma Testi", True),
            ):
                cur.execute(
                    """
                    INSERT INTO issues (
                        campus_id, user_id, category_id, building_id,
                        title, description, status, is_synthetic, geom
                    )
                    VALUES (
                        %s, %s, %s, %s, %s,
                        'Aşama 7 dışa aktarma ve hız sınırlandırma testi açıklaması.',
                        'open', %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326)
                    )
                    RETURNING id
                    """,
                    (
                        campus_id,
                        users_map["s7_student@example.invalid"],
                        cat_id,
                        building_id,
                        title,
                        is_synth,
                        lon,
                        lat,
                    ),
                )
                created_issue_ids.append(int(cur.fetchone()["id"]))
            conn.commit()

    yield {
        "lon": lon,
        "lat": lat,
        "issue_ids": created_issue_ids,
    }

    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute("DELETE FROM issues WHERE id = ANY(%s)", (created_issue_ids,))
            cur.execute(
                "DELETE FROM users WHERE email IN ("
                "'s7_student@example.invalid', "
                "'s7_admin@example.invalid', "
                "'s7_rate_reg_1@example.invalid', "
                "'s7_rate_reg_2@example.invalid', "
                "'s7_rate_reg_3@example.invalid'"
                ")"
            )
            conn.commit()


def test_rate_limiting_auth_and_issue_create(app: Flask, stage7_users: dict[str, object]) -> None:
    """IOG-05: Giriş, kayıt ve bildirim oluşturma uç noktalarında hız sınırlandırma 429 dönmeli."""
    reset_rate_limiter()
    app.config["RATE_LIMIT_ENABLED"] = True
    app.config["RATE_LIMIT_AUTH_MAX"] = 2
    app.config["RATE_LIMIT_AUTH_WINDOW"] = 60
    app.config["RATE_LIMIT_ISSUE_MAX"] = 2
    app.config["RATE_LIMIT_ISSUE_WINDOW"] = 60

    try:
        # 1) /api/auth/login sınırı (IP bazlı)
        c_login = app.test_client()
        for _ in range(2):
            r = c_login.post(
                "/api/auth/login",
                json={"email": "s7_student@example.invalid", "password": "wrong"},
                headers={"X-Forwarded-For": "198.51.100.10"},
            )
            assert r.status_code == 401

        r_blocked = c_login.post(
            "/api/auth/login",
            json={"email": "s7_student@example.invalid", "password": "wrong"},
            headers={"X-Forwarded-For": "198.51.100.10"},
        )
        assert r_blocked.status_code == 429
        assert int(r_blocked.headers.get("Retry-After", "0")) >= 1
        assert "Çok fazla istek" in r_blocked.get_json()["error"]

        # 2) /api/auth/register sınırı
        c_reg = app.test_client()
        for idx in (1, 2):
            r = c_reg.post(
                "/api/auth/register",
                json={
                    "full_name": f"Rate User {idx}",
                    "email": f"s7_rate_reg_{idx}@example.invalid",
                    "password": "Password123",
                },
                headers={"X-Forwarded-For": "198.51.100.20"},
            )
            assert r.status_code == 201

        r_reg_blocked = c_reg.post(
            "/api/auth/register",
            json={
                "full_name": "Rate User 3",
                "email": "s7_rate_reg_3@example.invalid",
                "password": "Password123",
            },
            headers={"X-Forwarded-For": "198.51.100.20"},
        )
        assert r_reg_blocked.status_code == 429

        # 3) /api/issues POST sınırı (kullanıcı bazlı)
        c_stu = app.test_client()
        login_res = c_stu.post(
            "/api/auth/login",
            json={"email": "s7_student@example.invalid", "password": "StudentPass123"},
            headers={"X-Forwarded-For": "198.51.100.30"},
        )
        assert login_res.status_code == 200
        csrf = login_res.get_json()["csrf_token"]

        created_extra: list[int] = []
        try:
            for idx in (1, 2):
                res = c_stu.post(
                    "/api/issues",
                    json={
                        "title": f"Hız sınırı testi bildirimi {idx}",
                        "description": "Hız sınırlandırma kontrolü için test açıklaması.",
                        "category_code": "lighting",
                        "lon": stage7_users["lon"],
                        "lat": stage7_users["lat"],
                    },
                    headers={"X-CSRF-Token": csrf},
                )
                assert res.status_code == 201
                created_extra.append(int(res.get_json()["issue"]["id"]))

            res_blocked = c_stu.post(
                "/api/issues",
                json={
                    "title": "Üçüncü bildirim engellenmeli",
                    "description": "Hız sınırlandırma kontrolü için üçüncü deneme.",
                    "category_code": "lighting",
                    "lon": stage7_users["lon"],
                    "lat": stage7_users["lat"],
                },
                headers={"X-CSRF-Token": csrf},
            )
            assert res_blocked.status_code == 429
            assert int(res_blocked.headers.get("Retry-After", "0")) >= 1
        finally:
            if created_extra:
                with app.app_context():
                    conn = get_db()
                    with conn.cursor() as cur:
                        cur.execute("DELETE FROM issues WHERE id = ANY(%s)", (created_extra,))
                        conn.commit()
    finally:
        app.config["RATE_LIMIT_ENABLED"] = False
        reset_rate_limiter()


def test_admin_issues_export_csv_and_geojson(app: Flask, stage7_users: dict[str, object]) -> None:
    """IG-01: /api/admin/issues/export RBAC, CSV BOM/formül koruması ve GeoJSON döndürmeli."""
    del stage7_users

    anon = app.test_client()
    assert anon.get("/api/admin/issues/export?format=csv").status_code == 401

    stu = app.test_client()
    assert (
        stu.post(
            "/api/auth/login",
            json={"email": "s7_student@example.invalid", "password": "StudentPass123"},
        ).status_code
        == 200
    )
    assert stu.get("/api/admin/issues/export?format=csv").status_code == 403

    adm = app.test_client()
    assert (
        adm.post(
            "/api/auth/login",
            json={"email": "s7_admin@example.invalid", "password": "AdminPass123!"},
        ).status_code
        == 200
    )

    assert adm.get("/api/admin/issues/export?format=xlsx").status_code == 400

    # CSV (yalnızca gerçek kayıtlar) + UTF-8 BOM + formül enjeksiyon koruması
    csv_resp = adm.get("/api/admin/issues/export?format=csv&include_synthetic=false")
    assert csv_resp.status_code == 200
    assert csv_resp.content_type.startswith("text/csv")
    assert "attachment;" in csv_resp.headers.get("Content-Disposition", "")
    assert csv_resp.data.startswith(b"\xef\xbb\xbf")
    csv_text = csv_resp.data.decode("utf-8-sig")
    assert "'=SUM(A1:A2) Formül Test Başlığı" in csv_text
    assert "Sentetik Dışa Aktarma Testi" not in csv_text

    # GeoJSON (gerçek + sentetik)
    gj_resp = adm.get("/api/admin/issues/export?format=geojson&include_synthetic=true")
    assert gj_resp.status_code == 200
    assert "geo+json" in gj_resp.content_type
    gj = gj_resp.get_json()
    assert gj["type"] == "FeatureCollection"
    assert gj["scope"] == "real_and_synthetic"
    assert gj["count"] >= 2
    titles = {f["properties"]["title"] for f in gj["features"]}
    assert "=SUM(A1:A2) Formül Test Başlığı" in titles
    assert "Sentetik Dışa Aktarma Testi" in titles
    for feat in gj["features"]:
        assert feat["geometry"]["type"] == "Point"
        lon, lat = feat["geometry"]["coordinates"]
        assert 30.0 < lon < 31.0 and 40.0 < lat < 41.0


def test_live_wms_get_feature_info_buildings(app: Flask) -> None:
    """Canlı GeoServer üzerinde campus_buildings WMS GetFeatureInfo JSON yanıtı doğrulanır."""
    if os.getenv("KAMPUS360_SKIP_LIVE_GEOSERVER") == "1":
        pytest.skip("CI ortamında harici GeoServer süreci çalıştırılmıyor.")

    c = app.test_client()
    qs = urlencode(
        {
            "SERVICE": "WMS",
            "VERSION": "1.3.0",
            "REQUEST": "GetFeatureInfo",
            "LAYERS": "kampus360:campus_buildings",
            "QUERY_LAYERS": "kampus360:campus_buildings",
            "INFO_FORMAT": "application/json",
            "FEATURE_COUNT": "1",
            "CRS": "EPSG:4326",
            "BBOX": "40.734,30.320,40.750,30.343",
            "WIDTH": "512",
            "HEIGHT": "512",
            "I": "256",
            "J": "256",
        }
    )
    resp = c.get(f"/api/geoserver/wms?{qs}")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["type"] == "FeatureCollection"


def test_operational_scripts_and_ci_workflow() -> None:
    """Aşama 7 operasyon betikleri (LF, +x, bash -n) ve CI iş akışı geçerli olmalıdır."""
    scripts_dir = Path(PROJECT_ROOT) / "scripts"
    for name in ("start_all.sh", "stop_all.sh", "check_status.sh"):
        p = scripts_dir / name
        assert p.is_file(), f"Eksik betik: {p}"
        raw = p.read_bytes()
        assert b"\r\n" not in raw, f"CRLF satır sonu bulundu: {p}"
        assert os.access(p, os.X_OK), f"Çalıştırma izni (+x) eksik: {p}"

    for sh_file in sorted(scripts_dir.glob("*.sh")):
        proc = subprocess.run(["bash", "-n", str(sh_file)], capture_output=True, text=True)
        assert proc.returncode == 0, f"bash -n hatası ({sh_file.name}): {proc.stderr}"

    ci_path = Path(PROJECT_ROOT) / ".github" / "workflows" / "ci.yml"
    assert ci_path.is_file()
    ci_text = ci_path.read_text(encoding="utf-8")
    for token in (
        "jobs:",
        "test-and-lint:",
        "postgis/postgis:16-3.4",
        "ruff check .",
        "bash -n scripts/*.sh",
        "KAMPUS360_SKIP_LIVE_GEOSERVER",
    ):
        assert token in ci_text


def test_stage7_frontend_cbs_enhancements_markup_and_js(app: Flask, stage7_users: dict) -> None:
    """WMS GetFeatureInfo, opaklık kaydırıcısı ve dışa aktarma UI öğeleri mevcut olmalıdır."""
    del stage7_users
    adm = app.test_client()
    assert (
        adm.post(
            "/api/auth/login",
            json={"email": "s7_admin@example.invalid", "password": "AdminPass123!"},
        ).status_code
        == 200
    )

    map_html = adm.get("/harita").get_data(as_text=True)
    assert 'id="map-building-info"' in map_html

    adm_issues_html = adm.get("/yonetim/bildirimler").get_data(as_text=True)
    assert 'id="adm-export-csv"' in adm_issues_html
    assert 'id="adm-export-geojson"' in adm_issues_html

    adm_analysis_html = adm.get("/yonetim/analiz").get_data(as_text=True)
    assert 'id="analysis-export-geojson"' in adm_analysis_html

    sprite_text = (
        Path(PROJECT_ROOT) / "frontend" / "assets" / "icons" / "sprite.svg"
    ).read_text(encoding="utf-8")
    assert 'id="icon-download"' in sprite_text

    js_root = Path(PROJECT_ROOT) / "frontend" / "assets" / "js"
    assert "fetchWmsBuildingFeatureInfo" in (js_root / "map" / "geoserver-layers.js").read_text(
        encoding="utf-8"
    )
    assert "setLayerOpacity" in (js_root / "map" / "campus-map.js").read_text(encoding="utf-8")
    assert "layer-opacity-slider" in (js_root / "map" / "layer-panel.js").read_text(
        encoding="utf-8"
    )
    assert "buildExportFeatureCollection" in (js_root / "pages" / "admin-analysis.js").read_text(
        encoding="utf-8"
    )
    assert "/api/admin/issues/export" in (js_root / "pages" / "admin-issues.js").read_text(
        encoding="utf-8"
    )
    assert not re.search(r"localStorage|sessionStorage|\.innerHTML", sprite_text)
