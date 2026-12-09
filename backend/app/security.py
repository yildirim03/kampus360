"""Kampüs360 kimlik doğrulama, rol tabanlı yetkilendirme (RBAC) ve CSRF koruması."""

from __future__ import annotations

import hmac
import secrets
import time
from collections.abc import Callable
from functools import wraps
from typing import Any

from flask import current_app, g, jsonify, request, session

from app.db import get_db


def ensure_csrf_token() -> str:
    """Aktif oturum için CSRF anahtarı üretir veya mevcut olanı döndürür."""
    token = session.get("csrf_token")
    if not isinstance(token, str) or len(token) < 24:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


def establish_user_session(user: dict[str, Any]) -> str:
    """Oturum sabitleme (session fixation) korumasıyla yeni oturum başlatır."""
    now = int(time.time())
    session.clear()
    session["user_id"] = int(user["id"])
    session["role"] = str(user["role"])
    session["campus_id"] = int(user["campus_id"])
    session["login_at"] = now
    session["last_active_at"] = now
    return ensure_csrf_token()


def was_session_expired() -> bool:
    """Mevcut istekte zaman aşımı nedeniyle oturumun sonlandırılıp sonlandırılmadığını döner."""
    return bool(getattr(g, "session_expired", False))


def load_current_user() -> dict[str, Any] | None:
    """Oturum zaman aşımını ve kullanıcıyı DB'den doğrulayıp `g.current_user` içine önbellekler."""
    if hasattr(g, "current_user"):
        return g.current_user

    g.session_expired = False
    user_id = session.get("user_id")
    if not isinstance(user_id, int) or isinstance(user_id, bool):
        g.current_user = None
        return None

    now = int(time.time())
    login_at = session.get("login_at")
    last_active_at = session.get("last_active_at")
    idle_limit = int(current_app.config.get("SESSION_IDLE_TIMEOUT_SECONDS", 1800))
    abs_limit = int(current_app.config.get("SESSION_ABSOLUTE_TIMEOUT_SECONDS", 28800))

    invalid_stamps = (
        not isinstance(login_at, int)
        or isinstance(login_at, bool)
        or not isinstance(last_active_at, int)
        or isinstance(last_active_at, bool)
    )
    idle_expired = not invalid_stamps and idle_limit > 0 and (now - last_active_at) > idle_limit
    abs_expired = not invalid_stamps and abs_limit > 0 and (now - login_at) > abs_limit

    if invalid_stamps or idle_expired or abs_expired:
        session.clear()
        g.session_expired = True
        g.current_user = None
        return None

    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                u.id,
                u.campus_id,
                c.code AS campus_code,
                u.full_name,
                u.email,
                u.role,
                u.is_active,
                u.created_at
            FROM users u
            JOIN campuses c ON c.id = u.campus_id
            WHERE u.id = %s
            """,
            (user_id,),
        )
        row = cur.fetchone()

    if not row or not row["is_active"]:
        session.clear()
        g.current_user = None
        return None

    if now > last_active_at:
        session["last_active_at"] = now
    g.current_user = row
    return row


def verify_csrf() -> bool:
    """İstek başlığındaki `X-CSRF-Token` değerini oturum belirteciyle sabit sürede karşılaştırır."""
    expected = session.get("csrf_token")
    provided = request.headers.get("X-CSRF-Token", "")
    if not isinstance(expected, str) or not expected or not provided:
        return False
    return hmac.compare_digest(expected, provided)


def login_required(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Yalnızca aktif oturumlu kullanıcıların erişmesine izin verir."""

    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        user = load_current_user()
        if user is None:
            if was_session_expired():
                return (
                    jsonify(
                        {
                            "error": "Oturum süreniz doldu. Lütfen tekrar giriş yapın.",
                            "session_expired": True,
                        }
                    ),
                    401,
                )
            return jsonify({"error": "Bu işlem için giriş yapmanız gerekmektedir."}), 401
        return fn(*args, **kwargs)

    return wrapper


def admin_required(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Yalnızca yönetici (`admin`) rolündeki kullanıcıların erişmesine izin verir."""

    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        user = load_current_user()
        if user is None:
            if was_session_expired():
                return (
                    jsonify(
                        {
                            "error": "Oturum süreniz doldu. Lütfen tekrar giriş yapın.",
                            "session_expired": True,
                        }
                    ),
                    401,
                )
            return jsonify({"error": "Bu işlem için giriş yapmanız gerekmektedir."}), 401
        if user["role"] != "admin":
            return jsonify({"error": "Bu işlem için yönetici yetkisi gerekmektedir."}), 403
        return fn(*args, **kwargs)

    return wrapper


def csrf_required(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Durum değiştiren isteklerde geçerli `X-CSRF-Token` başlığını zorunlu kılar."""

    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        if not verify_csrf():
            return jsonify({"error": "Geçersiz veya eksik CSRF doğrulama anahtarı."}), 403
        return fn(*args, **kwargs)

    return wrapper
