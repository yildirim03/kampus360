"""Aşama 5 — Kimlik doğrulama, CSRF, kampüs yapılandırması ve sorun bildirimi API testleri."""

from __future__ import annotations

from collections.abc import Generator

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.db import get_db


@pytest.fixture()
def api_cleanup(app: Flask) -> Generator[dict[str, object], None, None]:
    """Test DB'den referans bina sağlar ve test sonunda oluşturulan kayıtları temizler."""
    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    id,
                    name,
                    ST_X(ST_PointOnSurface(geom)) AS lon,
                    ST_Y(ST_PointOnSurface(geom)) AS lat
                FROM campus_buildings
                WHERE name IS NOT NULL
                ORDER BY id ASC
                LIMIT 1
                """
            )
            b1 = cur.fetchone()
            assert b1 is not None

            cur.execute(
                """
                SELECT ST_X(p) AS lon, ST_Y(p) AS lat
                FROM (
                    SELECT ST_Transform(
                        ST_Translate(
                            ST_Transform(ST_SetSRID(ST_MakePoint(%s, %s), 4326), 32636),
                            12.0, 0.0
                        ),
                        4326
                    ) AS p
                ) q
                """,
                (b1["lon"], b1["lat"]),
            )
            near_pt = cur.fetchone()

    yield {"b1": b1, "near_pt": near_pt}

    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM issues WHERE user_id IN "
                "(SELECT id FROM users WHERE email LIKE 'api_test_%@example.invalid')"
            )
            cur.execute("DELETE FROM users WHERE email LIKE 'api_test_%@example.invalid'")
            conn.commit()


def _register_user(
    client: FlaskClient,
    *,
    full_name: str,
    email: str,
    password: str = "TestPass123",
    extra: dict | None = None,
):
    body = {"full_name": full_name, "email": email, "password": password}
    if extra:
        body.update(extra)
    return client.post("/api/auth/register", json=body)


def test_register_login_logout_csrf_and_disclaimer(
    client: FlaskClient, api_cleanup: dict[str, object]
) -> None:
    """Kayıt `student` olmalı, kurumsal doğrulama iddiası taşımamalı ve CSRF zorunlu olmalı."""
    # Yetki yükseltme denemesi: role='admin' gönderilse bile yoksayılmalı
    res = _register_user(
        client,
        full_name="Test Öğrenci Bir",
        email="api_test_user1@example.invalid",
        extra={"role": "admin"},
    )
    assert res.status_code == 201
    data = res.get_json()
    assert data["user"]["role"] == "student"
    assert data["user"]["account_verified_university"] is False
    csrf = data["csrf_token"]
    assert len(csrf) >= 24

    # Mükerrer e-posta reddedilmeli
    dup = _register_user(
        client, full_name="Başka İsim", email="api_test_user1@example.invalid"
    )
    assert dup.status_code == 409

    # /api/auth/me aktif oturumu döndürmeli
    me_res = client.get("/api/auth/me")
    assert me_res.status_code == 200
    assert me_res.get_json()["authenticated"] is True

    # CSRF olmadan çıkış reddedilmeli
    no_csrf = client.post("/api/auth/logout")
    assert no_csrf.status_code == 403

    # Geçerli CSRF ile çıkış
    ok_logout = client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf})
    assert ok_logout.status_code == 200
    assert client.get("/api/auth/me").get_json()["authenticated"] is False

    # Yanlış parola reddedilmeli
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "api_test_user1@example.invalid", "password": "WrongPassword9"},
    )
    assert bad_login.status_code == 401

    # Doğru parola ile giriş
    good_login = client.post(
        "/api/auth/login",
        json={"email": "api_test_user1@example.invalid", "password": "TestPass123"},
    )
    assert good_login.status_code == 200
    assert good_login.get_json()["csrf_token"] != csrf


def test_campus_config_endpoint(client: FlaskClient) -> None:
    """Kampüs yapılandırması resmi hizmet uyarısı ve aktif kategorilerle dönmelidir."""
    res = client.get("/api/campus/config")
    assert res.status_code == 200
    payload = res.get_json()
    assert payload["campus"]["code"] == "sau_esentepe"
    assert payload["official_university_service"] is False
    assert len(payload["categories"]) >= 7
    assert len(payload["named_buildings"]) > 0


def test_create_issue_boundary_building_nearby_and_support(
    app: Flask, api_cleanup: dict[str, object]
) -> None:
    """Kampüs sınırı doğrulaması, otomatik bina eşleştirme, 30m benzer uyarı ve destekleme akışı."""
    b1 = api_cleanup["b1"]
    near_pt = api_cleanup["near_pt"]

    c1 = app.test_client()
    reg1 = _register_user(c1, full_name="Kullanıcı Bir", email="api_test_u1@example.invalid")
    csrf1 = reg1.get_json()["csrf_token"]

    # 1. Giriş yapmamış kullanıcı bildirim oluşturamaz
    anon = app.test_client()
    assert (
        anon.post(
            "/api/issues",
            json={
                "title": "Anonim deneme",
                "description": "Giriş yapmadan bildirim denemesi.",
                "category_code": "lighting",
                "lon": b1["lon"],
                "lat": b1["lat"],
            },
        ).status_code
        == 401
    )

    # 2. CSRF olmadan bildirim oluşturulamaz
    assert (
        c1.post(
            "/api/issues",
            json={
                "title": "CSRF eksik bildirim",
                "description": "CSRF başlığı olmadan gönderilen deneme.",
                "category_code": "lighting",
                "lon": b1["lon"],
                "lat": b1["lat"],
            },
        ).status_code
        == 403
    )

    # 3. Kampüs dışındaki koordinat reddedilmeli (422)
    outside = c1.post(
        "/api/issues",
        headers={"X-CSRF-Token": csrf1},
        json={
            "title": "Kampüs dışı konum testi",
            "description": "Esentepe Kampüsü sınırları dışından nokta testi.",
            "category_code": "lighting",
            "lon": 30.4000,
            "lat": 40.7750,
        },
    )
    assert outside.status_code == 422

    # 4. Geçerli kampüs içi bildirim -> otomatik bina eşleşmesi + is_synthetic=False
    created = c1.post(
        "/api/issues",
        headers={"X-CSRF-Token": csrf1},
        json={
            "title": "Giriş kapısı sokak lambası yanmıyor",
            "description": "Akşam saatlerinde bina girişindeki aydınlatma direği çalışmıyor.",
            "category_code": "lighting",
            "lon": b1["lon"],
            "lat": b1["lat"],
            "is_synthetic": True,  # İstemci gönderse bile yoksayılmalı!
        },
    )
    assert created.status_code == 201
    body = created.get_json()
    issue_id = body["issue"]["id"]
    assert body["issue"]["is_synthetic"] is False
    assert body["issue"]["building"]["id"] == b1["id"]
    assert body["building_match"]["match_type"] == "inside"

    # 5. 12m yakında ön kontrol -> has_similar_warning=True
    near_res = c1.get(
        f"/api/issues/nearby?lon={near_pt['lon']}&lat={near_pt['lat']}"
        "&category_code=lighting&radius_m=30"
    )
    assert near_res.status_code == 200
    near_data = near_res.get_json()
    assert near_data["in_campus"] is True
    assert near_data["has_similar_warning"] is True
    assert any(x["issue_id"] == issue_id for x in near_data["nearby_similar_issues"])

    # 6. İkinci kullanıcı bildirimi destekler, tekrar destekleyince mükerrer artmaz, sonra geri alır
    c2 = app.test_client()
    reg2 = _register_user(c2, full_name="Kullanıcı İki", email="api_test_u2@example.invalid")
    csrf2 = reg2.get_json()["csrf_token"]

    s1 = c2.post(f"/api/issues/{issue_id}/support", headers={"X-CSRF-Token": csrf2})
    assert s1.status_code == 201
    assert s1.get_json()["support_count"] == 1

    s2 = c2.post(f"/api/issues/{issue_id}/support", headers={"X-CSRF-Token": csrf2})
    assert s2.status_code == 200
    assert s2.get_json()["already_supported"] is True
    assert s2.get_json()["support_count"] == 1

    un = c2.delete(f"/api/issues/{issue_id}/support", headers={"X-CSRF-Token": csrf2})
    assert un.status_code == 200
    assert un.get_json()["support_count"] == 0
    assert un.get_json()["supported_by_me"] is False

    # 7. Gizlilik: Kullanıcı 2'nin liste ve detay sorgularında Kullanıcı 1'in e-postası/adı yok
    detail = c2.get(f"/api/issues/{issue_id}").get_json()
    assert "email" not in str(detail)
    assert "api_test_u1@example.invalid" not in str(detail)
    assert "Kullanıcı Bir" not in str(detail)
    assert detail["issue"]["is_owner"] is False
    assert len(detail["issue"]["status_history"]) == 1

    # 8. Kullanıcı 2'nin `/api/issues/mine` çağrısında Kullanıcı 1'in bildirimi görünmemeli
    mine2 = c2.get("/api/issues/mine").get_json()
    assert mine2["count"] == 0
