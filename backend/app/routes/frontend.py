"""Kampüs360 frontend HTML sayfa sunumu, sunucu tarafı erişim kontrolü ve yerel statik varlıklar."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

from flask import Blueprint, Response, abort, redirect, request, send_file, send_from_directory

from app.config import PROJECT_ROOT
from app.security import load_current_user

frontend_bp = Blueprint("frontend", __name__)

PAGES_DIR = (PROJECT_ROOT / "frontend" / "pages").resolve()
ASSETS_DIR = (PROJECT_ROOT / "frontend" / "assets").resolve()


def _send_html_page(filename: str, status_code: int = 200, *, private: bool = False) -> Response:
    page_path = (PAGES_DIR / filename).resolve()
    if page_path.parent != PAGES_DIR or not page_path.is_file():
        abort(404)
    resp = send_file(page_path, mimetype="text/html")
    resp.status_code = status_code
    if private:
        resp.headers["Cache-Control"] = "private, no-store"
    return resp


def _require_admin_page(filename: str) -> Response:
    """Yönetici sayfalarını sunucu tarafında kimlik ve rol kontrolüyle korur."""
    user = load_current_user()
    if user is None:
        next_param = quote(request.path, safe="/")
        return redirect(f"/giris?next={next_param}", code=302)
    if user["role"] != "admin":
        return _send_html_page("forbidden.html", status_code=403, private=True)
    return _send_html_page(filename, status_code=200, private=True)


@frontend_bp.get("/")
def page_home():
    return _send_html_page("home.html")


@frontend_bp.get("/giris")
def page_login():
    return _send_html_page("login.html")


@frontend_bp.get("/kayit")
def page_register():
    return _send_html_page("register.html")


@frontend_bp.get("/harita")
def page_map():
    return _send_html_page("map.html")


@frontend_bp.get("/bildirimlerim")
def page_my_issues():
    user = load_current_user()
    if user is None:
        return redirect("/giris?next=/bildirimlerim", code=302)
    return _send_html_page("my-issues.html", status_code=200, private=True)


@frontend_bp.get("/yonetim")
def page_admin_dashboard():
    return _require_admin_page("admin-dashboard.html")


@frontend_bp.get("/yonetim/bildirimler")
def page_admin_issues():
    return _require_admin_page("admin-issues.html")


@frontend_bp.get("/yonetim/analiz")
def page_admin_analysis():
    return _require_admin_page("admin-analysis.html")


@frontend_bp.get("/yonetim/oncelikler")
def page_admin_priority():
    return _require_admin_page("admin-priority.html")


@frontend_bp.get("/assets/<path:filename>")
def serve_asset(filename: str):
    """Yerel CSS, JS, ikon ve onaylı vendor statik varlıklarını güvenli biçimde sunar."""
    parts = Path(filename).parts
    if any(p.startswith(".") or p == ".." for p in parts):
        abort(404)
    return send_from_directory(ASSETS_DIR, filename)
