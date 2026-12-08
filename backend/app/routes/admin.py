"""Yönetici bildirim yönetimi, durum geçmişi, istatistikler ve mekânsal karar destek API'leri."""

from __future__ import annotations

import csv
import io
import json
from datetime import date
from typing import Any

from flask import Blueprint, Response, current_app, jsonify, request

from app.db import get_db
from app.routes.issues import VALID_STATUSES, _parse_bool_arg, _parse_coordinates
from app.security import admin_required, csrf_required, load_current_user

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


ADMIN_ISSUES_MAX_LIMIT = 250
ADMIN_EXPORT_MAX_LIMIT = 5000
MAX_ANALYSIS_POINTS = 5000
ACTIVE_STATUSES = ("open", "in_review", "planned")
ADMIN_SORT_SQL = {
    "priority": "COALESCE(pr.priority_score, 0) DESC, i.created_at DESC, i.id DESC",
    "newest": "i.created_at DESC, i.id DESC",
    "oldest": "i.created_at ASC, i.id ASC",
}
CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _scope_label(include_synthetic: bool) -> str:
    return "real_and_synthetic" if include_synthetic else "real_only"


def _parse_geojson(raw: Any) -> dict[str, Any] | None:
    if raw is None:
        return None
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        return json.loads(raw)
    return None


def _parse_iso_date(raw: str | None) -> date | None:
    if not raw:
        return None
    try:
        return date.fromisoformat(raw.strip())
    except ValueError:
        return None


def _csv_safe_cell(value: Any) -> Any:
    """Excel/Calc formül enjeksiyonunu önlemek için tehlikeli metin öneklerini etkisizleştirir."""
    if isinstance(value, str) and value.startswith(CSV_FORMULA_PREFIXES):
        return f"'{value}"
    return value


def _build_admin_issues_filters() -> tuple[dict[str, Any] | None, tuple[Response, int] | None]:
    """Yönetici bildirim listesi ve dışa aktarma uç noktaları için ortak filtre doğrulaması."""
    status_filter = request.args.get("status", "").strip()
    category_code = request.args.get("category_code", "").strip()
    building_id_raw = request.args.get("building_id", "").strip()
    date_from_raw = request.args.get("date_from", "").strip()
    date_to_raw = request.args.get("date_to", "").strip()
    include_synthetic = _parse_bool_arg("include_synthetic", default=False)
    sort_key = request.args.get("sort", "priority").strip().lower() or "priority"

    if status_filter and status_filter not in VALID_STATUSES:
        return None, (jsonify({"error": "Geçersiz bildirim durumu filtresi."}), 400)

    if sort_key not in ADMIN_SORT_SQL:
        return None, (
            jsonify(
                {
                    "error": (
                        "Geçersiz sıralama parametresi (sort). "
                        "İzinli değerler: priority, newest, oldest."
                    )
                }
            ),
            400,
        )

    building_id: int | None = None
    if building_id_raw:
        try:
            building_id = int(building_id_raw)
        except ValueError:
            return None, (jsonify({"error": "Geçersiz bina kimliği (building_id)."}), 400)

    date_from = _parse_iso_date(date_from_raw)
    date_to = _parse_iso_date(date_to_raw)
    if (date_from_raw and date_from is None) or (date_to_raw and date_to is None):
        return None, (jsonify({"error": "Tarih filtreleri YYYY-MM-DD biçiminde olmalıdır."}), 400)
    if date_from is not None and date_to is not None and date_from > date_to:
        return None, (jsonify({"error": "Başlangıç tarihi bitiş tarihinden büyük olamaz."}), 400)

    conditions = ["c.code = %s"]
    params: list[Any] = [current_app.config.get("DEFAULT_CAMPUS_CODE", "sau_esentepe")]

    if not include_synthetic:
        conditions.append("i.is_synthetic = FALSE")
    if status_filter:
        conditions.append("i.status = %s")
        params.append(status_filter)
    if category_code:
        conditions.append("cat.code = %s")
        params.append(category_code)
    if building_id is not None:
        conditions.append("i.building_id = %s")
        params.append(building_id)
    if date_from is not None:
        conditions.append("i.created_at::date >= %s")
        params.append(date_from)
    if date_to is not None:
        conditions.append("i.created_at::date <= %s")
        params.append(date_to)

    return {
        "include_synthetic": include_synthetic,
        "sort_key": sort_key,
        "where_sql": " AND ".join(conditions),
        "order_sql": ADMIN_SORT_SQL[sort_key],
        "params": params,
    }, None


