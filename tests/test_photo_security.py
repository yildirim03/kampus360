"""Aşama 5 — Fotoğraf yükleme güvenliği, EXIF/GPS temizliği, boyut/çözünürlük ve yetki testleri."""

from __future__ import annotations

import io
from collections.abc import Generator
from pathlib import Path

import pytest
from flask import Flask
from PIL import Image
from werkzeug.security import generate_password_hash

from app import create_app
from app.db import get_db


def _make_jpeg_with_exif(width: int = 2400, height: int = 1600) -> bytes:
    """EXIF kamera ve GPS benzeri metaveri içeren geçerli JPEG baytları üretir."""
    img = Image.new("RGB", (width, height), color=(37, 99, 235))
    exif = Image.Exif()
    exif[0x010F] = "TestCameraBrand"
    exif[0x0110] = "TestPhoneModel"
    exif[0x0131] = "SensitiveSoftwareTag"
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes(), quality=80)
    return buf.getvalue()


@pytest.fixture()
def photo_env(tmp_path: Path) -> Generator[dict[str, object], None, None]:
    """Geçici izole yükleme klasörü ile test uygulaması ve test kullanıcıları kurar."""
    upload_dir = tmp_path / "uploads_test"
    flask_app = create_app(
        config_override={"UPLOAD_DIR": str(upload_dir)},
        testing=True,
    )
    assert flask_app.config["DB_CONNINFO"]["dbname"] == "kampus360_test"

    with flask_app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM campuses WHERE code = 'sau_esentepe'")
            campus_id = int(cur.fetchone()["id"])
            cur.execute(
                """
                SELECT ST_X(ST_PointOnSurface(geom)) AS lon, ST_Y(ST_PointOnSurface(geom)) AS lat
                FROM campus_buildings WHERE name IS NOT NULL ORDER BY id ASC LIMIT 1
                """
            )
            pt = cur.fetchone()

            # Yönetici test hesabı oluştur
            cur.execute(
                """
                INSERT INTO users (campus_id, full_name, email, password_hash, role, is_active)
                VALUES (%s, 'Test Yönetici', 'photo_admin@example.invalid', %s, 'admin', TRUE)
                ON CONFLICT (email) DO UPDATE SET role = 'admin', is_active = TRUE
                """,
                (campus_id, generate_password_hash("AdminPass123!", method="scrypt")),
            )
            conn.commit()

    yield {"app": flask_app, "upload_dir": upload_dir, "pt": pt}

    with flask_app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM issues WHERE user_id IN "
                "(SELECT id FROM users WHERE email LIKE 'photo_%@example.invalid')"
            )
            cur.execute("DELETE FROM users WHERE email LIKE 'photo_%@example.invalid'")
            conn.commit()


