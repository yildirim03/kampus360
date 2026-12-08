"""Sorun bildirimi oluşturma, listeleme, yakınlık analizi, destekleme ve fotoğraf sunumu."""

from __future__ import annotations

from typing import Any

from flask import Blueprint, current_app, jsonify, request, send_file

from app.db import get_db
from app.rate_limit import rate_limit
from app.security import csrf_required, load_current_user, login_required
from app.uploads import (
    PhotoValidationError,
    delete_stored_photo,
    resolve_stored_photo_path,
    save_sanitized_photo,
)

issues_bp = Blueprint("issues", __name__, url_prefix="/api/issues")

VALID_STATUSES = {"open", "in_review", "planned", "resolved", "rejected"}

EXT_TO_MIME = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


def _parse_bool_arg(name: str, default: bool = False) -> bool:
    raw = request.args.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "evet"}


def _parse_coordinates(raw_lon: Any, raw_lat: Any) -> tuple[float, float] | None:
    try:
        lon = float(raw_lon)
        lat = float(raw_lat)
    except (TypeError, ValueError):
        return None
    if not (-180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0):
        return None
    return lon, lat


def _can_view_photo(issue_row: dict[str, Any], user: dict[str, Any] | None) -> bool:
    """Fotoğraf erişim kuralı: yalnız girişli kullanıcı; reddedilenlerde yalnız sahip/yönetici."""
    if not issue_row.get("photo_path") or user is None:
        return False
    if issue_row["status"] == "rejected":
        return user["role"] == "admin" or int(issue_row["user_id"]) == int(user["id"])
    return True


def _serialize_issue(row: dict[str, Any], user: dict[str, Any] | None) -> dict[str, Any]:
    """Başka kullanıcıların kişisel bilgilerini açığa çıkarmadan bildirim JSON'ı üretir."""
    is_owner = user is not None and int(row["user_id"]) == int(user["id"])
    has_photo = bool(row.get("photo_path"))
    photo_url = f"/api/issues/{row['id']}/photo" if _can_view_photo(row, user) else None

    return {
        "id": int(row["id"]),
        "campus_code": row["campus_code"],
        "category": {
            "id": int(row["category_id"]),
            "code": row["category_code"],
            "name": row["category_name"],
            "color_hex": row["color_hex"],
            "priority_weight": int(row["priority_weight"]),
        },
        "building": (
            {"id": int(row["building_id"]), "name": row["building_name"]}
            if row["building_id"] is not None
            else None
        ),
        "title": row["title"],
        "description": row["description"],
        "status": row["status"],
        "support_count": int(row["support_count"]),
        "supported_by_me": bool(row.get("supported_by_me", False)),
        "is_owner": is_owner,
        "has_photo": has_photo,
        "photo_url": photo_url,
        "is_synthetic": bool(row["is_synthetic"]),
        "location": {"lon": float(row["lon"]), "lat": float(row["lat"])},
        "created_at": row["created_at"].isoformat() if row.get("created_at") else None,
        "updated_at": row["updated_at"].isoformat() if row.get("updated_at") else None,
    }


def _resolve_active_campus(cur) -> dict[str, Any] | None:
    campus_code = current_app.config.get("DEFAULT_CAMPUS_CODE", "sau_esentepe")
    cur.execute(
        "SELECT id, code FROM campuses WHERE code = %s AND is_active = TRUE",
        (campus_code,),
    )
    return cur.fetchone()


