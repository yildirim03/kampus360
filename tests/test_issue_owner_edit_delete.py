"""Bildirim sahibinin yalnızca 'open' durumundaki bildirimini düzenleme ve silme testleri."""

from __future__ import annotations

import io
from collections.abc import Generator
from pathlib import Path

import pytest
from flask import Flask
from PIL import Image
from werkzeug.security import generate_password_hash

from app import create_app
from app.config import PROJECT_ROOT
from app.db import get_db


def _make_png_bytes() -> bytes:
    img = Image.new("RGB", (120, 90), color=(20, 43, 73))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture()
def owner_env(tmp_path: Path) -> Generator[dict[str, object], None, None]:
    """İzole `kampus360_test` DB ve geçici upload klasörü ile sahip düzenleme/silme ortamı."""
    upload_dir = tmp_path / "owner_uploads"
    flask_app = create_app(config_override={"UPLOAD_DIR": str(upload_dir)}, testing=True)
    assert flask_app.config["DB_CONNINFO"]["dbname"] == "kampus360_test"

    with flask_app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM campuses WHERE code = 'sau_esentepe'")
            campus_id = int(cur.fetchone()["id"])

            cur.execute(
                """
                SELECT
                    ST_X(ST_PointOnSurface(geom)) AS lon,
                    ST_Y(ST_PointOnSurface(geom)) AS lat
                FROM campus_buildings
                WHERE name IS NOT NULL
                ORDER BY id
                LIMIT 1
                """
            )
            pt = cur.fetchone()
            lon = float(pt["lon"])
            lat = float(pt["lat"])

            cur.execute(
                """
                INSERT INTO users (campus_id, full_name, email, password_hash, role, is_active)
                VALUES
                    (%s, 'Sahip Öğrenci', 'owner_stu1@example.invalid', %s, 'student', TRUE),
                    (%s, 'Diğer Öğrenci', 'owner_stu2@example.invalid', %s, 'student', TRUE),
                    (%s, 'Sahip Yönetici', 'owner_adm@example.invalid', %s, 'admin', TRUE)
                ON CONFLICT (email) DO UPDATE SET
                    role = EXCLUDED.role,
                    password_hash = EXCLUDED.password_hash,
                    is_active = TRUE
                """,
                (
                    campus_id,
                    generate_password_hash("StudentPass123", method="scrypt"),
                    campus_id,
                    generate_password_hash("StudentPass123", method="scrypt"),
                    campus_id,
                    generate_password_hash("AdminPass123!", method="scrypt"),
                ),
            )
            conn.commit()

    yield {"app": flask_app, "upload_dir": upload_dir, "lon": lon, "lat": lat}

    with flask_app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM issues WHERE user_id IN ("
                "SELECT id FROM users WHERE email IN ("
                "'owner_stu1@example.invalid', 'owner_stu2@example.invalid', "
                "'owner_adm@example.invalid'))"
            )
            cur.execute(
                "DELETE FROM users WHERE email IN ("
                "'owner_stu1@example.invalid', 'owner_stu2@example.invalid', "
                "'owner_adm@example.invalid')"
            )
            conn.commit()


def _login(app: Flask, email: str, password: str):
    c = app.test_client()
    r = c.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200
    return c, r.get_json()["csrf_token"]


