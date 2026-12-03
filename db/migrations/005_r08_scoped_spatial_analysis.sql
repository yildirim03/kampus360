-- Kampüs360 — 005_r08_scoped_spatial_analysis.sql
-- Aşama 6.5.1 (R-08 Çözümü): Sentetik veri kapsamı (p_include_synthetic) parametreli
-- PostGIS mekânsal analiz fonksiyonları ve varsayılan gerçek veri kapsamlı SQL VIEW'lar.
--
-- Tasarım ve Güvenlik İlkeleri:
--   1. p_include_synthetic = FALSE (varsayılan): Yalnızca is_synthetic = FALSE kayıtları.
--   2. p_include_synthetic = TRUE: Gerçek + sentetik kayıtlar birlikte.
--   3. Kapsam filtresi TÜM toplulaştırma, komşuluk sayımı (nearby_open_count, cluster_size),
--      baskın kategori ve yoğunluk ızgarası hesaplamalarından ÖNCE uygulanır.
--   4. 100 m x 100 m yoğunluk ızgarasında kenar/köşe üzerindeki noktaların birden fazla
--      hücrede sayılmasını önlemek için EPSG:32636 uzayında deterministik tek-hücre ataması
--      (DISTINCT ON (issue_id) + yarı-açık [i*100, (i+1)*100) önceliği) uygulanır.
--   5. Mevcut dört analiz VIEW'ının adları, sütunları, veri tipleri ve geometri SRID'leri
--      (EPSG:4326) birebir korunur; varsayılan olarak gerçek veri kapsamını (FALSE) döndürür.
--   6. Yeni fonksiyonlar için PUBLIC ve kampus360_geoserver EXECUTE yetkisi kaldırılır;
--      GeoServer rolü yalnızca izinli VIEW'lardan salt okunur SELECT yapabilir.

-- ============================================================================
-- 1. Bina Bazlı Sorun İstatistikleri Fonksiyonu ve VIEW'ı
-- ============================================================================
CREATE OR REPLACE FUNCTION fn_building_issue_stats(
    p_include_synthetic BOOLEAN DEFAULT FALSE
)
RETURNS TABLE (
    building_id INTEGER,
    campus_id INTEGER,
    campus_code VARCHAR(50),
    building_name VARCHAR(200),
    building_type VARCHAR(80),
    total_issue_count INTEGER,
    open_issue_count INTEGER,
    resolved_issue_count INTEGER,
    total_support_count INTEGER,
    dominant_category_code VARCHAR(50),
    geom geometry(MultiPolygon, 4326)
)
LANGUAGE sql
STABLE
AS $$
    WITH scoped_issues AS (
        SELECT
            i.id,
            i.building_id,
            i.category_id,
            i.status
        FROM issues i
        WHERE i.building_id IS NOT NULL
          AND (COALESCE(p_include_synthetic, FALSE) OR i.is_synthetic = FALSE)
    ),
    support_counts AS (
        SELECT
            s.issue_id,
            COUNT(*)::INTEGER AS support_count
        FROM issue_supports s
        JOIN scoped_issues si ON si.id = s.issue_id
        GROUP BY s.issue_id
    ),
    dominant_categories AS (
        SELECT DISTINCT ON (si.building_id)
            si.building_id,
            cat.code AS dominant_category_code
        FROM scoped_issues si
        JOIN issue_categories cat ON cat.id = si.category_id
        GROUP BY si.building_id, cat.code
        ORDER BY si.building_id ASC, COUNT(*) DESC, cat.code ASC
    )
    SELECT
        b.id AS building_id,
        b.campus_id,
        c.code AS campus_code,
        b.name AS building_name,
        b.building_type,
        COUNT(si.id)::INTEGER AS total_issue_count,
        COUNT(si.id) FILTER (
            WHERE si.status IN ('open', 'in_review', 'planned')
        )::INTEGER AS open_issue_count,
        COUNT(si.id) FILTER (WHERE si.status = 'resolved')::INTEGER AS resolved_issue_count,
        COALESCE(SUM(sc.support_count), 0)::INTEGER AS total_support_count,
        dc.dominant_category_code,
        b.geom::geometry(MultiPolygon, 4326) AS geom
    FROM campus_buildings b
    JOIN campuses c ON c.id = b.campus_id
    LEFT JOIN scoped_issues si ON si.building_id = b.id
    LEFT JOIN support_counts sc ON sc.issue_id = si.id
    LEFT JOIN dominant_categories dc ON dc.building_id = b.id
    GROUP BY
        b.id,
        b.campus_id,
        c.code,
        b.name,
        b.building_type,
        dc.dominant_category_code,
        b.geom;
