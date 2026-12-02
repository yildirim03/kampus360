#!/usr/bin/env bash
# Kampüs360 — Tekrarlanabilir (Idempotent) Veritabanı Migration Betiği
# Kullanım (WSL Ubuntu):
#   bash scripts/apply_migrations.sh        # Hem kampus360 hem kampus360_test
#   bash scripts/apply_migrations.sh dev    # Yalnızca kampus360 (kampus360_app)
#   bash scripts/apply_migrations.sh test   # Yalnızca kampus360_test (kampus360_test_app)
#
# Güvenlik: Veritabanı parolaları komut satırı argümanlarına yazılmaz; geçici 0600 PGPASSFILE
# kullanılarak işlem sonunda otomatik temizlenir.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
ENV_FILE="${PROJECT_ROOT}/.env"
MIGRATIONS_DIR="${PROJECT_ROOT}/db/migrations"
TARGET_MODE="${1:-all}"

if [[ -L "${ENV_FILE}" || ! -f "${ENV_FILE}" ]]; then
    echo "HATA: ${ENV_FILE} bulunamadı veya geçerli bir dosya değil." >&2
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

    # pgpass formatında ':' ve '\' karakterlerini kaçır
    local esc_pass="${db_pass//\\/\\\\}"
    esc_pass="${esc_pass//:/\\:}"
    printf '%s:%s:%s:%s:%s\n' "${db_host}" "${db_port}" "${db_name}" "${db_user}" "${esc_pass}" > "${TMP_PGPASS}"
}

run_migrations_for_db() {
    local db_host="$1"
    local db_port="$2"
    local db_name="$3"
    local db_user="$4"
    local db_pass="$5"

    echo "=== Migration uygulanıyor: ${db_name} (${db_host}:${db_port}, kullanıcı: ${db_user}) ==="
    create_temp_pgpass "${db_host}" "${db_port}" "${db_name}" "${db_user}" "${db_pass}"

    PGPASSFILE="${TMP_PGPASS}" psql \
        -h "${db_host}" -p "${db_port}" -U "${db_user}" -d "${db_name}" \
        -q -v ON_ERROR_STOP=1 <<'SQL'
CREATE TABLE IF NOT EXISTS schema_migrations (
    version VARCHAR(64) PRIMARY KEY,
    description TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
SQL

    local sql_file
    for sql_file in "${MIGRATIONS_DIR}"/*.sql; do
        [[ -e "${sql_file}" ]] || continue
        local filename
        filename="$(basename "${sql_file}")"
        local version="${filename%.sql}"

        local already_applied
        already_applied="$(PGPASSFILE="${TMP_PGPASS}" psql \
            -h "${db_host}" -p "${db_port}" -U "${db_user}" -d "${db_name}" \
            -tAc "SELECT 1 FROM schema_migrations WHERE version = '${version}';")"

        if [[ "${already_applied}" == "1" ]]; then
            echo "  [Atlandı] ${filename} (zaten uygulanmış)"
            continue
        fi

        echo "  [Uygulanıyor] ${filename}"
        PGPASSFILE="${TMP_PGPASS}" psql \
            -h "${db_host}" -p "${db_port}" -U "${db_user}" -d "${db_name}" \
            -q --single-transaction -v ON_ERROR_STOP=1 \
            -f "${sql_file}" \
            -c "INSERT INTO schema_migrations (version, description) VALUES ('${version}', '${filename}') ON CONFLICT (version) DO NOTHING;"
        echo "  [Tamam] ${filename}"
    done
}

case "${TARGET_MODE}" in
    dev)
        run_migrations_for_db "${DB_HOST}" "${DB_PORT}" "${DB_NAME}" "${DB_USER}" "${DB_PASSWORD}"
        ;;
    test)
        run_migrations_for_db "${TEST_DB_HOST}" "${TEST_DB_PORT}" "${TEST_DB_NAME}" "${TEST_DB_USER}" "${TEST_DB_PASSWORD}"
        ;;
    all)
        run_migrations_for_db "${DB_HOST}" "${DB_PORT}" "${DB_NAME}" "${DB_USER}" "${DB_PASSWORD}"
        run_migrations_for_db "${TEST_DB_HOST}" "${TEST_DB_PORT}" "${TEST_DB_NAME}" "${TEST_DB_USER}" "${TEST_DB_PASSWORD}"
        ;;
    *)
        echo "Kullanım: bash $0 [all|dev|test]" >&2
        exit 1
        ;;
esac

echo "=== Tüm migration işlemleri tamamlandı ==="
