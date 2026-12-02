#!/usr/bin/env python3
"""Mekânsal analizlerin ve GeoServer servislerinin doğrulanması için sentetik test verisi üretir.

UYARI:
  Bu betikle eklenen tüm bildirimler veritabanında `is_synthetic = TRUE` ve başlıklarında
  `[SENTETİK TEST]` etiketiyle işaretlenir. Gerçek öğrenci verisi veya resmî kampüs kaydı
  değildir. `--clean` parametresiyle tüm sentetik demo kayıtları tek komutla temizlenebilir.

Kullanım (WSL Ubuntu):
  .venv/bin/python scripts/seed_synthetic_spatial_demo.py --seed
  .venv/bin/python scripts/seed_synthetic_spatial_demo.py --clean
"""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from werkzeug.security import generate_password_hash  # noqa: E402

from app import create_app  # noqa: E402
from app.db import get_db  # noqa: E402

SYNTHETIC_EMAIL_PATTERN = "sentetik_demo_%@example.invalid"


def clean_synthetic_data() -> None:
    app = create_app(testing=False)
    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute("DELETE FROM issues WHERE is_synthetic = TRUE")
            del_issues = cur.rowcount
            cur.execute("DELETE FROM users WHERE email LIKE %s", (SYNTHETIC_EMAIL_PATTERN,))
            del_users = cur.rowcount
            conn.commit()
    print(
        f"[Temizlendi] {del_issues} sentetik bildirim ve {del_users} sentetik test hesabı silindi."
    )


