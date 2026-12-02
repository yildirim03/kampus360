-- Kampüs360 — 003_spatial_analysis_views.sql
-- PostGIS 3.4 mekânsal analiz fonksiyonları ve kişisel veriden arındırılmış SQL VIEW yapıları.
-- Metrik ilke: Mesafe ve tampon bölge hesaplamalarında EPSG:4326 derece birimi ASLA metre
-- olarak kullanılmaz; tüm metrik işlemler `geography` (WGS84 elipsoidi) veya Sakarya bölgesi
-- için uygun metrik projeksiyon `EPSG:32636` (WGS 84 / UTM Zone 36N) üzerinden yapılır.

-- ============================================================================
-- 1. Bildirimin kampüs sınırları içinde olup olmadığının kontrolü
-- ============================================================================
CREATE OR REPLACE FUNCTION fn_is_point_in_campus(
    p_campus_id INTEGER,
    p_lon DOUBLE PRECISION,
    p_lat DOUBLE PRECISION
)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
AS $$
    SELECT COALESCE(
        (
            SELECT ST_Covers(
                c.boundary_geom,
                ST_SetSRID(ST_MakePoint(p_lon, p_lat), 4326)
            )
            FROM campuses c
            WHERE c.id = p_campus_id
              AND c.is_active = TRUE
              AND c.boundary_geom IS NOT NULL
        ),
        FALSE
    );
$$;

-- ============================================================================
-- 2. Bildirimin içinde bulunduğu veya yakınındaki en yakın binanın belirlenmesi
-- ============================================================================
CREATE OR REPLACE FUNCTION fn_find_nearest_building(
    p_campus_id INTEGER,
    p_lon DOUBLE PRECISION,
    p_lat DOUBLE PRECISION,
    p_max_distance_m DOUBLE PRECISION DEFAULT 50.0
)
RETURNS TABLE (
    building_id INTEGER,
    building_name VARCHAR(200),
    building_type VARCHAR(80),
    distance_m NUMERIC(10, 2),
    match_type TEXT
)
LANGUAGE sql
STABLE
AS $$
    WITH pt AS (
        SELECT ST_SetSRID(ST_MakePoint(p_lon, p_lat), 4326) AS geom
    )
    SELECT
        b.id AS building_id,
        b.name AS building_name,
        b.building_type,
        ROUND(ST_Distance(b.geom::geography, pt.geom::geography)::numeric, 2) AS distance_m,
        CASE
            WHEN ST_Intersects(b.geom, pt.geom) THEN 'inside'
            ELSE 'nearby'
        END AS match_type
    FROM campus_buildings b
    CROSS JOIN pt
    WHERE b.campus_id = p_campus_id
      AND (
          ST_Intersects(b.geom, pt.geom)
          OR ST_DWithin(b.geom::geography, pt.geom::geography, p_max_distance_m)
      )
    ORDER BY
        CASE WHEN ST_Intersects(b.geom, pt.geom) THEN 0 ELSE 1 END,
        ST_Distance(b.geom::geography, pt.geom::geography) ASC
    LIMIT 1;
$$;

-- ============================================================================
-- 3. Yakın konumdaki benzer (aynı kategorili, açık) sorunların tespiti
-- ============================================================================
CREATE OR REPLACE FUNCTION fn_find_nearby_similar_issues(
    p_campus_id INTEGER,
    p_category_id INTEGER,
    p_lon DOUBLE PRECISION,
    p_lat DOUBLE PRECISION,
    p_radius_m DOUBLE PRECISION DEFAULT 30.0
)
RETURNS TABLE (
    issue_id INTEGER,
    status VARCHAR(20),
    distance_m NUMERIC(10, 2),
    support_count BIGINT,
    created_at TIMESTAMPTZ,
    is_synthetic BOOLEAN
)
LANGUAGE sql
STABLE
AS $$
    WITH pt AS (
        SELECT ST_SetSRID(ST_MakePoint(p_lon, p_lat), 4326) AS geom
    )
    SELECT
        i.id AS issue_id,
        i.status,
        ROUND(ST_Distance(i.geom::geography, pt.geom::geography)::numeric, 2) AS distance_m,
        COUNT(s.id) AS support_count,
        i.created_at,
        i.is_synthetic
    FROM issues i
    CROSS JOIN pt
    LEFT JOIN issue_supports s ON s.issue_id = i.id
    WHERE i.campus_id = p_campus_id
      AND i.category_id = p_category_id
      AND i.status IN ('open', 'in_review', 'planned')
      AND ST_DWithin(i.geom::geography, pt.geom::geography, p_radius_m)
    GROUP BY i.id, i.status, i.geom, pt.geom, i.created_at, i.is_synthetic
    ORDER BY distance_m ASC, i.created_at DESC;