$$;

-- NOT: PostgreSQL, VIEW içindeki fonksiyon EXECUTE iznini çağıran rol adına denetler.
-- GeoServer rolüne (kampus360_geoserver) fonksiyon çalıştırma yetkisi vermemek için
-- VIEW'lar doğrudan saf SQL (is_synthetic = FALSE kapsamı) ile tanımlanır; fn_*(FALSE)
-- ile birebir aynı mantığı üretir ve otomatik testlerle eşitliği doğrulanır.
CREATE OR REPLACE VIEW vw_building_issue_stats AS
WITH scoped_issues AS (
    SELECT
        i.id,
        i.building_id,
        i.category_id,
        i.status
    FROM issues i
    WHERE i.building_id IS NOT NULL
      AND i.is_synthetic = FALSE
),
support_counts AS (
    SELECT
        s.issue_id,
        COUNT(*)::INTEGER AS support_count
    FROM issue_supports s
    JOIN scoped_issues si ON si.id = s.issue_id
    GROUP BY s.issue_id
),
dominant_categories AS (
    SELECT DISTINCT ON (si.building_id)
        si.building_id,
        cat.code AS dominant_category_code
    FROM scoped_issues si
    JOIN issue_categories cat ON cat.id = si.category_id
    GROUP BY si.building_id, cat.code
    ORDER BY si.building_id ASC, COUNT(*) DESC, cat.code ASC
)
SELECT
    b.id AS building_id,
    b.campus_id,
    c.code::VARCHAR(50) AS campus_code,
    b.name::VARCHAR(200) AS building_name,
    b.building_type::VARCHAR(80) AS building_type,
    COUNT(si.id)::INTEGER AS total_issue_count,
    COUNT(si.id) FILTER (
        WHERE si.status IN ('open', 'in_review', 'planned')
    )::INTEGER AS open_issue_count,
    COUNT(si.id) FILTER (WHERE si.status = 'resolved')::INTEGER AS resolved_issue_count,
    COALESCE(SUM(sc.support_count), 0)::INTEGER AS total_support_count,
    dc.dominant_category_code::VARCHAR(50) AS dominant_category_code,
    b.geom::geometry(MultiPolygon, 4326) AS geom
FROM campus_buildings b
JOIN campuses c ON c.id = b.campus_id
LEFT JOIN scoped_issues si ON si.building_id = b.id
LEFT JOIN support_counts sc ON sc.issue_id = si.id
LEFT JOIN dominant_categories dc ON dc.building_id = b.id
GROUP BY
    b.id,
    b.campus_id,
    c.code,
    b.name,
    b.building_type,
    dc.dominant_category_code,
    b.geom;

