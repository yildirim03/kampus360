#!/usr/bin/env bash
# Kampüs360 — Yerel PostgreSQL 16 + PostGIS 3.4 Güvenli Kurulum Betiği
# Kullanım (WSL Ubuntu): sudo bash /home/batuhan/kampus360/scripts/setup_postgres.sh
#
# Güvenlik ilkeleri:
#   1. Üç ayrı en az yetkili rol (NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION):
#      - kampus360_app      : yalnızca `kampus360` veritabanına erişir
#      - kampus360_test_app : yalnızca `kampus360_test` veritabanına erişir (asıl DB'ye erişemez)
#      - kampus360_geoserver: yalnızca `kampus360` veritabanına salt okunur erişir (test DB'ye erişemez)
#   2. Her rol için ayrı kriptografik rastgele parola üretilir; parolalar CLI argümanlarına
#      veya ekrana yazılmaz, oturum loglaması kapatılarak yalnızca stdin üzerinden iletilir.
#   3. `.env` sembolik bağlantı kontrolünden geçer, ilk andan itibaren umask 077 / chmod 600 ile
#      oluşturulur ve mevcut `.env` dosyasının izin/sahipliği doğrulanır.
#   4. PostgreSQL `listen_addresses` yerel dışı bir arayüz içeriyorsa yapılandırmayı değiştirmeden
#      işlemi durdurur ve raporlar.

set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
    echo "HATA: Bu betik PostgreSQL sistem yöneticisi işlemleri için 'sudo' ile çalıştırılmalıdır." >&2
    echo "Örnek: sudo bash $0" >&2
    exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
ENV_FILE="${PROJECT_ROOT}/.env"
OWNER_USER="${SUDO_USER:-$(stat -c '%U' "${PROJECT_ROOT}")}"
OWNER_GROUP="$(id -gn "${OWNER_USER}")"

sql_escape_literal() {
    # Tek tırnakları SQL literal kaçışına çevirir; çıktı yalnızca stdin'de kullanılır
    printf "%s" "${1//\'/\'\'}"
}

read_env_value() {
    local key="$1"
    local file="$2"
    grep -E "^${key}=" "${file}" | head -n 1 | cut -d '=' -f 2- || true
}

if ! pg_isready -h 127.0.0.1 -p 5432 >/dev/null 2>&1; then
    echo "HATA: PostgreSQL 127.0.0.1:5432 üzerinde yanıt vermiyor." >&2
    exit 1
fi

echo "[1/5] PostgreSQL dinleme adresi güvenlik kontrolü yapılıyor..."
LISTEN_ADDR="$(cd /tmp && sudo -u postgres psql -tAc 'SHOW listen_addresses;')"
echo "      listen_addresses = '${LISTEN_ADDR}'"

# Yalnızca yerel dinleme adreslerine izin ver (otomatik değişiklik yapılmaz)
IFS=',' read -r -a LISTEN_ITEMS <<< "${LISTEN_ADDR}"
for raw_item in "${LISTEN_ITEMS[@]}"; do
    item="$(echo "${raw_item}" | xargs)"
    case "${item}" in
        ""|"localhost"|"127.0.0.1"|"::1")
            ;;
        *)
            echo "HATA: PostgreSQL dış ağ arayüzünde dinleyecek şekilde yapılandırılmış: '${LISTEN_ADDR}'." >&2
            echo "      Güvenlik kuralı gereği sunucu yapılandırması otomatik değiştirilmedi ve işlem durduruldu." >&2
            echo "      Lütfen postgresql.conf dosyasındaki listen_addresses değerini yalnızca 'localhost' veya '127.0.0.1' olacak şekilde manuel doğrulayın." >&2
            exit 1
            ;;
    esac
done

echo "[2/5] .env dosyası güvenlik, sembolik bağlantı ve izin kontrolleri yapılıyor..."
if [[ -L "${PROJECT_ROOT}" ]]; then
    echo "HATA: Proje kök dizini bir sembolik bağlantı olamaz: ${PROJECT_ROOT}" >&2
    exit 1
fi

if [[ -L "${ENV_FILE}" ]]; then
    echo "HATA: ${ENV_FILE} bir sembolik bağlantıdır; güvenlik nedeniyle işlem durduruldu." >&2
    exit 1
fi