def test_owner_edit_issue_permissions_validation_and_status_lock(
    owner_env: dict[str, object],
) -> None:
    """PATCH /api/issues/<id> yetki, CSRF, doğrulama ve open-durumu kilidini uygulamalı."""
    flask_app = owner_env["app"]
    assert isinstance(flask_app, Flask)
    lon = owner_env["lon"]
    lat = owner_env["lat"]

    c_owner, csrf_owner = _login(flask_app, "owner_stu1@example.invalid", "StudentPass123")
    c_other, csrf_other = _login(flask_app, "owner_stu2@example.invalid", "StudentPass123")
    c_admin, csrf_admin = _login(flask_app, "owner_adm@example.invalid", "AdminPass123!")

    create_res = c_owner.post(
        "/api/issues",
        json={
            "title": "İlk bildirim başlığı",
            "description": "İlk oluşturulan sorun açıklaması burada.",
            "category_code": "lighting",
            "lon": lon,
            "lat": lat,
        },
        headers={"X-CSRF-Token": csrf_owner},
    )
    assert create_res.status_code == 201
    issue_id = int(create_res.get_json()["issue"]["id"])

    # Anonim -> 401, eksik CSRF -> 403, eksik kayıt -> 404
    anon = flask_app.test_client()
    assert anon.patch(f"/api/issues/{issue_id}", json={}).status_code == 401
    assert c_owner.patch(f"/api/issues/{issue_id}", json={}).status_code == 403
    assert (
        c_owner.patch(
            "/api/issues/99999999",
            json={
                "title": "Olmayan kayıt başlığı",
                "description": "Olmayan kayıt açıklaması en az on karakter.",
                "category_code": "lighting",
            },
            headers={"X-CSRF-Token": csrf_owner},
        ).status_code
        == 404
    )

    # Başka öğrenci veya sahip olmayan yönetici -> 403
    for client_x, csrf_x in ((c_other, csrf_other), (c_admin, csrf_admin)):
        forbidden = client_x.patch(
            f"/api/issues/{issue_id}",
            json={
                "title": "Başkasının düzenleme denemesi",
                "description": "Başkasının bildirimini düzenleme denemesi açıklaması.",
                "category_code": "lighting",
            },
            headers={"X-CSRF-Token": csrf_x},
        )
        assert forbidden.status_code == 403

    # Geçersiz alanlar -> 400
    for bad_body in (
        {"title": "Kısa", "description": "Yeterince uzun açıklama.", "category_code": "lighting"},
        {"title": "Yeterli başlık", "description": "Kısa", "category_code": "lighting"},
        {
            "title": "Yeterli başlık",
            "description": "Yeterince uzun açıklama.",
            "category_code": "yok",
        },
    ):
        bad = c_owner.patch(
            f"/api/issues/{issue_id}",
            json=bad_body,
            headers={"X-CSRF-Token": csrf_owner},
        )
        assert bad.status_code == 400

    # Sahibi open durumundayken güncelleyebilmeli -> 200
    ok_res = c_owner.patch(
        f"/api/issues/{issue_id}",
        json={
            "title": "Güncellenmiş kaldırım arızası",
            "description": "Düzenlenen bildirim açıklaması burada netleştirildi.",
            "category_code": "sidewalk_road",
        },
        headers={"X-CSRF-Token": csrf_owner},
    )
    assert ok_res.status_code == 200
    updated = ok_res.get_json()["issue"]
    assert updated["title"] == "Güncellenmiş kaldırım arızası"
    assert updated["category"]["code"] == "sidewalk_road"
    assert updated["is_owner"] is True

    # Yönetici işlemine alındıktan sonra tüm non-open durumlarda -> 409
    for locked_status in ("in_review", "planned", "resolved", "rejected"):
        st_res = c_admin.patch(
            f"/api/admin/issues/{issue_id}/status",
            json={"status": locked_status, "note": "İşlem kilidi testi"},
            headers={"X-CSRF-Token": csrf_admin},
        )
        assert st_res.status_code == 200

        locked = c_owner.patch(
            f"/api/issues/{issue_id}",
            json={
                "title": "Kilitli düzenleme denemesi",
                "description": "İşleme alındıktan sonra düzenleme reddedilmeli.",
                "category_code": "lighting",
            },
            headers={"X-CSRF-Token": csrf_owner},
        )
        assert locked.status_code == 409