@admin_bp.get("/issues")
@admin_required
def admin_list_issues():
    """Yönetici için çoklu filtreli ve sayfalı bildirim listesi."""
    filters, err_resp = _build_admin_issues_filters()
    if err_resp is not None:
        return err_resp
    assert filters is not None

    limit_raw = request.args.get("limit", "").strip()
    offset_raw = request.args.get("offset", "").strip()
    try:
        limit = int(limit_raw) if limit_raw else ADMIN_ISSUES_MAX_LIMIT
        offset = int(offset_raw) if offset_raw else 0
    except ValueError:
        return jsonify({"error": "Geçersiz sayfalama parametresi (limit/offset)."}), 400

    if limit < 1 or limit > ADMIN_ISSUES_MAX_LIMIT:
        return jsonify(
            {"error": f"limit parametresi 1 ile {ADMIN_ISSUES_MAX_LIMIT} arasında olmalıdır."}
        ), 400
    if offset < 0:
        return jsonify({"error": "offset parametresi 0 veya daha büyük olmalıdır."}), 400

    include_synthetic = filters["include_synthetic"]
    sort_key = filters["sort_key"]
    where_sql = filters["where_sql"]
    order_sql = filters["order_sql"]
    params = filters["params"]
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            f"""
            SELECT COUNT(*) AS total_count
            FROM issues i
            JOIN campuses c ON c.id = i.campus_id
            JOIN issue_categories cat ON cat.id = i.category_id
            WHERE {where_sql}
            """,
            params,
        )
        total_count_row = cur.fetchone()
        total_count = int(total_count_row["total_count"]) if total_count_row else 0

        cur.execute(
            f"""
            SELECT
                i.id,
                c.code AS campus_code,
                cat.code AS category_code,
                cat.name AS category_name,
                cat.color_hex,
                i.building_id,
                b.name AS building_name,
                i.title,
                i.description,
                i.status,
                i.photo_path IS NOT NULL AS has_photo,
                i.is_synthetic,
                ST_X(i.geom) AS lon,
                ST_Y(i.geom) AS lat,
                COALESCE(sup.cnt, 0) AS support_count,
                pr.priority_score,
                pr.priority_level,
                i.created_at,
                i.updated_at
            FROM issues i
            JOIN campuses c ON c.id = i.campus_id
            JOIN issue_categories cat ON cat.id = i.category_id
            LEFT JOIN campus_buildings b ON b.id = i.building_id
            LEFT JOIN (
                SELECT issue_id, COUNT(*) AS cnt
                FROM issue_supports
                GROUP BY issue_id
            ) sup ON sup.issue_id = i.id
            LEFT JOIN fn_issue_priority(%s) pr ON pr.issue_id = i.id
            WHERE {where_sql}
            ORDER BY {order_sql}
            LIMIT %s OFFSET %s
            """,
            [include_synthetic, *params, limit, offset],
        )
        rows = cur.fetchall()

    items = [
        {
            "id": int(r["id"]),
            "campus_code": r["campus_code"],
            "category_code": r["category_code"],
            "category_name": r["category_name"],
            "color_hex": r["color_hex"],
            "building_id": int(r["building_id"]) if r["building_id"] is not None else None,
            "building_name": r["building_name"],
            "title": r["title"],
            "description": r["description"],
            "status": r["status"],
            "has_photo": bool(r["has_photo"]),
            "photo_url": f"/api/issues/{r['id']}/photo" if r["has_photo"] else None,
            "is_synthetic": bool(r["is_synthetic"]),
            "location": {"lon": float(r["lon"]), "lat": float(r["lat"])},
            "support_count": int(r["support_count"]),
            "priority_score": float(r["priority_score"])
            if r["priority_score"] is not None
            else None,
            "priority_level": r["priority_level"],
            "created_at": r["created_at"].isoformat(),
            "updated_at": r["updated_at"].isoformat(),
        }
        for r in rows
    ]

    return (
        jsonify(
            {
                "includes_synthetic": include_synthetic,
                "count": len(items),
                "total_count": total_count,
                "limit": limit,
                "offset": offset,
                "sort": sort_key,
                "issues": items,
            }
        ),
        200,
    )


