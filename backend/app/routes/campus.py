"""Aktif kampüs yapılandırması, kategoriler ve referans bina listesi uç noktası."""

from __future__ import annotations

from flask import Blueprint, current_app, jsonify

from app.db import get_db

campus_bp = Blueprint("campus", __name__, url_prefix="/api/campus")


@campus_bp.get("/config")
def campus_config():
    """Aktif kampüs kapsamını, kategorileri ve referans bina listesini döndürür."""
    campus_code = current_app.config.get("DEFAULT_CAMPUS_CODE", "sau_esentepe")
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                id,
                code,
                name,
                university_name,
                default_zoom,
                ST_X(center_geom) AS center_lon,
                ST_Y(center_geom) AS center_lat,
                ST_XMin(boundary_geom) AS min_lon,
                ST_YMin(boundary_geom) AS min_lat,
                ST_XMax(boundary_geom) AS max_lon,
                ST_YMax(boundary_geom) AS max_lat
            FROM campuses
            WHERE code = %s AND is_active = TRUE
            """,
            (campus_code,),
        )
        campus = cur.fetchone()
        if not campus:
            return jsonify({"error": "Aktif kampüs yapılandırması bulunamadı."}), 404

        cur.execute(
            """
            SELECT id, code, name, description, priority_weight, color_hex
            FROM issue_categories
            WHERE is_active = TRUE
            ORDER BY priority_weight DESC, name ASC
            """
        )
        categories = cur.fetchall()

        cur.execute(
            """
            SELECT id, name, building_type
            FROM campus_buildings
            WHERE campus_id = %s AND name IS NOT NULL AND TRIM(name) <> ''
            ORDER BY name ASC
            """,
            (campus["id"],),
        )
        named_buildings = cur.fetchall()

    return (
        jsonify(
            {
                "campus": {
                    "id": campus["id"],
                    "code": campus["code"],
                    "name": campus["name"],
                    "university_name": campus["university_name"],
                    "default_zoom": campus["default_zoom"],
                    "center": (
                        [float(campus["center_lon"]), float(campus["center_lat"])]
                        if campus["center_lon"] is not None
                        else None
                    ),
                    "bbox": (
                        [
                            float(campus["min_lon"]),
                            float(campus["min_lat"]),
                            float(campus["max_lon"]),
                            float(campus["max_lat"]),
                        ]
                        if campus["min_lon"] is not None
                        else None
                    ),
                },
                "categories": categories,
                "named_buildings": named_buildings,
                "official_university_service": False,
                "disclaimer": (
                    "Kampüs360, Sakarya Üniversitesi Esentepe Kampüsü için geliştirilen "
                    "akademik bir Web CBS pilot uygulamasıdır; resmî üniversite hizmeti değildir."
                ),
            }
        ),
        200,
    )
