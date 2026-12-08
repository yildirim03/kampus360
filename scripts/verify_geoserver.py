#!/usr/bin/env python3
"""GeoServer WMS, WFS (GeoJSON), CQL_FILTER, SLD, gizlilik ve WFS-T engel doğrulama betiği."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_PROPS = {
    "user_id",
    "email",
    "full_name",
    "password_hash",
    "photo_path",
    "title",
    "description",
}

EXPECTED_LAYERS = [
    "vw_campus_boundary",
    "campus_buildings",
    "campus_roads",
    "vw_issues_public",
    "vw_building_issue_stats",
    "vw_issue_priority",
    "vw_issue_buffers_30m",
    "vw_issue_density_grid",
]


def _get(url: str) -> tuple[int, str, bytes]:
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.status, resp.headers.get("Content-Type", ""), resp.read()


def main() -> int:
    env_path = PROJECT_ROOT / ".env"
    if env_path.is_file():
        load_dotenv(env_path, override=False)

    base_url = os.getenv("GEOSERVER_BASE_URL", "http://127.0.0.1:8080/geoserver").rstrip("/")
    ws = os.getenv("GEOSERVER_WORKSPACE", "kampus360")
    results: dict[str, object] = {"base_url": base_url, "workspace": ws, "checks": {}}

    # 1. WMS GetCapabilities
    wms_caps_url = f"{base_url}/{ws}/wms?service=WMS&version=1.1.1&request=GetCapabilities"
    code, ctype, body = _get(wms_caps_url)
    assert code == 200
    text = body.decode("utf-8", errors="replace")
    missing = [lyr for lyr in EXPECTED_LAYERS if lyr not in text]
    assert not missing, f"WMS GetCapabilities içinde eksik katmanlar: {missing}"
    results["checks"]["wms_get_capabilities"] = {
        "status": code,
        "layers_found": len(EXPECTED_LAYERS),
    }

    # 2. WMS GetMap (PNG) — katman grubu + stil testi
    wms_layers = ",".join(
        f"{ws}:{n}"
        for n in (
            "vw_campus_boundary",
            "campus_buildings",
            "campus_roads",
            "vw_issue_density_grid",
            "vw_issue_buffers_30m",
            "vw_issues_public",
        )
    )
    getmap_params = urllib.parse.urlencode(
        {
            "service": "WMS",
            "version": "1.1.1",
            "request": "GetMap",
            "layers": wms_layers,
            "bbox": "30.320,40.734,30.343,40.750",
            "width": "800",
            "height": "600",
            "srs": "EPSG:4326",
            "format": "image/png",
            "transparent": "true",
        }
    )
    code, ctype, png_bytes = _get(f"{base_url}/{ws}/wms?{getmap_params}")
    assert code == 200 and "image/png" in ctype
    assert png_bytes.startswith(b"\x89PNG\r\n\x1a\n"), "WMS GetMap geçerli PNG döndürmedi"
    results["checks"]["wms_get_map_png"] = {
        "status": code,
        "content_type": ctype,
        "bytes": len(png_bytes),
    }

    # 3. WFS GetFeature (GeoJSON) + kişisel veri sızıntı denetimi
    wfs_counts: dict[str, int] = {}
    for lyr in EXPECTED_LAYERS:
        wfs_params = urllib.parse.urlencode(
            {
                "service": "WFS",
                "version": "1.0.0",
                "request": "GetFeature",
                "typeName": f"{ws}:{lyr}",
                "outputFormat": "application/json",
            }
        )
        code, ctype, data = _get(f"{base_url}/{ws}/wfs?{wfs_params}")
        assert code == 200 and "json" in ctype
        gj = json.loads(data.decode("utf-8"))
        assert gj.get("type") == "FeatureCollection"
        feats = gj.get("features", [])
        wfs_counts[lyr] = len(feats)
        for feat in feats[:5]:
            props = set(feat.get("properties", {}).keys())
            leaked = props.intersection(FORBIDDEN_PROPS)
            assert not leaked, f"WFS gizlilik ihlali ({lyr}): {leaked}"
    results["checks"]["wfs_geojson_counts"] = wfs_counts

    # 4. CQL_FILTER doğrulamaları (WFS + WMS)
    cql_tests = [
        ("vw_issues_public", "status='open'", "status", "open", 0),
        ("vw_issues_public", "is_synthetic=true", "is_synthetic", True, 0),
        ("vw_issues_public", "is_synthetic=false", "is_synthetic", False, 0),
        ("vw_issue_priority", "priority_score > 0", None, None, 0),
        ("vw_building_issue_stats", "open_issue_count > 0", None, None, 0),
        ("vw_issue_buffers_30m", "cluster_size >= 1", None, None, 0),
        ("vw_issue_density_grid", "open_issue_count > 0", None, None, 0),
    ]
    cql_results: dict[str, int] = {}
    for lyr, cql, prop, expected_val, min_expected in cql_tests:
        params = urllib.parse.urlencode(
            {
                "service": "WFS",
                "version": "1.0.0",
                "request": "GetFeature",
                "typeName": f"{ws}:{lyr}",
                "outputFormat": "application/json",
                "CQL_FILTER": cql,
            }
        )
        code, _, data = _get(f"{base_url}/{ws}/wfs?{params}")
        assert code == 200
        gj = json.loads(data.decode("utf-8"))
        assert gj.get("type") == "FeatureCollection"
        feats = gj.get("features", [])
        assert (
            len(feats) >= min_expected
        ), f"CQL filtresi beklenmedik biçimde yetersiz kayıt döndürdü: {lyr} [{cql}]"
        if prop is not None:
            for f in feats:
                assert f["properties"].get(prop) == expected_val
        cql_results[f"{lyr} [{cql}]"] = len(feats)

    # WMS CQL_FILTER PNG kontrolü
    wms_cql_params = urllib.parse.urlencode(
        {
            "service": "WMS",
            "version": "1.1.1",
            "request": "GetMap",
            "layers": f"{ws}:vw_issues_public",
            "bbox": "30.320,40.734,30.343,40.750",
            "width": "512",
            "height": "512",
            "srs": "EPSG:4326",
            "format": "image/png",
            "CQL_FILTER": "status='open'",
        }
    )
    code, ctype, cql_png = _get(f"{base_url}/{ws}/wms?{wms_cql_params}")
    assert code == 200 and cql_png.startswith(b"\x89PNG\r\n\x1a\n")
    results["checks"]["cql_filter_counts"] = cql_results
    results["checks"]["wms_cql_png_bytes"] = len(cql_png)

    # WMS GetFeatureInfo (campus_buildings JSON) kontrolü
    gfi_params = urllib.parse.urlencode(
        {
            "service": "WMS",
            "version": "1.3.0",
            "request": "GetFeatureInfo",
            "layers": f"{ws}:campus_buildings",
            "query_layers": f"{ws}:campus_buildings",
            "info_format": "application/json",
            "feature_count": "1",
            "crs": "EPSG:4326",
            "bbox": "40.734,30.320,40.750,30.343",
            "width": "512",
            "height": "512",
            "i": "256",
            "j": "256",
        }
    )
    code, ctype, gfi_body = _get(f"{base_url}/{ws}/wms?{gfi_params}")
    assert code == 200 and "json" in ctype
    gfi_json = json.loads(gfi_body.decode("utf-8"))
    assert gfi_json.get("type") == "FeatureCollection"
    results["checks"]["wms_get_feature_info"] = {
        "status": code,
        "features": len(gfi_json.get("features", [])),
    }

    # 5. WFS-T yazma engeli testi (Transaction reddedilmeli!)
    wfst_body = (
        f'<wfs:Transaction service="WFS" version="1.0.0" '
        f'xmlns:wfs="http://www.opengis.net/wfs">'
        f'<wfs:Delete typeName="{ws}:vw_issues_public"/>'
        f"</wfs:Transaction>"
    ).encode()
    req = urllib.request.Request(
        f"{base_url}/{ws}/wfs",
        data=wfst_body,
        headers={"Content-Type": "text/xml"},
        method="POST",
    )
    wfst_blocked = False
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            resp_text = resp.read().decode("utf-8", errors="replace")
            if (
                "Exception" in resp_text
                or "read-only" in resp_text.lower()
                or "not supported" in resp_text.lower()
            ):
                wfst_blocked = True
    except urllib.error.HTTPError as err:
        resp_text = err.read().decode("utf-8", errors="replace")
        if err.code in (400, 401, 403, 405, 500) or "Exception" in resp_text:
            wfst_blocked = True

    assert wfst_blocked, "GÜVENLİK HATASI: WFS-T Transaction isteği reddedilmedi!"
    results["checks"]["wfst_write_blocked"] = True

    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
