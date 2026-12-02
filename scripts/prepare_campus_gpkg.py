#!/usr/bin/env python3
"""Ham OSM XML verisini temizleyip doğrulayarak standart GeoPackage (.gpkg) üretir.

Çıktı katmanları (`gis/processed/esentepe_kampus.gpkg`, EPSG:4326):
  - campus_boundary         : SAÜ Esentepe Kampüsü sınırı (MultiPolygon)
  - campus_buildings        : Kampüs binaları ve mevcut OSM bina adları (MultiPolygon)
  - campus_roads_vehicle    : Kampüs içi araç yolları (MultiLineString, sınıra kırpılmış)
  - campus_roads_pedestrian : Yaya yolları, merdivenler ve yürüyüş güzergâhları (MultiLineString)
"""

from __future__ import annotations

import json
import sqlite3
import subprocess
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_OSM_PATH = PROJECT_ROOT / "data" / "raw" / "sau_esentepe_raw.osm"
OUT_GPKG = PROJECT_ROOT / "gis" / "processed" / "esentepe_kampus.gpkg"
QUALITY_REPORT_PATH = PROJECT_ROOT / "gis" / "processed" / "esentepe_quality_report.json"

CAMPUS_OSM_WAY_ID = "216324005"

VEHICLE_HIGHWAYS = (
    "'motorway','trunk','primary','secondary','tertiary','unclassified',"
    "'residential','service','living_street','track','road',"
    "'motorway_link','trunk_link','primary_link','secondary_link','tertiary_link'"
)
PEDESTRIAN_HIGHWAYS = "'footway','pedestrian','path','steps','cycleway','bridleway','corridor'"


def _run(cmd: list[str]) -> str:
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(
            f"Komut başarısız oldu ({res.returncode}): {' '.join(cmd)}\n"
            f"STDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
        )
    return res.stdout


def _export_layer(
    src_gpkg: Path,
    dst_gpkg: Path,
    layer_name: str,
    geom_type: str,
    sql: str,
    *,
    first: bool = False,
) -> None:
    cmd = [
        "ogr2ogr",
        "-f",
        "GPKG",
        str(dst_gpkg),
        str(src_gpkg),
        "-dialect",
        "SQLite",
        "-sql",
        sql,
        "-nln",
        layer_name,
        "-nlt",
        geom_type,
        "-a_srs",
        "EPSG:4326",
    ]
    if first:
        cmd.append("-overwrite")
    else:
        cmd.extend(["-update", "-overwrite"])
    _run(cmd)


def _ogr_scalar_query(gpkg_path: Path, sql: str) -> str:
    return _run(["ogrinfo", "-q", "-dialect", "SQLite", "-sql", sql, str(gpkg_path)])


