#!/usr/bin/env bash
# Kampüs360 — Uygulama Servislerini Durdurma Betiği (Flask + GeoServer)
# Not: Sistem düzeyindeki PostgreSQL servisi diğer yerel araçlar için açık bırakılır.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=== Kampüs360 Uygulama Servisleri Durduruluyor ==="
"${SCRIPT_DIR}/stop_backend.sh"
"${SCRIPT_DIR}/stop_geoserver.sh"
echo "[Bilgi] PostgreSQL sistem servisine dokunulmadı."
