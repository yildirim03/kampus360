#!/usr/bin/env python3
"""Yerel proje veritabanında etkileşimli ve güvenli biçimde yönetici hesabı oluşturur.

Parolalar asla kaynak koda veya komut satırı argümanlarına yazılmaz; etkileşimli `getpass`
ile okunur ve Werkzeug `scrypt` özetiyle saklanır.

Kullanım (WSL Ubuntu):
  .venv/bin/python scripts/create_admin.py
"""

from __future__ import annotations

import getpass
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from werkzeug.security import generate_password_hash  # noqa: E402

from app import create_app  # noqa: E402
from app.db import get_db  # noqa: E402

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def main() -> int:
    full_name = input("Yönetici Adı Soyadı: ").strip()
    email = input("Yönetici E-posta: ").strip().lower()
    password = getpass.getpass("Yönetici Parolası (en az 10 karakter): ")
    password_confirm = getpass.getpass("Parolayı Onaylayın: ")

    if len(full_name) < 2:
        print("HATA: Ad soyad en az 2 karakter olmalıdır.", file=sys.stderr)
        return 1
    if not EMAIL_RE.match(email):
        print("HATA: Geçerli bir e-posta adresi giriniz.", file=sys.stderr)
        return 1
    if password != password_confirm:
        print("HATA: Parolalar eşleşmiyor.", file=sys.stderr)
        return 1
    if len(password) < 10 or not any(c.isalpha() for c in password) or not any(
        c.isdigit() for c in password
    ):
        print(
            "HATA: Yönetici parolası en az 10 karakter, harf ve rakam içermelidir.",
            file=sys.stderr,
        )
        return 1

    app = create_app(testing=False)
    pw_hash = generate_password_hash(password, method="scrypt")

    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM campuses WHERE code = 'sau_esentepe'")
            campus = cur.fetchone()
            if not campus:
                print("HATA: Varsayılan kampüs kaydı bulunamadı.", file=sys.stderr)
                return 1

            cur.execute(
                """
                INSERT INTO users (campus_id, full_name, email, password_hash, role, is_active)
                VALUES (%s, %s, %s, %s, 'admin', TRUE)
                ON CONFLICT (email) DO UPDATE SET
                    full_name = EXCLUDED.full_name,
                    password_hash = EXCLUDED.password_hash,
                    role = 'admin',
                    is_active = TRUE
                RETURNING id, email, role
                """,
                (campus["id"], full_name, email, pw_hash),
            )
            row = cur.fetchone()
            conn.commit()

    print(
        f"[Tamam] Yönetici hesabı hazır (id={row['id']}, email={row['email']}, role={row['role']})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
