"""Aşama 6.5.1 — R-08 sentetik veri tutarlılığı, CBS kenar/mesafe ve yönetici analiz API testleri.

Tüm testler yalnızca izole `kampus360_test` veritabanında çalışır, bilinen koordinat ve
değerlerle gerçek/sentetik kayıtların sayısal sonuçlarını bağımsız olarak doğrular ve
test sonunda oluşturduğu kayıtları temizler.
"""

from __future__ import annotations

import os
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import pytest
from flask import Flask
from werkzeug.security import generate_password_hash

from app.db import get_db


def _translate_32636(cur, lon: float, lat: float, dx_m: float, dy_m: float) -> tuple[float, float]:
    cur.execute(
        """
        SELECT
            ST_X(p) AS lon,
            ST_Y(p) AS lat
        FROM (
            SELECT ST_Transform(
                ST_Translate(
                    ST_Transform(ST_SetSRID(ST_MakePoint(%s, %s), 4326), 32636),
                    %s, %s
                ),
                4326
            ) AS p
        ) q
        """,
        (lon, lat, dx_m, dy_m),
    )
    row = cur.fetchone()
    return float(row["lon"]), float(row["lat"])


@pytest.fixture()
def r08_controlled_dataset(app: Flask) -> Generator[dict[str, object], None, None]:
    """R-08 doğrulaması için kontrollü gerçek ve sentetik veri kümesi kurar ve temizler."""
    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM campuses WHERE code = 'sau_esentepe'")
            campus_id = int(cur.fetchone()["id"])

            cur.execute(
                """
                SELECT
                    id,
                    name,
                    ST_X(ST_PointOnSurface(geom)) AS lon,
                    ST_Y(ST_PointOnSurface(geom)) AS lat
                FROM campus_buildings
                WHERE campus_id = %s AND name IS NOT NULL AND TRIM(name) <> ''
                ORDER BY id ASC
                LIMIT 2
                """,
                (campus_id,),
            )
            buildings = cur.fetchall()
            assert len(buildings) == 2
            b1, b2 = buildings[0], buildings[1]

            cur.execute("SELECT id, code, priority_weight FROM issue_categories")
            cats = {
                r["code"]: {"id": int(r["id"]), "weight": int(r["priority_weight"])}
                for r in cur.fetchall()
            }

            pw_stu = generate_password_hash("StudentPass123", method="scrypt")
            pw_adm = generate_password_hash("AdminPass123!", method="scrypt")
            cur.execute(
                """
                INSERT INTO users (campus_id, full_name, email, password_hash, role, is_active)
                VALUES
                    (%s, 'R08 Öğrenci 1', 'r08_stu1@example.invalid', %s, 'student', TRUE),
                    (%s, 'R08 Öğrenci 2', 'r08_stu2@example.invalid', %s, 'student', TRUE),
                    (%s, 'R08 Öğrenci 3', 'r08_stu3@example.invalid', %s, 'student', TRUE),
                    (%s, 'R08 Yönetici', 'r08_adm@example.invalid', %s, 'admin', TRUE)
                RETURNING id, email
                """,
                (campus_id, pw_stu, campus_id, pw_stu, campus_id, pw_stu, campus_id, pw_adm),
            )
            users = {r["email"]: int(r["id"]) for r in cur.fetchall()}

            now = datetime.now(UTC)

            def _add_issue(
                *,
                uid: int,
                cat_code: str,
                bid: int | None,
                lon: float,
                lat: float,
                status: str,
                is_synthetic: bool,
                days_ago: int,
                title: str,
            ) -> int:
                ts = now - timedelta(days=days_ago)
                cur.execute(
                    """
                    INSERT INTO issues (
                        campus_id, user_id, category_id, building_id,
                        title, description, status, is_synthetic, geom, created_at, updated_at
                    )
                    VALUES (
                        %s, %s, %s, %s, %s, 'R-08 kontrollü test açıklaması.',
                        %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326), %s, %s
                    )
                    RETURNING id
                    """,
                    (
                        campus_id,
                        uid,
                        cats[cat_code]["id"],
                        bid,
                        title,
                        status,
                        is_synthetic,
                        lon,
                        lat,
                        ts,
                        ts,
                    ),
                )
                return int(cur.fetchone()["id"])

            b1_lon, b1_lat = float(b1["lon"]), float(b1["lat"])
            pt_12m = _translate_32636(cur, b1_lon, b1_lat, 12.0, 0.0)
            pt_29m = _translate_32636(cur, b1_lon, b1_lat, 29.5, 0.0)
            pt_34m = _translate_32636(cur, b1_lon, b1_lat, -34.0, 0.0)
            pt_10m_n = _translate_32636(cur, b1_lon, b1_lat, 0.0, 10.0)
            pt_8m_w = _translate_32636(cur, b1_lon, b1_lat, -8.0, 0.0)
            pt_6m_s = _translate_32636(cur, b1_lon, b1_lat, 0.0, -6.0)

            u1 = users["r08_stu1@example.invalid"]
            u2 = users["r08_stu2@example.invalid"]
            u3 = users["r08_stu3@example.invalid"]

            # b1 binasında 2 GERÇEK kayıt (lighting -> gerçek baskın kategori = lighting)
            # real_1: open, 10 gün açık, 2 destek
            real_1 = _add_issue(
                uid=u1,
                cat_code="lighting",
                bid=int(b1["id"]),
                lon=b1_lon,
                lat=b1_lat,
                status="open",
                is_synthetic=False,
                days_ago=10,
                title="R08 Gerçek Aydınlatma Merkez",
            )
            # real_2: planned, ~12 m yakında, aynı kategori (lighting)
            real_2 = _add_issue(
                uid=u2,
                cat_code="lighting",
                bid=int(b1["id"]),
                lon=pt_12m[0],
                lat=pt_12m[1],
                status="planned",
                is_synthetic=False,
                days_ago=5,
                title="R08 Gerçek Aydınlatma 12m",
            )

            # b1 binasında 3 SENTETİK sidewalk_road kaydı (sentetik açıkta baskın = sidewalk_road)
            synth_1 = _add_issue(
                uid=u1,
                cat_code="sidewalk_road",
                bid=int(b1["id"]),
                lon=pt_10m_n[0],
                lat=pt_10m_n[1],
                status="open",
                is_synthetic=True,
                days_ago=3,
                title="R08 Sentetik Kaldırım 1",
            )
            synth_2 = _add_issue(
                uid=u2,
                cat_code="sidewalk_road",
                bid=int(b1["id"]),
                lon=pt_8m_w[0],
                lat=pt_8m_w[1],
                status="in_review",
                is_synthetic=True,
                days_ago=2,
                title="R08 Sentetik Kaldırım 2",
            )
            synth_3 = _add_issue(
                uid=u3,
                cat_code="sidewalk_road",
                bid=int(b1["id"]),
                lon=pt_6m_s[0],
                lat=pt_6m_s[1],
                status="resolved",
                is_synthetic=True,
                days_ago=1,
                title="R08 Sentetik Kaldırım Çözüldü",
            )

            # b1 yakınında (bid=None) aynı kategoride (lighting) sentetik aktif kayıt (~29.5 m)
            # 30 m sınır içi testi + sentetik komşuluk izolasyonu!
            synth_near_lighting = _add_issue(
                uid=u1,
                cat_code="lighting",
                bid=None,
                lon=pt_29m[0],
                lat=pt_29m[1],
                status="open",
                is_synthetic=True,
                days_ago=4,
                title="R08 Sentetik Aydınlatma 29.5m",
            )

            # 30 m DIŞI gerçek lighting (~34 m) -> nearby_open_count'a girmemeli!
            real_far_lighting = _add_issue(
                uid=u3,
                cat_code="lighting",
                bid=int(b2["id"]),
                lon=pt_34m[0],
                lat=pt_34m[1],
                status="open",
                is_synthetic=False,
                days_ago=1,
                title="R08 Gerçek Aydınlatma 34m Dışı",
            )

            # Farklı kategori gerçek kayıt (internet_wifi, 0 m) -> lighting komşuluğuna girmemeli
            real_diff_cat = _add_issue(
                uid=u2,
                cat_code="internet_wifi",
                bid=None,
                lon=b1_lon,
                lat=b1_lat,
                status="open",
                is_synthetic=False,
                days_ago=1,
                title="R08 Gerçek Farklı Kategori",
            )

            # Çözülen ve reddedilen gerçek lighting kayıtları (5 m) -> aktif komşuluğa ve
            # öncelik/tampon görünümlerine GİRMEMELİ
            real_resolved = _add_issue(
                uid=u1,
                cat_code="lighting",
                bid=None,
                lon=pt_12m[0],
                lat=pt_12m[1],
                status="resolved",
                is_synthetic=False,
                days_ago=7,
                title="R08 Gerçek Çözülmüş Aydınlatma",
            )
            real_rejected = _add_issue(
                uid=u2,
                cat_code="lighting",
                bid=None,
                lon=pt_12m[0],
                lat=pt_12m[1],
                status="rejected",
                is_synthetic=False,
                days_ago=7,
                title="R08 Gerçek Reddedilmiş Aydınlatma",
            )

            # Destekler: real_1 -> 2 gerçek destek; synth_1 -> 3 sentetik destek
            for suid in (u1, u2):
                cur.execute(
                    "INSERT INTO issue_supports (issue_id, user_id) VALUES (%s, %s)",
                    (real_1, suid),
                )
            for suid in (u1, u2, u3):
                cur.execute(
                    "INSERT INTO issue_supports (issue_id, user_id) VALUES (%s, %s)",
                    (synth_1, suid),
                )

            conn.commit()

    all_issue_ids = [
        real_1,
        real_2,
        synth_1,
        synth_2,
        synth_3,
        synth_near_lighting,
        real_far_lighting,
        real_diff_cat,
        real_resolved,
        real_rejected,
    ]
    yield {
        "campus_id": campus_id,
        "b1": b1,
        "b2": b2,
        "cats": cats,
        "users": users,
        "real_1": real_1,
        "real_2": real_2,
        "synth_1": synth_1,
        "synth_2": synth_2,
        "synth_3": synth_3,
        "synth_near_lighting": synth_near_lighting,
        "real_far_lighting": real_far_lighting,
        "real_diff_cat": real_diff_cat,
        "real_resolved": real_resolved,
        "real_rejected": real_rejected,
        "all_issue_ids": all_issue_ids,
    }

    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute("DELETE FROM issues WHERE id = ANY(%s)", (all_issue_ids,))
            cur.execute("DELETE FROM users WHERE email LIKE 'r08_%@example.invalid'")
            conn.commit()


