"""Kimlik doğrulama (kayıt, giriş, çıkış, oturum ve CSRF) uç noktaları."""

from __future__ import annotations

import re
from typing import Any

import psycopg
from flask import Blueprint, current_app, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from app.db import get_db
from app.rate_limit import rate_limit
from app.security import (
    csrf_required,
    ensure_csrf_token,
    establish_user_session,
    load_current_user,
    login_required,
    was_session_expired,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def _serialize_user(user: dict[str, Any]) -> dict[str, Any]:
    """Kullanıcı bilgilerini kurumsal doğrulama sınırını açıkça belirterek döndürür."""
    role = str(user["role"])
    role_label = (
        "Sistem Yöneticisi"
        if role == "admin"
        else "Kayıtlı Kampüs Kullanıcısı (Üniversite doğrulaması yapılmamıştır)"
    )
    return {
        "id": int(user["id"]),
        "full_name": user["full_name"],
        "email": user["email"],
        "role": role,
        "role_label": role_label,
        "campus_code": user.get("campus_code"),
        "account_verified_university": False,
    }


def _validate_password(password: str) -> str | None:
    if len(password) < 8 or len(password) > 128:
        return "Parola 8 ile 128 karakter arasında olmalıdır."
    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
        return "Parola en az bir harf ve en az bir rakam içermelidir."
    return None


@auth_bp.post("/register")
@rate_limit("auth_register", "RATE_LIMIT_AUTH_MAX", "RATE_LIMIT_AUTH_WINDOW")
def register():
    """Yeni kullanıcı hesabı oluşturur (her zaman `student` rolü; kurumsal doğrulama yoktur)."""
    data = request.get_json(silent=True) or {}
    full_name = str(data.get("full_name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    if len(full_name) < 2 or len(full_name) > 120:
        return jsonify({"error": "Ad soyad 2 ile 120 karakter arasında olmalıdır."}), 400
    if not EMAIL_RE.match(email) or len(email) > 255:
        return jsonify({"error": "Geçerli bir e-posta adresi giriniz."}), 400
    pw_err = _validate_password(password)
    if pw_err:
        return jsonify({"error": pw_err}), 400

    campus_code = current_app.config.get("DEFAULT_CAMPUS_CODE", "sau_esentepe")
    password_hash = generate_password_hash(password, method="scrypt")

    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, code FROM campuses WHERE code = %s AND is_active = TRUE",
            (campus_code,),
        )
        campus = cur.fetchone()
        if not campus:
            return jsonify({"error": "Varsayılan aktif kampüs bulunamadı."}), 500

        try:
            cur.execute(
                """
                INSERT INTO users (campus_id, full_name, email, password_hash, role, is_active)
                VALUES (%s, %s, %s, %s, 'student', TRUE)
                RETURNING id, campus_id, full_name, email, role, is_active, created_at
                """,
                (campus["id"], full_name, email, password_hash),
            )
            user = cur.fetchone()
            conn.commit()
        except psycopg.errors.UniqueViolation:
            conn.rollback()
            return jsonify({"error": "Bu e-posta adresi ile zaten bir hesap mevcuttur."}), 409

    user["campus_code"] = campus["code"]
    csrf_token = establish_user_session(user)

    return (
        jsonify(
            {
                "message": (
                    "Kayıt tamamlandı. Not: Bu uygulama akademik bir pilot sistemdir; "
                    "hesabınız resmî üniversite kimlik doğrulaması içermez."
                ),
                "user": _serialize_user(user),
                "csrf_token": csrf_token,
            }
        ),
        201,
    )


@auth_bp.post("/login")
@rate_limit("auth_login", "RATE_LIMIT_AUTH_MAX", "RATE_LIMIT_AUTH_WINDOW")
def login():
    """E-posta ve parola ile güvenli oturum başlatır."""
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    if not email or not password:
        return jsonify({"error": "E-posta ve parola alanları zorunludur."}), 400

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
                u.password_hash,
                u.role,
                u.is_active
            FROM users u
            JOIN campuses c ON c.id = u.campus_id
            WHERE u.email = %s
            """,
            (email,),
        )
        user = cur.fetchone()

    if (
        not user
        or not user["is_active"]
        or not check_password_hash(user["password_hash"], password)
    ):
        return jsonify({"error": "E-posta veya parola hatalı."}), 401

    csrf_token = establish_user_session(user)
    return (
        jsonify(
            {
                "message": "Giriş başarılı.",
                "user": _serialize_user(user),
                "csrf_token": csrf_token,
            }
        ),
        200,
    )


@auth_bp.post("/logout")
@login_required
@csrf_required
def logout():
    """Aktif kullanıcı oturumunu sonlandırır."""
    session.clear()
    return jsonify({"message": "Çıkış yapıldı."}), 200


@auth_bp.get("/me")
def me():
    """Aktif oturum durumunu ve CSRF anahtarını döndürür."""
    user = load_current_user()
    if user is None:
        return (
            jsonify(
                {
                    "authenticated": False,
                    "user": None,
                    "session_expired": was_session_expired(),
                }
            ),
            200,
        )
    return (
        jsonify(
            {
                "authenticated": True,
                "user": _serialize_user(user),
                "csrf_token": ensure_csrf_token(),
            }
        ),
        200,
    )