def _collect_layer_stats(gpkg_path: Path, layer_name: str) -> dict[str, object]:
    """GeoPackage katmanı için geometri geçerliliği, SRID, mükerrerlik ve kapsam raporu üretir."""
    with sqlite3.connect(gpkg_path) as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT srs_id, min_x, min_y, max_x, max_y FROM gpkg_contents WHERE table_name = ?",
            (layer_name,),
        )
        row = cur.fetchone()
        if not row:
            raise RuntimeError(f"Katman bulunamadı: {layer_name}")
        srs_id, min_x, min_y, max_x, max_y = row

        cur.execute(f'SELECT COUNT(*) FROM "{layer_name}"')  # noqa: S608
        total_count = int(cur.fetchone()[0])

        cur.execute(
            f'SELECT COUNT(*) FROM "{layer_name}" WHERE osm_id IS NOT NULL'  # noqa: S608
        )
        non_null_osm = int(cur.fetchone()[0])

        cur.execute(
            f'SELECT COUNT(*) - COUNT(DISTINCT osm_id) FROM "{layer_name}" '  # noqa: S608
            "WHERE osm_id IS NOT NULL"
        )
        duplicate_osm = int(cur.fetchone()[0])

        named_count = None
        cur.execute(f'PRAGMA table_info("{layer_name}")')
        cols = {c[1] for c in cur.fetchall()}
        if "name" in cols:
            cur.execute(
                f'SELECT COUNT(*) FROM "{layer_name}" '  # noqa: S608
                "WHERE name IS NOT NULL AND TRIM(name) <> ''"
            )
            named_count = int(cur.fetchone()[0])

    valid_out = _ogr_scalar_query(
        gpkg_path,
        f'SELECT SUM(CASE WHEN ST_IsValid(geom) = 1 THEN 1 ELSE 0 END) AS valid_cnt, '
        f'SUM(CASE WHEN ST_IsEmpty(geom) = 1 OR geom IS NULL THEN 1 ELSE 0 END) AS empty_cnt '
        f'FROM "{layer_name}"',
    )
    valid_cnt = 0
    empty_cnt = 0
    for line in valid_out.splitlines():
        line_s = line.strip()
        if line_s.startswith("valid_cnt"):
            valid_cnt = int(line_s.split("=")[-1].strip())
        elif line_s.startswith("empty_cnt"):
            empty_cnt = int(line_s.split("=")[-1].strip())

    return {
        "layer": layer_name,
        "srs_id": int(srs_id),
        "feature_count": total_count,
        "valid_geometry_count": valid_cnt,
        "invalid_geometry_count": total_count - valid_cnt,
        "empty_or_null_geometry_count": empty_cnt,
        "non_null_osm_id_count": non_null_osm,
        "duplicate_osm_id_count": duplicate_osm,
        "named_feature_count": named_count,
        "unnamed_feature_count": (total_count - named_count) if named_count is not None else None,
        "extent_wgs84": [
            round(float(min_x), 7),
            round(float(min_y), 7),
            round(float(max_x), 7),
            round(float(max_y), 7),
        ],
    }


