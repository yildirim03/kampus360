-- Kampüs360 — 004_geoserver_boundary_view.sql
-- GeoServer WMS/WFS için tek geometri sütunlu (MultiPolygon) aktif kampüs sınırı görünümü.

CREATE OR REPLACE VIEW vw_campus_boundary AS
SELECT
    id AS campus_id,
    code AS campus_code,
    name AS campus_name,
    university_name,
    default_zoom,
    boundary_geom::geometry(MultiPolygon, 4326) AS geom
FROM campuses
WHERE is_active = TRUE
  AND boundary_geom IS NOT NULL;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'kampus360_geoserver') THEN
        IF current_database() = 'kampus360' THEN
            GRANT SELECT ON TABLE vw_campus_boundary TO kampus360_geoserver;
        ELSE
            REVOKE ALL ON TABLE vw_campus_boundary FROM kampus360_geoserver;
        END IF;
    END IF;
END
$$;