def test_owner_delete_issue_cascades_and_cleans_photo(owner_env: dict[str, object]) -> None:
    """DELETE /api/issues/<id> open iken destek+fotoğrafı temizlemeli; işlem sonrası 409 vermeli."""
    flask_app = owner_env["app"]
    upload_dir = owner_env["upload_dir"]
    assert isinstance(flask_app, Flask)
    assert isinstance(upload_dir, Path)
    lon = owner_env["lon"]
    lat = owner_env["lat"]

    c_owner, csrf_owner = _login(flask_app, "owner_stu1@example.invalid", "StudentPass123")
    c_other, csrf_other = _login(flask_app, "owner_stu2@example.invalid", "StudentPass123")
    c_admin, csrf_admin = _login(flask_app, "owner_adm@example.invalid", "AdminPass123!")

    # Fotoğraflı yeni bildirim
    create_res = c_owner.post(
        "/api/issues",
        data={
            "title": "Silinecek fotoğraflı bildirim",
            "description": "Fotoğraflı test bildirimi kalıcı olarak silinecek.",
            "category_code": "lighting",
            "lon": str(lon),
            "lat": str(lat),
            "photo": (io.BytesIO(_make_png_bytes()), "kanit.png"),
        },
        content_type="multipart/form-data",
        headers={"X-CSRF-Token": csrf_owner},
    )
    assert create_res.status_code == 201
    issue_id = int(create_res.get_json()["issue"]["id"])

    # Başka kullanıcı desteklesin
    sup_res = c_other.post(
        f"/api/issues/{issue_id}/support",
        headers={"X-CSRF-Token": csrf_other},
    )
    assert sup_res.status_code == 201

    with flask_app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute("SELECT photo_path FROM issues WHERE id = %s", (issue_id,))
            photo_name = cur.fetchone()["photo_path"]
            assert photo_name
            assert (upload_dir / photo_name).is_file()

    # Yetki ve CSRF kontrolleri
    anon = flask_app.test_client()
    assert anon.delete(f"/api/issues/{issue_id}").status_code == 401
    assert c_owner.delete(f"/api/issues/{issue_id}").status_code == 403
    assert (
        c_other.delete(
            f"/api/issues/{issue_id}",
            headers={"X-CSRF-Token": csrf_other},
        ).status_code
        == 403
    )

    # Sahibi silebilmeli -> DB + support + history + diskteki fotoğraf silinir
    del_res = c_owner.delete(
        f"/api/issues/{issue_id}",
        headers={"X-CSRF-Token": csrf_owner},
    )
    assert del_res.status_code == 200
    assert del_res.get_json()["deleted_issue_id"] == issue_id
    assert not (upload_dir / photo_name).exists()
    assert c_owner.get(f"/api/issues/{issue_id}").status_code == 404

    with flask_app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS cnt FROM issue_supports WHERE issue_id = %s",
                (issue_id,),
            )
            assert cur.fetchone()["cnt"] == 0
            cur.execute(
                "SELECT COUNT(*) AS cnt FROM issue_status_history WHERE issue_id = %s",
                (issue_id,),
            )
            assert cur.fetchone()["cnt"] == 0

    # Yönetici işlemine alınmış bildirim silinememeli -> 409
    create_locked = c_owner.post(
        "/api/issues",
        json={
            "title": "İncelenen kilitli bildirim",
            "description": "Yönetici işlemine alınınca silinemeyecek kayıt.",
            "category_code": "lighting",
            "lon": lon,
            "lat": lat,
        },
        headers={"X-CSRF-Token": csrf_owner},
    )
    assert create_locked.status_code == 201
    locked_id = int(create_locked.get_json()["issue"]["id"])
    assert (
        c_admin.patch(
            f"/api/admin/issues/{locked_id}/status",
            json={"status": "in_review", "note": "İncelemeye alındı"},
            headers={"X-CSRF-Token": csrf_admin},
        ).status_code
        == 200
    )
    del_locked = c_owner.delete(
        f"/api/issues/{locked_id}",
        headers={"X-CSRF-Token": csrf_owner},
    )
    assert del_locked.status_code == 409


def test_owner_edit_delete_frontend_markers() -> None:
    """Detay paneli ve sayfa JS dosyalarında sahip düzenleme/silme akışları tanımlı olmalıdır."""
    js_root = Path(PROJECT_ROOT) / "frontend" / "assets" / "js"
    detail_js = (js_root / "components" / "issue-detail.js").read_text(encoding="utf-8")
    for token in (
        "detail-owner-edit-btn",
        "detail-owner-delete-btn",
        "owner-edit-form",
        "owner-delete-confirm",
        "onIssueUpdated",
        "onIssueDeleted",
        "method: \"PATCH\"",
        "method: \"DELETE\"",
    ):
        assert token in detail_js

    for rel in ("pages/my-issues.js", "pages/map.js"):
        src = (js_root / rel).read_text(encoding="utf-8")
        assert "onIssueUpdated" in src
        assert "onIssueDeleted" in src


def test_admin_can_create_issue_and_nav_exposes_report_action(
    owner_env: dict[str, object],
) -> None:
    """Yönetici hem API üzerinden bildirim açıp silebilmeli hem üst/yan menüde görmelidir."""
    flask_app = owner_env["app"]
    assert isinstance(flask_app, Flask)
    lon = owner_env["lon"]
    lat = owner_env["lat"]

    c_admin, csrf_admin = _login(flask_app, "owner_adm@example.invalid", "AdminPass123!")
    res_create = c_admin.post(
        "/api/issues",
        json={
            "title": "Yönetici saha denetimi bildirimi",
            "description": "Yönetici tarafından saha kontrolünde oluşturulan kayıt.",
            "category_code": "lighting",
            "lon": lon,
            "lat": lat,
        },
        headers={"X-CSRF-Token": csrf_admin},
    )
    assert res_create.status_code == 201
    issue = res_create.get_json()["issue"]
    assert issue["is_owner"] is True

    res_del = c_admin.delete(
        f"/api/issues/{issue['id']}",
        headers={"X-CSRF-Token": csrf_admin},
    )
    assert res_del.status_code == 200

    nav_js = (
        Path(PROJECT_ROOT) / "frontend" / "assets" / "js" / "components" / "nav.js"
    ).read_text(encoding="utf-8")
    topbar_block = nav_js.split("export function mountStudentTopbar")[1].split(
        "export function mountAdminSidebar"
    )[0]
    assert 'id: "nav-report-btn"' in topbar_block
    assert "if (!isAdmin) {\n      const reportBtn" not in topbar_block

    sidebar_block = nav_js.split("export function mountAdminSidebar")[1]
    assert "?bildir=1" in sidebar_block
    assert '"Sorun Bildir"' in sidebar_block