def _login_client(app: Flask, email: str, password: str):
    c = app.test_client()
    r = c.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200
    return c


def test_r08_building_stats_grid_priority_buffers_and_view_parity(
    app: Flask, r08_controlled_dataset: dict[str, object]
) -> None:
    """Dört PostGIS analiz fonksiyonu ve VIEW'ı gerçek/sentetik kapsamlarında doğrulanır."""
    ds = r08_controlled_dataset
    b1_id = int(ds["b1"]["id"])
    real_1 = int(ds["real_1"])
    real_2 = int(ds["real_2"])
    real_resolved = int(ds["real_resolved"])
    real_rejected = int(ds["real_rejected"])
    synth_near = int(ds["synth_near_lighting"])

    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            # 1) Bina istatistikleri: b1'de 2 gerçek (lighting, 2 destek) + 3 sentetik
            #    (sidewalk_road, 3 destek, 1 resolved) -> FALSE: 2/2/0/2/lighting;
            #    TRUE: 5/4/1/5/sidewalk_road
            cur.execute(
                "SELECT * FROM fn_building_issue_stats(FALSE) WHERE building_id = %s",
                (b1_id,),
            )
            b_real = cur.fetchone()
            assert b_real["total_issue_count"] == 2
            assert b_real["open_issue_count"] == 2
            assert b_real["resolved_issue_count"] == 0
            assert b_real["total_support_count"] == 2
            assert b_real["dominant_category_code"] == "lighting"

            cur.execute(
                "SELECT * FROM fn_building_issue_stats(TRUE) WHERE building_id = %s",
                (b1_id,),
            )
            b_all = cur.fetchone()
            assert b_all["total_issue_count"] == 5
            assert b_all["open_issue_count"] == 4
            assert b_all["resolved_issue_count"] == 1
            assert b_all["total_support_count"] == 5
            assert b_all["dominant_category_code"] == "sidewalk_road"

            # Bildirimi olmayan binalar sıfır değerlerle korunmalı
            cur.execute(
                "SELECT COUNT(*) AS zero_cnt FROM fn_building_issue_stats(FALSE) "
                "WHERE total_issue_count = 0"
            )
            assert int(cur.fetchone()["zero_cnt"]) > 150

            # 2) Öncelik skoru: real_1 (lighting w=5 -> 75, 2 destek -> 6, ~10 gün -> ~10)
            #    FALSE: yalnızca real_2 (12 m) nearby -> nearby_open_count = 1 (score +8)
            #    (34 m dışı, farklı kategori, çözülen, reddedilen ve 29.5 m sentetik hariç!)
            cur.execute(
                "SELECT * FROM fn_issue_priority(FALSE) WHERE issue_id = %s",
                (real_1,),
            )
            p_real = cur.fetchone()
            assert p_real is not None
            assert p_real["nearby_open_count"] == 1
            assert float(p_real["category_score"]) == 75.0
            assert float(p_real["support_score"]) == 6.0
            assert float(p_real["nearby_repeat_score"]) == 8.0
            assert 9.9 <= float(p_real["age_score"]) <= 10.2
            expected_real_score = round(
                75.0 + 6.0 + 8.0 + float(p_real["age_score"]),
                2,
            )
            assert float(p_real["priority_score"]) == expected_real_score
            assert p_real["priority_level"] == "medium"

            # TRUE: synth_near_lighting (29.5 m) eklenir -> nearby_open_count = 2 (+8 artış!)
            cur.execute(
                "SELECT * FROM fn_issue_priority(TRUE) WHERE issue_id = %s",
                (real_1,),
            )
            p_all = cur.fetchone()
            assert p_all["nearby_open_count"] == 2
            assert float(p_all["nearby_repeat_score"]) == 16.0
            assert round(float(p_all["priority_score"]) - float(p_real["priority_score"]), 2) == 8.0

            # Çözülen ve reddedilen kayıtlar aktif öncelik listesinde asla olmamalı
            cur.execute(
                "SELECT issue_id FROM fn_issue_priority(TRUE) WHERE issue_id = ANY(%s)",
                ([real_resolved, real_rejected],),
            )
            assert cur.fetchall() == []

            # 3) 30 m tampon cluster_size (merkez dahil):
            #    FALSE: real_1 için {real_1, real_2} -> cluster_size = 2
            #    TRUE:  real_1 için {real_1, real_2, synth_near_lighting} -> cluster_size = 3
            cur.execute(
                "SELECT cluster_size FROM fn_issue_buffers_30m(FALSE) WHERE issue_id = %s",
                (real_1,),
            )
            assert cur.fetchone()["cluster_size"] == 2
            cur.execute(
                "SELECT cluster_size FROM fn_issue_buffers_30m(TRUE) WHERE issue_id = %s",
                (real_1,),
            )
            assert cur.fetchone()["cluster_size"] == 3
            cur.execute(
                "SELECT issue_id FROM fn_issue_buffers_30m(FALSE) WHERE issue_id = %s",
                (synth_near,),
            )
            assert cur.fetchone() is None

            # 4) 100 m yoğunluk ızgarası toplamı: tüm kampüs içi kayıtlar tam 1 kez sayılmalı
            #    6 gerçek (4 aktif, 2 kapalı), 4 sentetik (3 aktif, 1 kapalı) = 10 toplam
            cur.execute(
                """
                SELECT
                    SUM(total_issue_count) AS tot,
                    SUM(open_issue_count) AS opn
                FROM fn_issue_density_grid(FALSE)
                """
            )
            g_real = cur.fetchone()
            assert int(g_real["tot"]) == 6
            assert int(g_real["opn"]) == 4

            cur.execute(
                """
                SELECT
                    SUM(total_issue_count) AS tot,
                    SUM(open_issue_count) AS opn
                FROM fn_issue_density_grid(TRUE)
                """
            )
            g_all = cur.fetchone()
            assert int(g_all["tot"]) == 10
            assert int(g_all["opn"]) == 7

            # 5) 4 SQL VIEW ile fn_*(FALSE) birebir eşit olmalıdır
            for vw_name, fn_name in (
                ("vw_building_issue_stats", "fn_building_issue_stats(FALSE)"),
                ("vw_issue_density_grid", "fn_issue_density_grid(FALSE)"),
                ("vw_issue_priority", "fn_issue_priority(FALSE)"),
                ("vw_issue_buffers_30m", "fn_issue_buffers_30m(FALSE)"),
            ):
                cur.execute(
                    f"""
                    SELECT COUNT(*) AS diff_cnt FROM (
                        (SELECT * FROM {vw_name} EXCEPT SELECT * FROM {fn_name})
                        UNION ALL
                        (SELECT * FROM {fn_name} EXCEPT SELECT * FROM {vw_name})
                    ) d
                    """
                )
                assert int(cur.fetchone()["diff_cnt"]) == 0, f"VIEW/FN farkı: {vw_name}"

            # 6) Benzer çiftlerde A-B / B-A tekrarı olmamalı
            cur.execute("SELECT issue_id_1, issue_id_2 FROM vw_nearby_similar_pairs")
            pairs = [(int(r["issue_id_1"]), int(r["issue_id_2"])) for r in cur.fetchall()]
            assert len(pairs) == len(set(pairs))
            for a, b in pairs:
                assert a < b
            assert (min(real_1, real_2), max(real_1, real_2)) in pairs


