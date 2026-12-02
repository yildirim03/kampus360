"""Aşama 3 — PostGIS coğrafi veri kalitesi, SRID, geçerlilik ve kapsam testleri."""

from __future__ import annotations

from flask import Flask

from app.db import get_db

VEHICLE_HIGHWAY_TYPES = {
    "motorway",
    "trunk",
    "primary",
    "secondary",
    "tertiary",
    "unclassified",
    "residential",
    "service",
    "living_street",
    "track",
    "road",
}
PEDESTRIAN_HIGHWAY_TYPES = {
    "footway",
    "pedestrian",
    "path",
    "steps",
    "cycleway",
    "bridleway",
    "corridor",
}


def test_campus_boundary_valid_and_in_esentepe_extent(app: Flask) -> None:
    """SAÜ Esentepe kampüs sınırı geçerli, EPSG:4326 ve gerçek koordinat aralığında olmalıdır."""
    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    ST_SRID(boundary_geom) AS srid,
                    ST_IsValid(boundary_geom) AS is_valid,
                    ST_IsValid(center_geom) AS center_valid,
                    ST_Contains(boundary_geom, center_geom) AS center_inside,
                    ST_X(center_geom) AS lon,
                    ST_Y(center_geom) AS lat,
                    ST_Area(boundary_geom::geography) / 10000.0 AS area_ha
                FROM campuses
                WHERE code = %s
                """,
                ("sau_esentepe",),
            )
            row = cur.fetchone()

    assert row is not None
    assert row["srid"] == 4326
    assert row["is_valid"] is True
    assert row["center_valid"] is True
    assert row["center_inside"] is True
    assert 30.31 <= row["lon"] <= 30.35
    assert 40.73 <= row["lat"] <= 40.76
    assert 80.0 <= row["area_ha"] <= 200.0


def test_buildings_valid_unique_and_within_campus(app: Flask) -> None:
    """Kampüs binaları geçerli, EPSG:4326, mükerrersiz ve kampüs sınırı içinde olmalıdır."""
    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    COUNT(*) AS total,
                    COUNT(*) FILTER (WHERE ST_IsValid(b.geom)) AS valid_cnt,
                    COUNT(*) FILTER (WHERE ST_SRID(b.geom) = 4326) AS srid_ok,
                    COUNT(*) FILTER (WHERE ST_IsEmpty(b.geom)) AS empty_cnt,
                    COUNT(*) - COUNT(DISTINCT b.osm_id) AS dup_osm,
                    COUNT(*) FILTER (WHERE b.name IS NOT NULL AND TRIM(b.name) <> '') AS named_cnt,
                    COUNT(*) FILTER (
                        WHERE ST_Within(ST_PointOnSurface(b.geom), c.boundary_geom)
                    ) AS inside_cnt
                FROM campus_buildings b
                JOIN campuses c ON c.id = b.campus_id
                WHERE c.code = %s
                """,
                ("sau_esentepe",),
            )
            row = cur.fetchone()

    assert row["total"] > 0
    assert row["valid_cnt"] == row["total"]
    assert row["srid_ok"] == row["total"]
    assert row["empty_cnt"] == 0
    assert row["dup_osm"] == 0
    assert row["inside_cnt"] == row["total"]
    assert row["named_cnt"] > 0


def test_roads_valid_unique_and_include_vehicle_and_pedestrian(app: Flask) -> None:
    """Araç yolları ile yaya yolları/yürüyüş güzergâhları geçerli ve mükerrersiz olmalıdır."""
    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    COUNT(*) AS total,
                    COUNT(*) FILTER (WHERE ST_IsValid(r.geom)) AS valid_cnt,
                    COUNT(*) FILTER (WHERE ST_SRID(r.geom) = 4326) AS srid_ok,
                    COUNT(*) FILTER (WHERE ST_IsEmpty(r.geom)) AS empty_cnt,
                    COUNT(*) - COUNT(DISTINCT r.osm_id) AS dup_osm
                FROM campus_roads r
                JOIN campuses c ON c.id = r.campus_id
                WHERE c.code = %s
                """,
                ("sau_esentepe",),
            )
            summary = cur.fetchone()

            cur.execute(
                """
                SELECT r.highway_type, COUNT(*) AS cnt
                FROM campus_roads r
                JOIN campuses c ON c.id = r.campus_id
                WHERE c.code = %s
                GROUP BY r.highway_type
                """,
                ("sau_esentepe",),
            )
            by_type = {r["highway_type"]: int(r["cnt"]) for r in cur.fetchall()}

    assert summary["total"] > 0
    assert summary["valid_cnt"] == summary["total"]
    assert summary["srid_ok"] == summary["total"]
    assert summary["empty_cnt"] == 0
    assert summary["dup_osm"] == 0

    vehicle_cnt = sum(cnt for htype, cnt in by_type.items() if htype in VEHICLE_HIGHWAY_TYPES)
    pedestrian_cnt = sum(cnt for htype, cnt in by_type.items() if htype in PEDESTRIAN_HIGHWAY_TYPES)
    assert vehicle_cnt > 0
    assert pedestrian_cnt > 0