@admin_bp.get("/issues/export")
@admin_required
def admin_export_issues():
    """Filtrelenmiş bildirimleri CSV veya GeoJSON (EPSG:4326) olarak dışa aktarır (IG-01)."""
    export_format = request.args.get("format", "csv").strip().lower() or "csv"
    if export_format not in {"csv", "geojson"}:
        return (
            jsonify(
                {"error": "Geçersiz dışa aktarma biçimi (format). İzinli: csv, geojson."}
            ),
            400,
        )

    filters, err_resp = _build_admin_issues_filters()
    if err_resp is not None:
        return err_resp
    assert filters is not None

    include_synthetic = filters["include_synthetic"]
    where_sql = filters["where_sql"]
    order_sql = filters["order_sql"]
    params = filters["params"]

    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            f"""
            SELECT
                i.id,
                cat.code AS category_code,
                cat.name AS category_name,
                i.building_id,
                b.name AS building_name,
                i.title,
                i.status,
                i.is_synthetic,
                ST_X(i.geom) AS lon,
                ST_Y(i.geom) AS lat,
                COALESCE(sup.cnt, 0) AS support_count,
                pr.priority_score,
                i.created_at
            FROM issues i
            JOIN campuses c ON c.id = i.campus_id
            JOIN issue_categories cat ON cat.id = i.category_id
            LEFT JOIN campus_buildings b ON b.id = i.building_id
            LEFT JOIN (
                SELECT issue_id, COUNT(*) AS cnt
                FROM issue_supports
                GROUP BY issue_id
            ) sup ON sup.issue_id = i.id
            LEFT JOIN fn_issue_priority(%s) pr ON pr.issue_id = i.id
            WHERE {where_sql}
            ORDER BY {order_sql}
            LIMIT %s
            """,
            [include_synthetic, *params, ADMIN_EXPORT_MAX_LIMIT],
        )
        rows = cur.fetchall()

    scope_tag = "gercek_ve_sentetik" if include_synthetic else "yalnizca_gercek"
    if export_format == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "id",
                "baslik",
                "kategori",
                "durum",
                "bina",
                "boylam",
                "enlem",
                "destek_sayisi",
                "oncelik_skoru",
                "sentetik",
                "olusturma_tarihi",
            ]
        )
        for r in rows:
            building_label = (
                r["building_name"]
                if r["building_name"]
                else (
                    f"İsimsiz OSM binası (#{r['building_id']})"
                    if r["building_id"]
                    else "Açık alan"
                )
            )
            writer.writerow(
                [
                    int(r["id"]),
                    _csv_safe_cell(r["title"]),
                    _csv_safe_cell(r["category_name"]),
                    _csv_safe_cell(r["status"]),
                    _csv_safe_cell(building_label),
                    f"{float(r['lon']):.6f}",
                    f"{float(r['lat']):.6f}",
                    int(r["support_count"]),
                    f"{float(r['priority_score']):.1f}" if r["priority_score"] is not None else "",
                    "evet" if r["is_synthetic"] else "hayir",
                    _csv_safe_cell(r["created_at"].isoformat()),
                ]
            )
        payload_bytes = ("\ufeff" + buf.getvalue()).encode("utf-8")
        resp = Response(payload_bytes, status=200, content_type="text/csv; charset=utf-8")
        resp.headers["Content-Disposition"] = (
            f'attachment; filename="kampus360_bildirimler_{scope_tag}.csv"'
        )
        resp.headers["Cache-Control"] = "no-store"
        return resp

    features = [
        {
            "type": "Feature",
            "id": int(r["id"]),
            "geometry": {
                "type": "Point",
                "coordinates": [float(r["lon"]), float(r["lat"])],
            },
            "properties": {
                "id": int(r["id"]),
                "title": r["title"],
                "category_code": r["category_code"],
                "category_name": r["category_name"],
                "status": r["status"],
                "building_id": int(r["building_id"]) if r["building_id"] is not None else None,
                "building_name": r["building_name"],
                "support_count": int(r["support_count"]),
                "priority_score": (
                    float(r["priority_score"]) if r["priority_score"] is not None else None
                ),
                "is_synthetic": bool(r["is_synthetic"]),
                "created_at": r["created_at"].isoformat(),
            },
        }
        for r in rows
    ]
    geojson_body = json.dumps(
        {
            "type": "FeatureCollection",
            "scope": _scope_label(include_synthetic),
            "count": len(features),
            "features": features,
        },
        ensure_ascii=False,
    )
    resp = Response(
        geojson_body.encode("utf-8"),
        status=200,
        content_type="application/geo+json; charset=utf-8",
    )
    resp.headers["Content-Disposition"] = (
        f'attachment; filename="kampus360_bildirimler_{scope_tag}.geojson"'
    )
    resp.headers["Cache-Control"] = "no-store"
    return resp


@admin_bp.patch("/issues/<int:issue_id>/status")
@admin_required
@csrf_required
def update_issue_status(issue_id: int):
    """Bildirim durumunu günceller ve durum geçmişine tarihçe kaydı işler."""
    admin_user = load_current_user()
    assert admin_user is not None

    data = request.get_json(silent=True) or {}
    new_status = str(data.get("status", "")).strip()
    note = str(data.get("note", "")).strip()

    if new_status not in VALID_STATUSES:
        return jsonify({"error": "Geçersiz bildirim durumu."}), 400
    if len(note) > 1000:
        return jsonify({"error": "Yönetici notu en fazla 1000 karakter olabilir."}), 400

    conn = get_db()
    with conn.cursor() as cur:
        cur.execute("SELECT id, status FROM issues WHERE id = %s", (issue_id,))
        issue = cur.fetchone()
        if not issue:
            return jsonify({"error": "Bildirim bulunamadı."}), 404

        old_status = issue["status"]
        if old_status == new_status and not note:
            return jsonify({"error": "Bildirim zaten bu durumda ve yeni not girilmedi."}), 400

        cur.execute(
            "UPDATE issues SET status = %s WHERE id = %s RETURNING updated_at",
            (new_status, issue_id),
        )
        updated_at = cur.fetchone()["updated_at"]

        cur.execute(
            """
            INSERT INTO issue_status_history (issue_id, old_status, new_status, changed_by, note)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id, changed_at
            """,
            (issue_id, old_status, new_status, admin_user["id"], note or None),
        )
        hist = cur.fetchone()
        conn.commit()

    return (
        jsonify(
            {
                "message": "Bildirim durumu güncellendi.",
                "issue_id": issue_id,
                "old_status": old_status,
                "new_status": new_status,
                "note": note or None,
                "history_id": int(hist["id"]),
                "updated_at": updated_at.isoformat(),
                "changed_at": hist["changed_at"].isoformat(),
            }
        ),
        200,
    )