-- ============================================================================
-- 2. 100 m x 100 m Metrik Sorun Yoğunluk Izgarası Fonksiyonu ve VIEW'ı
--    (EPSG:32636 üzerinde kırpılmış hücreler + deterministik tek-hücre ataması)
-- ============================================================================
CREATE OR REPLACE FUNCTION fn_issue_density_grid(
    p_include_synthetic BOOLEAN DEFAULT FALSE
)
RETURNS TABLE (
    cell_id TEXT,
    campus_id INTEGER,
    campus_code VARCHAR(50),
    total_issue_count INTEGER,
    open_issue_count INTEGER,
    density_level TEXT,
    geom geometry(MultiPolygon, 4326)
)
LANGUAGE sql
STABLE
AS $$
    WITH grid_raw AS (
        SELECT
            c.id AS campus_id,
            c.code AS campus_code,
            g.i AS grid_i,
            g.j AS grid_j,
            (c.code || '_' || g.i::text || '_' || g.j::text) AS cell_id,
            ST_Multi(
                ST_CollectionExtract(
                    ST_Intersection(g.geom, ST_Transform(c.boundary_geom, 32636)),
                    3
                )
            ) AS geom_32636
        FROM campuses c
        CROSS JOIN LATERAL ST_SquareGrid(
            100.0,
            ST_Transform(c.boundary_geom, 32636)
        ) AS g
        WHERE c.is_active = TRUE
          AND c.boundary_geom IS NOT NULL
          AND ST_Intersects(g.geom, ST_Transform(c.boundary_geom, 32636))
    ),
    grid_cells AS (
        SELECT
            gr.campus_id,
            gr.campus_code,
            gr.grid_i,
            gr.grid_j,
            gr.cell_id,
            gr.geom_32636,
            ST_Multi(
                ST_CollectionExtract(ST_Transform(gr.geom_32636, 4326), 3)
            )::geometry(MultiPolygon, 4326) AS geom
        FROM grid_raw gr
        WHERE NOT ST_IsEmpty(gr.geom_32636)
    ),
    scoped_issues AS (
        SELECT
            i.id AS issue_id,
            i.campus_id,
            i.status,
            ST_Transform(i.geom, 32636) AS geom_32636
        FROM issues i
        WHERE COALESCE(p_include_synthetic, FALSE) OR i.is_synthetic = FALSE
    ),
    assigned_issues AS (
        -- Kenar veya köşeye tam denk gelen bildirimler DISTINCT ON ile deterministik olarak
        -- yalnızca bir hücreye atanır: önce [i*100, (i+1)*100) x [j*100, (j+1)*100) yarı-açık
        -- hücresi tercih edilir; kampüs sınırında kırpılmışsa en küçük (grid_i, grid_j, cell_id).
        SELECT DISTINCT ON (si.issue_id)
            si.issue_id,
            si.status,
            gc.cell_id
        FROM scoped_issues si
        JOIN grid_cells gc
          ON gc.campus_id = si.campus_id
         AND ST_Intersects(gc.geom_32636, si.geom_32636)
        ORDER BY
            si.issue_id,
            CASE
                WHEN gc.grid_i = FLOOR(ST_X(si.geom_32636) / 100.0)::INTEGER
                 AND gc.grid_j = FLOOR(ST_Y(si.geom_32636) / 100.0)::INTEGER
                THEN 0
                ELSE 1
            END ASC,
            gc.grid_i ASC,
            gc.grid_j ASC,
            gc.cell_id ASC
    ),
    counted AS (
        SELECT
            gc.cell_id,
            gc.campus_id,
            gc.campus_code,
            COUNT(ai.issue_id)::INTEGER AS total_issue_count,
            COUNT(ai.issue_id) FILTER (
                WHERE ai.status IN ('open', 'in_review', 'planned')
            )::INTEGER AS open_issue_count,
            gc.geom
        FROM grid_cells gc
        LEFT JOIN assigned_issues ai ON ai.cell_id = gc.cell_id
        WHERE NOT ST_IsEmpty(gc.geom)
        GROUP BY gc.cell_id, gc.campus_id, gc.campus_code, gc.geom
    )
    SELECT
        cell_id,
        campus_id,
        campus_code,
        total_issue_count,
        open_issue_count,
        CASE
            WHEN open_issue_count >= 4 THEN 'high'
            WHEN open_issue_count >= 2 THEN 'medium'
            WHEN open_issue_count = 1 THEN 'low'
            ELSE 'none'
        END AS density_level,
        geom
    FROM counted;
$$;

