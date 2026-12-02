#!/usr/bin/env python3
"""Kampüs360 GeoServer 2.28.6 REST API yapılandırma betiği (Tekrarlanabilir / Idempotent).

Güvenlik İlkeleri:
  - Hiçbir parola kaynak koda yazılmaz; tüm kimlik bilgileri `.env` / ortam değişkenlerinden okunur.
  - PostGIS veri deposu yalnız salt okunur `kampus360_geoserver` rolüyle `kampus360`'a bağlanır.
  - WFS servis düzeyi `BASIC` olarak ayarlanır (WFS-T yazma/güncelleme/silme kapalı).
  - Yalnızca kamusal/kişisel veriden arındırılmış katmanlar ve SQL VIEW'lar yayımlanır.
"""

from __future__ import annotations

import base64
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
STYLES_DIR = PROJECT_ROOT / "gis" / "styles"

# SAÜ Esentepe Kampüsü kapsam kutusu (EPSG:4326)
BBOX = {"minx": 30.320, "maxx": 30.343, "miny": 40.734, "maxy": 40.750, "crs": "EPSG:4326"}

# (PostGIS tablo/view adı, katman başlığı, SLD stil adı)
LAYERS: list[tuple[str, str, str]] = [
    ("vw_campus_boundary", "SAÜ Esentepe Kampüs Sınırı", "campus_boundary"),
    ("campus_buildings", "Kampüs Binaları", "campus_buildings"),
    ("campus_roads", "Kampüs Araç ve Yaya Yolları", "campus_roads"),
    ("vw_issues_public", "Kampüs Sorun Bildirimleri (Anonim)", "issues_public"),
    ("vw_building_issue_stats", "Bina Bazlı Sorun İstatistikleri", "building_issue_stats"),
    ("vw_issue_priority", "Bakım Önceliği Göstergesi", "issue_priority"),
    ("vw_issue_buffers_30m", "30m Metrik Tampon Bölgeler", "issue_buffers_30m"),
    ("vw_issue_density_grid", "100m x 100m Sorun Yoğunluk Izgarası", "issue_density_grid"),
]


class GeoServerClient:
    def __init__(self, base_url: str, username: str, password: str) -> None:
        self.rest_base = base_url.rstrip("/") + "/rest"
        token = base64.b64encode(f"{username}:{password}".encode()).decode("ascii")
        self.auth_header = f"Basic {token}"

    def request(
        self,
        method: str,
        path: str,
        *,
        body: bytes | None = None,
        content_type: str = "application/json",
        accept: str = "application/json",
    ) -> tuple[int, bytes]:
        url = self.rest_base + path
        headers = {"Authorization": self.auth_header, "Accept": accept}
        if body is not None:
            headers["Content-Type"] = content_type
        req = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return resp.status, resp.read()
        except urllib.error.HTTPError as err:
            return err.code, err.read()

    def exists(self, path: str) -> bool:
        code, _ = self.request("GET", path)
        return code == 200


def _ensure_workspace(gs: GeoServerClient, workspace: str) -> None:
    if gs.exists(f"/workspaces/{workspace}"):
        print(f"  [Mevcut] Workspace: {workspace}")
        return
    payload = json.dumps({"workspace": {"name": workspace}}).encode("utf-8")
    code, body = gs.request("POST", "/workspaces", body=payload)
    if code not in (200, 201):
        raise RuntimeError(f"Workspace oluşturulamadı ({code}): {body.decode(errors='replace')}")
    print(f"  [Oluşturuldu] Workspace: {workspace}")


