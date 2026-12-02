#!/usr/bin/env bash
# Kampüs360 — GeoServer 2.28.6 Yerel ve Bellek Sınırlı Başlatma Betiği
# Güvenlik ve Kaynak Sınırları:
#   - Yalnızca 127.0.0.1:8080 üzerinde dinler (dış ağa kapalı).
#   - JVM bellek sınırı: -Xms256m -Xmx512m.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
GEOSERVER_HOME="${GEOSERVER_HOME:-${HOME}/geoserver}"
LOG_DIR="${PROJECT_ROOT}/logs"
PID_FILE="${LOG_DIR}/geoserver.pid"
LOG_FILE="${LOG_DIR}/geoserver.log"

mkdir -p "${LOG_DIR}"

if [[ ! -f "${GEOSERVER_HOME}/start.jar" ]]; then
    echo "HATA: GeoServer bulunamadı: ${GEOSERVER_HOME}/start.jar" >&2
    exit 1
fi

if [[ -f "${PID_FILE}" ]]; then
    OLD_PID="$(cat "${PID_FILE}")"
    if kill -0 "${OLD_PID}" 2>/dev/null; then
        echo "[Bilgi] GeoServer zaten çalışıyor (PID: ${OLD_PID})."
        exit 0
    fi
    rm -f "${PID_FILE}"
fi

if ss -tln | grep -q ':8080 '; then
    echo "[Bilgi] 8080 portu zaten dinlemede (mevcut GeoServer oturumu olabilir)."
    exit 0
fi

echo "[Başlatılıyor] GeoServer 2.28.6 (127.0.0.1:8080, JVM: -Xms256m -Xmx512m)..."
(
    cd "${GEOSERVER_HOME}"
    nohup java \
        -Xms256m \
        -Xmx512m \
        -Djava.net.preferIPv4Stack=true \
        -DGEOSERVER_DATA_DIR="${GEOSERVER_HOME}/data_dir" \
        -Djetty.http.host=127.0.0.1 \
        -Djetty.http.port=8080 \
        -Djava.awt.headless=true \
        -jar "${GEOSERVER_HOME}/start.jar" \
        >"${LOG_FILE}" 2>&1 &
    echo $! > "${PID_FILE}"
)

GS_PID="$(cat "${PID_FILE}")"
echo "[Bekleniyor] GeoServer hazır olma kontrolü (PID: ${GS_PID})..."
for i in $(seq 1 45); do
    if ! kill -0 "${GS_PID}" 2>/dev/null; then
        echo "HATA: GeoServer süreci beklenmedik şekilde sonlandı. Log: ${LOG_FILE}" >&2
        tail -n 30 "${LOG_FILE}" >&2 || true
        rm -f "${PID_FILE}"
        exit 1
    fi
    HTTP_CODE="$(curl -sS -o /dev/null -w '%{http_code}' --max-time 2 http://127.0.0.1:8080/geoserver/web/ || true)"
    if [[ "${HTTP_CODE}" == "200" || "${HTTP_CODE}" == "302" ]]; then
        RSS_KB="$(ps -o rss= -p "${GS_PID}" | xargs || echo 0)"
        RSS_MB="$((RSS_KB / 1024))"
        echo "[Hazır] GeoServer http://127.0.0.1:8080/geoserver adresinde çalışıyor (${i}s, RSS: ~${RSS_MB} MB)."
        exit 0
    fi
    sleep 1
done

echo "HATA: GeoServer 45 saniye içinde hazır olmadı. Log: ${LOG_FILE}" >&2
exit 1
