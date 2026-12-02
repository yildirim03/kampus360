#!/usr/bin/env bash
# Kampüs360 — Tekrarlanabilir (Idempotent) ve Güvenli PostGIS Coğrafi Veri Aktarım Betiği
# Kullanım (WSL Ubuntu):
#   bash scripts/load_gis_data.sh        # Varsayılan: yalnızca kampus360 (proje DB)
#   bash scripts/load_gis_data.sh dev    # Yalnızca kampus360
#   bash scripts/load_gis_data.sh test   # Yalnızca kampus360_test
#   bash scripts/load_gis_data.sh all    # Hem kampus360 hem kampus360_test
#
# Güvenlik ve Veri Bütünlüğü:
#   - Mevcut kullanıcı, sorun, destek ve durum geçmişi tablolarına dokunmaz.
#   - TRUNCATE/DROP yerine geçici staging tabloları üzerinden ON CONFLICT UPSERT uygular;
#     mevcut `campus_buildings.id` ve `campus_roads.id` ilişkileri korunur.
#   - Veritabanı parolaları CLI argümanlarına yazılmaz (0600 geçici PGPASSFILE kullanılır).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
ENV_FILE="${PROJECT_ROOT}/.env"
GPKG_FILE="${PROJECT_ROOT}/gis/processed/esentepe_kampus.gpkg"
TARGET_MODE="${1:-dev}"

if [[ -L "${ENV_FILE}" || ! -f "${ENV_FILE}" ]]; then
    echo "HATA: ${ENV_FILE} bulunamadı veya geçerli bir dosya değil." >&2
    exit 1
fi

if [[ ! -f "${GPKG_FILE}" ]]; then
    echo "HATA: GeoPackage bulunamadı: ${GPKG_FILE}" >&2
    echo "      Önce 'scripts/fetch_osm_campus.py' ve 'scripts/prepare_campus_gpkg.py' çalıştırın." >&2
    exit 1
fi

set -a
# shellcheck disable=SC1090
source "${ENV_FILE}"
set +a

TMP_PGPASS=""
cleanup() {
    if [[ -n "${TMP_PGPASS}" && -f "${TMP_PGPASS}" ]]; then
        rm -f "${TMP_PGPASS}"
    fi
}
trap cleanup EXIT

create_temp_pgpass() {
    local db_host="$1"
    local db_port="$2"
    local db_name="$3"
    local db_user="$4"
    local db_pass="$5"

    cleanup
    TMP_PGPASS="$(umask 077 && mktemp)"
    chmod 600 "${TMP_PGPASS}"

    local esc_pass="${db_pass//\\/\\\\}"
    esc_pass="${esc_pass//:/\\:}"
    printf '%s:%s:%s:%s:%s\n' "${db_host}" "${db_port}" "${db_name}" "${db_user}" "${esc_pass}" > "${TMP_PGPASS}"
}