@issues_bp.get("")
def list_issues():
    """Bildirimleri listeler (varsayılan olarak sentetik kayıtları hariç tutar)."""
    user = load_current_user()
    current_uid = int(user["id"]) if user is not None else -1

    status_filter = request.args.get("status", "").strip()
    category_code = request.args.get("category_code", "").strip()
    building_id_raw = request.args.get("building_id", "").strip()
    include_synthetic = _parse_bool_arg("include_synthetic", default=False)

    if status_filter and status_filter not in VALID_STATUSES:
        return jsonify({"error": "Geçersiz bildirim durumu filtresi."}), 400

    building_id: int | None = None
    if building_id_raw:
        try:
            building_id = int(building_id_raw)
        except ValueError:
            return jsonify({"error": "Geçersiz bina kimliği (building_id)."}), 400

    try:
        limit = min(max(int(request.args.get("limit", "100")), 1), 200)
        offset = max(int(request.args.get("offset", "0")), 0)
    except ValueError:
        return jsonify({"error": "Geçersiz sayfalama parametresi."}), 400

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
        total_count_row = cur.fetchone()
        total_count = int(total_count_row["total_count"]) if total_count_row else 0

        cur.execute(
            f"""
            SELECT
                i.id,
                i.user_id,
                c.code AS campus_code,
                i.category_id,
                cat.code AS category_code,
                cat.name AS category_name,
                cat.color_hex,
                cat.priority_weight,
                i.building_id,
                b.name AS building_name,
                i.title,
                i.description,
                i.status,
                i.photo_path,
                i.is_synthetic,
                ST_X(i.geom) AS lon,
                ST_Y(i.geom) AS lat,
                i.created_at,
                i.updated_at,
                COALESCE(sup.cnt, 0) AS support_count,
                EXISTS (
                    SELECT 1 FROM issue_supports ms
                    WHERE ms.issue_id = i.id AND ms.user_id = %s
                ) AS supported_by_me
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
            LIMIT %s OFFSET %s
            """,
            [current_uid, *params, limit, offset],
        )
        rows = cur.fetchall()

    return (
        jsonify(
            {
                "includes_synthetic": include_synthetic,
                "count": len(rows),
                "total_count": total_count,
                "issues": [_serialize_issue(r, user) for r in rows],
            }
        ),
        200,
    )


