#!/usr/bin/env bash
# Kampüs360 — Servis Sağlık, Port ve Bellek Durum Kontrolü Betiği

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
LOG_DIR="${PROJECT_ROOT}/logs"

ALL_OK=0

get_rss_mb() {
    local pid="$1"
    if [[ -n "${pid}" ]] && kill -0 "${pid}" 2>/dev/null; then
        local rss_kb
        rss_kb="$(ps -o rss= -p "${pid}" 2>/dev/null | xargs || echo 0)"
        echo "$((rss_kb / 1024)) MB"
    else
        echo "-"
    fi
}

echo "=== Kampüs360 Servis Durumu ==="

# 1. PostgreSQL
if pg_isready -h 127.0.0.1 -p 5432 >/dev/null 2>&1; then
    echo "[OK]   PostgreSQL (127.0.0.1:5432) — Erişilebilir"
else
    echo "[HATA] PostgreSQL (127.0.0.1:5432) — Yanıt vermiyor"
    ALL_OK=1
fi

# 2. GeoServer
GS_PID=""
if [[ -f "${LOG_DIR}/geoserver.pid" ]]; then
    GS_PID="$(cat "${LOG_DIR}/geoserver.pid" 2>/dev/null || true)"
fi
if [[ -z "${GS_PID}" ]] || ! kill -0 "${GS_PID}" 2>/dev/null; then
    GS_PID="$(ss -tlnp 2>/dev/null | awk '/:8080 / {match($0, /pid=([0-9]+)/, a); if (a[1]) print a[1]}' | head -n 1 || true)"
fi
GS_CODE="$(curl -sS -o /dev/null -w '%{http_code}' --max-time 3 http://127.0.0.1:8080/geoserver/web/ || echo 000)"
GS_RSS="$(get_rss_mb "${GS_PID}")"
if [[ "${GS_CODE}" == "200" || "${GS_CODE}" == "302" ]]; then
    echo "[OK]   GeoServer  (127.0.0.1:8080) — HTTP ${GS_CODE}, PID: ${GS_PID:-?}, RSS: ${GS_RSS}"
else
    echo "[HATA] GeoServer  (127.0.0.1:8080) — HTTP ${GS_CODE}, PID: ${GS_PID:-yok}"
    ALL_OK=1
fi

# 3. Flask API
FLASK_PID=""
if [[ -f "${LOG_DIR}/flask.pid" ]]; then
    FLASK_PID="$(cat "${LOG_DIR}/flask.pid" 2>/dev/null || true)"
fi
if [[ -z "${FLASK_PID}" ]] || ! kill -0 "${FLASK_PID}" 2>/dev/null; then
    FLASK_PID="$(ss -tlnp 2>/dev/null | awk '/:5000 / {match($0, /pid=([0-9]+)/, a); if (a[1]) print a[1]}' | head -n 1 || true)"
fi
FLASK_TMP="$(mktemp)"
FLASK_CODE="$(curl -sS -o "${FLASK_TMP}" -w '%{http_code}' --max-time 3 http://127.0.0.1:5000/api/health || echo 000)"
FLASK_RSS="$(get_rss_mb "${FLASK_PID}")"
if [[ "${FLASK_CODE}" == "200" ]]; then
    FLASK_STATUS="$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d.get("status","?"))' "${FLASK_TMP}" 2>/dev/null || echo "ok")"
    echo "[OK]   Flask API  (127.0.0.1:5000) — HTTP 200 (${FLASK_STATUS}), PID: ${FLASK_PID:-?}, RSS: ${FLASK_RSS}"
else
    echo "[HATA] Flask API  (127.0.0.1:5000) — HTTP ${FLASK_CODE}, PID: ${FLASK_PID:-yok}"
    ALL_OK=1
fi
rm -f "${FLASK_TMP}"

exit "${ALL_OK}"