def main() -> int:
    if not RAW_OSM_PATH.is_file():
        raise FileNotFoundError(
            f"Ham OSM dosyası bulunamadı: {RAW_OSM_PATH}. "
            "Önce scripts/fetch_osm_campus.py çalıştırın."
        )

    OUT_GPKG.parent.mkdir(parents=True, exist_ok=True)
    if OUT_GPKG.exists():
        OUT_GPKG.unlink()

    with tempfile.TemporaryDirectory(prefix="kampus360_osm_") as tmpdir:
        tmp_raw_gpkg = Path(tmpdir) / "raw_osm.gpkg"
        print("[1/5] Ham OSM XML -> geçici GDAL/OGR katmanlarına dönüştürülüyor...")
        _run(
            [
                "ogr2ogr",
                "-f",
                "GPKG",
                str(tmp_raw_gpkg),
                str(RAW_OSM_PATH),
                "-overwrite",
                "multipolygons",
                "lines",
            ]
        )

        print("[2/5] Kampüs sınırı (campus_boundary) ayıklanıyor...")
        boundary_sql = f"""
            SELECT
                CAST(osm_way_id AS INTEGER) AS osm_id,
                'sau_esentepe' AS code,
                'Esentepe Kampüsü' AS name,
                'Sakarya Üniversitesi' AS university_name,
                name AS osm_name,
                CastToMultiPolygon(geom) AS geom
            FROM multipolygons
            WHERE osm_way_id = '{CAMPUS_OSM_WAY_ID}'
              AND amenity = 'university'
              AND geom IS NOT NULL
              AND ST_IsValid(geom) = 1
        """
        _export_layer(
            tmp_raw_gpkg,
            OUT_GPKG,
            "campus_boundary",
            "MULTIPOLYGON",
            boundary_sql,
            first=True,
        )

        print("[3/5] Kampüs binaları (campus_buildings) ayıklanıyor...")
        buildings_sql = f"""
            SELECT
                CAST(COALESCE(b.osm_way_id, b.osm_id) AS INTEGER) AS osm_id,
                NULLIF(TRIM(b.name), '') AS name,
                NULLIF(TRIM(b.building), '') AS building_type,
                CastToMultiPolygon(b.geom) AS geom
            FROM multipolygons b
            JOIN (
                SELECT geom FROM multipolygons WHERE osm_way_id = '{CAMPUS_OSM_WAY_ID}'
            ) c
              ON ST_Intersects(b.geom, c.geom)
             AND ST_Within(ST_PointOnSurface(b.geom), c.geom)
            WHERE b.building IS NOT NULL
              AND b.geom IS NOT NULL
              AND ST_IsEmpty(b.geom) = 0
              AND ST_IsValid(b.geom) = 1
        """
        _export_layer(
            tmp_raw_gpkg,
            OUT_GPKG,
            "campus_buildings",
            "MULTIPOLYGON",
            buildings_sql,
        )

        print("[4/5] Araç yolları (campus_roads_vehicle) kampüs sınırına kırpılıyor...")
        vehicle_sql = f"""
            SELECT
                CAST(l.osm_id AS INTEGER) AS osm_id,
                NULLIF(TRIM(l.name), '') AS name,
                TRIM(l.highway) AS highway_type,
                'vehicle' AS road_group,
                CastToMultiLinestring(
                    CollectionExtract(ST_Intersection(l.geom, c.geom), 2)
                ) AS geom
            FROM lines l
            JOIN (
                SELECT geom FROM multipolygons WHERE osm_way_id = '{CAMPUS_OSM_WAY_ID}'
            ) c
              ON ST_Intersects(l.geom, c.geom)
            WHERE l.highway IN ({VEHICLE_HIGHWAYS})
              AND l.geom IS NOT NULL
              AND ST_IsValid(l.geom) = 1
              AND NOT ST_IsEmpty(CollectionExtract(ST_Intersection(l.geom, c.geom), 2))
        """
        _export_layer(
            tmp_raw_gpkg,
            OUT_GPKG,
            "campus_roads_vehicle",
            "MULTILINESTRING",
            vehicle_sql,
        )

        print("[5/5] Yaya yolları ve yürüyüş güzergâhları (campus_roads_pedestrian) kırpılıyor...")
        pedestrian_sql = f"""
            SELECT
                CAST(l.osm_id AS INTEGER) AS osm_id,
                NULLIF(TRIM(l.name), '') AS name,
                TRIM(l.highway) AS highway_type,
                'pedestrian' AS road_group,
                CastToMultiLinestring(
                    CollectionExtract(ST_Intersection(l.geom, c.geom), 2)
                ) AS geom
            FROM lines l
            JOIN (
                SELECT geom FROM multipolygons WHERE osm_way_id = '{CAMPUS_OSM_WAY_ID}'
            ) c
              ON ST_Intersects(l.geom, c.geom)
            WHERE l.highway IN ({PEDESTRIAN_HIGHWAYS})
              AND l.geom IS NOT NULL
              AND ST_IsValid(l.geom) = 1
              AND NOT ST_IsEmpty(CollectionExtract(ST_Intersection(l.geom, c.geom), 2))
        """
        _export_layer(
            tmp_raw_gpkg,
            OUT_GPKG,
            "campus_roads_pedestrian",
            "MULTILINESTRING",
            pedestrian_sql,
        )

    # Kalite raporu üret ve doğrula
    layers = [
        "campus_boundary",
        "campus_buildings",
        "campus_roads_vehicle",
        "campus_roads_pedestrian",
    ]
    report = {
        "gpkg_path": str(OUT_GPKG.relative_to(PROJECT_ROOT)),
        "crs": "EPSG:4326",
        "layers": [_collect_layer_stats(OUT_GPKG, lyr) for lyr in layers],
    }

    for item in report["layers"]:
        if item["srs_id"] != 4326:
            raise RuntimeError(f"Beklenmeyen SRID ({item['layer']}): {item['srs_id']}")
        if item["invalid_geometry_count"] != 0 or item["empty_or_null_geometry_count"] != 0:
            raise RuntimeError(f"Geçersiz veya boş geometri tespit edildi: {item}")
        if item["duplicate_osm_id_count"] != 0:
            raise RuntimeError(f"Mükerrer osm_id tespit edildi: {item}")

    QUALITY_REPORT_PATH.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"[Tamam] GeoPackage oluşturuldu ve doğrulandı: {OUT_GPKG}")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