def test_density_grid_edge_and_corner_points_never_double_counted(app: Flask) -> None:
    """100 m ızgara kenarı ve köşesine tam düşen noktalar deterministik olarak tek kez sayılır."""
    created_ids: list[int] = []
    with app.app_context():
        conn = get_db()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM campuses WHERE code = 'sau_esentepe'")
                campus_id = int(cur.fetchone()["id"])
                cur.execute("SELECT id FROM issue_categories ORDER BY id ASC LIMIT 1")
                cat_id = int(cur.fetchone()["id"])
                cur.execute(
                    """
                    INSERT INTO users (campus_id, full_name, email, password_hash, role, is_active)
                    VALUES (%s, 'Grid Test', 'r08_grid@example.invalid', %s, 'student', TRUE)
                    RETURNING id
                    """,
                    (campus_id, generate_password_hash("GridPass123!", method="scrypt")),
                )
                uid = int(cur.fetchone()["id"])

                # Kampüs sınırı içinde 4 komşu hücrenin kesiştiği gerçek bir 100 m köşe noktası
                # ve 2 hücrenin kesiştiği bir kenar noktası üret (EPSG:32636 tam 100 katları)
                cur.execute(
                    """
                    WITH c AS (
                        SELECT ST_Transform(boundary_geom, 32636) AS b32636
                        FROM campuses WHERE id = %s
                    ),
                    center_utm AS (
                        SELECT
                            ROUND(ST_X(ST_PointOnSurface(b32636)) / 100.0) * 100.0 AS gx,
                            ROUND(ST_Y(ST_PointOnSurface(b32636)) / 100.0) * 100.0 AS gy
                        FROM c
                    )
                    SELECT
                        ST_X(ST_Transform(ST_SetSRID(ST_MakePoint(gx, gy), 32636), 4326)) AS c_lon,
                        ST_Y(ST_Transform(ST_SetSRID(ST_MakePoint(gx, gy), 32636), 4326)) AS c_lat,
                        ST_X(ST_Transform(ST_SetSRID(ST_MakePoint(gx, gy + 50.0), 32636), 4326))
                            AS e_lon,
                        ST_Y(ST_Transform(ST_SetSRID(ST_MakePoint(gx, gy + 50.0), 32636), 4326))
                            AS e_lat
                    FROM center_utm
                    """,
                    (campus_id,),
                )
                pts = cur.fetchone()

                for title, lon, lat in (
                    ("Izgara 4-Hücre Köşe Testi", pts["c_lon"], pts["c_lat"]),
                    ("Izgara 2-Hücre Kenar Testi", pts["e_lon"], pts["e_lat"]),
                ):
                    cur.execute(
                        """
                        INSERT INTO issues (
                            campus_id, user_id, category_id, title, description,
                            status, is_synthetic, geom
                        )
                        VALUES (
                            %s, %s, %s, %s, 'Kenar ve köşe tekil atama testi.',
                            'open', FALSE, ST_SetSRID(ST_MakePoint(%s, %s), 4326)
                        )
                        RETURNING id
                        """,
                        (campus_id, uid, cat_id, title, lon, lat),
                    )
                    created_ids.append(int(cur.fetchone()["id"]))
                conn.commit()

                cur.execute(
                    """
                    SELECT
                        SUM(total_issue_count) AS tot,
                        SUM(open_issue_count) AS opn
                    FROM fn_issue_density_grid(FALSE)
                    """
                )
                res = cur.fetchone()
                # 2 nokta asla 4+2=6 olarak değil, tam olarak 2 olarak sayılmalıdır!
                assert int(res["tot"]) == 2
                assert int(res["opn"]) == 2
        finally:
            with conn.cursor() as cur:
                if created_ids:
                    cur.execute("DELETE FROM issues WHERE id = ANY(%s)", (created_ids,))
                cur.execute("DELETE FROM users WHERE email = 'r08_grid@example.invalid'")
                conn.commit()


