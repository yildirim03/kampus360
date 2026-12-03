"""Aşama 4 — PostGIS mekânsal analiz fonksiyonları ve SQL VIEW doğrulama testleri.

Tüm testler yalnızca `kampus360_test` veritabanında, açıkça `is_synthetic = TRUE`
işaretli geçici test bildirimleriyle çalışır ve test sonunda oluşturduğu kayıtları temizler.
"""

from __future__ import annotations

from collections.abc import Generator
from datetime import UTC, datetime, timedelta

import pytest
from flask import Flask
from werkzeug.security import generate_password_hash

from app.db import get_db

FORBIDDEN_PUBLIC_VIEW_COLUMNS = {
    "user_id",
    "email",
    "full_name",
    "password_hash",
    "photo_path",
    "title",
    "description",
}

PUBLIC_VIEWS = (
    "vw_issues_public",
    "vw_building_issue_stats",
    "vw_issue_priority",
    "vw_issue_buffers_30m",
    "vw_issue_density_grid",
    "vw_nearby_similar_pairs",
)


@pytest.fixture()
def synthetic_spatial_dataset(app: Flask) -> Generator[dict[str, object], None, None]:
    """Gerçek kampüs bina geometrilerine dayalı sentetik test bildirimleri kurar ve temizler."""
    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM campuses WHERE code = 'sau_esentepe'")
            campus_id = int(cur.fetchone()["id"])

            # Gerçek adı bilinen iki farklı kampüs binasını ve iç noktalarını al
            cur.execute(
                """
                SELECT
                    id,
                    name,
                    ST_X(ST_PointOnSurface(geom)) AS lon,
                    ST_Y(ST_PointOnSurface(geom)) AS lat
                FROM campus_buildings
                WHERE campus_id = %s AND name IS NOT NULL
                ORDER BY id ASC
                LIMIT 2
                """,
                (campus_id,),
            )
            buildings = cur.fetchall()
            assert len(buildings) == 2
            b1, b2 = buildings[0], buildings[1]

            # b1 merkezinden gerçek metrik 12 metre doğuda bir ikinci nokta (EPSG:32636 ile)
            cur.execute(
                """
                WITH p1 AS (
                    SELECT ST_SetSRID(ST_MakePoint(%s, %s), 4326) AS g
                ),
                p2 AS (
                    SELECT ST_Transform(
                        ST_Translate(ST_Transform(g, 32636), 12.0, 0.0),
                        4326
                    ) AS g
                    FROM p1
                )
                SELECT ST_X(g) AS lon, ST_Y(g) AS lat FROM p2
                """,
                (b1["lon"], b1["lat"]),
            )
            near_pt = cur.fetchone()

            # Kategorileri al
            cur.execute("SELECT id, code FROM issue_categories")
            cats = {r["code"]: int(r["id"]) for r in cur.fetchall()}

            # Sentetik test kullanıcıları (yalnız test DB)
            pw_hash = generate_password_hash("SyntheticTestOnly!123")
            user_ids: list[int] = []
            for idx in range(1, 5):
                cur.execute(
                    """
                    INSERT INTO users (campus_id, full_name, email, password_hash, role, is_active)
                    VALUES (%s, %s, %s, %s, 'student', FALSE)
                    RETURNING id
                    """,
                    (
                        campus_id,
                        f"Sentetik Test Kullanıcı {idx}",
                        f"sentetik_spatial_{idx}@example.invalid",
                        pw_hash,
                    ),
                )
                user_ids.append(int(cur.fetchone()["id"]))

            now = datetime.now(UTC)

            def _insert_issue(
                *,
                uid: int,
                cat_code: str,
                bid: int | None,
                lon: float,
                lat: float,
                status: str = "open",
                days_ago: int = 0,
                label: str,
            ) -> int:
                created_at = now - timedelta(days=days_ago)
                cur.execute(
                    """
                    INSERT INTO issues (
                        campus_id, user_id, category_id, building_id,
                        title, description, status, is_synthetic, geom, created_at, updated_at
                    )
                    VALUES (
                        %s, %s, %s, %s, %s, %s, %s, TRUE,
                        ST_SetSRID(ST_MakePoint(%s, %s), 4326), %s, %s
                    )
                    RETURNING id
                    """,
                    (
                        campus_id,
                        uid,
                        cats[cat_code],
                        bid,
                        f"[SENTETİK TEST] {label}",
                        "Otomatik mekânsal analiz doğrulaması için sentetik test kaydı.",
                        status,
                        lon,
                        lat,
                        created_at,
                        created_at,
                    ),
                )
                return int(cur.fetchone()["id"])

            # 1) Yüksek öncelikli lighting bildirimi (b1, 20 gün açık, 3 destek, 1 yakın -> 112)
            issue_high = _insert_issue(
                uid=user_ids[0],
                cat_code="lighting",
                bid=b1["id"],
                lon=b1["lon"],
                lat=b1["lat"],
                status="open",
                days_ago=20,
                label="Aydınlatma 1",
            )
            # 2) Aynı kategoride 12m yakında 2. açık lighting bildirimi
            issue_near = _insert_issue(
                uid=user_ids[1],
                cat_code="lighting",
                bid=b1["id"],
                lon=near_pt["lon"],
                lat=near_pt["lat"],
                status="open",
                days_ago=2,
                label="Aydınlatma 2 (12m yakın)",
            )
            # 3) Farklı kategoride b1 yakınında düşük öncelikli (other) bildirim
            issue_low = _insert_issue(
                uid=user_ids[2],
                cat_code="other",
                bid=b2["id"],
                lon=b2["lon"],
                lat=b2["lat"],
                status="open",
                days_ago=0,
                label="Diğer düşük öncelik",
            )
            # 4) Çözülmüş bildirim (b1 üzerinde — öncelik görünümünde olmamalı)
            issue_resolved = _insert_issue(
                uid=user_ids[3],
                cat_code="lighting",
                bid=b1["id"],
                lon=b1["lon"],
                lat=b1["lat"],
                status="resolved",
                days_ago=5,
                label="Çözülmüş aydınlatma",
            )

            # issue_high için 3 destek ekle
            for sup_uid in user_ids[:3]:
                cur.execute(
                    "INSERT INTO issue_supports (issue_id, user_id) VALUES (%s, %s)",
                    (issue_high, sup_uid),
                )
            conn.commit()

        yield {
            "campus_id": campus_id,
            "b1": b1,
            "b2": b2,
            "near_pt": near_pt,
            "cats": cats,
            "issue_high": issue_high,
            "issue_near": issue_near,
            "issue_low": issue_low,
            "issue_resolved": issue_resolved,
        }

        # Temizlik (yalnız test DB'deki bu sentetik kayıtlar)
        with conn.cursor() as cur:
            cur.execute("DELETE FROM issues WHERE is_synthetic = TRUE")
            cur.execute("DELETE FROM users WHERE email LIKE 'sentetik_spatial_%@example.invalid'")
            conn.commit()


