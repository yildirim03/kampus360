#!/usr/bin/env bash
# Kampüs360 — Tüm Yerel Servisleri Başlatma Betiği (PostgreSQL + GeoServer + Flask)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=== Kampüs360 Yerel Servisleri Başlatılıyor ==="

if ! pg_isready -h 127.0.0.1 -p 5432 >/dev/null 2>&1; then
    echo "HATA: PostgreSQL (127.0.0.1:5432) çalışmıyor." >&2
    echo "      Başlatmak için: sudo service postgresql start" >&2
    exit 1
fi
echo "[Hazır] PostgreSQL 127.0.0.1:5432 üzerinde yanıt veriyor."

"${SCRIPT_DIR}/start_geoserver.sh"
"${SCRIPT_DIR}/start_backend.sh"

echo ""
echo "Yerel Erişim Adresleri:"
echo "  - Kampüs360 Web CBS : http://127.0.0.1:5000"
echo "  - GeoServer Paneli  : http://127.0.0.1:8080/geoserver"
echo ""

"${SCRIPT_DIR}/check_status.sh"
