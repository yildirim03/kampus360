"""İzinli katmanlarla sınırlı, salt okunur GeoServer WMS/WFS proxy uç noktaları.

Güvenlik İlkeleri:
  - Yalnızca GET isteklerine izin verilir (WFS-T yazma işlemleri engellenir).
  - Yalnızca `kampus360` çalışma alanındaki 8 anonimleştirilmiş katman kabul edilir.
  - İstemciden harici URL alınmaz (SSRF koruması); hedef daima yerel `GEOSERVER_BASE_URL`'dir.
  - `CQL_FILTER` parametresi tehlikeli SQL/komut desenlerine karşı doğrulanır.
"""

from __future__ import annotations

import re
import urllib.error
import urllib.parse
import urllib.request

from flask import Blueprint, Response, current_app, jsonify, request

geoserver_proxy_bp = Blueprint("geoserver_proxy", __name__, url_prefix="/api/geoserver")

ALLOWED_LAYERS = frozenset(
    {
        "vw_campus_boundary",
        "campus_buildings",
        "campus_roads",
        "vw_issues_public",
        "vw_building_issue_stats",
        "vw_issue_priority",
        "vw_issue_buffers_30m",
        "vw_issue_density_grid",
    }
)

ALLOWED_WMS_REQUESTS = frozenset(
    {"GETMAP", "GETFEATUREINFO", "GETLEGENDGRAPHIC", "GETCAPABILITIES"}
)
ALLOWED_WFS_REQUESTS = frozenset({"GETFEATURE", "DESCRIBEFEATURETYPE", "GETCAPABILITIES"})

ALLOWED_WMS_PARAMS = frozenset(
    {
        "service",
        "version",
        "request",
        "layers",
        "query_layers",
        "layer",
        "styles",
        "bbox",
        "width",
        "height",
        "srs",
        "crs",
        "format",
        "transparent",
        "info_format",
        "x",
        "y",
        "i",
        "j",
        "feature_count",
        "cql_filter",
        "exceptions",
    }
)

ALLOWED_WFS_PARAMS = frozenset(
    {
        "service",
        "version",
        "request",
        "typename",
        "typenames",
        "outputformat",
        "srsname",
        "bbox",
        "maxfeatures",
        "count",
        "cql_filter",
    }
)

CQL_ALLOWED_CHARS_RE = re.compile(r"^[A-Za-z0-9_'\s=<>!.,()\-]+$")
CQL_FORBIDDEN_RE = re.compile(
    r"(;|--|/\*|\*/|\b(DROP|DELETE|INSERT|UPDATE|UNION|SELECT|ALTER|CREATE|EXEC|PG_SLEEP)\b)",
    re.IGNORECASE,
)


def _normalize_and_validate_layers(raw_value: str, workspace: str) -> str | None:
    """Virgülle ayrılmış katman listesini yalnızca izinli `kampus360:*` katmanlarıyla sınırlar."""
    parts = [p.strip() for p in raw_value.split(",") if p.strip()]
    if not parts or len(parts) > 10:
        return None

    normalized: list[str] = []
    for part in parts:
        if ":" in part:
            ws_part, layer_name = part.split(":", 1)
            if ws_part != workspace:
                return None
        else:
            layer_name = part

        if layer_name not in ALLOWED_LAYERS:
            return None
        normalized.append(f"{workspace}:{layer_name}")

    return ",".join(normalized)


def _validate_cql_filter(cql: str) -> bool:
    cleaned = cql.strip()
    if not cleaned or len(cleaned) > 300:
        return False
    if not CQL_ALLOWED_CHARS_RE.match(cleaned):
        return False
    if CQL_FORBIDDEN_RE.search(cleaned):
        return False
    return True