CREATE OR REPLACE VIEW vw_issue_density_grid AS
WITH grid_raw AS (
    SELECT
        c.id AS campus_id,
        c.code AS campus_code,
        g.i AS grid_i,
        g.j AS grid_j,
        (c.code || '_' || g.i::text || '_' || g.j::text) AS cell_id,
        ST_Multi(
            ST_CollectionExtract(
                ST_Intersection(g.geom, ST_Transform(c.boundary_geom, 32636)),
                3
            )
        ) AS geom_32636
    FROM campuses c
    CROSS JOIN LATERAL ST_SquareGrid(
        100.0,
        ST_Transform(c.boundary_geom, 32636)
    ) AS g
    WHERE c.is_active = TRUE
      AND c.boundary_geom IS NOT NULL
      AND ST_Intersects(g.geom, ST_Transform(c.boundary_geom, 32636))
),
grid_cells AS (
    SELECT
        gr.campus_id,
        gr.campus_code,
        gr.grid_i,
        gr.grid_j,
        gr.cell_id,
        gr.geom_32636,
        ST_Multi(
            ST_CollectionExtract(ST_Transform(gr.geom_32636, 4326), 3)
        )::geometry(MultiPolygon, 4326) AS geom
    FROM grid_raw gr
    WHERE NOT ST_IsEmpty(gr.geom_32636)
),
scoped_issues AS (
    SELECT
        i.id AS issue_id,
        i.campus_id,
        i.status,
        ST_Transform(i.geom, 32636) AS geom_32636
    FROM issues i
    WHERE i.is_synthetic = FALSE
),
assigned_issues AS (
    SELECT DISTINCT ON (si.issue_id)
        si.issue_id,
        si.status,
        gc.cell_id
    FROM scoped_issues si
    JOIN grid_cells gc
      ON gc.campus_id = si.campus_id
     AND ST_Intersects(gc.geom_32636, si.geom_32636)
    ORDER BY
        si.issue_id,
        CASE
            WHEN gc.grid_i = FLOOR(ST_X(si.geom_32636) / 100.0)::INTEGER
             AND gc.grid_j = FLOOR(ST_Y(si.geom_32636) / 100.0)::INTEGER
            THEN 0
            ELSE 1
        END ASC,
        gc.grid_i ASC,
        gc.grid_j ASC,
        gc.cell_id ASC
),
counted AS (
    SELECT
        gc.cell_id,
        gc.campus_id,
        gc.campus_code,
        COUNT(ai.issue_id)::INTEGER AS total_issue_count,
        COUNT(ai.issue_id) FILTER (
            WHERE ai.status IN ('open', 'in_review', 'planned')
        )::INTEGER AS open_issue_count,
        gc.geom
    FROM grid_cells gc
    LEFT JOIN assigned_issues ai ON ai.cell_id = gc.cell_id
    WHERE NOT ST_IsEmpty(gc.geom)
    GROUP BY gc.cell_id, gc.campus_id, gc.campus_code, gc.geom
)
SELECT
    cell_id,
    campus_id,
    campus_code::VARCHAR(50) AS campus_code,
    total_issue_count,
    open_issue_count,
    CASE
        WHEN open_issue_count >= 4 THEN 'high'
        WHEN open_issue_count >= 2 THEN 'medium'
        WHEN open_issue_count = 1 THEN 'low'
        ELSE 'none'
    END AS density_level,
    geom::geometry(MultiPolygon, 4326) AS geom
FROM counted;

-- ============================================================================
-- 3. Açıklanabilir Bakım Önceliği Skoru Fonksiyonu ve VIEW'ı
--    NOT: Mevcut ağırlıklandırma formülü ve eşikler (110 / 65) aynen korunur.
--    Çözülen (resolved) ve reddedilen (rejected) kayıtlar hariç tutulur.
--    nearby_open_count yalnızca aynı veri kapsamındaki, aynı kampüs ve aynı
--    kategorideki diğer aktif bildirimleri (kendisi hariç, <= 30 m geography) sayar.
-- ============================================================================
CREATE OR REPLACE FUNCTION fn_issue_priority(
    p_include_synthetic BOOLEAN DEFAULT FALSE
)
RETURNS TABLE (
    issue_id INTEGER,
    campus_id INTEGER,
    campus_code VARCHAR(50),
    category_code VARCHAR(50),
    category_name VARCHAR(100),
    building_id INTEGER,
    building_name VARCHAR(200),
    status VARCHAR(20),
    support_count INTEGER,
    nearby_open_count INTEGER,
    open_days NUMERIC,
    category_score NUMERIC,
    support_score NUMERIC,
    nearby_repeat_score NUMERIC,
    age_score NUMERIC,
    priority_score NUMERIC,
    priority_level TEXT,
    is_synthetic BOOLEAN,
    created_at TIMESTAMPTZ,
    geom geometry(Point, 4326)
)
LANGUAGE sql
STABLE
AS $$
    WITH scoped_active AS (
        SELECT
            v.issue_id,
            v.campus_id,
            v.campus_code,
            v.category_code,
            v.category_name,
            v.priority_weight,
            v.building_id,
            v.building_name,
            v.status,
            v.support_count,
            v.open_days,
            v.is_synthetic,
            v.created_at,
            v.geom
        FROM vw_issues_public v
        WHERE v.status IN ('open', 'in_review', 'planned')
          AND (COALESCE(p_include_synthetic, FALSE) OR v.is_synthetic = FALSE)
    ),
    base AS (
        SELECT
            sa.*,
            (
                SELECT COUNT(*)::INTEGER
                FROM scoped_active other
                WHERE other.issue_id <> sa.issue_id
                  AND other.campus_id = sa.campus_id
                  AND other.category_code = sa.category_code
                  AND ST_DWithin(other.geom::geography, sa.geom::geography, 30.0)
            ) AS nearby_open_count
        FROM scoped_active sa
    ),
    scored AS (
        SELECT
            base.*,
            ROUND((base.priority_weight * 15.0)::numeric, 2) AS category_score,
            ROUND((LEAST(base.support_count, 20) * 3.0)::numeric, 2) AS support_score,
            ROUND((LEAST(base.nearby_open_count, 10) * 8.0)::numeric, 2) AS nearby_repeat_score,
            ROUND(LEAST(base.open_days, 30.0)::numeric, 2) AS age_score
        FROM base
    )
    SELECT
        issue_id,
        campus_id,
        campus_code,
        category_code,
        category_name,
        building_id,
        building_name,
        status,
        support_count,
        nearby_open_count,
        open_days,
        category_score,
        support_score,
        nearby_repeat_score,
        age_score,
        ROUND((category_score + support_score + nearby_repeat_score + age_score)::numeric, 2)
            AS priority_score,
        CASE
            WHEN (category_score + support_score + nearby_repeat_score + age_score) >= 110
                THEN 'high'
            WHEN (category_score + support_score + nearby_repeat_score + age_score) >= 65
                THEN 'medium'
            ELSE 'low'
        END AS priority_level,
        is_synthetic,
        created_at,
        geom::geometry(Point, 4326) AS geom
    FROM scored;
