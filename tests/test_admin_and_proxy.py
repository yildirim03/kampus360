"""Aşama 5 — Yönetici RBAC, sentetik veri ayrımı, karar destek API ve GeoServer proxy testleri."""

from __future__ import annotations

import os
import urllib.error
from collections.abc import Generator

import pytest
from flask import Flask
from werkzeug.security import generate_password_hash

from app.db import get_db


@pytest.fixture()
def admin_and_mixed_issues(app: Flask) -> Generator[dict[str, object], None, None]:
    """Test DB'de 1 öğrenci, 1 yönetici, 1 gerçek bildirim ve 2 yakın sentetik bildirim kurar."""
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
                ORDER BY id ASC
                LIMIT 1
                """
            )
            b1 = cur.fetchone()
            cur.execute(
                """
                SELECT ST_X(p) AS lon, ST_Y(p) AS lat
                FROM (
                    SELECT ST_Transform(
                        ST_Translate(
                            ST_Transform(ST_SetSRID(ST_MakePoint(%s, %s), 4326), 32636),
                            10.0, 0.0
                        ),
                        4326
                    ) AS p
                ) q
                """,
                (b1["lon"], b1["lat"]),
            )
            near_pt = cur.fetchone()

            cur.execute("SELECT id, code FROM issue_categories")
            cats = {r["code"]: int(r["id"]) for r in cur.fetchall()}

            pw_student = generate_password_hash("StudentPass123", method="scrypt")
            pw_admin = generate_password_hash("AdminPass123!", method="scrypt")

            cur.execute(
                """
                INSERT INTO users (campus_id, full_name, email, password_hash, role, is_active)
                VALUES (%s, 'Test Öğrenci', 'adm_test_student@example.invalid', %s, 'student', TRUE)
                RETURNING id
                """,
                (campus_id, pw_student),
            )
            student_id = int(cur.fetchone()["id"])

            cur.execute(
                """
                INSERT INTO users (campus_id, full_name, email, password_hash, role, is_active)
                VALUES (%s, 'Test Yönetici', 'adm_test_admin@example.invalid', %s, 'admin', TRUE)
                RETURNING id
                """,
                (campus_id, pw_admin),
            )
            admin_id = int(cur.fetchone()["id"])

            # 1 gerçek (is_synthetic=FALSE) bildirim
            cur.execute(
                """
                INSERT INTO issues (
                    campus_id, user_id, category_id, building_id,
                    title, description, status, is_synthetic, geom
                )
                VALUES (
                    %s, %s, %s, %s,
                    'Gerçek test bildirimi', 'Gerçek kullanıcı kaydını temsil eden test.',
                    'open', FALSE, ST_SetSRID(ST_MakePoint(%s, %s), 4326)
                )
                RETURNING id
                """,
                (campus_id, student_id, cats["lighting"], b1["id"], b1["lon"], b1["lat"]),
            )
            real_issue_id = int(cur.fetchone()["id"])

            # 2 yakın sentetik (is_synthetic=TRUE) bildirim (10m aralıklı)
            syn_ids: list[int] = []
            for idx, (lon, lat) in enumerate(
                [(b1["lon"], b1["lat"]), (near_pt["lon"], near_pt["lat"])], start=1
            ):
                cur.execute(
                    """
                    INSERT INTO issues (
                        campus_id, user_id, category_id, building_id,
                        title, description, status, is_synthetic, geom
                    )
                    VALUES (
                        %s, %s, %s, %s,
                        %s, 'Sentetik test verisi.',
                        'open', TRUE, ST_SetSRID(ST_MakePoint(%s, %s), 4326)
                    )
                    RETURNING id
                    """,
                    (
                        campus_id,
                        student_id,
                        cats["accessibility"],
                        b1["id"],
                        f"[SENTETİK TEST] Erişilebilirlik {idx}",
                        lon,
                        lat,
                    ),
                )
                syn_ids.append(int(cur.fetchone()["id"]))

            conn.commit()

    yield {
        "b1": b1,
        "real_issue_id": real_issue_id,
        "syn_ids": syn_ids,
        "student_id": student_id,
        "admin_id": admin_id,
    }

    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM issues WHERE user_id IN "
                "(SELECT id FROM users WHERE email LIKE 'adm_test_%@example.invalid')"
            )
            cur.execute("DELETE FROM users WHERE email LIKE 'adm_test_%@example.invalid'")
            conn.commit()


def test_admin_rbac_and_status_history(
    app: Flask, admin_and_mixed_issues: dict[str, object]
) -> None:
    """Anonim 401, öğrenci 403 almalı; yönetici durum güncelleyip tarihçe yazabilmelidir."""
    real_issue_id = admin_and_mixed_issues["real_issue_id"]

    admin_eps = (
        "/api/admin/stats",
        "/api/admin/priority",
        "/api/admin/clusters",
        "/api/admin/issues",
    )
    # 1. Anonim erişim -> 401
    anon = app.test_client()
    for ep in admin_eps:
        assert anon.get(ep).status_code == 401

    # 2. Öğrenci erişimi -> 403
    student = app.test_client()
    s_login = student.post(
        "/api/auth/login",
        json={"email": "adm_test_student@example.invalid", "password": "StudentPass123"},
    )
    assert s_login.status_code == 200
    s_csrf = s_login.get_json()["csrf_token"]
    for ep in admin_eps:
        assert student.get(ep).status_code == 403
    assert (
        student.patch(
            f"/api/admin/issues/{real_issue_id}/status",
            headers={"X-CSRF-Token": s_csrf},
            json={"status": "resolved"},
        ).status_code
        == 403
    )

    # 3. Yönetici CSRF olmadan -> 403; CSRF ile -> 200 + durum geçmişi kaydı
    admin = app.test_client()
    a_login = admin.post(
        "/api/auth/login",
        json={"email": "adm_test_admin@example.invalid", "password": "AdminPass123!"},
    )
    assert a_login.status_code == 200
    a_csrf = a_login.get_json()["csrf_token"]

    assert (
        admin.patch(
            f"/api/admin/issues/{real_issue_id}/status",
            json={"status": "in_review", "note": "CSRF yok"},
        ).status_code
        == 403
    )

    upd = admin.patch(
        f"/api/admin/issues/{real_issue_id}/status",
        headers={"X-CSRF-Token": a_csrf},
        json={"status": "in_review", "note": "Teknik inceleme başlatıldı."},
    )
    assert upd.status_code == 200
    upd_data = upd.get_json()
    assert upd_data["old_status"] == "open"
    assert upd_data["new_status"] == "in_review"

    detail = admin.get(f"/api/issues/{real_issue_id}").get_json()["issue"]
    assert detail["status"] == "in_review"
    assert any(
        h["new_status"] == "in_review" and h["changed_by_role"] == "admin"
        for h in detail["status_history"]
    )


def test_admin_decision_support_excludes_synthetic_by_default(
    app: Flask, admin_and_mixed_issues: dict[str, object]
) -> None:
    """Sentetik bildirimler varsayılan olarak gerçek istatistiklere dahil edilmemelidir."""
    b1 = admin_and_mixed_issues["b1"]
    admin = app.test_client()
    admin.post(
        "/api/auth/login",
        json={"email": "adm_test_admin@example.invalid", "password": "AdminPass123!"},
    )

    # 1. İstatistikler (varsayılan: sentetik hariç)
    st_default = admin.get("/api/admin/stats").get_json()
    assert st_default["includes_synthetic"] is False
    assert st_default["official_university_evaluation"] is False
    assert st_default["summary"]["total"] == 1
    assert st_default["synthetic_total_in_db"] == 2

    # İstatistikler (?include_synthetic=true)
    st_all = admin.get("/api/admin/stats?include_synthetic=true").get_json()
    assert st_all["includes_synthetic"] is True
    assert st_all["summary"]["total"] == 3

    # 2. Öncelik sıralaması (vw_issue_priority)
    pr_default = admin.get("/api/admin/priority").get_json()
    assert pr_default["count"] == 1
    assert all(item["is_synthetic"] is False for item in pr_default["items"])

    pr_all = admin.get("/api/admin/priority?include_synthetic=true").get_json()
    assert pr_all["count"] == 3

    # 3. Yakın benzer kümeler (vw_nearby_similar_pairs)
    cl_default = admin.get("/api/admin/clusters").get_json()
    assert cl_default["count"] == 0

    cl_all = admin.get("/api/admin/clusters?include_synthetic=true").get_json()
    assert cl_all["count"] == 1
    assert cl_all["pairs"][0]["has_synthetic"] is True

    # 4. Tampon bölge analizi (fn_issues_within_buffer)
    buf_default = admin.get(
        f"/api/admin/buffer-analysis?lon={b1['lon']}&lat={b1['lat']}&radius_m=50"
    ).get_json()
    assert buf_default["count"] == 1

    buf_all = admin.get(
        f"/api/admin/buffer-analysis?lon={b1['lon']}&lat={b1['lat']}&radius_m=50&include_synthetic=true"
    ).get_json()
    assert buf_all["count"] == 3


def test_geoserver_proxy_whitelist_cql_readonly_and_live(app: Flask, monkeypatch) -> None:
    """GeoServer proxy yalnızca izinli katmanları, güvenli CQL'i ve GET'i geçirmelidir."""
    client = app.test_client()

    # 1. İzin listesi dışı katmanlar -> 403
    assert (
        client.get(
            "/api/geoserver/wms?request=GetMap&layers=topp:states&bbox=0,0,1,1&width=10&height=10"
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/api/geoserver/wfs?request=GetFeature&typeName=kampus360:users&outputFormat=application/json"
        ).status_code
        == 403
    )

    # 2. Yazma girişimleri (POST veya Transaction) -> 405 / 403
    assert client.post("/api/geoserver/wfs", data="<wfs:Transaction/>").status_code == 405
    assert (
        client.get(
            "/api/geoserver/wfs?request=Transaction&typeName=kampus360:vw_issues_public"
        ).status_code
        == 403
    )

    # 3. Güvensiz CQL_FILTER -> 400
    assert (
        client.get(
            "/api/geoserver/wfs?request=GetFeature&typeName=vw_issues_public"
            "&CQL_FILTER=status='open';DROP TABLE users"
        ).status_code
        == 400
    )

    # 4. Canlı yerel GeoServer üzerinden WMS PNG ve WFS GeoJSON doğrulaması
    if os.getenv("KAMPUS360_SKIP_LIVE_GEOSERVER") != "1":
        wms_res = client.get(
            "/api/geoserver/wms?version=1.1.1&request=GetMap"
            "&layers=vw_campus_boundary,vw_issues_public"
            "&bbox=30.320,40.734,30.343,40.750&width=256&height=256"
            "&srs=EPSG:4326&format=image/png"
        )
        assert wms_res.status_code == 200
        assert "image/png" in wms_res.content_type
        assert wms_res.data.startswith(b"\x89PNG\r\n\x1a\n")

        wfs_res = client.get(
            "/api/geoserver/wfs?version=1.0.0&request=GetFeature&typeName=vw_issues_public"
            "&outputFormat=application/json&CQL_FILTER=status='open'"
        )
        assert wfs_res.status_code == 200
        gj = wfs_res.get_json()
        assert gj["type"] == "FeatureCollection"
        assert isinstance(gj["features"], list)
        for feat in gj["features"]:
            assert feat["properties"]["status"] == "open"
            assert "email" not in feat["properties"]
            assert "photo_path" not in feat["properties"]

    # 5. GeoServer erişilemezse zarif 502 JSON dönmeli
    def _fail_urlopen(*_args, **_kwargs):
        raise urllib.error.URLError("connection refused")

    monkeypatch.setattr("app.routes.geoserver_proxy.urllib.request.urlopen", _fail_urlopen)
    down_res = client.get(
        "/api/geoserver/wfs?request=GetFeature&typeName=vw_issues_public&outputFormat=application/json"
    )
    assert down_res.status_code == 502
    assert "error" in down_res.get_json()


def test_stage64_r09_pagination_total_count_sorting_and_status_propagation(
    app: Flask, admin_and_mixed_issues: dict[str, object]
) -> None:
    """R-09 total_count/sayfalama, yönetici sıralama/filtre ve öğrenciye durum yansıması."""
    del admin_and_mixed_issues
    student_client = app.test_client()
    s_login = student_client.post(
        "/api/auth/login",
        json={"email": "adm_test_student@example.invalid", "password": "StudentPass123"},
    )
    assert s_login.status_code == 200
    student_csrf = s_login.get_json()["csrf_token"]

    admin_client = app.test_client()
    a_login = admin_client.post(
        "/api/auth/login",
        json={"email": "adm_test_admin@example.invalid", "password": "AdminPass123!"},
    )
    assert a_login.status_code == 200
    admin_csrf = a_login.get_json()["csrf_token"]

    anon_client = app.test_client()

    cfg = student_client.get("/api/campus/config").get_json()
    center_lon, center_lat = cfg["campus"]["center"]
    cat_a = cfg["categories"][0]["code"]
    cat_b = cfg["categories"][1]["code"]

    created_ids: list[int] = []
    try:
        # 3 gerçek bildirim oluştur
        for idx in range(3):
            res = student_client.post(
                "/api/issues",
                json={
                    "category_code": cat_a if idx < 2 else cat_b,
                    "title": f"R09 test bildirimi #{idx + 1}",
                    "description": f"Sayfalama ve toplam sayı doğrulama kaydı #{idx + 1}.",
                    "lon": center_lon + idx * 0.00012,
                    "lat": center_lat + idx * 0.00005,
                },
                headers={"X-CSRF-Token": student_csrf},
            )
            assert res.status_code == 201
            created_ids.append(int(res.get_json()["issue"]["id"]))

        # 1) /api/issues R-09 total_count ve sayfalama tutarlılığı
        p1 = student_client.get("/api/issues?limit=2&offset=0")
        assert p1.status_code == 200
        d1 = p1.get_json()
        assert d1["count"] == 2
        assert d1["total_count"] >= 3

        p_empty = student_client.get(f"/api/issues?limit=2&offset={d1['total_count'] + 50}")
        assert p_empty.status_code == 200
        d_empty = p_empty.get_json()
        assert d_empty["count"] == 0
        assert d_empty["total_count"] == d1["total_count"]

        p_cat = student_client.get(f"/api/issues?category_code={cat_b}&limit=1&offset=0")
        assert p_cat.status_code == 200
        assert p_cat.get_json()["total_count"] >= 1
        assert p_cat.get_json()["count"] == 1

        # 2) /api/admin/issues doğrulamaları, deterministik sort ve sayfalama
        assert admin_client.get("/api/admin/issues?limit=0").status_code == 400
        assert admin_client.get("/api/admin/issues?limit=251").status_code == 400
        assert admin_client.get("/api/admin/issues?offset=-1").status_code == 400
        assert admin_client.get("/api/admin/issues?sort=invalid").status_code == 400
        assert (
            admin_client.get(
                "/api/admin/issues?date_from=2026-06-10&date_to=2026-06-01"
            ).status_code
            == 400
        )

        adm_new = admin_client.get("/api/admin/issues?sort=newest&limit=2&offset=0")
        assert adm_new.status_code == 200
        dn = adm_new.get_json()
        assert dn["count"] == 2
        assert dn["total_count"] == d1["total_count"]
        assert dn["sort"] == "newest"
        assert dn["issues"][0]["id"] > dn["issues"][1]["id"]

        adm_old = admin_client.get("/api/admin/issues?sort=oldest&limit=2&offset=0")
        assert adm_old.status_code == 200
        do = adm_old.get_json()
        assert do["issues"][0]["id"] < do["issues"][1]["id"]

        # 3) Sentetik kayıt aç/kapa tutarlılığı (istatistik + liste + öğrenci izolasyonu)
        stats_real = admin_client.get("/api/admin/stats?include_synthetic=false").get_json()
        stats_all = admin_client.get("/api/admin/stats?include_synthetic=true").get_json()
        list_real = admin_client.get("/api/admin/issues?include_synthetic=false&limit=1").get_json()
        list_all = admin_client.get("/api/admin/issues?include_synthetic=true&limit=1").get_json()
        assert stats_real["summary"]["total"] == list_real["total_count"]
        assert stats_all["summary"]["total"] == list_all["total_count"]
        assert stats_all["summary"]["total"] >= stats_real["summary"]["total"]
        # Öğrenci varsayılanı yalnız gerçek kayıtları görür
        stu_default = student_client.get("/api/issues?limit=1").get_json()
        assert stu_default["includes_synthetic"] is False
        assert stu_default["total_count"] == list_real["total_count"]

        # 4) Durum güncelleme RBAC + 1000 karakter sınırı + öğrenciye yansıma
        target_id = created_ids[-1]
        assert (
            anon_client.patch(
                f"/api/admin/issues/{target_id}/status",
                json={"status": "in_review", "note": "Anonim deneme"},
            ).status_code
            == 401
        )
        assert (
            student_client.patch(
                f"/api/admin/issues/{target_id}/status",
                json={"status": "in_review", "note": "Öğrenci denemesi"},
                headers={"X-CSRF-Token": student_csrf},
            ).status_code
            == 403
        )
        assert (
            admin_client.patch(
                f"/api/admin/issues/{target_id}/status",
                json={"status": "in_review", "note": "CSRF eksik"},
            ).status_code
            == 403
        )
        assert (
            admin_client.patch(
                f"/api/admin/issues/{target_id}/status",
                json={"status": "in_review", "note": "x" * 1001},
                headers={"X-CSRF-Token": admin_csrf},
            ).status_code
            == 400
        )

        exact_note = "Yönetici saha incelemesi planlandı. " + ("A" * 900)
        ok_patch = admin_client.patch(
            f"/api/admin/issues/{target_id}/status",
            json={"status": "planned", "note": exact_note},
            headers={"X-CSRF-Token": admin_csrf},
        )
        assert ok_patch.status_code == 200
        assert ok_patch.get_json()["new_status"] == "planned"

        # Öğrenci detay görünümünde yeni durum ve anonimleştirilmiş yönetici notu görünmeli
        stu_detail = student_client.get(f"/api/issues/{target_id}")
        assert stu_detail.status_code == 200
        issue_json = stu_detail.get_json()["issue"]
        assert issue_json["status"] == "planned"
        last_step = issue_json["status_history"][-1]
        assert last_step["new_status"] == "planned"
        assert last_step["note"] == exact_note
        assert last_step["changed_by_role"] == "admin"
        assert "email" not in last_step
        assert "changed_by_name" not in last_step

        # /api/admin/stats planlandı sayacı artmış olmalı
        stats_after = admin_client.get("/api/admin/stats?include_synthetic=false").get_json()
        assert stats_after["summary"]["planned_count"] >= 1
    finally:
        if created_ids:
            with app.app_context():
                conn = get_db()
                with conn.cursor() as cur:
                    cur.execute("DELETE FROM issues WHERE id = ANY(%s)", (created_ids,))
                    conn.commit()
