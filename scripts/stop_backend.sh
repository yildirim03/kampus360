#!/usr/bin/env bash
# Kampüs360 — Yerel Flask Uygulaması Durdurma Betiği

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
PID_FILE="${PROJECT_ROOT}/logs/flask.pid"

if [[ ! -f "${PID_FILE}" ]]; then
    echo "[Bilgi] Kayıtlı Flask PID dosyası bulunamadı."
    exit 0
fi

APP_PID="$(cat "${PID_FILE}")"
if kill -0 "${APP_PID}" 2>/dev/null; then
    kill "${APP_PID}" 2>/dev/null || true
    for _ in $(seq 1 10); do
        if ! kill -0 "${APP_PID}" 2>/dev/null; then
            break
        fi
        sleep 1
    done
    echo "[Durduruldu] Flask kapatıldı (PID: ${APP_PID})."
else
    echo "[Bilgi] PID ${APP_PID} zaten çalışmıyor."
fi

rm -f "${PID_FILE}"