def test_point_in_campus_check(app: Flask) -> None:
    """Kampüs içindeki nokta True, dışındaki (Adapazarı merkezi) nokta False dönmelidir."""
    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    id,
                    ST_X(center_geom) AS lon,
                    ST_Y(center_geom) AS lat
                FROM campuses
                WHERE code = 'sau_esentepe'
                """
            )
            c = cur.fetchone()

            cur.execute(
                "SELECT fn_is_point_in_campus(%s, %s, %s) AS inside",
                (c["id"], c["lon"], c["lat"]),
            )
            assert cur.fetchone()["inside"] is True

            # Kampüs dışında bir nokta (Sakarya / Adapazarı merkezi civarı)
            cur.execute(
                "SELECT fn_is_point_in_campus(%s, %s, %s) AS inside",
                (c["id"], 30.4000, 40.7750),
            )
            assert cur.fetchone()["inside"] is False


def test_nearest_building_inside_and_nearby(
    app: Flask, synthetic_spatial_dataset: dict[str, object]
) -> None:
    """Bina içindeki nokta 'inside' (0m), yakındaki nokta <=50m mesafeyle eşleşmelidir."""
    campus_id = synthetic_spatial_dataset["campus_id"]
    b1 = synthetic_spatial_dataset["b1"]

    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM fn_find_nearest_building(%s, %s, %s, 50.0)",
                (campus_id, b1["lon"], b1["lat"]),
            )
            inside = cur.fetchone()
            assert inside is not None
            assert inside["building_id"] == b1["id"]
            assert inside["match_type"] == "inside"
            assert float(inside["distance_m"]) == 0.0

            # Bina dış kenarından yaklaşık 20 m uzakta bir test noktası üret
            cur.execute(
                """
                WITH b AS (
                    SELECT geom FROM campus_buildings WHERE id = %s
                ),
                ext_pt AS (
                    SELECT ST_Transform(
                        ST_PointOnSurface(
                            ST_Difference(
                                ST_Buffer(ST_Transform(geom, 32636), 25.0),
                                ST_Buffer(ST_Transform(geom, 32636), 15.0)
                            )
                        ),
                        4326
                    ) AS pt
                    FROM b
                )
                SELECT ST_X(pt) AS lon, ST_Y(pt) AS lat FROM ext_pt
                """,
                (b1["id"],),
            )
            outside_pt = cur.fetchone()
            cur.execute(
                "SELECT * FROM fn_find_nearest_building(%s, %s, %s, 50.0)",
                (campus_id, outside_pt["lon"], outside_pt["lat"]),
            )
            nearby = cur.fetchone()
            assert nearby is not None
            assert 0.0 <= float(nearby["distance_m"]) <= 50.0


def test_nearby_similar_issues_and_pairs(
    app: Flask, synthetic_spatial_dataset: dict[str, object]
) -> None:
    """30m içindeki aynı kategorili açık sorunlar tespit edilmeli, çözülenler hariç kalmalıdır."""
    campus_id = synthetic_spatial_dataset["campus_id"]
    b1 = synthetic_spatial_dataset["b1"]
    cats = synthetic_spatial_dataset["cats"]
    issue_high = synthetic_spatial_dataset["issue_high"]
    issue_near = synthetic_spatial_dataset["issue_near"]
    issue_resolved = synthetic_spatial_dataset["issue_resolved"]

    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM fn_find_nearby_similar_issues(%s, %s, %s, %s, 30.0)",
                (campus_id, cats["lighting"], b1["lon"], b1["lat"]),
            )
            found = cur.fetchall()
            found_ids = [r["issue_id"] for r in found]
            assert issue_high in found_ids
            assert issue_near in found_ids
            assert issue_resolved not in found_ids

            near_row = next(r for r in found if r["issue_id"] == issue_near)
            assert 10.0 <= float(near_row["distance_m"]) <= 14.0

            cur.execute("SELECT * FROM vw_nearby_similar_pairs")
            pairs = cur.fetchall()
            pair_tuples = {(r["issue_id_1"], r["issue_id_2"]) for r in pairs}
            assert (min(issue_high, issue_near), max(issue_high, issue_near)) in pair_tuples


def test_metric_buffer_30m_accuracy_and_function(
    app: Flask, synthetic_spatial_dataset: dict[str, object]
) -> None:
    """30m tampon poligon alanı ~2827 m² olmalı (EPSG:4326 derece hatası olmamalıdır)."""
    campus_id = synthetic_spatial_dataset["campus_id"]
    b1 = synthetic_spatial_dataset["b1"]
    issue_high = synthetic_spatial_dataset["issue_high"]
    issue_near = synthetic_spatial_dataset["issue_near"]

    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            # R-08: vw_issue_buffers_30m varsayılan gerçek kapsamda sentetik kaydı dışlamalıdır
            cur.execute(
                "SELECT 1 FROM vw_issue_buffers_30m WHERE issue_id = %s",
                (issue_high,),
            )
            assert cur.fetchone() is None

            cur.execute(
                """
                SELECT
                    issue_id,
                    cluster_size,
                    ST_SRID(geom) AS srid,
                    ST_IsValid(geom) AS valid,
                    ST_Area(geom::geography) AS area_m2
                FROM fn_issue_buffers_30m(TRUE)
                WHERE issue_id = %s
                """,
                (issue_high,),
            )
            row = cur.fetchone()
            assert row is not None
            assert row["srid"] == 4326
            assert row["valid"] is True
            assert row["cluster_size"] == 2
            # pi * 30^2 ≈ 2827.43 m² (32 segmentli ST_Buffer için ~2800-2850 m²)
            assert 2750.0 <= float(row["area_m2"]) <= 2900.0

            cur.execute(
                "SELECT issue_id FROM fn_issues_within_buffer(%s, %s, %s, 50.0)",
                (campus_id, b1["lon"], b1["lat"]),
            )
            buf_ids = {r["issue_id"] for r in cur.fetchall()}
            assert issue_high in buf_ids
            assert issue_near in buf_ids


def test_building_stats_and_density_grid(
    app: Flask, synthetic_spatial_dataset: dict[str, object]
) -> None:
    """Bina bazlı istatistikler ve 100m x 100m yoğunluk ızgarası tutarlı sonuç vermelidir."""
    b1 = synthetic_spatial_dataset["b1"]

    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            # R-08: vw_building_issue_stats sentetik kayıtları dışlar; fn_*(TRUE) dahil eder
            cur.execute(
                "SELECT total_issue_count FROM vw_building_issue_stats WHERE building_id = %s",
                (b1["id"],),
            )
            assert cur.fetchone()["total_issue_count"] == 0

            cur.execute(
                """
                SELECT
                    total_issue_count,
                    open_issue_count,
                    resolved_issue_count,
                    total_support_count,
                    dominant_category_code
                FROM fn_building_issue_stats(TRUE)
                WHERE building_id = %s
                """,
                (b1["id"],),
            )
            st = cur.fetchone()
            assert st["total_issue_count"] == 3
            assert st["open_issue_count"] == 2
            assert st["resolved_issue_count"] == 1
            assert st["total_support_count"] == 3
            assert st["dominant_category_code"] == "lighting"

            cur.execute(
                """
                SELECT
                    COUNT(*) AS cell_cnt,
                    COUNT(*) FILTER (WHERE ST_IsValid(geom)) AS valid_cnt,
                    MAX(open_issue_count) AS max_open
                FROM fn_issue_density_grid(TRUE)
                """
            )
            grid = cur.fetchone()
            assert grid["cell_cnt"] > 50
            assert grid["valid_cnt"] == grid["cell_cnt"]
            assert grid["max_open"] >= 2


def test_explainable_priority_score_and_ordering(
    app: Flask, synthetic_spatial_dataset: dict[str, object]
) -> None:
    """Öncelik skoru bileşenleri toplamı doğru olmalı ve yüksek öncelik üstte sıralanmalıdır."""
    issue_high = synthetic_spatial_dataset["issue_high"]
    issue_low = synthetic_spatial_dataset["issue_low"]
    issue_resolved = synthetic_spatial_dataset["issue_resolved"]

    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            # R-08: vw_issue_priority sentetik kayıtları dışlar; fn_issue_priority(TRUE) dahil eder
            cur.execute("SELECT issue_id FROM vw_issue_priority")
            real_ids = {r["issue_id"] for r in cur.fetchall()}
            assert issue_high not in real_ids
            assert issue_low not in real_ids

            cur.execute("SELECT * FROM fn_issue_priority(TRUE) ORDER BY priority_score DESC")
            rows = cur.fetchall()

    ids = [r["issue_id"] for r in rows]
    assert issue_high in ids
    assert issue_low in ids
    assert issue_resolved not in ids
    assert ids.index(issue_high) < ids.index(issue_low)

    high_row = next(r for r in rows if r["issue_id"] == issue_high)
    low_row = next(r for r in rows if r["issue_id"] == issue_low)

    # Açıklanabilir bileşen toplamı doğrulaması
    expected_high = round(
        float(high_row["category_score"])
        + float(high_row["support_score"])
        + float(high_row["nearby_repeat_score"])
        + float(high_row["age_score"]),
        2,
    )
    assert float(high_row["priority_score"]) == expected_high
    assert high_row["priority_level"] == "high"
    assert low_row["priority_level"] == "low"


def test_public_views_exclude_personal_and_sensitive_columns(app: Flask) -> None:
    """GeoServer SQL VIEW'ları kişisel ve hassas sütunlardan arındırılmış olmalıdır."""
    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            for view_name in PUBLIC_VIEWS:
                cur.execute(
                    """
                    SELECT column_name
                    FROM information_schema.columns
                    WHERE table_schema = 'public' AND table_name = %s
                    """,
                    (view_name,),
                )
                cols = {r["column_name"] for r in cur.fetchall()}
                assert cols, f"VIEW bulunamadı: {view_name}"
                leaked = cols.intersection(FORBIDDEN_PUBLIC_VIEW_COLUMNS)
                assert not leaked, f"{view_name} içinde yasaklı sütun tespit edildi: {leaked}"