$$;

CREATE OR REPLACE VIEW vw_issue_priority AS
WITH scoped_active AS (
    SELECT
        v.issue_id,
        v.campus_id,
        v.campus_code,
        v.category_code,
        v.category_name,
        v.priority_weight,
        v.building_id,
        v.building_name,
        v.status,
        v.support_count,
        v.open_days,
        v.is_synthetic,
        v.created_at,
        v.geom
    FROM vw_issues_public v
    WHERE v.status IN ('open', 'in_review', 'planned')
      AND v.is_synthetic = FALSE
),
base AS (
    SELECT
        sa.*,
        (
            SELECT COUNT(*)::INTEGER
            FROM scoped_active other
            WHERE other.issue_id <> sa.issue_id
              AND other.campus_id = sa.campus_id
              AND other.category_code = sa.category_code
              AND ST_DWithin(other.geom::geography, sa.geom::geography, 30.0)
        ) AS nearby_open_count
    FROM scoped_active sa
),
scored AS (
    SELECT
        base.*,
        ROUND((base.priority_weight * 15.0)::numeric, 2) AS category_score,
        ROUND((LEAST(base.support_count, 20) * 3.0)::numeric, 2) AS support_score,
        ROUND((LEAST(base.nearby_open_count, 10) * 8.0)::numeric, 2) AS nearby_repeat_score,
        ROUND(LEAST(base.open_days, 30.0)::numeric, 2) AS age_score
    FROM base
)
SELECT
    issue_id,
    campus_id,
    campus_code::VARCHAR(50) AS campus_code,
    category_code::VARCHAR(50) AS category_code,
    category_name::VARCHAR(100) AS category_name,
    building_id,
    building_name::VARCHAR(200) AS building_name,
    status::VARCHAR(20) AS status,
    support_count,
    nearby_open_count,
    open_days,
    category_score,
    support_score,
    nearby_repeat_score,
    age_score,
    ROUND((category_score + support_score + nearby_repeat_score + age_score)::numeric, 2)
        AS priority_score,
    CASE
        WHEN (category_score + support_score + nearby_repeat_score + age_score) >= 110
            THEN 'high'
        WHEN (category_score + support_score + nearby_repeat_score + age_score) >= 65
            THEN 'medium'
        ELSE 'low'
    END AS priority_level,
    is_synthetic,
    created_at,
    geom::geometry(Point, 4326) AS geom
FROM scored;

