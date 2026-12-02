"""PostgreSQL + PostGIS bağlantı yönetimi ve sağlık kontrolü yardımcıları."""

from __future__ import annotations

from typing import Any

import psycopg
from flask import current_app, g
from psycopg.rows import dict_row


def get_db() -> psycopg.Connection[dict[str, Any]]:
    """İstek kapsamlı PostgreSQL bağlantısını döndürür."""
    conn: psycopg.Connection[dict[str, Any]] | None = g.get("db_conn")
    if conn is None or conn.closed:
        conninfo = current_app.config["DB_CONNINFO"]
        conn = psycopg.connect(**conninfo, row_factory=dict_row)
        g.db_conn = conn
    return conn


def close_db(_exc: BaseException | None = None) -> None:
    """İstek sonunda açık PostgreSQL bağlantısını güvenle kapatır."""
    conn: psycopg.Connection[dict[str, Any]] | None = g.pop("db_conn", None)
    if conn is not None and not conn.closed:
        conn.close()


def check_database_health() -> dict[str, Any]:
    """PostgreSQL bağlantısını, PostGIS eklentisini ve migration durumunu doğrular."""
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                current_database() AS database_name,
                current_user AS database_user,
                version() AS postgres_version,
                PostGIS_Version() AS postgis_version
            """
        )
        info = cur.fetchone() or {}

        cur.execute(
            """
            SELECT EXISTS (
                SELECT 1
                FROM information_schema.tables
                WHERE table_schema = 'public' AND table_name = 'schema_migrations'
            ) AS has_migrations
            """
        )
        mig_exists_row = cur.fetchone() or {}
        applied_migrations = 0
        if mig_exists_row.get("has_migrations"):
            cur.execute("SELECT COUNT(*) AS cnt FROM schema_migrations")
            cnt_row = cur.fetchone() or {}
            applied_migrations = int(cnt_row.get("cnt", 0))

    return {
        "connected": True,
        "database": info.get("database_name"),
        "postgis_version": info.get("postgis_version"),
        "applied_migrations": applied_migrations,
    }
