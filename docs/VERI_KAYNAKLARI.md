# Kampüs360 — Coğrafi Veri Kaynakları ve Doğrulama Raporu

## 1. Çalışma Alanı ve Veri Kaynağı Bilgisi

- **Pilot Bölge:** Sakarya Üniversitesi Esentepe Kampüsü (Serdivan / Sakarya)
- **Birincil Veri Kaynağı:** Resmî **OpenStreetMap API v0.6** (`https://api.openstreetmap.org/api/0.6/map?bbox=30.3195,40.7345,30.3435,40.7498`)
- **Yedek Kaynak Politikası:** Genel Overpass API uç noktaları (`overpass-api.de`, `lz4.overpass-api.de`, `maps.mail.ru`) yoğunluk/zaman aşımı durumlarında yedek kaynak olarak [scripts/fetch_osm_campus.py](../scripts/fetch_osm_campus.py) içinde tanımlıdır. Ülke/bölge boyutunda gereksiz büyük dosya indirilmemiştir (yalnızca Esentepe Kampüsü çevresi için `1.73 MB` ham `.osm` XML).
- **Veri Temin Tarihi:** `2026-12-02` (`2026-12-02T15:24:28Z`, bkz. [esentepe_source_metadata.json](../gis/processed/esentepe_source_metadata.json))
- **Kampüs Ana OSM Nesnesi:** `way/216324005` (`amenity=university`, `name="Sakarya Üniversitesi"`)
- **Doğrulanan Kapsam (WGS 84 / EPSG:4326):** `BOX(30.321597 40.7357405, 30.3412494 40.7484387)`
- **Kampüs Yüzölçümü ve Merkez Noktası (PostGIS `geography`):** `129.19 hektar`, merkez `(30.331007° D, 40.742134° K)`
- **Bağımsızlık İlkesi:** Tüm coğrafi veriler önceki CBS ödevlerinden bağımsız olarak sıfırdan temin edilmiş ve işlenmiştir.

---

## 2. Doğrulanmış Veri Envanteri (Aşama 3)

Tüm katmanlar `EPSG:4326` koordinat sisteminde [gis/processed/esentepe_kampus.gpkg](../gis/processed/esentepe_kampus.gpkg) dosyasına işlenmiş, hem GDAL/OGR (SQLite/SpatiaLite) hem QGIS 3.44.15 GEOS motoru hem de PostGIS 3.4.2 ile doğrulanarak `kampus360` ve `kampus360_test` veritabanlarına aktarılmıştır:

| Katman (GeoPackage -> PostGIS) | Geometri Türü | Kayıt Sayısı | Geçerli Geometri | Mükerrer `osm_id` | Adı Dolu / Boş | Metrik Özet |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| `campus_boundary` -> `campuses` | `MultiPolygon` (`4326`) | **1** | 1 / 1 (%100) | 0 | 1 / 0 (%100) | Alan: `129.19 ha` |
| `campus_buildings` -> `campus_buildings` | `MultiPolygon` (`4326`) | **181** | 181 / 181 (%100) | 0 | **43 / 138** (%23.8 dolu) | Toplam taban alanı: `10.65 ha` |
| `campus_roads_vehicle` -> `campus_roads` | `MultiLineString` (`4326`) | **102** | 102 / 102 (%100) | 0 | **9 / 93** (%8.8 dolu) | Toplam uzunluk: `21.16 km` |
| `campus_roads_pedestrian` -> `campus_roads` | `MultiLineString` (`4326`) | **62** | 62 / 62 (%100) | 0 | **0 / 62** (%0.0 dolu) | Toplam uzunluk: `3.08 km` |

### 2.1. Yol Sınıfları Dağılımı (`campus_roads` — Toplam 164 Kayıt, `24.24 km`)
- **Araç Yolları (`102` kayıt, `21.16 km`):** `residential` (58), `service` (27), `tertiary` (14), `track` (2), `unclassified` (1).
- **Yaya Yolları ve Yürüyüş Güzergâhları (`62` kayıt, `3.08 km`):** `footway` (33), `steps` (17 — merdivenler), `pedestrian` (11), `path` (1).
- Tüm yollar kampüs sınırı poligonuna (`ST_Intersection` + çizgi süzme) kırpılmıştır; kampüs dışına taşma yoktur.

---

## 3. Bilinen Veri Eksiklikleri ve Dürüstlük Notları

