"""Kampüs360 pytest ortak fikstürleri ve test veritabanı/rol yalıtım koruması."""

from __future__ import annotations

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app import create_app


@pytest.fixture()
def app() -> Flask:
    """Yalnızca `kampus360_test` ve `kampus360_test_app` ile çalışan test uygulaması."""
    flask_app = create_app(testing=True)
    conninfo = flask_app.config["DB_CONNINFO"]
    db_name = conninfo["dbname"]
    db_user = conninfo["user"]

    # Güvenlik bariyeri: Otomatik testler asla asıl proje veritabanı veya rolüyle çalışmamalıdır.
    if db_name != "kampus360_test":
        pytest.fail(
            f"Güvenlik ihlali engellendi: Testler yalnızca 'kampus360_test' "
            f"veritabanında çalışabilir (algılanan: {db_name!r})."
        )
    if db_user != "kampus360_test_app":
        pytest.fail(
            f"Güvenlik ihlali engellendi: Testler yalnızca 'kampus360_test_app' "
            f"rolüyle çalışabilir (algılanan: {db_user!r})."
        )

    return flask_app


@pytest.fixture()
def client(app: Flask) -> FlaskClient:
    """Flask test istemcisi."""
    return app.test_client()