$$;

-- ============================================================================
-- 4. Metrik tampon bölge (EPSG:32636) içinde kalan tüm sorunların analizi
-- ============================================================================
CREATE OR REPLACE FUNCTION fn_issues_within_buffer(
    p_campus_id INTEGER,
    p_lon DOUBLE PRECISION,
    p_lat DOUBLE PRECISION,
    p_radius_m DOUBLE PRECISION DEFAULT 50.0
)
RETURNS TABLE (
    issue_id INTEGER,
    category_code VARCHAR(50),
    status VARCHAR(20),
    distance_m NUMERIC(10, 2),
    is_synthetic BOOLEAN
)
LANGUAGE sql
STABLE
AS $$
    WITH buf AS (
        SELECT
            ST_SetSRID(ST_MakePoint(p_lon, p_lat), 4326) AS center_pt,
            ST_Transform(
                ST_Buffer(
                    ST_Transform(ST_SetSRID(ST_MakePoint(p_lon, p_lat), 4326), 32636),
                    p_radius_m
                ),
                4326
            ) AS buffer_geom
    )
    SELECT
        i.id AS issue_id,
        cat.code AS category_code,
        i.status,
        ROUND(ST_Distance(i.geom::geography, buf.center_pt::geography)::numeric, 2) AS distance_m,
        i.is_synthetic
    FROM issues i
    JOIN issue_categories cat ON cat.id = i.category_id
    CROSS JOIN buf
    WHERE i.campus_id = p_campus_id
      AND ST_Intersects(i.geom, buf.buffer_geom)
    ORDER BY distance_m ASC;
$$;

-- ============================================================================
-- 5. SQL VIEW: Kişisel veriden arındırılmış kamusal sorun harita katmanı
--    NOT: user_id, email, full_name, password_hash, photo_path, title, description
--    kesinlikle bu görünüme dahil edilmez (GeoServer gizlilik ilkesi).
-- ============================================================================
CREATE OR REPLACE VIEW vw_issues_public AS
SELECT
    i.id AS issue_id,
    i.campus_id,
    c.code AS campus_code,
    cat.code AS category_code,
    cat.name AS category_name,
    cat.priority_weight,
    cat.color_hex,
    i.building_id,
    b.name AS building_name,
    i.status,
    COALESCE(sup.support_count, 0)::INTEGER AS support_count,
    i.is_synthetic,
    i.created_at,
    ROUND(
        GREATEST(EXTRACT(EPOCH FROM (NOW() - i.created_at)) / 86400.0, 0.0)::numeric,
        2
    ) AS open_days,
    i.geom::geometry(Point, 4326) AS geom
FROM issues i
JOIN campuses c ON c.id = i.campus_id
JOIN issue_categories cat ON cat.id = i.category_id
LEFT JOIN campus_buildings b ON b.id = i.building_id
LEFT JOIN (
    SELECT issue_id, COUNT(*) AS support_count
    FROM issue_supports
    GROUP BY issue_id
) sup ON sup.issue_id = i.id;

