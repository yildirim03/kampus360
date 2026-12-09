"""Paket 1 + 2 + 3 ön yüz UI/UX sadeleştirme ve modernizasyon regresyon testleri."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import pytest
from flask import Flask
from werkzeug.security import generate_password_hash

from app.config import PROJECT_ROOT
from app.db import get_db

FRONTEND_ROOT = Path(PROJECT_ROOT) / "frontend"


@pytest.fixture()
def admin_ui_client(app: Flask) -> Generator[object, None, None]:
    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM campuses WHERE code = 'sau_esentepe'")
            cid = int(cur.fetchone()["id"])
            cur.execute(
                """
                INSERT INTO users (campus_id, full_name, email, password_hash, role, is_active)
                VALUES (%s, 'UI Test Yönetici', 'ui_adm@example.invalid', %s, 'admin', TRUE)
                ON CONFLICT (email) DO UPDATE SET
                    role = 'admin',
                    password_hash = EXCLUDED.password_hash,
                    is_active = TRUE
                """,
                (cid, generate_password_hash("AdminPass123!", method="scrypt")),
            )
            conn.commit()
    c = app.test_client()
    r = c.post(
        "/api/auth/login",
        json={"email": "ui_adm@example.invalid", "password": "AdminPass123!"},
    )
    assert r.status_code == 200
    yield c
    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute("DELETE FROM users WHERE email = 'ui_adm@example.invalid'")
            conn.commit()


def test_navigation_and_shared_ui_redesign_invariants() -> None:
    """nav.js tekrar temizliği ve ui.js toast + skeleton yardımcıları mevcut olmalıdır."""
    nav_js = (FRONTEND_ROOT / "assets" / "js" / "components" / "nav.js").read_text(
        encoding="utf-8"
    )
    assert "quickLogout" not in nav_js
    assert 'label: "Yönetim Paneli"' in nav_js
    assert "inAdminArea" in nav_js

    ui_js = (FRONTEND_ROOT / "assets" / "js" / "components" / "ui.js").read_text(encoding="utf-8")
    assert "export function showToast(" in ui_js
    assert "export function createSkeletonRows(" in ui_js
    assert "export function createSkeletonCards(" in ui_js

    sprite = (FRONTEND_ROOT / "assets" / "icons" / "sprite.svg").read_text(encoding="utf-8")
    assert 'id="icon-chevron-down"' in sprite
    assert 'id="icon-navigation"' in sprite


def test_admin_pages_redesign_markup(admin_ui_client) -> None:
    """4 yönetici ekranında 4 KPI, sekmeli operasyon, tek Dışa Aktar ve overlay drawer olmalı."""
    adm = admin_ui_client

    dash_html = adm.get("/yonetim").get_data(as_text=True)
    assert 'class="kpi-grid--four"' in dash_html
    assert 'id="kpi-in-progress"' in dash_html
    assert 'id="dash-tab-priority"' in dash_html
    assert 'id="dash-tab-recent"' in dash_html
    assert "API üst sınırı: 25 bina" not in dash_html

    issues_html = adm.get("/yonetim/bildirimler").get_data(as_text=True)
    assert 'id="adm-status-tabs"' in issues_html
    assert 'id="adm-f-search"' in issues_html
    assert 'id="adm-export-menu-btn"' in issues_html
    assert "detail-drawer detail-drawer--overlay" in issues_html
    assert "detail-drawer--inline" not in issues_html

    analysis_html = adm.get("/yonetim/analiz").get_data(as_text=True)
    assert "analysis-option-grid" in analysis_html
    assert 'id="analysis-panel-toggle"' in analysis_html
    assert 'id="analysis-panel-expand"' in analysis_html
    assert 'id="analysis-scope-tag"' not in analysis_html
    assert '<details class="analysis-desc-details" open>' not in analysis_html

    prio_html = adm.get("/yonetim/oncelikler").get_data(as_text=True)
    assert 'class="priority-notice-bar"' in prio_html
    assert 'id="prio-f-level"' not in prio_html
    assert 'class="score-legend-inline"' not in prio_html
    assert "<th>Öncelik Skoru</th>" in prio_html


def test_student_pages_redesign_markup(app: Flask) -> None:
    """Normal kullanıcı ekranlarında tek CTA, kategori çipleri, dropzone ve konum bulma olmalı."""
    map_html = app.test_client().get("/harita").get_data(as_text=True)
    assert '<body class="page-map">' in map_html
    assert 'id="sidebar-report-btn"' not in map_html
    assert 'id="btn-sidebar-collapse"' in map_html
    assert 'id="btn-sidebar-expand"' in map_html
    assert 'id="map-filter-search"' in map_html
    assert 'id="map-filter-toggle-btn"' in map_html
    assert 'id="report-category-chips"' in map_html
    assert 'id="report-photo-dropzone"' in map_html
    assert 'id="btn-map-locate"' in map_html

    home_html = app.test_client().get("/").get_data(as_text=True)
    assert 'class="home-preview-foot"' in home_html

    my_html = (FRONTEND_ROOT / "pages" / "my-issues.html").read_text(encoding="utf-8")
    assert 'id="my-sum-total"' in my_html
    assert 'id="my-status-tabs"' in my_html
    assert "detail-drawer detail-drawer--overlay" in my_html
    assert "detail-drawer--inline" not in my_html
