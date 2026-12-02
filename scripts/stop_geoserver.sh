#!/usr/bin/env bash
# Kampüs360 — GeoServer Durdurma Betiği

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
PID_FILE="${PROJECT_ROOT}/logs/geoserver.pid"

if [[ ! -f "${PID_FILE}" ]]; then
    echo "[Bilgi] Kayıtlı GeoServer PID dosyası bulunamadı."
    exit 0
fi

GS_PID="$(cat "${PID_FILE}")"
if kill -0 "${GS_PID}" 2>/dev/null; then
    echo "[Durduruluyor] GeoServer (PID: ${GS_PID})..."
    kill "${GS_PID}"
    for _ in $(seq 1 15); do
        if ! kill -0 "${GS_PID}" 2>/dev/null; then
            break
        fi
        sleep 1
    done
    if kill -0 "${GS_PID}" 2>/dev/null; then
        kill -9 "${GS_PID}" 2>/dev/null || true
    fi
    echo "[Durduruldu] GeoServer kapatıldı."
else
    echo "[Bilgi] PID ${GS_PID} zaten çalışmıyor."
fi

rm -f "${PID_FILE}"