def test_admin_analysis_apis_rbac_contracts_and_issues_priority_parity(
    app: Flask, r08_controlled_dataset: dict[str, object]
) -> None:
    """Yeni analiz API'leri, RBAC, GeoJSON geometrileri ve /issues sort=priority tutarlılığı."""
    ds = r08_controlled_dataset
    b1 = ds["b1"]
    real_1 = int(ds["real_1"])

    anon = app.test_client()
    student = _login_client(app, "r08_stu1@example.invalid", "StudentPass123")
    admin = _login_client(app, "r08_adm@example.invalid", "AdminPass123!")

    endpoints = (
        "/api/admin/analysis/points",
        "/api/admin/analysis/density-grid",
        "/api/admin/analysis/building-stats",
        "/api/admin/analysis/buffers",
        "/api/admin/priority",
        "/api/admin/clusters",
        f"/api/admin/buffer-analysis?lon={b1['lon']}&lat={b1['lat']}&radius_m=30",
    )
    for ep in endpoints:
        assert anon.get(ep).status_code == 401, f"Anonim 401 bekleniyordu: {ep}"
        assert student.get(ep).status_code == 403, f"Öğrenci 403 bekleniyordu: {ep}"

    # Geçersiz parametre doğrulamaları -> 400
    assert admin.get("/api/admin/analysis/points?status=invalid").status_code == 400
    assert admin.get("/api/admin/analysis/points?building_id=abc").status_code == 400
    assert (
        admin.get("/api/admin/analysis/points?date_from=2026-09-10&date_to=2026-09-01").status_code
        == 400
    )
    assert admin.get("/api/admin/analysis/buffers?min_cluster_size=0").status_code == 400
    assert (
        admin.get("/api/admin/buffer-analysis?lon=30.33&lat=40.74&radius_m=999").status_code == 400
    )

    # 1) /api/admin/analysis/points (Gerçek vs Tümü + aktif filtresi + truncation meta)
    pts_real = admin.get("/api/admin/analysis/points").get_json()
    assert pts_real["type"] == "FeatureCollection"
    assert pts_real["crs"] == "EPSG:4326"
    assert pts_real["includes_synthetic"] is False
    assert pts_real["scope"] == "real_only"
    assert pts_real["total_count"] == 6
    assert pts_real["returned_count"] == 6
    assert pts_real["truncated"] is False
    assert all(f["geometry"]["type"] == "Point" for f in pts_real["features"])

    pts_all = admin.get(
        "/api/admin/analysis/points?include_synthetic=true&status=active"
    ).get_json()
    assert pts_all["includes_synthetic"] is True
    assert pts_all["scope"] == "real_and_synthetic"
    assert pts_all["total_count"] == 7

    # 2) /api/admin/analysis/building-stats
    bs_real = admin.get("/api/admin/analysis/building-stats").get_json()
    assert bs_real["type"] == "FeatureCollection"
    assert bs_real["summary"]["total_buildings"] >= 180
    b1_feat_real = next(f for f in bs_real["features"] if f["id"] == int(b1["id"]))
    assert b1_feat_real["geometry"]["type"] == "MultiPolygon"
    assert b1_feat_real["properties"]["total_issue_count"] == 2
    assert b1_feat_real["properties"]["dominant_category_code"] == "lighting"

    bs_all = admin.get("/api/admin/analysis/building-stats?include_synthetic=true").get_json()
    b1_feat_all = next(f for f in bs_all["features"] if f["id"] == int(b1["id"]))
    assert b1_feat_all["properties"]["total_issue_count"] == 5
    assert b1_feat_all["properties"]["dominant_category_code"] == "sidewalk_road"

    # 3) /api/admin/analysis/density-grid
    dg_real = admin.get("/api/admin/analysis/density-grid").get_json()
    assert dg_real["type"] == "FeatureCollection"
    assert dg_real["cell_size_m"] == 100.0
    assert dg_real["metric_srid"] == 32636
    assert dg_real["summary"]["total_issues_in_grid"] == 6
    assert dg_real["summary"]["open_issues_in_grid"] == 4

    dg_all = admin.get(
        "/api/admin/analysis/density-grid?include_synthetic=true&only_non_empty=true"
    ).get_json()
    assert dg_all["summary"]["total_issues_in_grid"] == 10
    assert dg_all["count"] == dg_all["summary"]["non_empty_cells"]

    # 4) /api/admin/analysis/buffers
    buf_real = admin.get("/api/admin/analysis/buffers").get_json()
    assert buf_real["type"] == "FeatureCollection"
    assert buf_real["cluster_size_includes_self"] is True
    r1_buf_real = next(f for f in buf_real["features"] if f["id"] == real_1)
    assert r1_buf_real["geometry"]["type"] == "Polygon"
    assert r1_buf_real["properties"]["cluster_size"] == 2
    assert 2750.0 <= r1_buf_real["properties"]["area_m2"] <= 2900.0

    buf_all = admin.get("/api/admin/analysis/buffers?include_synthetic=true").get_json()
    r1_buf_all = next(f for f in buf_all["features"] if f["id"] == real_1)
    assert r1_buf_all["properties"]["cluster_size"] == 3

    # 5) /api/admin/clusters LineString GeoJSON + gerçek vs sentetik ayrımı
    cl_real = admin.get("/api/admin/clusters").get_json()
    assert cl_real["count"] == 1
    pair = cl_real["pairs"][0]
    assert pair["geometry"]["type"] == "LineString"
    assert len(pair["geometry"]["coordinates"]) == 2
    assert "location_1" in pair and "location_2" in pair

    cl_all = admin.get("/api/admin/clusters?include_synthetic=true").get_json()
    assert cl_all["count"] >= 2

    # 6) /api/admin/buffer-analysis buffer_geometry + alan + kapsam ayrımı
    ba_real = admin.get(
        f"/api/admin/buffer-analysis?lon={b1['lon']}&lat={b1['lat']}&radius_m=30"
    ).get_json()
    assert ba_real["in_campus"] is True
    assert ba_real["buffer_geometry"]["type"] == "Polygon"
    assert 2750.0 <= ba_real["area_m2"] <= 2900.0
    assert all(not it["is_synthetic"] for it in ba_real["issues"])
    assert all("location" in it for it in ba_real["issues"])

    ba_all = admin.get(
        f"/api/admin/buffer-analysis?lon={b1['lon']}&lat={b1['lat']}"
        "&radius_m=30&include_synthetic=true"
    ).get_json()
    assert ba_all["count"] > ba_real["count"]

    # 7) /api/admin/issues?sort=priority ile /api/admin/priority aynı kapsamda birebir eşleşmeli
    for flag in ("false", "true"):
        prio_items = admin.get(f"/api/admin/priority?include_synthetic={flag}").get_json()["items"]
        prio_map = {int(it["issue_id"]): float(it["priority_score"]) for it in prio_items}

        adm_issues = admin.get(
            f"/api/admin/issues?sort=priority&include_synthetic={flag}&limit=250"
        ).get_json()["issues"]
        active_adm = [it for it in adm_issues if it["status"] in ("open", "in_review", "planned")]
        assert len(active_adm) == len(prio_items)
        for it in active_adm:
            assert float(it["priority_score"]) == prio_map[int(it["id"])]
        # Sıralama azalan priority_score düzeninde olmalı
        scores = [float(it["priority_score"]) for it in active_adm]
        assert scores == sorted(scores, reverse=True)


