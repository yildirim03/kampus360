#!/usr/bin/env python3
"""SAÜ Esentepe Kampüsü için ücretsiz ve gerçek OpenStreetMap verisini indirir.

Öncelikli kaynak: Resmî OpenStreetMap API v0.6 (`/api/0.6/map?bbox=...`).
Yedek kaynaklar: Genel Overpass API uç noktaları.
Yalnızca SAÜ Esentepe Kampüsü'nü kapsayan küçük sınırlayıcı kutu (bbox) indirilir;
ülke veya bölge boyutunda gereksiz büyük veri dosyası indirilmez.
"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
RAW_OSM_PATH = RAW_DIR / "sau_esentepe_raw.osm"
META_PATH = PROJECT_ROOT / "gis" / "processed" / "esentepe_source_metadata.json"

# Nominatim ile doğrulanan SAÜ Esentepe Kampüsü (way/216324005) çevresi için küçük tamponlu bbox
# Sıra: (min_lon, min_lat, max_lon, max_lat)
BBOX = (30.3195, 40.7345, 30.3435, 40.7498)
USER_AGENT = "Kampus360-Academic-WebGIS/0.1 (Sakarya University GIS Project)"


def _download_bytes(url: str, *, data: bytes | None = None, timeout: int = 30) -> bytes:
    req = urllib.request.Request(
        url,
        data=data,
        headers={"User-Agent": USER_AGENT, "Accept": "application/xml, text/xml, */*"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if resp.status != 200:
            raise urllib.error.HTTPError(
                url, resp.status, "Unexpected HTTP status", resp.headers, None
            )
        return resp.read()


def fetch_osm_xml() -> tuple[bytes, str, str]:
    """Resmî OSM API v0.6 ve yedek Overpass uç noktalarını sırayla dener."""
    min_lon, min_lat, max_lon, max_lat = BBOX
    osm_api_url = (
        f"https://api.openstreetmap.org/api/0.6/map"
        f"?bbox={min_lon},{min_lat},{max_lon},{max_lat}"
    )

    overpass_query = (
        f"[out:xml][timeout:25];"
        f"(node({min_lat},{min_lon},{max_lat},{max_lon});"
        f"way({min_lat},{min_lon},{max_lat},{max_lon});"
        f"relation({min_lat},{min_lon},{max_lat},{max_lon}););"
        f"(._;>;);out body;"
    )
    overpass_payload = urllib.parse.urlencode({"data": overpass_query}).encode("utf-8")

    candidates = [
        ("OpenStreetMap API v0.6", osm_api_url, None),
        (
            "Overpass API (overpass-api.de)",
            "https://overpass-api.de/api/interpreter",
            overpass_payload,
        ),
        (
            "Overpass API (lz4.overpass-api.de)",
            "https://lz4.overpass-api.de/api/interpreter",
            overpass_payload,
        ),
        (
            "Overpass API (maps.mail.ru)",
            "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
            overpass_payload,
        ),
    ]

    errors: list[str] = []
    for label, url, payload in candidates:
        try:
            print(f"[Deneniyor] {label}...")
            content = _download_bytes(url, data=payload, timeout=30)
            if b"<osm" not in content[:512]:
                raise ValueError("Yanıt geçerli OSM XML başlığı içermiyor.")
            print(f"[Başarılı] {label} ({len(content):,} bayt indirildi)")
            return content, label, url
        except Exception as exc:  # noqa: BLE001
            msg = f"{label}: {exc}"
            errors.append(msg)
            print(f"[Uyarı] Başarısız -> {msg}", file=sys.stderr)

    raise RuntimeError("Hiçbir OSM veri kaynağından yanıt alınamadı:\n  - " + "\n  - ".join(errors))


def main() -> int:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    META_PATH.parent.mkdir(parents=True, exist_ok=True)

    xml_bytes, source_name, source_url = fetch_osm_xml()
    RAW_OSM_PATH.write_bytes(xml_bytes)

    now_utc = datetime.now(UTC)
    metadata = {
        "campus_code": "sau_esentepe",
        "campus_name": "Sakarya Üniversitesi Esentepe Kampüsü",
        "source_name": source_name,
        "source_url": source_url,
        "bbox_wgs84": {
            "min_lon": BBOX[0],
            "min_lat": BBOX[1],
            "max_lon": BBOX[2],
            "max_lat": BBOX[3],
        },
        "downloaded_at_utc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "raw_file_bytes": len(xml_bytes),
        "license": "Open Database License (ODbL 1.0)",
        "license_url": "https://www.openstreetmap.org/copyright",
        "attribution": "© OpenStreetMap contributors",
    }
    META_PATH.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"[Kaydedildi] Ham OSM: {RAW_OSM_PATH}")
    print(f"[Kaydedildi] Kaynak metaverisi: {META_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