-- ============================================================================
-- 4. 30 m Metrik Tampon Bölge Analizi Fonksiyonu ve VIEW'ı (EPSG:32636)
--    NOT: cluster_size hesabına merkez bildirim dahildir (tek başına aktif kayıt = 1).
--    Yalnızca aynı kapsam, aynı kampüs ve aynı kategorideki aktif kayıtlar sayılır.
-- ============================================================================
CREATE OR REPLACE FUNCTION fn_issue_buffers_30m(
    p_include_synthetic BOOLEAN DEFAULT FALSE
)
RETURNS TABLE (
    issue_id INTEGER,
    campus_id INTEGER,
    campus_code VARCHAR(50),
    category_code VARCHAR(50),
    category_name VARCHAR(100),
    status VARCHAR(20),
    is_synthetic BOOLEAN,
    cluster_size INTEGER,
    geom geometry(Polygon, 4326)
)
LANGUAGE sql
STABLE
AS $$
    WITH scoped_active AS (
        SELECT
            v.issue_id,
            v.campus_id,
            v.campus_code,
            v.category_code,
            v.category_name,
            v.status,
            v.is_synthetic,
            v.geom
        FROM vw_issues_public v
        WHERE v.status IN ('open', 'in_review', 'planned')
          AND (COALESCE(p_include_synthetic, FALSE) OR v.is_synthetic = FALSE)
    )
    SELECT
        sa.issue_id,
        sa.campus_id,
        sa.campus_code,
        sa.category_code,
        sa.category_name,
        sa.status,
        sa.is_synthetic,
        (
            SELECT COUNT(*)::INTEGER
            FROM scoped_active s2
            WHERE s2.campus_id = sa.campus_id
              AND s2.category_code = sa.category_code
              AND ST_DWithin(s2.geom::geography, sa.geom::geography, 30.0)
        ) AS cluster_size,
        ST_Transform(
            ST_Buffer(ST_Transform(sa.geom, 32636), 30.0),
            4326
        )::geometry(Polygon, 4326) AS geom
    FROM scoped_active sa;
$$;

CREATE OR REPLACE VIEW vw_issue_buffers_30m AS
WITH scoped_active AS (
    SELECT
        v.issue_id,
        v.campus_id,
        v.campus_code,
        v.category_code,
        v.category_name,
        v.status,
        v.is_synthetic,
        v.geom
    FROM vw_issues_public v
    WHERE v.status IN ('open', 'in_review', 'planned')
      AND v.is_synthetic = FALSE
)
SELECT
    sa.issue_id,
    sa.campus_id,
    sa.campus_code::VARCHAR(50) AS campus_code,
    sa.category_code::VARCHAR(50) AS category_code,
    sa.category_name::VARCHAR(100) AS category_name,
    sa.status::VARCHAR(20) AS status,
    sa.is_synthetic,
    (
        SELECT COUNT(*)::INTEGER
        FROM scoped_active s2
        WHERE s2.campus_id = sa.campus_id
          AND s2.category_code = sa.category_code
          AND ST_DWithin(s2.geom::geography, sa.geom::geography, 30.0)
    ) AS cluster_size,
    ST_Transform(
        ST_Buffer(ST_Transform(sa.geom, 32636), 30.0),
        4326
    )::geometry(Polygon, 4326) AS geom
FROM scoped_active sa;

-- ============================================================================
-- 5. En Az Yetki (Least Privilege) ve GeoServer Salt Okunur İzin Denetimi
--    - Yeni analiz fonksiyonlarında PUBLIC ve kampus360_geoserver EXECUTE yetkisi kapatılır.
--    - GeoServer yalnızca kampus360 veritabanındaki izinli VIEW'lardan SELECT yapabilir.
--    - Test veritabanında (kampus360_test) GeoServer erişimi tamamen kapalı kalır.
-- ============================================================================
REVOKE ALL ON FUNCTION fn_building_issue_stats(BOOLEAN) FROM PUBLIC;
REVOKE ALL ON FUNCTION fn_issue_density_grid(BOOLEAN) FROM PUBLIC;
REVOKE ALL ON FUNCTION fn_issue_priority(BOOLEAN) FROM PUBLIC;
REVOKE ALL ON FUNCTION fn_issue_buffers_30m(BOOLEAN) FROM PUBLIC;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'kampus360_geoserver') THEN
        REVOKE ALL ON FUNCTION fn_building_issue_stats(BOOLEAN) FROM kampus360_geoserver;
        REVOKE ALL ON FUNCTION fn_issue_density_grid(BOOLEAN) FROM kampus360_geoserver;
        REVOKE ALL ON FUNCTION fn_issue_priority(BOOLEAN) FROM kampus360_geoserver;
        REVOKE ALL ON FUNCTION fn_issue_buffers_30m(BOOLEAN) FROM kampus360_geoserver;

        IF current_database() = 'kampus360' THEN
            GRANT SELECT ON TABLE
                vw_building_issue_stats,
                vw_issue_density_grid,
                vw_issue_priority,
                vw_issue_buffers_30m
            TO kampus360_geoserver;
        ELSE
            REVOKE ALL ON TABLE
                vw_building_issue_stats,
                vw_issue_density_grid,
                vw_issue_priority,
                vw_issue_buffers_30m
            FROM kampus360_geoserver;
        END IF;
    END IF;
END
$$;
