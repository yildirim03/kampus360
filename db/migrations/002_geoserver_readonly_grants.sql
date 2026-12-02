-- Kampüs360 — 002_geoserver_readonly_grants.sql
-- GeoServer harita servisleri için en az yetkili ve gizlilik korumalı salt okunur erişim politikası.
-- Kurallar:
--   1. GeoServer rolü (`kampus360_geoserver`) YALNIZCA proje veritabanına (`kampus360`) erişir;
--      test veritabanında (`kampus360_test`) hiçbir erişim yetkisi verilmez.
--   2. `users`, `issues` (ham tablo - user_id/photo_path içerir), `issue_supports` ve
--      `issue_status_history` tablolarına ASLA erişemez.
--   3. Aşama 4'te oluşturulacak kişisel veriden arındırılmış SQL VIEW'lar için ayrıca yalnızca SELECT verilecektir.

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'kampus360_geoserver') THEN
        REVOKE ALL ON ALL TABLES IN SCHEMA public FROM kampus360_geoserver;

        IF current_database() = 'kampus360' THEN
            -- Yalnızca kamusal/referans coğrafi katmanlara salt okunur SELECT
            GRANT SELECT ON TABLE campuses TO kampus360_geoserver;
            GRANT SELECT ON TABLE campus_buildings TO kampus360_geoserver;
            GRANT SELECT ON TABLE campus_roads TO kampus360_geoserver;
            GRANT SELECT ON TABLE issue_categories TO kampus360_geoserver;
        END IF;
    END IF;
END
$$;