def _enforce_wfs_readonly(gs: GeoServerClient, workspace: str) -> None:
    """Yalnızca `kampus360` çalışma alanı kapsamında WFS düzeyini BASIC (salt okunur) yapar.

    GeoServer'ın küresel (global) WFS ayarlarına ve diğer çalışma alanlarına dokunmaz.
    Ek savunma olarak PostGIS veri deposu da salt okunur `kampus360_geoserver` rolünü kullanır.
    """
    wfs_payload = json.dumps(
        {
            "wfs": {
                "enabled": True,
                "name": "WFS",
                "serviceLevel": "BASIC",
                "maxFeatures": 5000,
                "featureBounding": True,
                "canonicalSchemaLocation": False,
            }
        }
    ).encode("utf-8")

    ep = f"/services/wfs/workspaces/{workspace}/settings"
    code, body = gs.request("PUT", ep, body=wfs_payload)
    if code not in (200, 201):
        raise RuntimeError(
            f"Workspace WFS BASIC ayarı başarısız ({ep}, {code}): {body.decode(errors='replace')}"
        )
    print(
        f"  [Güvenlik] Yalnızca '{workspace}' workspace WFS düzeyi BASIC "
        "(salt okunur, WFS-T kapalı) olarak ayarlandı."
    )


def _ensure_datastore(
    gs: GeoServerClient,
    workspace: str,
    store_name: str,
    *,
    db_host: str,
    db_port: str,
    db_name: str,
    db_user: str,
    db_password: str,
) -> None:
    payload = json.dumps(
        {
            "dataStore": {
                "name": store_name,
                "type": "PostGIS",
                "enabled": True,
                "connectionParameters": {
                    "entry": [
                        {"@key": "dbtype", "$": "postgis"},
                        {"@key": "host", "$": db_host},
                        {"@key": "port", "$": str(db_port)},
                        {"@key": "database", "$": db_name},
                        {"@key": "schema", "$": "public"},
                        {"@key": "user", "$": db_user},
                        {"@key": "passwd", "$": db_password},
                        {"@key": "Expose primary keys", "$": "true"},
                        {"@key": "validate connections", "$": "true"},
                        {"@key": "max connections", "$": "10"},
                        {"@key": "min connections", "$": "1"},
                    ]
                },
            }
        }
    ).encode("utf-8")

    if gs.exists(f"/workspaces/{workspace}/datastores/{store_name}"):
        code, body = gs.request(
            "PUT", f"/workspaces/{workspace}/datastores/{store_name}", body=payload
        )
        action = "Güncellendi"
    else:
        code, body = gs.request("POST", f"/workspaces/{workspace}/datastores", body=payload)
        action = "Oluşturuldu"

    if code not in (200, 201):
        raise RuntimeError(f"PostGIS datastore hatası ({code}): {body.decode(errors='replace')}")
    print(
        f"  [{action}] PostGIS Datastore: {workspace}:{store_name} "
        f"(rol: {db_user}, DB: {db_name})"
    )


def _ensure_style(gs: GeoServerClient, workspace: str, style_name: str, sld_path: Path) -> None:
    sld_bytes = sld_path.read_bytes()
    if gs.exists(f"/workspaces/{workspace}/styles/{style_name}"):
        code, body = gs.request(
            "PUT",
            f"/workspaces/{workspace}/styles/{style_name}",
            body=sld_bytes,
            content_type="application/vnd.ogc.sld+xml",
        )
        action = "Stil Güncellendi"
    else:
        code, body = gs.request(
            "POST",
            f"/workspaces/{workspace}/styles?name={style_name}",
            body=sld_bytes,
            content_type="application/vnd.ogc.sld+xml",
        )
        action = "Stil Yüklendi"

    if code not in (200, 201):
        raise RuntimeError(
            f"SLD yüklenemedi ({style_name}, {code}): {body.decode(errors='replace')}"
        )
    print(f"  [{action}] {workspace}:{style_name} <- {sld_path.name}")


