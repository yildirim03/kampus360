#!/usr/bin/env bash
# Kampüs360 — Yerel Flask Uygulaması Başlatma Betiği (127.0.0.1:5000, IPv4)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
LOG_DIR="${PROJECT_ROOT}/logs"
PID_FILE="${LOG_DIR}/flask.pid"
LOG_FILE="${LOG_DIR}/flask.log"

mkdir -p "${LOG_DIR}"

if [[ -f "${PID_FILE}" ]]; then
    OLD_PID="$(cat "${PID_FILE}")"
    if kill -0 "${OLD_PID}" 2>/dev/null; then
        echo "[Bilgi] Flask sunucusu zaten çalışıyor (PID: ${OLD_PID})."
        exit 0
    fi
    rm -f "${PID_FILE}"
fi

cd "${PROJECT_ROOT}"
PYTHONPATH=backend nohup .venv/bin/flask --app wsgi run \
    --host 127.0.0.1 --port 5000 --no-reload \
    >"${LOG_FILE}" 2>&1 </dev/null &
APP_PID=$!
echo "${APP_PID}" > "${PID_FILE}"

for i in $(seq 1 15); do
    if ! kill -0 "${APP_PID}" 2>/dev/null; then
        echo "HATA: Flask başlatılamadı. Log: ${LOG_FILE}" >&2
        tail -n 20 "${LOG_FILE}" >&2 || true
        rm -f "${PID_FILE}"
        exit 1
    fi
    CODE="$(curl -sS -o /dev/null -w '%{http_code}' --max-time 2 http://127.0.0.1:5000/api/health || true)"
    if [[ "${CODE}" == "200" ]]; then
        echo "[Hazır] Kampüs360 http://127.0.0.1:5000 adresinde çalışıyor (PID: ${APP_PID}, ${i}s)."
        exit 0
    fi
    sleep 1
done

echo "HATA: Flask 15 saniye içinde yanıt vermedi. Log: ${LOG_FILE}" >&2
exit 1