if [[ -e "${ENV_FILE}" ]]; then
    if [[ ! -f "${ENV_FILE}" ]]; then
        echo "HATA: ${ENV_FILE} normal bir dosya değil; işlem durduruldu." >&2
        exit 1
    fi

    ENV_PERMS="$(stat -c '%a' "${ENV_FILE}")"
    ENV_OWNER="$(stat -c '%U' "${ENV_FILE}")"

    if [[ "${ENV_OWNER}" != "${OWNER_USER}" && "${ENV_OWNER}" != "root" ]]; then
        echo "HATA: Mevcut .env dosyasının sahibi beklenmeyen kullanıcı ('${ENV_OWNER}', beklenen: '${OWNER_USER}')." >&2
        exit 1
    fi

    if [[ "${ENV_PERMS}" != "600" ]]; then
        echo "HATA: Mevcut .env dosyasının izinleri güvensiz (${ENV_PERMS}). Beklenen: 600." >&2
        echo "      Lütfen önce 'chmod 600 ${ENV_FILE}' çalıştırıp doğruladıktan sonra tekrar deneyin." >&2
        exit 1
    fi

    echo "      Mevcut .env doğrulandı (sahiplik: ${ENV_OWNER}, izin: ${ENV_PERMS})."
    APP_DB_PASS="$(read_env_value DB_PASSWORD "${ENV_FILE}")"
    TEST_DB_PASS="$(read_env_value TEST_DB_PASSWORD "${ENV_FILE}")"
    GEOSERVER_DB_PASS="$(read_env_value GEOSERVER_DB_PASSWORD "${ENV_FILE}")"

    if [[ -z "${APP_DB_PASS}" || -z "${TEST_DB_PASS}" || -z "${GEOSERVER_DB_PASS}" ]]; then
        echo "HATA: Mevcut .env içinde DB_PASSWORD, TEST_DB_PASSWORD veya GEOSERVER_DB_PASSWORD eksik." >&2
        exit 1
    fi

    if [[ "${APP_DB_PASS}" == "${TEST_DB_PASS}" || "${APP_DB_PASS}" == "${GEOSERVER_DB_PASS}" || "${TEST_DB_PASS}" == "${GEOSERVER_DB_PASS}" ]]; then
        echo "HATA: Uygulama, test ve GeoServer veritabanı parolaları birbirinden farklı olmalıdır." >&2
        exit 1
    fi
else
    echo "      .env bulunamadı; ilk andan itibaren umask 077 / chmod 600 ile oluşturuluyor..."
    SECRET_KEY_VAL="$(openssl rand -hex 32)"
    APP_DB_PASS="$(openssl rand -hex 24)"
    TEST_DB_PASS="$(openssl rand -hex 24)"
    GEOSERVER_DB_PASS="$(openssl rand -hex 24)"

    (
        umask 077
        install -m 600 -o "${OWNER_USER}" -g "${OWNER_GROUP}" /dev/null "${ENV_FILE}"
        cat > "${ENV_FILE}" <<EOF
# Kampüs360 — Yerel Ortam Yapılandırması (Git'e eklenmez)
FLASK_ENV=development
APP_HOST=127.0.0.1
APP_PORT=5000
SECRET_KEY=${SECRET_KEY_VAL}
DEFAULT_CAMPUS_CODE=sau_esentepe

# --- Proje Veritabanı (Yalnızca kampus360) ---
DB_HOST=127.0.0.1
DB_PORT=5432
DB_NAME=kampus360
DB_USER=kampus360_app
DB_PASSWORD=${APP_DB_PASS}

# --- Test Veritabanı (Yalnızca kampus360_test, ayrı kullanıcı ve parola) ---
TEST_DB_HOST=127.0.0.1
TEST_DB_PORT=5432
TEST_DB_NAME=kampus360_test
TEST_DB_USER=kampus360_test_app
TEST_DB_PASSWORD=${TEST_DB_PASS}

# --- GeoServer (Yalnızca kampus360, salt okunur) ---
GEOSERVER_BASE_URL=http://127.0.0.1:8080/geoserver
GEOSERVER_WORKSPACE=kampus360
GEOSERVER_DB_USER=kampus360_geoserver
GEOSERVER_DB_PASSWORD=${GEOSERVER_DB_PASS}

# --- Fotoğraf Yükleme Sınırları ---
UPLOAD_DIR=uploads/issues
MAX_UPLOAD_MB=5
EOF
    )

    chmod 600 "${ENV_FILE}"
    chown "${OWNER_USER}:${OWNER_GROUP}" "${ENV_FILE}"

    CREATED_PERMS="$(stat -c '%a' "${ENV_FILE}")"
    CREATED_OWNER="$(stat -c '%U' "${ENV_FILE}")"
    if [[ "${CREATED_PERMS}" != "600" || "${CREATED_OWNER}" != "${OWNER_USER}" ]]; then
        echo "HATA: .env izin/sahiplik doğrulaması başarısız (${CREATED_OWNER}:${CREATED_PERMS})." >&2
        exit 1
    fi
    echo "      .env güvenle oluşturuldu (sahiplik: ${CREATED_OWNER}, izin: ${CREATED_PERMS})."
fi

echo "[3/5] En az yetkili roller oluşturuluyor / güncelleniyor (şifreler yalnızca stdin ile)..."
APP_PW_ESC="$(sql_escape_literal "${APP_DB_PASS}")"
TEST_PW_ESC="$(sql_escape_literal "${TEST_DB_PASS}")"
GS_PW_ESC="$(sql_escape_literal "${GEOSERVER_DB_PASS}")"