@admin_bp.get("/stats")
@admin_required
def admin_stats():
    """Kategori, durum ve bina bazında istatistikleri döndürür (varsayılan: sentetik hariç)."""
    include_synthetic = _parse_bool_arg("include_synthetic", default=False)
    campus_code = current_app.config.get("DEFAULT_CAMPUS_CODE", "sau_esentepe")

    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(*) AS cnt
            FROM issues i
            JOIN campuses c ON c.id = i.campus_id
            WHERE c.code = %s AND i.is_synthetic = TRUE
            """,
            (campus_code,),
        )
        synthetic_total = int(cur.fetchone()["cnt"])

        cur.execute(
            """
            SELECT
                COUNT(*)::INTEGER AS total,
                COUNT(*) FILTER (WHERE i.status = 'open')::INTEGER AS open_count,
                COUNT(*) FILTER (WHERE i.status = 'in_review')::INTEGER AS in_review_count,
                COUNT(*) FILTER (WHERE i.status = 'planned')::INTEGER AS planned_count,
                COUNT(*) FILTER (WHERE i.status = 'resolved')::INTEGER AS resolved_count,
                COUNT(*) FILTER (WHERE i.status = 'rejected')::INTEGER AS rejected_count
            FROM issues i
            JOIN campuses c ON c.id = i.campus_id
            WHERE c.code = %s
              AND (%s OR i.is_synthetic = FALSE)
            """,
            (campus_code, include_synthetic),
        )
        summary = cur.fetchone()

        cur.execute(
            """
            SELECT
                cat.code AS category_code,
                cat.name AS category_name,
                cat.color_hex,
                COUNT(i.id)::INTEGER AS total_count,
                COUNT(i.id) FILTER (
                    WHERE i.status IN ('open', 'in_review', 'planned')
                )::INTEGER AS active_count
            FROM issue_categories cat
            LEFT JOIN (
                SELECT i.*
                FROM issues i
                JOIN campuses c ON c.id = i.campus_id
                WHERE c.code = %s AND (%s OR i.is_synthetic = FALSE)
            ) i ON i.category_id = cat.id
            WHERE cat.is_active = TRUE
            GROUP BY cat.id, cat.code, cat.name, cat.color_hex
            ORDER BY total_count DESC, cat.name ASC
            """,
            (campus_code, include_synthetic),
        )
        by_category = cur.fetchall()

        cur.execute(
            """
            SELECT
                b.id AS building_id,
                COALESCE(b.name, 'İsimsiz Bina (#' || b.id || ')') AS building_name,
                COUNT(i.id)::INTEGER AS total_count,
                COUNT(i.id) FILTER (
                    WHERE i.status IN ('open', 'in_review', 'planned')
                )::INTEGER AS active_count,
                COUNT(i.id) FILTER (WHERE i.status = 'resolved')::INTEGER AS resolved_count
            FROM campus_buildings b
            JOIN campuses c ON c.id = b.campus_id
            JOIN issues i ON i.building_id = b.id
            WHERE c.code = %s
              AND (%s OR i.is_synthetic = FALSE)
            GROUP BY b.id, b.name
            ORDER BY active_count DESC, total_count DESC, b.id ASC
            LIMIT 25
            """,
            (campus_code, include_synthetic),
        )
        by_building = cur.fetchall()

    return (
        jsonify(
            {
                "campus_code": campus_code,
                "includes_synthetic": include_synthetic,
                "synthetic_total_in_db": synthetic_total,
                "official_university_evaluation": False,
                "summary": summary,
                "by_category": by_category,
                "by_building": by_building,
            }
        ),
        200,
    )


@admin_bp.get("/priority")
@admin_required
def admin_priority():
    """`fn_issue_priority` üzerinden kapsam-tutarlı açıklanabilir bakım önceliği listesi."""
    include_synthetic = _parse_bool_arg("include_synthetic", default=False)
    campus_code = current_app.config.get("DEFAULT_CAMPUS_CODE", "sau_esentepe")

    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                p.issue_id,
                i.title,
                p.category_code,
                p.category_name,
                cat.color_hex,
                p.building_id,
                p.building_name,
                p.status,
                p.support_count,
                p.nearby_open_count,
                p.open_days,
                p.category_score,
                p.support_score,
                p.nearby_repeat_score,
                p.age_score,
                p.priority_score,
                p.priority_level,
                p.is_synthetic,
                ST_X(p.geom) AS lon,
                ST_Y(p.geom) AS lat,
                p.created_at
            FROM fn_issue_priority(%s) p
            JOIN issues i ON i.id = p.issue_id
            JOIN issue_categories cat ON cat.id = i.category_id
            WHERE p.campus_code = %s
            ORDER BY p.priority_score DESC, p.created_at ASC, p.issue_id ASC
            """,
            (include_synthetic, campus_code),
        )
        rows = cur.fetchall()

    items = [
        {
            "issue_id": int(r["issue_id"]),
            "title": r["title"],
            "category_code": r["category_code"],
            "category_name": r["category_name"],
            "color_hex": r["color_hex"],
            "building_id": int(r["building_id"]) if r["building_id"] is not None else None,
            "building_name": r["building_name"],
            "status": r["status"],
            "support_count": int(r["support_count"]),
            "nearby_open_count": int(r["nearby_open_count"]),
            "open_days": float(r["open_days"]),
            "score_breakdown": {
                "category_score": float(r["category_score"]),
                "support_score": float(r["support_score"]),
                "nearby_repeat_score": float(r["nearby_repeat_score"]),
                "age_score": float(r["age_score"]),
            },
            "priority_score": float(r["priority_score"]),
            "priority_level": r["priority_level"],
            "is_synthetic": bool(r["is_synthetic"]),
            "location": {"lon": float(r["lon"]), "lat": float(r["lat"])},
            "created_at": r["created_at"].isoformat(),
        }
        for r in rows
    ]

    return (
        jsonify(
            {
                "campus_code": campus_code,
                "includes_synthetic": include_synthetic,
                "scope": _scope_label(include_synthetic),
                "official_university_evaluation": False,
                "note": (
                    "Öncelik skoru akademik karar destek göstergesidir; "
                    "resmî üniversite bakım değerlendirmesi değildir."
                ),
                "count": len(items),
                "total_count": len(items),
                "items": items,
            }
        ),
        200,
    )