-- ============================================================================
-- 6. SQL VIEW: Bina bazlı sorun istatistikleri (GeoServer tematik poligon katmanı)
-- ============================================================================
CREATE OR REPLACE VIEW vw_building_issue_stats AS
SELECT
    b.id AS building_id,
    b.campus_id,
    c.code AS campus_code,
    b.name AS building_name,
    b.building_type,
    COUNT(i.id)::INTEGER AS total_issue_count,
    COUNT(i.id) FILTER (WHERE i.status IN ('open', 'in_review', 'planned'))::INTEGER AS open_issue_count,
    COUNT(i.id) FILTER (WHERE i.status = 'resolved')::INTEGER AS resolved_issue_count,
    COALESCE(SUM(sup.support_count), 0)::INTEGER AS total_support_count,
    (
        SELECT cat2.code
        FROM issues i2
        JOIN issue_categories cat2 ON cat2.id = i2.category_id
        WHERE i2.building_id = b.id
        GROUP BY cat2.code
        ORDER BY COUNT(*) DESC, cat2.code ASC
        LIMIT 1
    ) AS dominant_category_code,
    b.geom::geometry(MultiPolygon, 4326) AS geom
FROM campus_buildings b
JOIN campuses c ON c.id = b.campus_id
LEFT JOIN issues i ON i.building_id = b.id
LEFT JOIN (
    SELECT issue_id, COUNT(*) AS support_count
    FROM issue_supports
    GROUP BY issue_id
) sup ON sup.issue_id = i.id
GROUP BY b.id, b.campus_id, c.code, b.name, b.building_type, b.geom;