def test_photo_exif_stripped_resized_uuid_and_access_control(photo_env: dict[str, object]) -> None:
    """EXIF temizlenmeli, >1600px küçültülmeli, UUID ad kullanılmalı ve erişim korunmalıdır."""
    app: Flask = photo_env["app"]
    upload_dir: Path = photo_env["upload_dir"]
    pt = photo_env["pt"]

    owner_client = app.test_client()
    r1 = owner_client.post(
        "/api/auth/register",
        json={
            "full_name": "Foto Sahibi",
            "email": "photo_owner@example.invalid",
            "password": "PhotoUser123",
        },
    )
    assert r1.status_code == 201
    csrf_owner = r1.get_json()["csrf_token"]

    raw_jpeg = _make_jpeg_with_exif(2400, 1600)
    # Girdi dosyasında EXIF bulunduğunu önceden doğrula
    with Image.open(io.BytesIO(raw_jpeg)) as orig:
        assert len(orig.getexif()) >= 3

    create_res = owner_client.post(
        "/api/issues",
        headers={"X-CSRF-Token": csrf_owner},
        data={
            "title": "Kaldırım taşı kırılmış fotoğraf testi",
            "description": "EXIF ve çözünürlük temizliği testi için yüklenen örnek fotoğraf.",
            "category_code": "sidewalk_road",
            "lon": str(pt["lon"]),
            "lat": str(pt["lat"]),
            "photo": (io.BytesIO(raw_jpeg), "../../evil_name.jpg"),
        },
        content_type="multipart/form-data",
    )
    assert create_res.status_code == 201
    issue_id = create_res.get_json()["issue"]["id"]
    assert create_res.get_json()["issue"]["has_photo"] is True
    assert create_res.get_json()["issue"]["photo_url"] == f"/api/issues/{issue_id}/photo"

    # Diskte yalnızca 1 adet rastgele UUID dosya olmalı; EXIF boş ve kenar <= 1600 olmalı
    stored_files = list(upload_dir.iterdir())
    assert len(stored_files) == 1
    stored = stored_files[0]
    assert "evil" not in stored.name
    assert stored.suffix == ".jpg"
    with Image.open(stored) as saved_img:
        assert max(saved_img.size) <= 1600
        assert len(saved_img.getexif()) == 0
    assert b"TestCameraBrand" not in stored.read_bytes()

    # Anonim kullanıcı fotoğrafı göremez (401)
    anon = app.test_client()
    assert anon.get(f"/api/issues/{issue_id}/photo").status_code == 401

    # Başka girişli öğrenci açık bildirimin fotoğrafını görebilir (200)
    other_client = app.test_client()
    other_client.post(
        "/api/auth/register",
        json={
            "full_name": "Diğer Öğrenci",
            "email": "photo_other@example.invalid",
            "password": "PhotoUser123",
        },
    )
    ok_photo = other_client.get(f"/api/issues/{issue_id}/photo")
    assert ok_photo.status_code == 200
    assert ok_photo.content_type == "image/jpeg"
    assert ok_photo.headers.get("X-Content-Type-Options") == "nosniff"
    assert "private" in ok_photo.headers.get("Cache-Control", "")

    # Yönetici bildirimi 'rejected' yapınca diğer öğrenci artık fotoğrafı göremez (403)
    admin_client = app.test_client()
    adm_login = admin_client.post(
        "/api/auth/login",
        json={"email": "photo_admin@example.invalid", "password": "AdminPass123!"},
    )
    csrf_admin = adm_login.get_json()["csrf_token"]
    rej = admin_client.patch(
        f"/api/admin/issues/{issue_id}/status",
        headers={"X-CSRF-Token": csrf_admin},
        json={"status": "rejected", "note": "Uygunsuz içerik testi"},
    )
    assert rej.status_code == 200

    assert other_client.get(f"/api/issues/{issue_id}/photo").status_code == 403
    assert owner_client.get(f"/api/issues/{issue_id}/photo").status_code == 200
    assert admin_client.get(f"/api/issues/{issue_id}/photo").status_code == 200


def test_rejects_fake_image_tiny_image_and_oversized_upload(
    photo_env: dict[str, object],
) -> None:
    """Sahte uzantılı dosya, çok küçük görsel ve boyut sınırını aşan yükleme reddedilmelidir."""
    app: Flask = photo_env["app"]
    pt = photo_env["pt"]

    client = app.test_client()
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Güvenlik Testi",
            "email": "photo_sec@example.invalid",
            "password": "PhotoUser123",
        },
    )
    csrf = reg.get_json()["csrf_token"]

    # 1. Sahte .jpg (aslında HTML/script içeriği)
    fake = client.post(
        "/api/issues",
        headers={"X-CSRF-Token": csrf},
        data={
            "title": "Sahte fotoğraf yükleme testi",
            "description": "Metin dosyası jpg uzantısıyla yüklenmeye çalışılıyor.",
            "category_code": "other",
            "lon": str(pt["lon"]),
            "lat": str(pt["lat"]),
            "photo": (io.BytesIO(b"<script>alert(1)</script>"), "fake.jpg"),
        },
        content_type="multipart/form-data",
    )
    assert fake.status_code == 400

    # 2. Aşırı küçük çözünürlük (8x8 < 16x16)
    tiny_buf = io.BytesIO()
    Image.new("RGB", (8, 8), color=(0, 0, 0)).save(tiny_buf, format="PNG")
    tiny = client.post(
        "/api/issues",
        headers={"X-CSRF-Token": csrf},
        data={
            "title": "Çok küçük görsel testi",
            "description": "Minimum çözünürlük altı PNG testi.",
            "category_code": "other",
            "lon": str(pt["lon"]),
            "lat": str(pt["lat"]),
            "photo": (io.BytesIO(tiny_buf.getvalue()), "tiny.png"),
        },
        content_type="multipart/form-data",
    )
    assert tiny.status_code == 400

    # 3. 5 MB sınırını aşan yükleme (413)
    oversize_bytes = b"\xff" * (5 * 1024 * 1024 + 2048)
    big = client.post(
        "/api/issues",
        headers={"X-CSRF-Token": csrf},
        data={
            "title": "Büyük dosya sınırı testi",
            "description": "5 MB sınırını aşan dosya testi.",
            "category_code": "other",
            "lon": str(pt["lon"]),
            "lat": str(pt["lat"]),
            "photo": (io.BytesIO(oversize_bytes), "huge.jpg"),
        },
        content_type="multipart/form-data",
    )
    assert big.status_code == 413