@issues_bp.get("/mine")
@login_required
def list_my_issues():
    """Yalnızca oturum açmış kullanıcının kendi bildirimlerini ve durum geçmişini döndürür."""
    user = load_current_user()
    assert user is not None

    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                i.id,
                i.user_id,
                c.code AS campus_code,
                i.category_id,
                cat.code AS category_code,
                cat.name AS category_name,
                cat.color_hex,
                cat.priority_weight,
                i.building_id,
                b.name AS building_name,
                i.title,
                i.description,
                i.status,
                i.photo_path,
                i.is_synthetic,
                ST_X(i.geom) AS lon,
                ST_Y(i.geom) AS lat,
                i.created_at,
                i.updated_at,
                COALESCE(sup.cnt, 0) AS support_count,
                EXISTS (
                    SELECT 1 FROM issue_supports ms
                    WHERE ms.issue_id = i.id AND ms.user_id = %s
                ) AS supported_by_me
            FROM issues i
            JOIN campuses c ON c.id = i.campus_id
            JOIN issue_categories cat ON cat.id = i.category_id
            LEFT JOIN campus_buildings b ON b.id = i.building_id
            LEFT JOIN (
                SELECT issue_id, COUNT(*) AS cnt
                FROM issue_supports
                GROUP BY issue_id
            ) sup ON sup.issue_id = i.id
            WHERE i.user_id = %s
            ORDER BY i.created_at DESC, i.id DESC
            """,
            (user["id"], user["id"]),
        )
        rows = cur.fetchall()

    return (
        jsonify(
            {
                "count": len(rows),
                "issues": [_serialize_issue(r, user) for r in rows],
            }
        ),
        200,
    )


@issues_bp.get("/nearby")
def check_nearby_issues():
    """PostGIS fonksiyonlarıyla kampüs kapsama, en yakın bina ve 30m benzer sorun ön kontrolü."""
    coords = _parse_coordinates(request.args.get("lon"), request.args.get("lat"))
    if coords is None:
        return jsonify({"error": "Geçerli `lon` ve `lat` koordinatları zorunludur."}), 400
    lon, lat = coords

    try:
        radius_m = float(request.args.get("radius_m", "30"))
    except ValueError:
        return jsonify({"error": "Geçersiz yarıçap (radius_m) değeri."}), 400
    if not (5.0 <= radius_m <= 200.0):
        return jsonify({"error": "Yarıçap 5 ile 200 metre arasında olmalıdır."}), 400

    category_code = request.args.get("category_code", "").strip()
    include_synthetic = _parse_bool_arg("include_synthetic", default=False)

    conn = get_db()
    with conn.cursor() as cur:
        campus = _resolve_active_campus(cur)
        if not campus:
            return jsonify({"error": "Aktif kampüs bulunamadı."}), 404

        cur.execute(
            "SELECT fn_is_point_in_campus(%s, %s, %s) AS inside",
            (campus["id"], lon, lat),
        )
        in_campus = bool(cur.fetchone()["inside"])

        nearest_building = None
        if in_campus:
            cur.execute(
                "SELECT * FROM fn_find_nearest_building(%s, %s, %s, 50.0)",
                (campus["id"], lon, lat),
            )
            b_row = cur.fetchone()
            if b_row:
                nearest_building = {
                    "building_id": int(b_row["building_id"]),
                    "building_name": b_row["building_name"],
                    "building_type": b_row["building_type"],
                    "distance_m": float(b_row["distance_m"]),
                    "match_type": b_row["match_type"],
                }

        nearby_similar: list[dict[str, Any]] = []
        if in_campus and category_code:
            cur.execute(
                "SELECT id FROM issue_categories WHERE code = %s AND is_active = TRUE",
                (category_code,),
            )
            cat_row = cur.fetchone()
            if not cat_row:
                return jsonify({"error": "Geçersiz kategori kodu."}), 400

            cur.execute(
                """
                SELECT
                    n.issue_id,
                    i.title,
                    n.status,
                    n.distance_m,
                    n.support_count,
                    n.created_at,
                    n.is_synthetic
                FROM fn_find_nearby_similar_issues(%s, %s, %s, %s, %s) n
                JOIN issues i ON i.id = n.issue_id
                WHERE (%s OR n.is_synthetic = FALSE)
                """,
                (campus["id"], cat_row["id"], lon, lat, radius_m, include_synthetic),
            )
            for row in cur.fetchall():
                nearby_similar.append(
                    {
                        "issue_id": int(row["issue_id"]),
                        "title": row["title"],
                        "status": row["status"],
                        "distance_m": float(row["distance_m"]),
                        "support_count": int(row["support_count"]),
                        "is_synthetic": bool(row["is_synthetic"]),
                        "created_at": row["created_at"].isoformat(),
                    }
                )

    return (
        jsonify(
            {
                "in_campus": in_campus,
                "radius_m": radius_m,
                "nearest_building": nearest_building,
                "nearby_similar_issues": nearby_similar,
                "has_similar_warning": len(nearby_similar) > 0,
            }
        ),
        200,
    )


@issues_bp.post("")
@login_required
@csrf_required
@rate_limit("issue_create", "RATE_LIMIT_ISSUE_MAX", "RATE_LIMIT_ISSUE_WINDOW", per_user=True)
def create_issue():
    """Konum ve isteğe bağlı güvenli fotoğraf içeren yeni sorun bildirimi oluşturur."""
    user = load_current_user()
    assert user is not None

    if request.content_type and "multipart/form-data" in request.content_type:
        payload = request.form
        photo_file = request.files.get("photo")
    else:
        payload = request.get_json(silent=True) or {}
        photo_file = None

    title = str(payload.get("title", "")).strip()
    description = str(payload.get("description", "")).strip()
    category_code = str(payload.get("category_code", "")).strip()
    coords = _parse_coordinates(payload.get("lon"), payload.get("lat"))

    if len(title) < 5 or len(title) > 160:
        return jsonify({"error": "Başlık 5 ile 160 karakter arasında olmalıdır."}), 400
    if len(description) < 10 or len(description) > 2000:
        return jsonify({"error": "Açıklama 10 ile 2000 karakter arasında olmalıdır."}), 400
    if not category_code:
        return jsonify({"error": "Sorun kategorisi (category_code) zorunludur."}), 400
    if coords is None:
        return jsonify({"error": "Geçerli `lon` ve `lat` koordinatları zorunludur."}), 400
    lon, lat = coords

    conn = get_db()
    saved_filename: str | None = None
    upload_dir = current_app.config["UPLOAD_DIR"]
    max_bytes = int(current_app.config.get("MAX_CONTENT_LENGTH", 5 * 1024 * 1024))

    try:
        with conn.cursor() as cur:
            campus = _resolve_active_campus(cur)
            if not campus:
                return jsonify({"error": "Aktif kampüs bulunamadı."}), 500

            cur.execute(
                "SELECT id, code FROM issue_categories WHERE code = %s AND is_active = TRUE",
                (category_code,),
            )
            category = cur.fetchone()
            if not category:
                return jsonify({"error": "Geçersiz veya pasif sorun kategorisi."}), 400

            # 1. Mevcut PostGIS fonksiyonu ile kampüs sınırı doğrulaması
            cur.execute(
                "SELECT fn_is_point_in_campus(%s, %s, %s) AS inside",
                (campus["id"], lon, lat),
            )
            if not cur.fetchone()["inside"]:
                return (
                    jsonify(
                        {
                            "error": (
                                "Seçilen konum SAÜ Esentepe Kampüsü sınırları dışındadır. "
                                "Lütfen kampüs içerisinden bir nokta seçiniz."
                            )
                        }
                    ),
                    422,
                )

            # 2. Mevcut PostGIS fonksiyonu ile otomatik bina ilişkilendirmesi
            cur.execute(
                "SELECT * FROM fn_find_nearest_building(%s, %s, %s, 50.0)",
                (campus["id"], lon, lat),
            )
            nearest_b = cur.fetchone()
            building_id = int(nearest_b["building_id"]) if nearest_b else None

            # 3. Mevcut PostGIS fonksiyonu ile 30m çevredeki benzer açık bildirimlerin tespiti
            cur.execute(
                """
                SELECT
                    n.issue_id,
                    i.title,
                    n.status,
                    n.distance_m,
                    n.support_count
                FROM fn_find_nearby_similar_issues(%s, %s, %s, %s, 30.0) n
                JOIN issues i ON i.id = n.issue_id
                WHERE n.is_synthetic = FALSE
                """,
                (campus["id"], category["id"], lon, lat),
            )
            nearby_similar = [
                {
                    "issue_id": int(r["issue_id"]),
                    "title": r["title"],
                    "status": r["status"],
                    "distance_m": float(r["distance_m"]),
                    "support_count": int(r["support_count"]),
                }
                for r in cur.fetchall()
            ]

            # 4. İsteğe bağlı fotoğraf doğrulama, EXIF temizleme ve kayıt
            if photo_file is not None and photo_file.filename:
                saved_filename = save_sanitized_photo(
                    photo_file,
                    upload_dir,
                    max_bytes=max_bytes,
                )

            # 5. Bildirim + ilk durum geçmişi kaydı (is_synthetic her zaman FALSE)
            cur.execute(
                """
                INSERT INTO issues (
                    campus_id, user_id, category_id, building_id,
                    title, description, status, photo_path, is_synthetic, geom
                )
                VALUES (
                    %s, %s, %s, %s, %s, %s, 'open', %s, FALSE,
                    ST_SetSRID(ST_MakePoint(%s, %s), 4326)
                )
                RETURNING id
                """,
                (
                    campus["id"],
                    user["id"],
                    category["id"],
                    building_id,
                    title,
                    description,
                    saved_filename,
                    lon,
                    lat,
                ),
            )
            issue_id = int(cur.fetchone()["id"])

            cur.execute(
                """
                INSERT INTO issue_status_history (
                    issue_id, old_status, new_status, changed_by, note
                )
                VALUES (%s, NULL, 'open', %s, %s)
                """,
                (issue_id, user["id"], "Bildirim oluşturuldu."),
            )

            cur.execute(
                """
                SELECT
                    i.id,
                    i.user_id,
                    c.code AS campus_code,
                    i.category_id,
                    cat.code AS category_code,
                    cat.name AS category_name,
                    cat.color_hex,
                    cat.priority_weight,
                    i.building_id,
                    b.name AS building_name,
                    i.title,
                    i.description,
                    i.status,
                    i.photo_path,
                    i.is_synthetic,
                    ST_X(i.geom) AS lon,
                    ST_Y(i.geom) AS lat,
                    i.created_at,
                    i.updated_at,
                    0 AS support_count,
                    FALSE AS supported_by_me
                FROM issues i
                JOIN campuses c ON c.id = i.campus_id
                JOIN issue_categories cat ON cat.id = i.category_id
                LEFT JOIN campus_buildings b ON b.id = i.building_id
                WHERE i.id = %s
                """,
                (issue_id,),
            )
            created_row = cur.fetchone()
            conn.commit()
    except PhotoValidationError as exc:
        conn.rollback()
        delete_stored_photo(upload_dir, saved_filename)
        return jsonify({"error": str(exc)}), exc.status_code
    except Exception:
        conn.rollback()
        delete_stored_photo(upload_dir, saved_filename)
        raise

    building_match = (
        {
            "building_id": int(nearest_b["building_id"]),
            "building_name": nearest_b["building_name"],
            "distance_m": float(nearest_b["distance_m"]),
            "match_type": nearest_b["match_type"],
        }
        if nearest_b
        else None
    )

    return (
        jsonify(
            {
                "message": "Sorun bildirimi başarıyla oluşturuldu.",
                "issue": _serialize_issue(created_row, user),
                "building_match": building_match,
                "nearby_similar_issues": nearby_similar,
            }
        ),
        201,
    )


@issues_bp.get("/<int:issue_id>")
def get_issue_detail(issue_id: int):
    """Tekil bildirim detayını ve kişisel veriden arındırılmış durum geçmişini döndürür."""
    user = load_current_user()
    current_uid = int(user["id"]) if user is not None else -1

    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                i.id,
                i.user_id,
                c.code AS campus_code,
                i.category_id,
                cat.code AS category_code,
                cat.name AS category_name,
                cat.color_hex,
                cat.priority_weight,
                i.building_id,
                b.name AS building_name,
                i.title,
                i.description,
                i.status,
                i.photo_path,
                i.is_synthetic,
                ST_X(i.geom) AS lon,
                ST_Y(i.geom) AS lat,
                i.created_at,
                i.updated_at,
                (SELECT COUNT(*) FROM issue_supports s WHERE s.issue_id = i.id) AS support_count,
                EXISTS (
                    SELECT 1 FROM issue_supports ms
                    WHERE ms.issue_id = i.id AND ms.user_id = %s
                ) AS supported_by_me
            FROM issues i
            JOIN campuses c ON c.id = i.campus_id
            JOIN issue_categories cat ON cat.id = i.category_id
            LEFT JOIN campus_buildings b ON b.id = i.building_id
            WHERE i.id = %s
            """,
            (current_uid, issue_id),
        )
        row = cur.fetchone()
        if not row:
            return jsonify({"error": "Bildirim bulunamadı."}), 404

        cur.execute(
            """
            SELECT
                h.id,
                h.old_status,
                h.new_status,
                h.note,
                h.changed_at,
                u.role AS changed_by_role
            FROM issue_status_history h
            JOIN users u ON u.id = h.changed_by
            WHERE h.issue_id = %s
            ORDER BY h.changed_at ASC, h.id ASC
            """,
            (issue_id,),
        )
        history = [
            {
                "id": int(h["id"]),
                "old_status": h["old_status"],
                "new_status": h["new_status"],
                "note": h["note"],
                "changed_by_role": h["changed_by_role"],
                "changed_at": h["changed_at"].isoformat(),
            }
            for h in cur.fetchall()
        ]

    payload = _serialize_issue(row, user)
    payload["status_history"] = history
    return jsonify({"issue": payload}), 200