def _forward_to_geoserver(service_path: str, params: dict[str, str]) -> Response:
    base_url = str(
        current_app.config.get("GEOSERVER_BASE_URL", "http://127.0.0.1:8080/geoserver")
    ).rstrip("/")
    workspace = str(current_app.config.get("GEOSERVER_WORKSPACE", "kampus360"))
    target_url = f"{base_url}/{workspace}/{service_path}?{urllib.parse.urlencode(params)}"

    req = urllib.request.Request(target_url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=15) as upstream:
            body = upstream.read()
            ctype = upstream.headers.get("Content-Type", "application/octet-stream")
            resp = Response(body, status=upstream.status, content_type=ctype)
            resp.headers["Cache-Control"] = "no-store"
            return resp
    except urllib.error.HTTPError as err:
        return (
            jsonify(
                {
                    "error": "GeoServer isteği geçersiz veya reddedildi.",
                    "upstream_status": err.code,
                }
            ),
            502,
        )
    except urllib.error.URLError:
        return (
            jsonify(
                {
                    "error": (
                        "Harita sunucusuna (GeoServer) şu anda ulaşılamıyor. "
                        "Lütfen GeoServer servisinin çalıştığını doğrulayın."
                    )
                }
            ),
            502,
        )


@geoserver_proxy_bp.get("/wms")
def proxy_wms():
    """Yalnızca izinli `kampus360` katmanları için salt okunur WMS proxy."""
    workspace = str(current_app.config.get("GEOSERVER_WORKSPACE", "kampus360"))
    incoming = {k.lower(): v for k, v in request.args.items()}

    req_type = incoming.get("request", "").strip().upper()
    if req_type not in ALLOWED_WMS_REQUESTS:
        return jsonify({"error": "İzin verilmeyen veya eksik WMS `request` parametresi."}), 400

    filtered: dict[str, str] = {"service": "WMS"}
    for key, val in incoming.items():
        if key not in ALLOWED_WMS_PARAMS:
            continue
        if key in {"layers", "query_layers", "layer"}:
            norm = _normalize_and_validate_layers(val, workspace)
            if norm is None:
                return jsonify({"error": "İzin listesi dışında harita katmanı talep edildi."}), 403
            filtered[key] = norm
        elif key == "cql_filter":
            if not _validate_cql_filter(val):
                return jsonify({"error": "Geçersiz veya güvensiz CQL_FILTER ifadesi."}), 400
            filtered["CQL_FILTER"] = val.strip()
        else:
            filtered[key] = val

    if req_type != "GETCAPABILITIES" and not any(
        k in filtered for k in ("layers", "layer", "query_layers")
    ):
        return jsonify({"error": "WMS isteği için izinli bir katman adı zorunludur."}), 400

    return _forward_to_geoserver("wms", filtered)


@geoserver_proxy_bp.get("/wfs")
def proxy_wfs():
    """Yalnızca izinli `kampus360` katmanları için salt okunur WFS proxy."""
    workspace = str(current_app.config.get("GEOSERVER_WORKSPACE", "kampus360"))
    incoming = {k.lower(): v for k, v in request.args.items()}

    req_type = incoming.get("request", "").strip().upper()
    if req_type not in ALLOWED_WFS_REQUESTS:
        return (
            jsonify(
                {"error": "Yalnızca salt okunur WFS işlemlerine (GetFeature vb.) izin verilir."}
            ),
            403 if req_type == "TRANSACTION" else 400,
        )

    filtered: dict[str, str] = {"service": "WFS"}
    for key, val in incoming.items():
        if key not in ALLOWED_WFS_PARAMS:
            continue
        if key in {"typename", "typenames"}:
            norm = _normalize_and_validate_layers(val, workspace)
            if norm is None:
                return jsonify({"error": "İzin listesi dışında WFS katmanı talep edildi."}), 403
            filtered["typeName" if key == "typename" else "typeNames"] = norm
        elif key == "cql_filter":
            if not _validate_cql_filter(val):
                return jsonify({"error": "Geçersiz veya güvensiz CQL_FILTER ifadesi."}), 400
            filtered["CQL_FILTER"] = val.strip()
        elif key == "outputformat":
            filtered["outputFormat"] = val
        elif key == "srsname":
            filtered["srsName"] = val
        elif key == "maxfeatures":
            filtered["maxFeatures"] = val
        else:
            filtered[key] = val

    if req_type != "GETCAPABILITIES" and not any(
        k in filtered for k in ("typeName", "typeNames")
    ):
        return jsonify({"error": "WFS isteği için izinli bir `typeName` zorunludur."}), 400

    return _forward_to_geoserver("wfs", filtered)
