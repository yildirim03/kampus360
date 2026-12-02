-- Kampüs360 — 001_initial_schema.sql
-- Çoklu kampüs uyumlu, yalın PostgreSQL 16 + PostGIS 3.4 temel şeması.
-- Not: PostGIS eklentisi kurulum aşamasında veritabanı yöneticisi tarafından etkinleştirilmiş olmalıdır.

CREATE TABLE IF NOT EXISTS schema_migrations (
    version VARCHAR(64) PRIMARY KEY,
    description TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- 1. Kampüsler (İlk sürümde yalnızca SAÜ Esentepe Kampüsü aktiftir; ileride yeni kampüs eklenebilir.)
CREATE TABLE IF NOT EXISTS campuses (
    id SERIAL PRIMARY KEY,
    code VARCHAR(50) NOT NULL UNIQUE,
    name VARCHAR(150) NOT NULL,
    university_name VARCHAR(150) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    default_zoom SMALLINT NOT NULL DEFAULT 16 CHECK (default_zoom BETWEEN 1 AND 22),
    center_geom geometry(Point, 4326),
    boundary_geom geometry(MultiPolygon, 4326),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_campuses_boundary_geom
    ON campuses USING GIST (boundary_geom);

DROP TRIGGER IF EXISTS trg_campuses_updated_at ON campuses;
CREATE TRIGGER trg_campuses_updated_at
    BEFORE UPDATE ON campuses
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- Pilot kampüs başlangıç kaydı (geometriler Aşama 3'te QGIS/OSM doğrulaması sonrası yüklenecektir)
INSERT INTO campuses (code, name, university_name, is_active, default_zoom)
VALUES ('sau_esentepe', 'Esentepe Kampüsü', 'Sakarya Üniversitesi', TRUE, 16)
ON CONFLICT (code) DO NOTHING;

-- 2. Kampüs Binaları
CREATE TABLE IF NOT EXISTS campus_buildings (
    id SERIAL PRIMARY KEY,
    campus_id INTEGER NOT NULL REFERENCES campuses(id) ON DELETE RESTRICT,
    osm_id BIGINT,
    name VARCHAR(200),
    building_type VARCHAR(80),
    geom geometry(MultiPolygon, 4326) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_campus_buildings_geom
    ON campus_buildings USING GIST (geom);

CREATE INDEX IF NOT EXISTS idx_campus_buildings_campus_id
    ON campus_buildings (campus_id);

CREATE UNIQUE INDEX IF NOT EXISTS uq_campus_buildings_campus_osm
    ON campus_buildings (campus_id, osm_id)
    WHERE osm_id IS NOT NULL;

-- 3. Kampüs Yolları
CREATE TABLE IF NOT EXISTS campus_roads (
    id SERIAL PRIMARY KEY,
    campus_id INTEGER NOT NULL REFERENCES campuses(id) ON DELETE RESTRICT,
    osm_id BIGINT,
    name VARCHAR(200),
    highway_type VARCHAR(80),
    geom geometry(MultiLineString, 4326) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_campus_roads_geom
    ON campus_roads USING GIST (geom);

CREATE INDEX IF NOT EXISTS idx_campus_roads_campus_id
    ON campus_roads (campus_id);

CREATE UNIQUE INDEX IF NOT EXISTS uq_campus_roads_campus_osm
    ON campus_roads (campus_id, osm_id)
    WHERE osm_id IS NOT NULL;

-- 4. Kullanıcılar (Kişisel veri ve parola özeti içerir — GeoServer'a kesinlikle açılmaz)
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    campus_id INTEGER NOT NULL REFERENCES campuses(id) ON DELETE RESTRICT,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'student' CHECK (role IN ('student', 'admin')),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_users_campus_role
    ON users (campus_id, role);

DROP TRIGGER IF EXISTS trg_users_updated_at ON users;
CREATE TRIGGER trg_users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- 5. Sorun Kategorileri
CREATE TABLE IF NOT EXISTS issue_categories (
    id SERIAL PRIMARY KEY,
    code VARCHAR(50) NOT NULL UNIQUE,
    name VARCHAR(100) NOT NULL,
    description TEXT,
    priority_weight SMALLINT NOT NULL DEFAULT 3 CHECK (priority_weight BETWEEN 1 AND 5),
    color_hex CHAR(7) NOT NULL DEFAULT '#2563EB' CHECK (color_hex ~ '^#[0-9A-Fa-f]{6}$'),
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

INSERT INTO issue_categories (code, name, description, priority_weight, color_hex)
VALUES
    ('sidewalk_road', 'Kaldırım ve Yol', 'Bozuk kaldırım, çukur, kaygan zemin veya yol engelleri', 4, '#EA580C'),
    ('lighting', 'Aydınlatma', 'Çalışmayan sokak/yaya yolu lambaları veya karanlık noktalar', 5, '#EAB308'),
    ('internet_wifi', 'İnternet / Wi-Fi', 'Kablosuz ağ erişim kesintisi veya zayıf kapsama', 3, '#2563EB'),
    ('accessibility', 'Erişilebilirlik', 'Rampa, asansör, hissedilebilir yüzey veya engelsiz erişim sorunları', 5, '#9333EA'),
    ('cleanliness_env', 'Temizlik ve Çevre', 'Atık birikimi, taşan çöp kutusu veya çevre bakımı sorunları', 3, '#16A34A'),
    ('building_infra', 'Bina ve Altyapı', 'Su sızıntısı, kapı/pencere arızası, ısıtma veya yapısal bakım ihtiyacı', 4, '#DC2626'),
    ('other', 'Diğer', 'Diğer fiziksel kampüs sorunları', 2, '#64748B')
ON CONFLICT (code) DO NOTHING;

-- 6. Sorun Bildirimleri
CREATE TABLE IF NOT EXISTS issues (
    id SERIAL PRIMARY KEY,
    campus_id INTEGER NOT NULL REFERENCES campuses(id) ON DELETE RESTRICT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    category_id INTEGER NOT NULL REFERENCES issue_categories(id) ON DELETE RESTRICT,
    building_id INTEGER REFERENCES campus_buildings(id) ON DELETE SET NULL,
    title VARCHAR(160) NOT NULL,
    description TEXT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'open'
        CHECK (status IN ('open', 'in_review', 'planned', 'resolved', 'rejected')),
    photo_path VARCHAR(255),
    is_synthetic BOOLEAN NOT NULL DEFAULT FALSE,
    geom geometry(Point, 4326) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_issues_geom
    ON issues USING GIST (geom);

CREATE INDEX IF NOT EXISTS idx_issues_campus_status
    ON issues (campus_id, status);

CREATE INDEX IF NOT EXISTS idx_issues_category_id
    ON issues (category_id);

CREATE INDEX IF NOT EXISTS idx_issues_building_id
    ON issues (building_id);

CREATE INDEX IF NOT EXISTS idx_issues_user_id
    ON issues (user_id);

CREATE INDEX IF NOT EXISTS idx_issues_created_at
    ON issues (created_at DESC);

DROP TRIGGER IF EXISTS trg_issues_updated_at ON issues;
CREATE TRIGGER trg_issues_updated_at
    BEFORE UPDATE ON issues
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- 7. Bildirim Destekleri (Kullanıcı başına bildirimde en fazla 1 destek)
CREATE TABLE IF NOT EXISTS issue_supports (
    id SERIAL PRIMARY KEY,
    issue_id INTEGER NOT NULL REFERENCES issues(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_issue_supports_issue_user UNIQUE (issue_id, user_id)
);

CREATE INDEX IF NOT EXISTS idx_issue_supports_issue_id
    ON issue_supports (issue_id);

-- 8. Bildirim Durum Geçmişi
CREATE TABLE IF NOT EXISTS issue_status_history (
    id SERIAL PRIMARY KEY,
    issue_id INTEGER NOT NULL REFERENCES issues(id) ON DELETE CASCADE,
    old_status VARCHAR(20)
        CHECK (old_status IS NULL OR old_status IN ('open', 'in_review', 'planned', 'resolved', 'rejected')),
    new_status VARCHAR(20) NOT NULL
        CHECK (new_status IN ('open', 'in_review', 'planned', 'resolved', 'rejected')),
    changed_by INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    note TEXT,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_issue_status_history_issue_time
    ON issue_status_history (issue_id, changed_at DESC);