def _ensure_layer(
    gs: GeoServerClient,
    workspace: str,
    store_name: str,
    table_name: str,
    title: str,
    style_name: str,
) -> None:
    ft_payload = json.dumps(
        {
            "featureType": {
                "name": table_name,
                "nativeName": table_name,
                "title": title,
                "srs": "EPSG:4326",
                "nativeCRS": "EPSG:4326",
                "projectionPolicy": "FORCE_DECLARED",
                "enabled": True,
                "nativeBoundingBox": BBOX,
                "latLonBoundingBox": BBOX,
            }
        }
    ).encode("utf-8")

    ft_path = f"/workspaces/{workspace}/datastores/{store_name}/featuretypes/{table_name}"
    if gs.exists(ft_path):
        code, body = gs.request("PUT", ft_path, body=ft_payload)
        action = "Güncellendi"
    else:
        code, body = gs.request(
            "POST",
            f"/workspaces/{workspace}/datastores/{store_name}/featuretypes",
            body=ft_payload,
        )
        action = "Yayımlandı"

    if code not in (200, 201):
        raise RuntimeError(
            f"Katman yayımlanamadı ({table_name}, {code}): {body.decode(errors='replace')}"
        )

    # Varsayılan SLD stilini ata
    layer_payload = json.dumps(
        {
            "layer": {
                "defaultStyle": {"name": f"{workspace}:{style_name}"},
                "enabled": True,
            }
        }
    ).encode("utf-8")
    code, body = gs.request("PUT", f"/layers/{workspace}:{table_name}", body=layer_payload)
    if code not in (200, 201):
        raise RuntimeError(
            f"Varsayılan stil atanamadı ({table_name}, {code}): {body.decode(errors='replace')}"
        )
    print(f"  [{action}] Katman: {workspace}:{table_name} (stil: {style_name})")


def main() -> int:
    env_path = PROJECT_ROOT / ".env"
    if env_path.is_symlink():
        print("HATA: .env bir sembolik bağlantı olamaz.", file=sys.stderr)
        return 2
    if env_path.is_file():
        load_dotenv(env_path, override=False)

    base_url = os.getenv("GEOSERVER_BASE_URL", "http://127.0.0.1:8080/geoserver")
    workspace = os.getenv("GEOSERVER_WORKSPACE", "kampus360")
    admin_user = os.getenv("GEOSERVER_ADMIN_USER", "admin")
    admin_pass = os.getenv("GEOSERVER_ADMIN_PASSWORD", "")

    if not admin_pass:
        print(
            "HATA: GEOSERVER_ADMIN_PASSWORD ortam değişkeni (veya .env) tanımlı değil.\n"
            "Güvenlik gereği parola kaynak koda gömülmemiştir.",
            file=sys.stderr,
        )
        return 2

    db_host = os.getenv("DB_HOST", "127.0.0.1")
    db_port = os.getenv("DB_PORT", "5432")
    db_name = os.getenv("DB_NAME", "kampus360")
    gs_db_user = os.getenv("GEOSERVER_DB_USER", "kampus360_geoserver")
    gs_db_pass = os.getenv("GEOSERVER_DB_PASSWORD", "")
    if not gs_db_pass:
        print("HATA: GEOSERVER_DB_PASSWORD .env içinde eksik.", file=sys.stderr)
        return 2

    gs = GeoServerClient(base_url, admin_user, admin_pass)
    code, _ = gs.request("GET", "/about/version")
    if code == 401:
        print("HATA: GeoServer yönetici kimlik doğrulaması reddedildi (HTTP 401).", file=sys.stderr)
        return 3
    if code != 200:
        print(f"HATA: GeoServer REST API yanıt vermedi (HTTP {code}).", file=sys.stderr)
        return 4

    print(f"=== GeoServer yapılandırması başlıyor ({base_url}, workspace: {workspace}) ===")
    _ensure_workspace(gs, workspace)
    _enforce_wfs_readonly(gs, workspace)
    _ensure_datastore(
        gs,
        workspace,
        "kampus360_postgis",
        db_host=db_host,
        db_port=db_port,
        db_name=db_name,
        db_user=gs_db_user,
        db_password=gs_db_pass,
    )

    for _, _, style_name in LAYERS:
        sld_file = STYLES_DIR / f"{style_name}.sld"
        if not sld_file.is_file():
            raise FileNotFoundError(f"SLD dosyası bulunamadı: {sld_file}")
        _ensure_style(gs, workspace, style_name, sld_file)

    for table_name, title, style_name in LAYERS:
        _ensure_layer(gs, workspace, "kampus360_postgis", table_name, title, style_name)

    print("=== GeoServer yapılandırması başarıyla tamamlandı ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