@issues_bp.patch("/<int:issue_id>")
@login_required
@csrf_required
def update_my_issue(issue_id: int):
    """Bildirim sahibinin yalnızca 'open' durumundaki bildirimini düzenlemesini sağlar."""
    user = load_current_user()
    assert user is not None

    payload = request.get_json(silent=True) or {}
    title = str(payload.get("title", "")).strip()
    description = str(payload.get("description", "")).strip()
    category_code = str(payload.get("category_code", "")).strip()

    if len(title) < 5 or len(title) > 160:
        return jsonify({"error": "Başlık 5 ile 160 karakter arasında olmalıdır."}), 400
    if len(description) < 10 or len(description) > 2000:
        return jsonify({"error": "Açıklama 10 ile 2000 karakter arasında olmalıdır."}), 400
    if not category_code:
        return jsonify({"error": "Sorun kategorisi (category_code) zorunludur."}), 400

    conn = get_db()
    with conn.cursor() as cur:
        cur.execute("SELECT id, user_id, status FROM issues WHERE id = %s", (issue_id,))
        existing = cur.fetchone()
        if not existing:
            return jsonify({"error": "Bildirim bulunamadı."}), 404
        if int(existing["user_id"]) != int(user["id"]):
            return (
                jsonify(
                    {"error": "Yalnızca kendi oluşturduğunuz bildirimleri düzenleyebilirsiniz."}
                ),
                403,
            )
        if existing["status"] != "open":
            return (
                jsonify(
                    {
                        "error": (
                            "Yalnızca 'Yeni' durumundaki (henüz işleme alınmamış) "
                            "bildirimler düzenlenebilir."
                        )
                    }
                ),
                409,
            )

        cur.execute(
            "SELECT id FROM issue_categories WHERE code = %s AND is_active = TRUE",
            (category_code,),
        )
        cat = cur.fetchone()
        if not cat:
            return jsonify({"error": "Geçersiz veya pasif sorun kategorisi."}), 400

        cur.execute(
            """
            UPDATE issues
            SET title = %s, description = %s, category_id = %s
            WHERE id = %s
            """,
            (title, description, cat["id"], issue_id),
        )
        conn.commit()

        cur.execute(
            """
            SELECT
                i.id,
                i.user_id,
                c.code AS campus_code,
                i.category_id,
                cat.code AS category_code,
                cat.name AS category_name,
                cat.color_hex,
                cat.priority_weight,
                i.building_id,
                b.name AS building_name,
                i.title,
                i.description,
                i.status,
                i.photo_path,
                i.is_synthetic,
                ST_X(i.geom) AS lon,
                ST_Y(i.geom) AS lat,
                i.created_at,
                i.updated_at,
                (SELECT COUNT(*) FROM issue_supports s WHERE s.issue_id = i.id) AS support_count,
                EXISTS (
                    SELECT 1 FROM issue_supports ms
                    WHERE ms.issue_id = i.id AND ms.user_id = %s
                ) AS supported_by_me
            FROM issues i
            JOIN campuses c ON c.id = i.campus_id
            JOIN issue_categories cat ON cat.id = i.category_id
            LEFT JOIN campus_buildings b ON b.id = i.building_id
            WHERE i.id = %s
            """,
            (int(user["id"]), issue_id),
        )
        updated_row = cur.fetchone()

        cur.execute(
            """
            SELECT
                h.id,
                h.old_status,
                h.new_status,
                h.note,
                h.changed_at,
                u.role AS changed_by_role
            FROM issue_status_history h
            JOIN users u ON u.id = h.changed_by
            WHERE h.issue_id = %s
            ORDER BY h.changed_at ASC, h.id ASC
            """,
            (issue_id,),
        )
        history = [
            {
                "id": int(h["id"]),
                "old_status": h["old_status"],
                "new_status": h["new_status"],
                "note": h["note"],
                "changed_by_role": h["changed_by_role"],
                "changed_at": h["changed_at"].isoformat(),
            }
            for h in cur.fetchall()
        ]

    issue_payload = _serialize_issue(updated_row, user)
    issue_payload["status_history"] = history
    return jsonify({"message": "Bildiriminiz güncellendi.", "issue": issue_payload}), 200