def test_zero_records_scenario_and_function_least_privilege_and_geoserver_live(app: Flask) -> None:
    """Sıfır kayıt senaryosu, yeni fonksiyon yetkileri ve canlı GeoServer katmanları doğrulanır."""
    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            # 1) Yeni analiz fonksiyonlarında PUBLIC ve kampus360_geoserver EXECUTE=FALSE
            for fn_sig in (
                "fn_building_issue_stats(boolean)",
                "fn_issue_density_grid(boolean)",
                "fn_issue_priority(boolean)",
                "fn_issue_buffers_30m(boolean)",
            ):
                cur.execute(
                    "SELECT has_function_privilege('public', %s, 'EXECUTE') AS allowed",
                    (fn_sig,),
                )
                assert cur.fetchone()["allowed"] is False, f"PUBLIC EXECUTE açık: {fn_sig}"

                cur.execute(
                    "SELECT has_function_privilege('kampus360_geoserver', %s, 'EXECUTE') AS ok",
                    (fn_sig,),
                )
                assert cur.fetchone()["ok"] is False, f"GeoServer EXECUTE açık: {fn_sig}"

            # 2) Test DB boşken (0 bildirim) geçici admin ile tüm analiz API'leri 200 dönmeli
            cur.execute("SELECT COUNT(*) AS cnt FROM issues")
            assert int(cur.fetchone()["cnt"]) == 0

            cur.execute("SELECT id FROM campuses WHERE code = 'sau_esentepe'")
            campus_id = int(cur.fetchone()["id"])
            cur.execute(
                """
                INSERT INTO users (campus_id, full_name, email, password_hash, role, is_active)
                VALUES (%s, 'Zero Admin', 'r08_zero_adm@example.invalid', %s, 'admin', TRUE)
                """,
                (campus_id, generate_password_hash("AdminPass123!", method="scrypt")),
            )
            conn.commit()

    try:
        adm = _login_client(app, "r08_zero_adm@example.invalid", "AdminPass123!")
        assert adm.get("/api/admin/analysis/points").get_json()["total_count"] == 0
        assert adm.get("/api/admin/analysis/buffers").get_json()["count"] == 0
        assert adm.get("/api/admin/priority").get_json()["count"] == 0
        assert adm.get("/api/admin/clusters").get_json()["count"] == 0

        dg0 = adm.get("/api/admin/analysis/density-grid").get_json()
        assert dg0["total_cells"] > 50
        assert dg0["summary"]["total_issues_in_grid"] == 0

        bs0 = adm.get("/api/admin/analysis/building-stats").get_json()
        assert bs0["total_buildings"] >= 180
        assert bs0["summary"]["total_issues"] == 0

        # 3) Canlı GeoServer 4 analiz katmanı WMS GetMap + WFS GetFeature kontrolü
        if os.getenv("KAMPUS360_SKIP_LIVE_GEOSERVER") != "1":
            for layer in (
                "vw_building_issue_stats",
                "vw_issue_density_grid",
                "vw_issue_priority",
                "vw_issue_buffers_30m",
            ):
                wfs_qs = urlencode(
                    {
                        "service": "WFS",
                        "version": "1.0.0",
                        "request": "GetFeature",
                        "typeName": f"kampus360:{layer}",
                        "outputFormat": "application/json",
                    }
                )
                wfs_r = adm.get(f"/api/geoserver/wfs?{wfs_qs}")
                assert wfs_r.status_code == 200, f"WFS başarısız: {layer}"
                assert wfs_r.get_json()["type"] == "FeatureCollection"

                wms_qs = urlencode(
                    {
                        "SERVICE": "WMS",
                        "VERSION": "1.1.1",
                        "REQUEST": "GetMap",
                        "LAYERS": f"kampus360:{layer}",
                        "BBOX": "30.320,40.734,30.343,40.750",
                        "WIDTH": "256",
                        "HEIGHT": "256",
                        "SRS": "EPSG:4326",
                        "FORMAT": "image/png",
                        "TRANSPARENT": "true",
                    }
                )
                wms_r = adm.get(f"/api/geoserver/wms?{wms_qs}")
                assert wms_r.status_code == 200, f"WMS başarısız: {layer}"
                assert wms_r.data[:8] == b"\x89PNG\r\n\x1a\n"
    finally:
        with app.app_context():
            conn = get_db()
            with conn.cursor() as cur:
                cur.execute("DELETE FROM users WHERE email = 'r08_zero_adm@example.invalid'")
                conn.commit()