load_into_db() {
    local db_host="$1"
    local db_port="$2"
    local db_name="$3"
    local db_user="$4"
    local db_pass="$5"

    echo "=== PostGIS coğrafi veri aktarımı başlıyor: ${db_name} (kullanıcı: ${db_user}) ==="
    create_temp_pgpass "${db_host}" "${db_port}" "${db_name}" "${db_user}" "${db_pass}"

    export PGHOST="${db_host}"
    export PGPORT="${db_port}"
    export PGDATABASE="${db_name}"
    export PGUSER="${db_user}"
    export PGPASSFILE="${TMP_PGPASS}"

    echo "  [1/3] ogr2ogr ile geçici staging katmanları aktarılıyor..."
    ogr2ogr -f PostgreSQL "PG:" "${GPKG_FILE}" campus_boundary \
        -nln _stg_campus_boundary -nlt MULTIPOLYGON -a_srs EPSG:4326 \
        -lco GEOMETRY_NAME=geom -overwrite

    ogr2ogr -f PostgreSQL "PG:" "${GPKG_FILE}" campus_buildings \
        -nln _stg_campus_buildings -nlt MULTIPOLYGON -a_srs EPSG:4326 \
        -lco GEOMETRY_NAME=geom -overwrite

    ogr2ogr -f PostgreSQL "PG:" "${GPKG_FILE}" campus_roads_vehicle \
        -nln _stg_campus_roads_vehicle -nlt MULTILINESTRING -a_srs EPSG:4326 \
        -lco GEOMETRY_NAME=geom -overwrite

    ogr2ogr -f PostgreSQL "PG:" "${GPKG_FILE}" campus_roads_pedestrian \
        -nln _stg_campus_roads_pedestrian -nlt MULTILINESTRING -a_srs EPSG:4326 \
        -lco GEOMETRY_NAME=geom -overwrite

    echo "  [2/3] Tek transaction içinde güvenli UPSERT uygulanıyor..."
    psql -q --single-transaction -v ON_ERROR_STOP=1 <<'SQL'
-- 1. Kampüs sınırı ve merkez noktası güncellemesi
UPDATE campuses c
SET
    name = s.name,
    university_name = s.university_name,
    boundary_geom = ST_Multi(ST_MakeValid(s.geom)),
    center_geom = ST_PointOnSurface(ST_MakeValid(s.geom)),
    updated_at = NOW()
FROM _stg_campus_boundary s
WHERE c.code = s.code;

-- 2. Kampüs binaları (UPSERT: mevcut building_id ilişkilerini korur)
INSERT INTO campus_buildings (campus_id, osm_id, name, building_type, geom)
SELECT
    c.id,
    s.osm_id::BIGINT,
    NULLIF(TRIM(s.name), ''),
    NULLIF(TRIM(s.building_type), ''),
    ST_Multi(ST_MakeValid(s.geom))
FROM _stg_campus_buildings s
JOIN campuses c ON c.code = 'sau_esentepe'
ON CONFLICT (campus_id, osm_id) WHERE osm_id IS NOT NULL
DO UPDATE SET
    name = EXCLUDED.name,
    building_type = EXCLUDED.building_type,
    geom = EXCLUDED.geom;

-- 3. Araç yolları + yaya yolları (UPSERT: mevcut road id korunur)
INSERT INTO campus_roads (campus_id, osm_id, name, highway_type, geom)
SELECT
    c.id,
    r.osm_id::BIGINT,
    NULLIF(TRIM(r.name), ''),
    NULLIF(TRIM(r.highway_type), ''),
    ST_Multi(r.geom)
FROM (
    SELECT osm_id, name, highway_type, geom FROM _stg_campus_roads_vehicle
    UNION ALL
    SELECT osm_id, name, highway_type, geom FROM _stg_campus_roads_pedestrian
) r
JOIN campuses c ON c.code = 'sau_esentepe'
ON CONFLICT (campus_id, osm_id) WHERE osm_id IS NOT NULL
DO UPDATE SET
    name = EXCLUDED.name,
    highway_type = EXCLUDED.highway_type,
    geom = EXCLUDED.geom;

-- 4. Geçici staging tablolarını temizle
DROP TABLE IF EXISTS
    _stg_campus_boundary,
    _stg_campus_buildings,
    _stg_campus_roads_vehicle,
    _stg_campus_roads_pedestrian;
SQL

    echo "  [3/3] İstatistikler güncelleniyor ve özet doğrulanıyor..."
    psql -q -v ON_ERROR_STOP=1 -c "ANALYZE campuses, campus_buildings, campus_roads;"
    psql -v ON_ERROR_STOP=1 <<'SQL'
SELECT
    'campuses' AS katman,
    COUNT(*) AS kayit_sayisi,
    COUNT(*) FILTER (WHERE boundary_geom IS NOT NULL AND ST_IsValid(boundary_geom)) AS gecerli_geometri,
    ROUND(ST_Area(boundary_geom::geography)::numeric / 10000.0, 2) AS alan_hektar
FROM campuses
WHERE code = 'sau_esentepe'
GROUP BY boundary_geom
UNION ALL
SELECT
    'campus_buildings',
    COUNT(*),
    COUNT(*) FILTER (WHERE ST_IsValid(geom)),
    NULL
FROM campus_buildings
UNION ALL
SELECT
    'campus_roads',
    COUNT(*),
    COUNT(*) FILTER (WHERE ST_IsValid(geom)),
    NULL
FROM campus_roads;
SQL

    unset PGHOST PGPORT PGDATABASE PGUSER PGPASSFILE
    echo "=== Aktarım tamamlandı: ${db_name} ==="
}

case "${TARGET_MODE}" in
    dev)
        load_into_db "${DB_HOST}" "${DB_PORT}" "${DB_NAME}" "${DB_USER}" "${DB_PASSWORD}"
        ;;
    test)
        load_into_db "${TEST_DB_HOST}" "${TEST_DB_PORT}" "${TEST_DB_NAME}" "${TEST_DB_USER}" "${TEST_DB_PASSWORD}"
        ;;
    all)
        load_into_db "${DB_HOST}" "${DB_PORT}" "${DB_NAME}" "${DB_USER}" "${DB_PASSWORD}"
        load_into_db "${TEST_DB_HOST}" "${TEST_DB_PORT}" "${TEST_DB_NAME}" "${TEST_DB_USER}" "${TEST_DB_PASSWORD}"
        ;;
    *)
        echo "Kullanım: bash $0 [dev|test|all]" >&2
        exit 1
        ;;
esac