@issues_bp.delete("/<int:issue_id>")
@login_required
@csrf_required
def delete_my_issue(issue_id: int):
    """Bildirim sahibinin yalnızca 'open' durumundaki bildirimini kalıcı olarak siler."""
    user = load_current_user()
    assert user is not None

    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, user_id, status, photo_path FROM issues WHERE id = %s",
            (issue_id,),
        )
        existing = cur.fetchone()
        if not existing:
            return jsonify({"error": "Bildirim bulunamadı."}), 404
        if int(existing["user_id"]) != int(user["id"]):
            return (
                jsonify({"error": "Yalnızca kendi oluşturduğunuz bildirimleri silebilirsiniz."}),
                403,
            )
        if existing["status"] != "open":
            return (
                jsonify(
                    {
                        "error": (
                            "Yalnızca 'Yeni' durumundaki (henüz işleme alınmamış) "
                            "bildirimler silinebilir."
                        )
                    }
                ),
                409,
            )

        photo_path = existing.get("photo_path")
        cur.execute("DELETE FROM issues WHERE id = %s", (issue_id,))
        conn.commit()

    if photo_path:
        delete_stored_photo(current_app.config["UPLOAD_DIR"], photo_path)

    return jsonify({"message": "Bildiriminiz silindi.", "deleted_issue_id": issue_id}), 200