def test_migration_005_registered_and_idempotent_reapply_in_rollback(app: Flask) -> None:
    """005 migration kayıtlı olmalı ve mevcut şema üzerinde tekrar uygulanabilmelidir."""
    from pathlib import Path

    from app.config import PROJECT_ROOT

    mig_path = (
        Path(PROJECT_ROOT) / "db" / "migrations" / "005_r08_scoped_spatial_analysis.sql"
    )
    assert mig_path.is_file()
    sql_text = mig_path.read_text(encoding="utf-8")

    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute("SELECT version FROM schema_migrations ORDER BY version")
            versions = [r["version"] for r in cur.fetchall()]
            assert "005_r08_scoped_spatial_analysis" in versions
            assert len(versions) >= 5

            # Yükseltme / tekrarlı çalıştırma doğrulaması (ROLLBACK ile yan etkisiz)
            cur.execute("SAVEPOINT test_reapply_005")
            cur.execute(sql_text)
            cur.execute("ROLLBACK TO SAVEPOINT test_reapply_005")
            cur.execute("RELEASE SAVEPOINT test_reapply_005")


def test_views_and_parametric_functions_schema_and_result_parity_regression(
    app: Flask, r08_controlled_dataset: dict[str, object]
) -> None:
    """4 analiz VIEW'ı ile fn_*(FALSE) hem sütun şemasında hem sonuç kümesinde birebir eşleşir.

    Kalıcı regresyon koruması: VIEW ve parametrik fonksiyon ayrı SQL gövdeleri taşıdığından
    ileride tek taraflı yapılacak herhangi bir değişiklik bu test tarafından yakalanır.
    """
    del r08_controlled_dataset
    pairs = (
        ("vw_building_issue_stats", "fn_building_issue_stats(FALSE)"),
        ("vw_issue_density_grid", "fn_issue_density_grid(FALSE)"),
        ("vw_issue_priority", "fn_issue_priority(FALSE)"),
        ("vw_issue_buffers_30m", "fn_issue_buffers_30m(FALSE)"),
    )
    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            for vw_name, fn_call in pairs:
                # 1) Sütun adları ve sırası birebir aynı olmalıdır
                cur.execute(f"SELECT * FROM {vw_name} LIMIT 0")
                vw_cols = [desc.name for desc in cur.description]
                cur.execute(f"SELECT * FROM {fn_call} LIMIT 0")
                fn_cols = [desc.name for desc in cur.description]
                assert vw_cols == fn_cols, (
                    f"Sütun uyuşmazlığı ({vw_name} vs {fn_call}): {vw_cols} != {fn_cols}"
                )

                # 2) Geometri SRID'i ve geçerliliği her iki tarafta korunmalıdır
                cur.execute(
                    f"""
                    SELECT
                        COUNT(*) AS cnt,
                        COUNT(*) FILTER (WHERE ST_SRID(geom) <> 4326 OR NOT ST_IsValid(geom))
                            AS bad_geom
                    FROM {vw_name}
                    """
                )
                vw_meta = cur.fetchone()
                assert int(vw_meta["bad_geom"]) == 0, f"Geçersiz VIEW geometrisi: {vw_name}"

                # 3) Simetrik EXCEPT farkı tam 0 satır olmalıdır
                cur.execute(
                    f"""
                    SELECT COUNT(*) AS diff_cnt FROM (
                        (SELECT * FROM {vw_name} EXCEPT SELECT * FROM {fn_call})
                        UNION ALL
                        (SELECT * FROM {fn_call} EXCEPT SELECT * FROM {vw_name})
                    ) diff
                    """
                )
                assert int(cur.fetchone()["diff_cnt"]) == 0, (
                    f"VIEW/fonksiyon sonuç farkı tespit edildi: {vw_name} vs {fn_call}"
                )