(
    cd /tmp
    sudo -u postgres psql -q -v ON_ERROR_STOP=1 <<SQL
SET log_statement = 'none';

DO \$role_setup\$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'kampus360_app') THEN
        EXECUTE format(
            'CREATE ROLE kampus360_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD %L',
            '${APP_PW_ESC}'
        );
    ELSE
        EXECUTE format(
            'ALTER ROLE kampus360_app WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD %L',
            '${APP_PW_ESC}'
        );
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'kampus360_test_app') THEN
        EXECUTE format(
            'CREATE ROLE kampus360_test_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD %L',
            '${TEST_PW_ESC}'
        );
    ELSE
        EXECUTE format(
            'ALTER ROLE kampus360_test_app WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD %L',
            '${TEST_PW_ESC}'
        );
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'kampus360_geoserver') THEN
        EXECUTE format(
            'CREATE ROLE kampus360_geoserver LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD %L',
            '${GS_PW_ESC}'
        );
    ELSE
        EXECUTE format(
            'ALTER ROLE kampus360_geoserver WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD %L',
            '${GS_PW_ESC}'
        );
    END IF;
END
\$role_setup\$;
SQL
)

unset APP_DB_PASS TEST_DB_PASS GEOSERVER_DB_PASS APP_PW_ESC TEST_PW_ESC GS_PW_ESC SECRET_KEY_VAL

echo "[4/5] kampus360 ve kampus360_test veritabanları oluşturuluyor..."
for DB_TARGET in kampus360 kampus360_test; do
    DB_EXISTS="$(cd /tmp && sudo -u postgres psql -tAc "SELECT 1 FROM pg_database WHERE datname = '${DB_TARGET}';")"
    if [[ "${DB_EXISTS}" != "1" ]]; then
        (cd /tmp && sudo -u postgres createdb -E UTF8 -O postgres "${DB_TARGET}")
        echo "      Veritabanı oluşturuldu: ${DB_TARGET}"
    else
        echo "      Veritabanı zaten mevcut: ${DB_TARGET}"
    fi
done

echo "[5/5] PostGIS eklentisi ve katı veritabanı erişim izolasyonu ayarlanıyor..."
(
    cd /tmp
    sudo -u postgres psql -q -v ON_ERROR_STOP=1 -d kampus360 <<'SQL'
CREATE EXTENSION IF NOT EXISTS postgis;

-- Proje veritabanı: yalnızca kampus360_app ve salt okunur kampus360_geoserver erişebilir
REVOKE ALL ON DATABASE kampus360 FROM PUBLIC;
REVOKE ALL ON DATABASE kampus360 FROM kampus360_test_app;
GRANT CONNECT ON DATABASE kampus360 TO kampus360_app;
GRANT CONNECT ON DATABASE kampus360 TO kampus360_geoserver;

REVOKE ALL ON SCHEMA public FROM PUBLIC;
REVOKE ALL ON SCHEMA public FROM kampus360_test_app;
GRANT USAGE, CREATE ON SCHEMA public TO kampus360_app;
GRANT USAGE ON SCHEMA public TO kampus360_geoserver;
SQL
)
POSTGIS_PROD="$(cd /tmp && sudo -u postgres psql -tAc 'SELECT PostGIS_Version();' -d kampus360)"
echo "      kampus360      -> PostGIS: ${POSTGIS_PROD} (erişim: kampus360_app, kampus360_geoserver)"

(
    cd /tmp
    sudo -u postgres psql -q -v ON_ERROR_STOP=1 -d kampus360_test <<'SQL'
CREATE EXTENSION IF NOT EXISTS postgis;

-- Test veritabanı: yalnızca kampus360_test_app erişebilir (uygulama ve GeoServer erişemez)
REVOKE ALL ON DATABASE kampus360_test FROM PUBLIC;
REVOKE ALL ON DATABASE kampus360_test FROM kampus360_app;
REVOKE ALL ON DATABASE kampus360_test FROM kampus360_geoserver;
GRANT CONNECT ON DATABASE kampus360_test TO kampus360_test_app;

REVOKE ALL ON SCHEMA public FROM PUBLIC;
REVOKE ALL ON SCHEMA public FROM kampus360_app;
REVOKE ALL ON SCHEMA public FROM kampus360_geoserver;
GRANT USAGE, CREATE ON SCHEMA public TO kampus360_test_app;
SQL
)
POSTGIS_TEST="$(cd /tmp && sudo -u postgres psql -tAc 'SELECT PostGIS_Version();' -d kampus360_test)"
echo "      kampus360_test -> PostGIS: ${POSTGIS_TEST} (erişim: yalnızca kampus360_test_app)"

echo "[Tamam] PostgreSQL + PostGIS güvenli kurulumu tamamlandı."