@issues_bp.post("/<int:issue_id>/support")
@login_required
@csrf_required
def support_issue(issue_id: int):
    """Mevcut bir bildirimi kullanıcı başına en fazla bir kez destekler."""
    user = load_current_user()
    assert user is not None

    conn = get_db()
    with conn.cursor() as cur:
        cur.execute("SELECT id, status FROM issues WHERE id = %s", (issue_id,))
        issue = cur.fetchone()
        if not issue:
            return jsonify({"error": "Bildirim bulunamadı."}), 404
        if issue["status"] == "rejected":
            return jsonify({"error": "Reddedilmiş bir bildirim desteklenemez."}), 400

        cur.execute(
            """
            INSERT INTO issue_supports (issue_id, user_id)
            VALUES (%s, %s)
            ON CONFLICT (issue_id, user_id) DO NOTHING
            RETURNING id
            """,
            (issue_id, user["id"]),
        )
        inserted = cur.fetchone() is not None
        cur.execute("SELECT COUNT(*) AS cnt FROM issue_supports WHERE issue_id = %s", (issue_id,))
        support_count = int(cur.fetchone()["cnt"])
        conn.commit()

    return (
        jsonify(
            {
                "issue_id": issue_id,
                "supported_by_me": True,
                "already_supported": not inserted,
                "support_count": support_count,
            }
        ),
        201 if inserted else 200,
    )