@admin_bp.get("/clusters")
@admin_required
def admin_clusters():
    """`vw_nearby_similar_pairs` VIEW üzerinden 30 m yakın benzer aktif sorun çiftleri."""
    include_synthetic = _parse_bool_arg("include_synthetic", default=False)
    campus_code = current_app.config.get("DEFAULT_CAMPUS_CODE", "sau_esentepe")

    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                p.category_code,
                p.category_name,
                cat.color_hex,
                p.issue_id_1,
                i1.title AS title_1,
                i1.status AS status_1,
                ST_X(i1.geom) AS lon_1,
                ST_Y(i1.geom) AS lat_1,
                p.issue_id_2,
                i2.title AS title_2,
                i2.status AS status_2,
                ST_X(i2.geom) AS lon_2,
                ST_Y(i2.geom) AS lat_2,
                ST_AsGeoJSON(ST_MakeLine(i1.geom, i2.geom)) AS line_geojson,
                p.distance_m,
                p.has_synthetic
            FROM vw_nearby_similar_pairs p
            JOIN issues i1 ON i1.id = p.issue_id_1
            JOIN issues i2 ON i2.id = p.issue_id_2
            JOIN issue_categories cat ON cat.id = i1.category_id
            WHERE p.campus_code = %s
              AND (%s OR p.has_synthetic = FALSE)
            ORDER BY p.distance_m ASC, p.issue_id_1 ASC, p.issue_id_2 ASC
            """,
            (campus_code, include_synthetic),
        )
        rows = cur.fetchall()

    pairs = [
        {
            "category_code": r["category_code"],
            "category_name": r["category_name"],
            "color_hex": r["color_hex"],
            "issue_id_1": int(r["issue_id_1"]),
            "title_1": r["title_1"],
            "status_1": r["status_1"],
            "location_1": {"lon": float(r["lon_1"]), "lat": float(r["lat_1"])},
            "issue_id_2": int(r["issue_id_2"]),
            "title_2": r["title_2"],
            "status_2": r["status_2"],
            "location_2": {"lon": float(r["lon_2"]), "lat": float(r["lat_2"])},
            "geometry": _parse_geojson(r["line_geojson"]),
            "distance_m": float(r["distance_m"]),
            "has_synthetic": bool(r["has_synthetic"]),
        }
        for r in rows
    ]

    return (
        jsonify(
            {
                "campus_code": campus_code,
                "crs": "EPSG:4326",
                "includes_synthetic": include_synthetic,
                "scope": _scope_label(include_synthetic),
                "radius_m": 30.0,
                "count": len(pairs),
                "total_count": len(pairs),
                "pairs": pairs,
            }
        ),
        200,
    )


@admin_bp.get("/buffer-analysis")
@admin_required
def admin_buffer_analysis():
    """`fn_issues_within_buffer` ile metrik (EPSG:32636) etkileşimli tampon analizi."""
    coords = _parse_coordinates(request.args.get("lon"), request.args.get("lat"))
    if coords is None:
        return jsonify({"error": "Geçerli `lon` ve `lat` koordinatları zorunludur."}), 400
    lon, lat = coords

    try:
        radius_m = float(request.args.get("radius_m", "50"))
    except ValueError:
        return jsonify({"error": "Geçersiz yarıçap (radius_m) değeri."}), 400
    if not (5.0 <= radius_m <= 300.0):
        return jsonify({"error": "Tampon yarıçapı 5 ile 300 metre arasında olmalıdır."}), 400

    include_synthetic = _parse_bool_arg("include_synthetic", default=False)
    campus_code = current_app.config.get("DEFAULT_CAMPUS_CODE", "sau_esentepe")

    conn = get_db()
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM campuses WHERE code = %s AND is_active = TRUE", (campus_code,))
        campus = cur.fetchone()
        if not campus:
            return jsonify({"error": "Aktif kampüs bulunamadı."}), 404

        cur.execute(
            """
            WITH buf AS (
                SELECT ST_Transform(
                    ST_Buffer(
                        ST_Transform(ST_SetSRID(ST_MakePoint(%s, %s), 4326), 32636),
                        %s
                    ),
                    4326
                ) AS geom
            )
            SELECT
                fn_is_point_in_campus(%s, %s, %s) AS in_campus,
                ST_AsGeoJSON(geom) AS buffer_geojson,
                ROUND(ST_Area(geom::geography)::numeric, 2) AS area_m2
            FROM buf
            """,
            (lon, lat, radius_m, campus["id"], lon, lat),
        )
        meta_row = cur.fetchone()

        cur.execute(
            """
            SELECT
                b.issue_id,
                i.title,
                b.category_code,
                cat.name AS category_name,
                cat.color_hex,
                i.building_id,
                cb.name AS building_name,
                b.status,
                b.distance_m,
                b.is_synthetic,
                COALESCE(sup.cnt, 0) AS support_count,
                ST_X(i.geom) AS lon,
                ST_Y(i.geom) AS lat,
                i.created_at
            FROM fn_issues_within_buffer(%s, %s, %s, %s) b
            JOIN issues i ON i.id = b.issue_id
            JOIN issue_categories cat ON cat.id = i.category_id
            LEFT JOIN campus_buildings cb ON cb.id = i.building_id
            LEFT JOIN (
                SELECT issue_id, COUNT(*) AS cnt
                FROM issue_supports
                GROUP BY issue_id
            ) sup ON sup.issue_id = i.id
            WHERE (%s OR b.is_synthetic = FALSE)
            ORDER BY b.distance_m ASC, b.issue_id ASC
            """,
            (campus["id"], lon, lat, radius_m, include_synthetic),
        )
        rows = [
            {
                "issue_id": int(r["issue_id"]),
                "title": r["title"],
                "category_code": r["category_code"],
                "category_name": r["category_name"],
                "color_hex": r["color_hex"],
                "building_id": int(r["building_id"]) if r["building_id"] is not None else None,
                "building_name": r["building_name"],
                "status": r["status"],
                "distance_m": float(r["distance_m"]),
                "is_synthetic": bool(r["is_synthetic"]),
                "support_count": int(r["support_count"]),
                "location": {"lon": float(r["lon"]), "lat": float(r["lat"])},
                "created_at": r["created_at"].isoformat(),
            }
            for r in cur.fetchall()
        ]

    return (
        jsonify(
            {
                "campus_code": campus_code,
                "crs": "EPSG:4326",
                "metric_srid": 32636,
                "center": {"lon": lon, "lat": lat},
                "in_campus": bool(meta_row["in_campus"]) if meta_row else False,
                "radius_m": radius_m,
                "area_m2": float(meta_row["area_m2"]) if meta_row else 0.0,
                "buffer_geometry": _parse_geojson(
                    meta_row["buffer_geojson"] if meta_row else None
                ),
                "includes_synthetic": include_synthetic,
                "scope": _scope_label(include_synthetic),
                "count": len(rows),
                "total_count": len(rows),
                "issues": rows,
            }
        ),
        200,
    )


@admin_bp.get("/analysis/points")
@admin_required
def admin_analysis_points():
    """Isı haritası ve mekânsal analizler için kapsam-doğru EPSG:4326 GeoJSON nokta katmanı."""
    include_synthetic = _parse_bool_arg("include_synthetic", default=False)
    status_param = request.args.get("status", "").strip().lower()
    category_code = request.args.get("category_code", "").strip()
    building_id_raw = request.args.get("building_id", "").strip()
    date_from_raw = request.args.get("date_from", "").strip()
    date_to_raw = request.args.get("date_to", "").strip()
    campus_code = current_app.config.get("DEFAULT_CAMPUS_CODE", "sau_esentepe")

    if status_param and status_param not in {"all", "active", *VALID_STATUSES}:
        return jsonify({"error": "Geçersiz bildirim durumu filtresi."}), 400

    building_id: int | None = None
    if building_id_raw:
        try:
            building_id = int(building_id_raw)
        except ValueError:
            return jsonify({"error": "Geçersiz bina kimliği (building_id)."}), 400

    date_from = _parse_iso_date(date_from_raw)
    date_to = _parse_iso_date(date_to_raw)
    if (date_from_raw and date_from is None) or (date_to_raw and date_to is None):
        return jsonify({"error": "Tarih filtreleri YYYY-MM-DD biçiminde olmalıdır."}), 400
    if date_from is not None and date_to is not None and date_from > date_to:
        return jsonify({"error": "Başlangıç tarihi bitiş tarihinden büyük olamaz."}), 400

    conditions = ["c.code = %s"]
    params: list[Any] = [campus_code]

    if not include_synthetic:
        conditions.append("i.is_synthetic = FALSE")
    if status_param == "active":
        conditions.append("i.status IN ('open', 'in_review', 'planned')")
    elif status_param and status_param != "all":
        conditions.append("i.status = %s")
        params.append(status_param)
    if category_code:
        conditions.append("cat.code = %s")
        params.append(category_code)
    if building_id is not None:
        conditions.append("i.building_id = %s")
        params.append(building_id)
    if date_from is not None:
        conditions.append("i.created_at::date >= %s")
        params.append(date_from)
    if date_to is not None:
        conditions.append("i.created_at::date <= %s")
        params.append(date_to)

    where_sql = " AND ".join(conditions)
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            f"""
            SELECT COUNT(*) AS total_count
            FROM issues i
            JOIN campuses c ON c.id = i.campus_id
            JOIN issue_categories cat ON cat.id = i.category_id
            WHERE {where_sql}
            """,
            params,
        )
        total_count = int(cur.fetchone()["total_count"])

        cur.execute(
            f"""
            SELECT
                i.id AS issue_id,
                i.title,
                cat.code AS category_code,
                cat.name AS category_name,
                cat.color_hex,
                i.building_id,
                b.name AS building_name,
                i.status,
                i.is_synthetic,
                COALESCE(sup.cnt, 0) AS support_count,
                i.created_at,
                ST_AsGeoJSON(i.geom) AS geom_json
            FROM issues i
            JOIN campuses c ON c.id = i.campus_id
            JOIN issue_categories cat ON cat.id = i.category_id
            LEFT JOIN campus_buildings b ON b.id = i.building_id
            LEFT JOIN (
                SELECT issue_id, COUNT(*) AS cnt
                FROM issue_supports
                GROUP BY issue_id
            ) sup ON sup.issue_id = i.id
            WHERE {where_sql}
            ORDER BY i.created_at DESC, i.id DESC
            LIMIT %s
            """,
            [*params, MAX_ANALYSIS_POINTS],
        )
        rows = cur.fetchall()

    features = [
        {
            "type": "Feature",
            "id": int(r["issue_id"]),
            "geometry": _parse_geojson(r["geom_json"]),
            "properties": {
                "issue_id": int(r["issue_id"]),
                "title": r["title"],
                "category_code": r["category_code"],
                "category_name": r["category_name"],
                "color_hex": r["color_hex"],
                "building_id": int(r["building_id"]) if r["building_id"] is not None else None,
                "building_name": r["building_name"],
                "status": r["status"],
                "support_count": int(r["support_count"]),
                "is_synthetic": bool(r["is_synthetic"]),
                "created_at": r["created_at"].isoformat(),
            },
        }
        for r in rows
    ]

    return (
        jsonify(
            {
                "type": "FeatureCollection",
                "crs": "EPSG:4326",
                "campus_code": campus_code,
                "includes_synthetic": include_synthetic,
                "scope": _scope_label(include_synthetic),
                "total_count": total_count,
                "returned_count": len(features),
                "max_points": MAX_ANALYSIS_POINTS,
                "truncated": total_count > len(features),
                "features": features,
            }
        ),
        200,
    )


@admin_bp.get("/analysis/density-grid")
@admin_required
def admin_analysis_density_grid():
    """`fn_issue_density_grid` üzerinden 100 m x 100 m metrik yoğunluk ızgarası GeoJSON."""
    include_synthetic = _parse_bool_arg("include_synthetic", default=False)
    only_non_empty = _parse_bool_arg("only_non_empty", default=False)
    campus_code = current_app.config.get("DEFAULT_CAMPUS_CODE", "sau_esentepe")

    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                cell_id,
                campus_code,
                total_issue_count,
                open_issue_count,
                density_level,
                ST_AsGeoJSON(geom) AS geom_json
            FROM fn_issue_density_grid(%s)
            WHERE campus_code = %s
            ORDER BY open_issue_count DESC, total_issue_count DESC, cell_id ASC
            """,
            (include_synthetic, campus_code),
        )
        all_rows = cur.fetchall()

    total_cells = len(all_rows)
    non_empty_cells = sum(1 for r in all_rows if int(r["total_issue_count"]) > 0)
    active_cells = sum(1 for r in all_rows if int(r["open_issue_count"]) > 0)
    total_issues = sum(int(r["total_issue_count"]) for r in all_rows)
    open_issues = sum(int(r["open_issue_count"]) for r in all_rows)
    max_open = max((int(r["open_issue_count"]) for r in all_rows), default=0)

    filtered_rows = (
        [r for r in all_rows if int(r["total_issue_count"]) > 0] if only_non_empty else all_rows
    )

    features = [
        {
            "type": "Feature",
            "id": r["cell_id"],
            "geometry": _parse_geojson(r["geom_json"]),
            "properties": {
                "cell_id": r["cell_id"],
                "campus_code": r["campus_code"],
                "total_issue_count": int(r["total_issue_count"]),
                "open_issue_count": int(r["open_issue_count"]),
                "density_level": r["density_level"],
            },
        }
        for r in filtered_rows
    ]

    return (
        jsonify(
            {
                "type": "FeatureCollection",
                "crs": "EPSG:4326",
                "metric_srid": 32636,
                "cell_size_m": 100.0,
                "campus_code": campus_code,
                "includes_synthetic": include_synthetic,
                "scope": _scope_label(include_synthetic),
                "only_non_empty": only_non_empty,
                "count": len(features),
                "total_cells": total_cells,
                "summary": {
                    "total_cells": total_cells,
                    "non_empty_cells": non_empty_cells,
                    "active_cells": active_cells,
                    "total_issues_in_grid": total_issues,
                    "open_issues_in_grid": open_issues,
                    "max_open_in_cell": max_open,
                },
                "features": features,
            }
        ),
        200,
    )


@admin_bp.get("/analysis/building-stats")
@admin_required
def admin_analysis_building_stats():
    """`fn_building_issue_stats` üzerinden bina bazlı istatistikler GeoJSON."""
    include_synthetic = _parse_bool_arg("include_synthetic", default=False)
    only_with_issues = _parse_bool_arg("only_with_issues", default=False)
    campus_code = current_app.config.get("DEFAULT_CAMPUS_CODE", "sau_esentepe")

    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                building_id,
                campus_code,
                building_name,
                building_type,
                total_issue_count,
                open_issue_count,
                resolved_issue_count,
                total_support_count,
                dominant_category_code,
                ST_AsGeoJSON(geom) AS geom_json
            FROM fn_building_issue_stats(%s)
            WHERE campus_code = %s
            ORDER BY open_issue_count DESC, total_issue_count DESC, building_id ASC
            """,
            (include_synthetic, campus_code),
        )
        all_rows = cur.fetchall()

    total_buildings = len(all_rows)
    buildings_with_issues = sum(1 for r in all_rows if int(r["total_issue_count"]) > 0)
    buildings_with_open = sum(1 for r in all_rows if int(r["open_issue_count"]) > 0)
    total_issues = sum(int(r["total_issue_count"]) for r in all_rows)
    open_issues = sum(int(r["open_issue_count"]) for r in all_rows)
    resolved_issues = sum(int(r["resolved_issue_count"]) for r in all_rows)
    total_supports = sum(int(r["total_support_count"]) for r in all_rows)

    filtered_rows = (
        [r for r in all_rows if int(r["total_issue_count"]) > 0] if only_with_issues else all_rows
    )

    features = [
        {
            "type": "Feature",
            "id": int(r["building_id"]),
            "geometry": _parse_geojson(r["geom_json"]),
            "properties": {
                "building_id": int(r["building_id"]),
                "campus_code": r["campus_code"],
                "building_name": r["building_name"],
                "building_type": r["building_type"],
                "total_issue_count": int(r["total_issue_count"]),
                "open_issue_count": int(r["open_issue_count"]),
                "resolved_issue_count": int(r["resolved_issue_count"]),
                "total_support_count": int(r["total_support_count"]),
                "dominant_category_code": r["dominant_category_code"],
            },
        }
        for r in filtered_rows
    ]

    return (
        jsonify(
            {
                "type": "FeatureCollection",
                "crs": "EPSG:4326",
                "campus_code": campus_code,
                "includes_synthetic": include_synthetic,
                "scope": _scope_label(include_synthetic),
                "only_with_issues": only_with_issues,
                "count": len(features),
                "total_buildings": total_buildings,
                "summary": {
                    "total_buildings": total_buildings,
                    "buildings_with_issues": buildings_with_issues,
                    "buildings_with_open_issues": buildings_with_open,
                    "total_issues": total_issues,
                    "open_issues": open_issues,
                    "resolved_issues": resolved_issues,
                    "total_supports": total_supports,
                },
                "features": features,
            }
        ),
        200,
    )


@admin_bp.get("/analysis/buffers")
@admin_required
def admin_analysis_buffers():
    """`fn_issue_buffers_30m` üzerinden aktif sorunların 30 m metrik tampon poligonları."""
    include_synthetic = _parse_bool_arg("include_synthetic", default=False)
    category_code = request.args.get("category_code", "").strip()
    min_cluster_raw = request.args.get("min_cluster_size", "").strip()
    campus_code = current_app.config.get("DEFAULT_CAMPUS_CODE", "sau_esentepe")

    min_cluster_size = 1
    if min_cluster_raw:
        try:
            min_cluster_size = int(min_cluster_raw)
        except ValueError:
            return jsonify({"error": "min_cluster_size tamsayı olmalıdır."}), 400
        if min_cluster_size < 1:
            return jsonify({"error": "min_cluster_size en az 1 olmalıdır."}), 400

    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                b.issue_id,
                i.title,
                b.category_code,
                b.category_name,
                cat.color_hex,
                b.status,
                b.is_synthetic,
                b.cluster_size,
                ST_X(i.geom) AS lon,
                ST_Y(i.geom) AS lat,
                ROUND(ST_Area(b.geom::geography)::numeric, 2) AS area_m2,
                ST_AsGeoJSON(b.geom) AS geom_json
            FROM fn_issue_buffers_30m(%s) b
            JOIN issues i ON i.id = b.issue_id
            JOIN issue_categories cat ON cat.id = i.category_id
            WHERE b.campus_code = %s
              AND (%s = '' OR b.category_code = %s)
              AND b.cluster_size >= %s
            ORDER BY b.cluster_size DESC, b.issue_id ASC
            """,
            (include_synthetic, campus_code, category_code, category_code, min_cluster_size),
        )
        rows = cur.fetchall()

    features = [
        {
            "type": "Feature",
            "id": int(r["issue_id"]),
            "geometry": _parse_geojson(r["geom_json"]),
            "properties": {
                "issue_id": int(r["issue_id"]),
                "title": r["title"],
                "category_code": r["category_code"],
                "category_name": r["category_name"],
                "color_hex": r["color_hex"],
                "status": r["status"],
                "is_synthetic": bool(r["is_synthetic"]),
                "cluster_size": int(r["cluster_size"]),
                "radius_m": 30.0,
                "area_m2": float(r["area_m2"]),
                "center": {"lon": float(r["lon"]), "lat": float(r["lat"])},
            },
        }
        for r in rows
    ]

    return (
        jsonify(
            {
                "type": "FeatureCollection",
                "crs": "EPSG:4326",
                "metric_srid": 32636,
                "radius_m": 30.0,
                "cluster_size_includes_self": True,
                "campus_code": campus_code,
                "includes_synthetic": include_synthetic,
                "scope": _scope_label(include_synthetic),
                "count": len(features),
                "total_count": len(features),
                "features": features,
            }
        ),
        200,
    )