-- ============================================================================
-- 7. SQL VIEW: Açıklanabilir bakım önceliği skoru (Karar destek göstergesi)
--    NOT: Akademik karar destek göstergesidir; resmî üniversite değerlendirmesi değildir.
--    Formül:
--      category_score      = priority_weight * 15.0               (15 .. 75)
--      support_score       = LEAST(support_count, 20) * 3.0       (0 .. 60)
--      nearby_repeat_score = LEAST(nearby_open_count, 10) * 8.0   (0 .. 80, 30m içinde aynı kategori)
--      age_score           = LEAST(open_days, 30.0) * 1.0         (0 .. 30)
--      priority_score      = toplam (15 .. 245)
-- ============================================================================
CREATE OR REPLACE VIEW vw_issue_priority AS
WITH base AS (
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
        v.geom,
        (
            SELECT COUNT(*)::INTEGER
            FROM issues other
            JOIN issue_categories ocat ON ocat.id = other.category_id
            WHERE other.id <> v.issue_id
              AND other.campus_id = v.campus_id
              AND ocat.code = v.category_code
              AND other.status IN ('open', 'in_review', 'planned')
              AND ST_DWithin(other.geom::geography, v.geom::geography, 30.0)
        ) AS nearby_open_count
    FROM vw_issues_public v
    WHERE v.status IN ('open', 'in_review', 'planned')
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
    ROUND((category_score + support_score + nearby_repeat_score + age_score)::numeric, 2) AS priority_score,
    CASE
        WHEN (category_score + support_score + nearby_repeat_score + age_score) >= 110 THEN 'high'
        WHEN (category_score + support_score + nearby_repeat_score + age_score) >= 65 THEN 'medium'
        ELSE 'low'
    END AS priority_level,
    is_synthetic,
    created_at,
    geom::geometry(Point, 4326) AS geom
FROM scored;

-- ============================================================================
-- 8. SQL VIEW: Açık sorunlar için 30 metre metrik tampon bölge analizi (EPSG:32636)
-- ============================================================================
CREATE OR REPLACE VIEW vw_issue_buffers_30m AS
SELECT
    v.issue_id,
    v.campus_id,
    v.campus_code,
    v.category_code,
    v.category_name,
    v.status,
    v.is_synthetic,
    (
        SELECT COUNT(*)::INTEGER
        FROM issues i2
        JOIN issue_categories c2 ON c2.id = i2.category_id
        WHERE i2.campus_id = v.campus_id
          AND c2.code = v.category_code
          AND i2.status IN ('open', 'in_review', 'planned')
          AND ST_DWithin(i2.geom::geography, v.geom::geography, 30.0)
    ) AS cluster_size,
    ST_Transform(
        ST_Buffer(ST_Transform(v.geom, 32636), 30.0),
        4326
    )::geometry(Polygon, 4326) AS geom
FROM vw_issues_public v
WHERE v.status IN ('open', 'in_review', 'planned');

-- ============================================================================
-- 9. SQL VIEW: 100m x 100m metrik ızgara sorun yoğunluk analizi (EPSG:32636)
-- ============================================================================
CREATE OR REPLACE VIEW vw_issue_density_grid AS
WITH grid_cells AS (
    SELECT
        c.id AS campus_id,
        c.code AS campus_code,
        (c.code || '_' || g.i::text || '_' || g.j::text) AS cell_id,
        ST_Multi(
            ST_CollectionExtract(
                ST_Transform(
                    ST_Intersection(g.geom, ST_Transform(c.boundary_geom, 32636)),
                    4326
                ),
                3
            )
        )::geometry(MultiPolygon, 4326) AS geom
    FROM campuses c
    CROSS JOIN LATERAL ST_SquareGrid(100.0, ST_Transform(c.boundary_geom, 32636)) AS g
    WHERE c.is_active = TRUE
      AND c.boundary_geom IS NOT NULL
      AND ST_Intersects(g.geom, ST_Transform(c.boundary_geom, 32636))
),
counted AS (
    SELECT
        gc.cell_id,
        gc.campus_id,
        gc.campus_code,
        COUNT(i.id)::INTEGER AS total_issue_count,
        COUNT(i.id) FILTER (WHERE i.status IN ('open', 'in_review', 'planned'))::INTEGER AS open_issue_count,
        gc.geom
    FROM grid_cells gc
    LEFT JOIN issues i
      ON i.campus_id = gc.campus_id
     AND ST_Intersects(gc.geom, i.geom)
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

-- ============================================================================
-- 10. SQL VIEW: Yakın konumdaki benzer açık sorun çiftleri (<= 30 metre)
-- ============================================================================
CREATE OR REPLACE VIEW vw_nearby_similar_pairs AS
SELECT
    i1.campus_id,
    c.code AS campus_code,
    cat.code AS category_code,
    cat.name AS category_name,
    i1.id AS issue_id_1,
    i2.id AS issue_id_2,
    ROUND(ST_Distance(i1.geom::geography, i2.geom::geography)::numeric, 2) AS distance_m,
    (i1.is_synthetic OR i2.is_synthetic) AS has_synthetic
FROM issues i1
JOIN issues i2
  ON i1.campus_id = i2.campus_id
 AND i1.category_id = i2.category_id
 AND i1.id < i2.id
 AND i1.status IN ('open', 'in_review', 'planned')
 AND i2.status IN ('open', 'in_review', 'planned')
 AND ST_DWithin(i1.geom::geography, i2.geom::geography, 30.0)
JOIN campuses c ON c.id = i1.campus_id
JOIN issue_categories cat ON cat.id = i1.category_id;

-- ============================================================================
-- 11. GeoServer salt okunur yetki güncellemesi (Yalnızca kampus360 veritabanı!)
-- ============================================================================
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'kampus360_geoserver') THEN
        IF current_database() = 'kampus360' THEN
            GRANT SELECT ON TABLE
                vw_issues_public,
                vw_building_issue_stats,
                vw_issue_priority,
                vw_issue_buffers_30m,
                vw_issue_density_grid,
                vw_nearby_similar_pairs
            TO kampus360_geoserver;
        ELSE
            REVOKE ALL ON TABLE
                vw_issues_public,
                vw_building_issue_stats,
                vw_issue_priority,
                vw_issue_buffers_30m,
                vw_issue_density_grid,
                vw_nearby_similar_pairs
            FROM kampus360_geoserver;
        END IF;
    END IF;
END
$$;