@issues_bp.delete("/<int:issue_id>/support")
@login_required
@csrf_required
def unsupport_issue(issue_id: int):
    """Kullanıcının mevcut bir bildirimdeki desteğini geri alır."""
    user = load_current_user()
    assert user is not None

    conn = get_db()
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM issues WHERE id = %s", (issue_id,))
        if not cur.fetchone():
            return jsonify({"error": "Bildirim bulunamadı."}), 404

        cur.execute(
            "DELETE FROM issue_supports WHERE issue_id = %s AND user_id = %s",
            (issue_id, user["id"]),
        )
        removed = cur.rowcount > 0
        cur.execute("SELECT COUNT(*) AS cnt FROM issue_supports WHERE issue_id = %s", (issue_id,))
        support_count = int(cur.fetchone()["cnt"])
        conn.commit()

    return (
        jsonify(
            {
                "issue_id": issue_id,
                "supported_by_me": False,
                "removed": removed,
                "support_count": support_count,
            }
        ),
        200,
    )


@issues_bp.get("/<int:issue_id>/photo")
@login_required
def get_issue_photo(issue_id: int):
    """Bildirim fotoğrafını erişim denetimi ve path traversal korumasıyla sunar."""
    user = load_current_user()
    assert user is not None

    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, user_id, status, photo_path FROM issues WHERE id = %s",
            (issue_id,),
        )
        row = cur.fetchone()

    if not row or not row["photo_path"]:
        return jsonify({"error": "Bu bildirim için kayıtlı fotoğraf bulunamadı."}), 404

    if not _can_view_photo(row, user):
        return jsonify({"error": "Bu fotoğrafı görüntüleme yetkiniz bulunmamaktadır."}), 403

    photo_path = resolve_stored_photo_path(current_app.config["UPLOAD_DIR"], row["photo_path"])
    if photo_path is None:
        return jsonify({"error": "Fotoğraf dosyasına ulaşılamadı."}), 404

    mimetype = EXT_TO_MIME.get(photo_path.suffix.lower(), "application/octet-stream")
    resp = send_file(photo_path, mimetype=mimetype, conditional=False)
    resp.headers["Cache-Control"] = "private, no-store"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp
