"""Yönetici bildirim yönetimi, durum geçmişi, istatistikler ve mekânsal karar destek API'leri."""

from __future__ import annotations

from datetime import date
from typing import Any

from flask import Blueprint, current_app, jsonify, request

from app.db import get_db
from app.routes.issues import VALID_STATUSES, _parse_bool_arg, _parse_coordinates
from app.security import admin_required, csrf_required, load_current_user

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


ADMIN_ISSUES_MAX_LIMIT = 250
ADMIN_SORT_SQL = {
    "priority": "COALESCE(pr.priority_score, 0) DESC, i.created_at DESC, i.id DESC",
    "newest": "i.created_at DESC, i.id DESC",
    "oldest": "i.created_at ASC, i.id ASC",
}


def _parse_iso_date(raw: str | None) -> date | None:
    if not raw:
        return None
    try:
        return date.fromisoformat(raw.strip())
    except ValueError:
        return None


@admin_bp.get("/issues")
@admin_required
def admin_list_issues():
    """Yönetici için çoklu filtreli ve sayfalı bildirim listesi."""
    status_filter = request.args.get("status", "").strip()
    category_code = request.args.get("category_code", "").strip()
    building_id_raw = request.args.get("building_id", "").strip()
    date_from_raw = request.args.get("date_from", "").strip()
    date_to_raw = request.args.get("date_to", "").strip()
    include_synthetic = _parse_bool_arg("include_synthetic", default=False)
    sort_key = request.args.get("sort", "priority").strip().lower() or "priority"

    if status_filter and status_filter not in VALID_STATUSES:
        return jsonify({"error": "Geçersiz bildirim durumu filtresi."}), 400

    if sort_key not in ADMIN_SORT_SQL:
        return jsonify(
            {
                "error": (
                    "Geçersiz sıralama parametresi (sort). "
                    "İzinli değerler: priority, newest, oldest."
                )
            }
        ), 400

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

    where_sql = " AND ".join(conditions)
    order_sql = ADMIN_SORT_SQL[sort_key]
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
            LEFT JOIN vw_issue_priority pr ON pr.issue_id = i.id
            WHERE {where_sql}
            ORDER BY {order_sql}
            LIMIT %s OFFSET %s
            """,
            [*params, limit, offset],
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
    """Mevcut `vw_issue_priority` VIEW üzerinden açıklanabilir bakım önceliği listesini döndürür."""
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
            FROM vw_issue_priority p
            JOIN issues i ON i.id = p.issue_id
            WHERE p.campus_code = %s
              AND (%s OR p.is_synthetic = FALSE)
            ORDER BY p.priority_score DESC, p.created_at ASC
            """,
            (campus_code, include_synthetic),
        )
        rows = cur.fetchall()

    items = [
        {
            "issue_id": int(r["issue_id"]),
            "title": r["title"],
            "category_code": r["category_code"],
            "category_name": r["category_name"],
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
                "includes_synthetic": include_synthetic,
                "official_university_evaluation": False,
                "note": (
                    "Öncelik skoru akademik karar destek göstergesidir; "
                    "resmî üniversite bakım değerlendirmesi değildir."
                ),
                "count": len(items),
                "items": items,
            }
        ),
        200,
    )


@admin_bp.get("/clusters")
@admin_required
def admin_clusters():
    """`vw_nearby_similar_pairs` VIEW üzerinden 30m yakın benzer sorun çiftlerini döndürür."""
    include_synthetic = _parse_bool_arg("include_synthetic", default=False)
    campus_code = current_app.config.get("DEFAULT_CAMPUS_CODE", "sau_esentepe")

    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                p.category_code,
                p.category_name,
                p.issue_id_1,
                i1.title AS title_1,
                p.issue_id_2,
                i2.title AS title_2,
                p.distance_m,
                p.has_synthetic
            FROM vw_nearby_similar_pairs p
            JOIN issues i1 ON i1.id = p.issue_id_1
            JOIN issues i2 ON i2.id = p.issue_id_2
            WHERE p.campus_code = %s
              AND (%s OR p.has_synthetic = FALSE)
            ORDER BY p.distance_m ASC
            """,
            (campus_code, include_synthetic),
        )
        rows = cur.fetchall()

    pairs = [
        {
            "category_code": r["category_code"],
            "category_name": r["category_name"],
            "issue_id_1": int(r["issue_id_1"]),
            "title_1": r["title_1"],
            "issue_id_2": int(r["issue_id_2"]),
            "title_2": r["title_2"],
            "distance_m": float(r["distance_m"]),
            "has_synthetic": bool(r["has_synthetic"]),
        }
        for r in rows
    ]

    return (
        jsonify(
            {
                "includes_synthetic": include_synthetic,
                "radius_m": 30.0,
                "count": len(pairs),
                "pairs": pairs,
            }
        ),
        200,
    )


@admin_bp.get("/buffer-analysis")
@admin_required
def admin_buffer_analysis():
    """Mevcut `fn_issues_within_buffer` PostGIS fonksiyonuyla metrik tampon analizini çalıştırır."""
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
            SELECT
                b.issue_id,
                i.title,
                b.category_code,
                b.status,
                b.distance_m,
                b.is_synthetic
            FROM fn_issues_within_buffer(%s, %s, %s, %s) b
            JOIN issues i ON i.id = b.issue_id
            WHERE (%s OR b.is_synthetic = FALSE)
            ORDER BY b.distance_m ASC
            """,
            (campus["id"], lon, lat, radius_m, include_synthetic),
        )
        rows = [
            {
                "issue_id": int(r["issue_id"]),
                "title": r["title"],
                "category_code": r["category_code"],
                "status": r["status"],
                "distance_m": float(r["distance_m"]),
                "is_synthetic": bool(r["is_synthetic"]),
            }
            for r in cur.fetchall()
        ]

    return (
        jsonify(
            {
                "center": {"lon": lon, "lat": lat},
                "radius_m": radius_m,
                "includes_synthetic": include_synthetic,
                "count": len(rows),
                "issues": rows,
            }
        ),
        200,
    )
