"""PostgreSQL şema, PostGIS indeks, başlangıç verisi ve erişim izolasyonu testleri."""

from __future__ import annotations

import psycopg
import pytest
from flask import Flask

from app.db import get_db

EXPECTED_TABLES = {
    "schema_migrations",
    "campuses",
    "campus_buildings",
    "campus_roads",
    "users",
    "issue_categories",
    "issues",
    "issue_supports",
    "issue_status_history",
}

EXPECTED_GIST_INDEXES = {
    "idx_campuses_boundary_geom",
    "idx_campus_buildings_geom",
    "idx_campus_roads_geom",
    "idx_issues_geom",
}


def test_expected_tables_exist(app: Flask) -> None:
    """Temel ilişkisel ve konumsal tabloların tamamı oluşturulmuş olmalıdır."""
    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
                """
            )
            found = {row["table_name"] for row in cur.fetchall()}

    assert EXPECTED_TABLES.issubset(found)


def test_spatial_gist_indexes_exist(app: Flask) -> None:
    """Tüm konumsal geometri sütunlarında GIST indeks bulunmalıdır."""
    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT indexname
                FROM pg_indexes
                WHERE schemaname = 'public' AND indexdef ILIKE '%USING gist%'
                """
            )
            found_gist = {row["indexname"] for row in cur.fetchall()}

    assert EXPECTED_GIST_INDEXES.issubset(found_gist)


def test_initial_campus_and_categories_seeded(app: Flask) -> None:
    """SAÜ Esentepe başlangıç kaydı ve 7 sorun kategorisi yüklenmiş olmalıdır."""
    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT code, name, university_name, is_active, boundary_geom
                FROM campuses
                WHERE code = %s
                """,
                ("sau_esentepe",),
            )
            campus = cur.fetchone()
            cur.execute("SELECT COUNT(*) AS cnt FROM issue_categories WHERE is_active = TRUE")
            cat_count = cur.fetchone()["cnt"]

    assert campus is not None
    assert campus["name"] == "Esentepe Kampüsü"
    assert campus["university_name"] == "Sakarya Üniversitesi"
    assert campus["is_active"] is True
    # Coğrafi sınır Aşama 3'te doğrulanmadan önce NULL olmalıdır (doğrulanmamış veri yok)
    assert campus["boundary_geom"] is None
    assert cat_count >= 7


def test_least_privilege_roles(app: Flask) -> None:
    """Tüm proje rolleri superuser, createdb, createrole ve replication yetkisi taşımamalıdır."""
    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT rolname, rolsuper, rolcreatedb, rolcreaterole, rolreplication
                FROM pg_roles
                WHERE rolname IN ('kampus360_app', 'kampus360_test_app', 'kampus360_geoserver')
                ORDER BY rolname
                """
            )
            roles = cur.fetchall()

    assert [r["rolname"] for r in roles] == [
        "kampus360_app",
        "kampus360_geoserver",
        "kampus360_test_app",
    ]
    for role in roles:
        assert role["rolsuper"] is False
        assert role["rolcreatedb"] is False
        assert role["rolcreaterole"] is False
        assert role["rolreplication"] is False


def test_database_access_isolation(app: Flask) -> None:
    """Roller yalnızca kendi yetkili veritabanlarına bağlanabilmelidir."""
    expected_matrix = [
        ("kampus360_app", "kampus360", True),
        ("kampus360_app", "kampus360_test", False),
        ("kampus360_test_app", "kampus360_test", True),
        ("kampus360_test_app", "kampus360", False),
        ("kampus360_geoserver", "kampus360", True),
        ("kampus360_geoserver", "kampus360_test", False),
        ("public", "kampus360", False),
        ("public", "kampus360_test", False),
    ]

    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            for role_name, db_name, expected_connect in expected_matrix:
                cur.execute(
                    "SELECT has_database_privilege(%s, %s, 'CONNECT') AS can_connect",
                    (role_name, db_name),
                )
                actual = cur.fetchone()["can_connect"]
                assert actual is expected_connect, (
                    f"{role_name} -> {db_name} CONNECT beklentisi {expected_connect}, "
                    f"gerçekleşen {actual}"
                )


def test_test_user_cannot_connect_to_production_db(app: Flask) -> None:
    """Test kullanıcısı gerçek TCP bağlantısında asıl `kampus360` veritabanına reddedilmelidir."""
    conninfo = dict(app.config["DB_CONNINFO"])
    conninfo["dbname"] = "kampus360"

    with pytest.raises(psycopg.OperationalError):
        psycopg.connect(**conninfo)


def test_non_test_roles_have_no_access_in_test_db(app: Flask) -> None:
    """Test veritabanında GeoServer ve asıl uygulama rollerinin şema/tablo erişimi olmamalıdır."""
    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            for isolated_role in ("kampus360_geoserver", "kampus360_app"):
                cur.execute(
                    "SELECT has_schema_privilege(%s, 'public', 'USAGE') AS has_usage",
                    (isolated_role,),
                )
                assert cur.fetchone()["has_usage"] is False

                for table_name in (
                    "campuses",
                    "campus_buildings",
                    "campus_roads",
                    "issue_categories",
                    "users",
                    "issues",
                    "issue_supports",
                    "issue_status_history",
                ):
                    cur.execute(
                        "SELECT has_table_privilege(%s, %s, 'SELECT') AS allowed",
                        (isolated_role, table_name),
                    )
                    assert cur.fetchone()["allowed"] is False