def seed_synthetic_data() -> None:
    app = create_app(testing=False)
    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            # Tekrarlanabilirlik: önceki sentetik demo kayıtlarını sil (gerçek kayıtlara dokunmaz)
            cur.execute("DELETE FROM issues WHERE is_synthetic = TRUE")
            cur.execute("DELETE FROM users WHERE email LIKE %s", (SYNTHETIC_EMAIL_PATTERN,))

            cur.execute("SELECT id FROM campuses WHERE code = 'sau_esentepe'")
            campus_id = int(cur.fetchone()["id"])

            cur.execute("SELECT id, code FROM issue_categories")
            cats = {r["code"]: int(r["id"]) for r in cur.fetchall()}

            # Kampüste adı bilinen gerçek binalardan 5 farklı referans noktası seç
            cur.execute(
                """
                SELECT
                    id,
                    name,
                    ST_X(ST_PointOnSurface(geom)) AS lon,
                    ST_Y(ST_PointOnSurface(geom)) AS lat
                FROM campus_buildings
                WHERE campus_id = %s
                  AND name IN (
                      'Sakarya Üniversitesi Süleyman Demirel Kütüphanesi',
                      'Sakarya Üniversitesi Mühendislik Fakültesi Dekanlığı',
                      'Sakarya Üniversitesi Öğrenci Yemekhanesi',
                      'Sakarya Üniversitesi Bilişim Fakültesi',
                      'Kültür ve Kongre Merkezi'
                  )
                ORDER BY name ASC
                """,
                (campus_id,),
            )
            buildings = cur.fetchall()
            if len(buildings) < 5:
                raise RuntimeError("Beklenen 5 referans bina veritabanında bulunamadı.")

            # Pasif sentetik test kullanıcıları (giriş için değil, FK bütünlüğü için)
            pw_hash = generate_password_hash("SyntheticDemoDisabled!2026")
            uids: list[int] = []
            for idx in range(1, 7):
                cur.execute(
                    """
                    INSERT INTO users (campus_id, full_name, email, password_hash, role, is_active)
                    VALUES (%s, %s, %s, %s, 'student', FALSE)
                    RETURNING id
                    """,
                    (
                        campus_id,
                        f"Sentetik Demo Hesap {idx}",
                        f"sentetik_demo_{idx}@example.invalid",
                        pw_hash,
                    ),
                )
                uids.append(int(cur.fetchone()["id"]))

            def _offset_point(
                lon: float, lat: float, dx_m: float, dy_m: float
            ) -> tuple[float, float]:
                cur.execute(
                    """
                    SELECT
                        ST_X(p) AS lon,
                        ST_Y(p) AS lat
                    FROM (
                        SELECT ST_Transform(
                            ST_Translate(
                                ST_Transform(ST_SetSRID(ST_MakePoint(%s, %s), 4326), 32636),
                                %s, %s
                            ),
                            4326
                        ) AS p
                    ) q
                    """,
                    (lon, lat, dx_m, dy_m),
                )
                r = cur.fetchone()
                return float(r["lon"]), float(r["lat"])

            now = datetime.now(UTC)
            b_kkm, b_bilisim, b_muh, b_kutuphane, b_yemekhane = buildings

            near_kutuphane = _offset_point(b_kutuphane["lon"], b_kutuphane["lat"], 14.0, 6.0)
            near_muh = _offset_point(b_muh["lon"], b_muh["lat"], -10.0, 12.0)

            specs = [
                # 1-2: Kütüphane çevresinde 15m yakın 2 aydınlatma sorunu (yüksek öncelik + küme)
                (
                    uids[0],
                    "lighting",
                    b_kutuphane["id"],
                    b_kutuphane["lon"],
                    b_kutuphane["lat"],
                    "open",
                    18,
                    5,
                    "Kütüphane girişi aydınlatma arızası",
                ),
                (
                    uids[1],
                    "lighting",
                    b_kutuphane["id"],
                    near_kutuphane[0],
                    near_kutuphane[1],
                    "open",
                    7,
                    3,
                    "Kütüphane yaya yolu karanlık nokta",
                ),
                # 3-4: Mühendislik çevresinde 16m yakın 2 erişilebilirlik engeli (yüksek öncelik)
                (
                    uids[2],
                    "accessibility",
                    b_muh["id"],
                    b_muh["lon"],
                    b_muh["lat"],
                    "in_review",
                    14,
                    4,
                    "Mühendislik girişi rampa erişim sorunu",
                ),
                (
                    uids[3],
                    "accessibility",
                    b_muh["id"],
                    near_muh[0],
                    near_muh[1],
                    "open",
                    4,
                    2,
                    "Mühendislik yan merdiven korkuluk eksikliği",
                ),
                # 5: Bilişim Fakültesi — kaldırım/yol (orta öncelik)
                (
                    uids[4],
                    "sidewalk_road",
                    b_bilisim["id"],
                    b_bilisim["lon"],
                    b_bilisim["lat"],
                    "planned",
                    10,
                    2,
                    "Bilişim Fakültesi önü bozuk kaldırım taşı",
                ),
                # 6: Öğrenci Yemekhanesi — internet/Wi-Fi (orta öncelik)
                (
                    uids[5],
                    "internet_wifi",
                    b_yemekhane["id"],
                    b_yemekhane["lon"],
                    b_yemekhane["lat"],
                    "open",
                    5,
                    3,
                    "Yemekhane çevresi kablosuz ağ kesintisi",
                ),
                # 7: Kültür ve Kongre Merkezi — diğer (düşük öncelik)
                (
                    uids[0],
                    "other",
                    b_kkm["id"],
                    b_kkm["lon"],
                    b_kkm["lat"],
                    "open",
                    1,
                    0,
                    "KKM çevresi yönlendirme tabelası yıpranması",
                ),
                # 8: Kütüphane — çözülmüş bildirim (bina istatistiklerinde var, öncelikte yok)
                (
                    uids[1],
                    "cleanliness_env",
                    b_kutuphane["id"],
                    b_kutuphane["lon"],
                    b_kutuphane["lat"],
                    "resolved",
                    12,
                    1,
                    "Kütüphane önü atık birikimi (çözüldü)",
                ),
            ]

            created_ids: list[int] = []
            for uid, cat_code, bid, lon, lat, status, days_ago, sup_n, title in specs:
                ts = now - timedelta(days=days_ago)
                cur.execute(
                    """
                    INSERT INTO issues (
                        campus_id, user_id, category_id, building_id,
                        title, description, status, is_synthetic, geom, created_at, updated_at
                    )
                    VALUES (
                        %s, %s, %s, %s, %s, %s, %s, TRUE,
                        ST_SetSRID(ST_MakePoint(%s, %s), 4326), %s, %s
                    )
                    RETURNING id
                    """,
                    (
                        campus_id,
                        uid,
                        cats[cat_code],
                        bid,
                        f"[SENTETİK TEST] {title}",
                        "Aşama 4 mekânsal analiz ve GeoServer testi için sentetik kayıttır.",
                        status,
                        lon,
                        lat,
                        ts,
                        ts,
                    ),
                )
                iid = int(cur.fetchone()["id"])
                created_ids.append(iid)
                for sup_uid in uids[:sup_n]:
                    cur.execute(
                        "INSERT INTO issue_supports (issue_id, user_id) VALUES (%s, %s)",
                        (iid, sup_uid),
                    )

            conn.commit()
    print(f"[Tamam] {len(created_ids)} adet açıkça işaretli [SENTETİK TEST] bildirimi oluşturuldu.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Kampüs360 sentetik mekânsal test verisi aracı")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--seed", action="store_true", help="Sentetik test bildirimlerini ekle")
    group.add_argument("--clean", action="store_true", help="Sentetik test bildirimlerini temizle")
    args = parser.parse_args()

    if args.clean:
        clean_synthetic_data()
    else:
        seed_synthetic_data()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