- **İsimsiz Bina Poligonları:** 181 binanın **138'inde (%76.2)** OpenStreetMap üzerinde `name` etiketi bulunmamaktadır (ör. yardımcı binalar, bazı bloklar, kulübeler veya adlandırılmamış fakülte ek yapıları). Bu bina adları **kesinlikle uydurulmamış**, veritabanında `NULL` olarak bırakılmıştır.
- **İsimsiz Yollar:** Araç yollarının 93'ünde ve yaya yollarının tamamında (62/62) OSM `name` etiketi boştur; bu durum OpenStreetMap kampüs içi yol verilerinde olağandır.
- **Görsel Kontrol ve Saha Doğrulaması Sınırı:**
  - Geometri geçerliliği, SRID, mükerrerlik ve kapsam kontrolleri GDAL/OGR, QGIS 3.44.15 PyQGIS GEOS motoru ve PostGIS üzerinden otomatik doğrulanmıştır.
  - Proje dosyası (`gis/qgis/kampus360_esentepe.qgz`) Windows **QGIS 3.44.15** masaüstü uygulamasında kullanıcı tarafından manuel olarak açılıp görsel olarak incelenmiş; tüm katmanların (kampüs sınırı, binalar, araç yolları, yaya yolları ve OSM altlık haritası) başarıyla görüntülendiği doğrulanmıştır.
  - İlk oluşturulan proje dosyasında OpenStreetMap altlık katmanının en üstte kalma hatası tespit edilerek `scripts/build_qgis_project.py` üzerinde düzeltilmiş ve yukarıdan aşağıya doğru `1. Yaya yolları -> 2. Araç yolları -> 3. Kampüs binaları -> 4. Kampüs sınırı -> 5. OpenStreetMap altlık` sırası kesinleştirilmiştir.
  - **Saha Doğrulaması Uyarısı:** Veri seti OpenStreetMap kaynaklıdır ve **kampüs içinde fiziksel saha doğrulaması (GPS/arazi ölçümü) yapılmamıştır**. Yeni yapılan, yıkılan veya OSM'ye işlenmemiş yapı/yaya yolları eksik olabilir.

---

## 4. Tekrarlanabilir Veri İşleme Hattı

1. **Veri İndirme:** `.venv/bin/python scripts/fetch_osm_campus.py` -> `data/raw/sau_esentepe_raw.osm` (Git'e eklenmez) + `gis/processed/esentepe_source_metadata.json`.
2. **Temizleme ve GeoPackage Üretimi:** `.venv/bin/python scripts/prepare_campus_gpkg.py` -> `gis/processed/esentepe_kampus.gpkg` + `gis/processed/esentepe_quality_report.json`.
3. **QGIS Projesi Üretimi ve GEOS Doğrulaması:** Windows üzerinde `"C:\Program Files\QGIS 3.44.15\bin\python-qgis-ltr.bat" scripts\build_qgis_project.py` -> `gis/qgis/kampus360_esentepe.qgz` + `gis/processed/qgis_validity_report.json`.
4. **PostGIS Güvenli UPSERT Aktarımı:** `bash scripts/load_gis_data.sh dev` (veya `all`) — mevcut `users`, `issues`, `issue_supports`, `issue_status_history` verilerine dokunmadan staging tabloları üzerinden `ON CONFLICT` ile günceller.

---

## 5. Sentetik / Test Verileri Politikası

- Geliştirme veritabanındaki (`kampus360`) sorun bildirimleri (`issues`) tablosunda toplam **12 sentetik/test kaydı** (`is_synthetic = TRUE`, 8 sentetik demo + 4 sentetik olarak işaretlenmiş manuel geliştirme testi) ve **0 gerçek kampüs saha kaydı** (`is_synthetic = FALSE`) bulunmaktadır.
- Tüm örnek ve sunum bildirimleri veritabanında `is_synthetic = TRUE` bayrağıyla gerçek verilerden ayrılır; öğrenci haritasının varsayılan görünümünde ve gerçek veri analiz kapsamlarında (`include_synthetic = false`) yer almaz, gerçek öğrenci/kurum verisi gibi sunulmaz.

---

## 6. Lisans ve Atıf

- **OpenStreetMap Verileri:** **Open Database License (ODbL 1.0)** — `https://www.openstreetmap.org/copyright`
- **Zorunlu Atıf:** `© OpenStreetMap contributors` (hem harita arayüzünde hem akademik dokümantasyonda yer alır).
- **Ücretli Veri / API Kullanımı:** Yoktur.
