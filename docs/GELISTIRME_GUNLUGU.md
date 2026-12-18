# Kampüs360 — Geliştirme Günlüğü

Bu belge, proje boyunca yürütülen çalışmaların, yapılan ortam doğrulamalarının, alınan teknik kararların ve karşılaşılan sorunların kronolojik kaydıdır.

---

## 2026-12-02 — Aşama 1: Proje Başlangıcı, Ortam Doğrulama ve Dokümantasyon

### 1. Yapılan Ortam ve Araç Kontrolleri (Salt Okunur)

| Bileşen | Ortam | Doğrulanan Sürüm / Durum | Notlar |
| :--- | :--- | :--- | :--- |
| Proje Dizini | WSL / Windows UNC | `~/kampus360` (`\\wsl.localhost\Ubuntu-24.04\home\<kullanici>\kampus360`) | Sadece `.git` dizini mevcut (0 commit, `main` dalı) |
| Git Uzak Deposu | WSL | `origin -> https://github.com/yildirim03/kampus360.git` | Onaysız commit/push yapılmadı |
| Git | Windows / WSL | Windows: `2.56.1.windows.1` / WSL: `2.43.0` | Windows Git, WSL UNC yolunda `dubious ownership` hatası veriyor; WSL Git sorunsuz çalışıyor |
| Python | Windows / WSL | Windows: `3.13.17` (`pip 26.2.2`) / WSL: `3.12.3` | WSL'de `python3-pip` ve `python3.12-venv` (`ensurepip`) kurulu değil |
| VS Code | Windows | Erişilebilir (`code.cmd`) | — |
| QGIS | Windows | `QGIS 3.44.15` (`C:\Program Files\QGIS 3.44.15`) | PATH'te değil, kurulu dizinden erişilebilir |
| PostgreSQL | WSL | `16.15` (Cluster `16/main`, port `5432`) | **Çalışıyor** (`online`, `127.0.0.1:5432` dinlemede) |
| PostGIS | WSL | `postgresql-16-postgis-3` `3.4.2` | Kurulu (`postgis` CLI aracı `shp2pgsql` ayrı paket olarak kurulu değil; `ogr2ogr` yeterli) |
| GDAL / OGR | WSL | `GDAL 3.8.4` (`gdalinfo`, `ogr2ogr`) | Kurulu ve çalışıyor |
| Java | WSL | `OpenJDK 17.0.21.1` | Kurulu ve çalışıyor |
| GeoServer | WSL | `2.28.6` (`~/geoserver`, GeoTools `34.6`, GeoWebCache `1.28.6`) | Kurulu; şu anda **durdurulmuş** (port `8080` dinlemede değil) |
| `curl` | WSL | `8.5.0` | Kurulu |
| Kaynaklar | WSL | RAM: `7.6 GiB` (`6.7 GiB` kullanılabilir), Swap: `2.0 GiB`, Disk: `953 GB` boş | Kaynak kapasitesi yeterli |

### 2. Alınan Teknik Kararlar

- **TK-01 (Çalışma Ortamı İş Bölümü):** Backend (Flask), veritabanı (PostgreSQL/PostGIS), GeoServer, GDAL/OGR ve Git işlemlerinin tamamı **WSL Ubuntu 24.04** içinde yürütülecek; **Windows** tarafı QGIS 3.44, VS Code ve tarayıcı için kullanılacaktır. Gerekçe: UNC yolu üzerinden Windows Git sahiplik uyarısı vermekte, ayrıca Windows Python ile WSL dosya sisteminde sanal ortam ve yüksek G/Ç işlemleri yavaşlık ve CRLF/izin uyumsuzluğu yaratmaktadır.
- **TK-02 (Proje Talimat Dosyası Doğrulaması):** Kullanılan CLI geliştirme ortamının dahili kural dokümantasyonu (`rules.md`) incelenmiş; proje kökündeki **`AGENTS.md`** dosyasının doğrudan ve otomatik olarak okunduğu (24 KB sınırı dahilinde, frontmatter gerektirmeden) doğrulanmıştır. Bu nedenle ayrı ve çakışma riski taşıyan ikinci bir kural dosyası oluşturulmayıp tek doğruluk kaynağı olarak yalnızca `AGENTS.md` belirlenmiştir.
- **TK-03 (Çoklu Kampüs Genişletilebilirliği):** İlk sürüm yalnızca SAÜ Esentepe Kampüsü'nü kapsamakla birlikte, veritabanı şeması baştan `campuses` tablosu ve `campus_id` yabancı anahtarıyla tasarlanacaktır.
- **TK-04 (Coğrafi Veri Aktarım Aracı):** WSL'de `osm2pgsql`, `osmium-tool` ve `shp2pgsql` kurulu değildir; ek sistem paketi kurulumunu en aza indirmek için Overpass API + QGIS 3.44 + mevcut `ogr2ogr` (GDAL 3.8.4) hattı kullanılacaktır.
- **TK-05 (Kaynak Tasarrufu):** GeoServer başlatma betiğinde JVM bellek sınırı (`-Xms256m -Xmx512m`) tanımlanacaktır.

### 3. Tespit Edilen Riskler ve Eksiklikler

1. **WSL Python Sanal Ortam Eksikliği (Yüksek Öncelik — Aşama 2 Ön Koşulu):** WSL Ubuntu'da `Python 3.12.3` kurulu ancak `python3.12-venv` (`ensurepip`) ve `python3-pip` kurulu değildir. Aşama 2'de backend sanal ortamı oluşturmak için kullanıcı onayıyla `python3.12-venv` kurulması gerekecektir.
2. **Windows Git Sahiplik Uyarısı (Orta):** Windows'tan WSL dizininde `git` çalıştırmak `dubious ownership` hatası üretir; tüm Git işlemleri WSL içinden yapılmalıdır.
3. **WSL Komut Erişimi (Bilgi):** Windows ortamından `wsl.exe` çağrıları standart yalıtılmış çalıştırmada `Wsl/E_ACCESSDENIED` döndürdüğünden Linux komutları yükseltilmiş komut izni gerektirir; dosya okuma/yazma ise doğrudan UNC yoluyla sorunsuz yapılmaktadır.
4. **Coğrafi Veri Eksikliği Belirsizliği (Yüksek):** Esentepe Kampüsü OpenStreetMap verileri henüz indirilmemiştir; bina adları veya kampüs sınırı eksik/güncel olmayabilir. Aşama 3'te QGIS ile doğrulanacaktır.
5. **PostgreSQL Rol / Kimlik Doğrulama Durumu (Orta):** PostgreSQL 16 çalışıyor ancak `kampus360` veritabanı ve uygulama rolü henüz oluşturulmamış/doğrulanmamıştır (Aşama 2'de ele alınacak).
6. **GeoServer CORS ve Yönetici Yapılandırması (Orta):** GeoServer şu an kapalıdır; Aşama 4'te başlatma, bellek sınırı, CORS veya Flask proxy stratejisi doğrulanacaktır.

### 4. Oluşturulan Dosyalar

- `AGENTS.md`
- `README.md`
- `.gitignore`
- `docs/PROJE_PLANI.md`
- `docs/GEREKSINIMLER.md`
- `docs/MIMARI.md`
- `docs/VERI_KAYNAKLARI.md`
- `docs/GELISTIRME_GUNLUGU.md`
- `docs/TEST_PLANI.md`
- `docs/PROJE_DURUMU.md`

### 5. Aşama 1 Doğrulama Sonucu

- Ortam ve araç kontrolleri salt okunur biçimde tamamlandı.
- Tüm 10 doküman oluşturuldu, dosya biçimi ve tutarlılık kontrolleri gerçekleştirildi.
- Onaysız hiçbir paket kurulumu, uygulama kodlaması veya Git commit/push işlemi yapılmadı.

---

## 2026-12-02 — Aşama 2: Geliştirme Altyapısı, Veritabanı Şeması, Güvenlik ve Doğrulama (Tamamlandı)

### 1. Yapılan İşlemler
- Kullanıcı onayıyla Aşama 2'ye geçildi; `python3.12-venv` ve `setup_postgres.sh` WSL üzerinde kullanıcı tarafından `sudo` ile güvenle çalıştırıldı.
- Proje klasör yapısı (`backend/`, `frontend/`, `db/migrations/`, `gis/`, `scripts/`, `tests/`, `uploads/`), `.env.example`, `pyproject.toml`, SQL şema/yetki betikleri, Flask uygulama fabrikası + `/api/health` ve `pytest` test paketi oluşturuldu.
- Salt okunur OSM ön kontrolünde Nominatim üzerinden `Sakarya Üniversitesi` (`way/216324005`, `amenity=university`, bbox `[40.7357405, 40.7484387, 30.3215970, 30.3412494]`) doğrulandı; genel Overpass API uç noktalarının zaman zaman `502`/zaman aşımı verebildiği gözlemlendi (Aşama 3 veri temin stratejisinde dikkate alınacak).
- `setup_postgres.sh` çalıştırılmadan önce kullanıcı incelemesi doğrultusunda güvenlik sertleştirmesi uygulandı:
  - **TK-06 (Üçlü Rol ve Veritabanı İzolasyonu):** `kampus360_app` (yalnızca `kampus360`), `kampus360_test_app` (yalnızca `kampus360_test`, asıl DB erişimi yok) ve `kampus360_geoserver` (yalnızca `kampus360`, salt okunur, test DB erişimi yok) için 3 ayrı en az yetkili rol ve 3 ayrı rastgele parola tanımlandı.
  - **TK-07 (Sıfır Argüman/Log Parola İletimi):** `setup_postgres.sh` içinde `-v` parola argümanları kaldırıldı; parolalar `SET log_statement = 'none';` ile yalnızca `stdin` üzerinden iletildi. `apply_migrations.sh` içinde ise işlem bitiminde otomatik silinen `0600` izinli geçici `PGPASSFILE` kullanıldı.
  - **TK-08 (`.env` ve `listen_addresses` Koruması):** `.env` oluşturma ve okuma adımlarına sembolik bağlantı (`-L`), `umask 077`, `chmod 600` ve sahiplik doğrulaması eklendi; PostgreSQL `listen_addresses` yerel dışı bir adres içeriyorsa sunucu yapılandırmasını değiştirmeden kurulumu durduran güvenlik kontrolü eklendi.
  - **TK-09 (Bağımlılık Sabitleme):** WSL `.venv` içine kurulan tüm paketlerin kesin sürümleri `backend/requirements.txt`, `backend/requirements-dev.txt` ve tam geçişli kilit dosyası `backend/requirements.lock` içine kaydedildi.

### 2. Kurulan Python Paketleri (`.venv` — Python 3.12.3)
- Doğrudan uygulama bağımlılıkları: `Flask==3.1.3`, `psycopg[binary]==3.3.9` (`psycopg==3.3.9`, `psycopg-binary==3.3.9`), `python-dotenv==1.2.4`, `Pillow==13.0.0`.
- Doğrudan geliştirme/test bağımlılıkları: `pytest==9.2.0`, `ruff==0.17.6`.
- Geçişli bağımlılıklar: `Werkzeug==3.1.9`, `Jinja2==3.1.6`, `click==8.5.1`, `blinker==1.9.0`, `itsdangerous==2.2.0`, `MarkupSafe==3.0.4`, `typing_extensions==4.16.0`, `pluggy==1.7.0`, `iniconfig==2.3.1`, `packaging==26.4`, `Pygments==2.21.0`.

### 3. Doğrulama ve Test Sonuçları
- **`.env` İzinleri:** `600` (`<kullanici>:<kullanici>`), `.gitignore` ile Git takibinden hariç.
- **Migration Uygulaması (`scripts/apply_migrations.sh all`):** `001_initial_schema.sql` ve `002_geoserver_readonly_grants.sql` hem `kampus360` hem `kampus360_test` veritabanlarına hatasız uygulandı; ikinci çalıştırmada her iki migration da `[Atlandı]` olarak doğrulanıp idempotent olduğu kanıtlandı.
  - *Not:* `002_geoserver_readonly_grants.sql` içindeki `REVOKE ALL ON ALL TABLES IN SCHEMA public` ifadesi, sahibi `postgres` olan PostGIS sistem görünümleri (`spatial_ref_sys`, `geometry_columns`, `geography_columns`) için zararsız `WARNING` üretmektedir; uygulama tablolarındaki yetki kısıtlamalarını etkilemez.
- **Otomatik Testler (`.venv/bin/pytest` — yalnız `kampus360_test` / `kampus360_test_app`):** **10/10 PASSED** (`0.19s`).
- **Kod Kalitesi (`.venv/bin/ruff check backend tests`):** İlk koşumda tespit edilen 2 satır uzunluğu (`E501`) düzeltildi; son koşumda **0 hata (`All checks passed!`)**.
- **Veritabanı İzolasyonu ve Canlı Sağlık Kontrolü:**
  - `GET http://127.0.0.1:5055/api/health` -> `HTTP 200 OK`, `database: kampus360`, `postgis_version: 3.4 USE_GEOS=1 USE_PROJ=1 USE_STATS=1`, `applied_migrations: 2`, güvenlik başlıkları (`nosniff`, `SAMEORIGIN`, `strict-origin-when-cross-origin`) mevcut.
  - `kampus360_app` -> `kampus360_test` bağlantı denemesi reddedildi (`OperationalError`).
  - `kampus360_test_app` -> `kampus360` bağlantı denemesi reddedildi (`OperationalError`).
  - `kampus360_geoserver` -> `kampus360_test` bağlantı denemesi reddedildi (`OperationalError`).
  - `kampus360_geoserver` -> `kampus360` bağlantısında `campuses` okundu, `users` sorgusu `InsufficientPrivilege` ile reddedildi ve tüm izinli harita tablolarında `INSERT` yetkisinin olmadığı doğrulandı.

---

## 2026-12-02 — İlk Yerel Commit ve Aşama 3: Coğrafi Veri Temini, QGIS ve PostGIS Aktarımı

### 1. İlk Yerel Git Commit (WSL Git)
- `.env`, `.venv/`, önbellekler ve geçici dosyaların `.gitignore` ile hariç tutulduğu ve izlenecek 32 dosyada gerçek parola/kişisel veri bulunmadığı doğrulandı.
- WSL Git üzerinden depo-yerel kimlik (`yildirim03`) ile ilk yerel commit (`abcf408`) Türkçe mesajla oluşturuldu; push yapılmadı.

### 2. Coğrafi Veri Temini ve İşleme (SAÜ Esentepe Kampüsü)
- **TK-10 (Resmî OSM API v0.6 + Yedek Overpass Stratejisi):** Önceki kontrolde genel Overpass uç noktalarında `502`/zaman aşımı gözlendiğinden `scripts/fetch_osm_campus.py` öncelikli olarak resmî OpenStreetMap API v0.6 (`bbox=30.3195,40.7345,30.3435,40.7498`, yalnızca `1.73 MB` ham XML) kullanacak, hata hâlinde 3 Overpass aynasına düşecek şekilde geliştirildi.
- **TK-11 (Temiz GeoPackage + Araç/Yaya Yolu Ayrımı):** `scripts/prepare_campus_gpkg.py` ile ham OSM verisi GDAL/OGR 3.8.4 üzerinden `gis/processed/esentepe_kampus.gpkg` (`EPSG:4326`) içine 4 temiz katman olarak işlendi:
  - `campus_boundary`: 1 kayıt (`way/216324005`, `129.19 ha`)
  - `campus_buildings`: 181 kayıt (43 adı dolu, 138 adı boş — eksik isimler uydurulmadı, `NULL` bırakıldı)
  - `campus_roads_vehicle`: 102 kayıt (`21.16 km`, kampüs sınırına kırpılmış)
  - `campus_roads_pedestrian`: 62 kayıt (`3.08 km`, yaya yolları ve 17 merdiven dâhil, kampüs sınırına kırpılmış)
- **TK-12 (QGIS 3.44.15 PyQGIS Projesi ve WSL2 9P Kilit Bulgu/Çözümü):**
  - Windows SQLite/GDAL sürücülerinin `\\wsl.localhost` (WSL2 9P) üzerindeki `.gpkg` dosyalarında dosya kilidi (`database is locked`) hatası verdiği doğrulandı.
  - `scripts/build_qgis_project.py` bu durumu yerel geçici NTFS dizininde birebir aynı göreli klasör yapısıyla aşarak gerçek QGIS 3.44.15 PyQGIS motoruyla 4 katmanda GEOS geometri doğrulamasını (`%100` geçerli) gerçekleştirdi ve göreli yollarla (`../processed/esentepe_kampus.gpkg`) stillendirilmiş, bina etiketli ve OSM altlıklı `gis/qgis/kampus360_esentepe.qgz` projesini üretti.
  - Masaüstü Windows QGIS 3.44.15 uygulamasında kullanıcı tarafından manuel görsel kontrol gerçekleştirildi ve tüm katmanların başarıyla görüntülendiği doğrulandı. İlk üretimde OSM altlık katmanının `addMapLayer()` varsayılan davranışı nedeniyle en üstte kalması tespit edilip `addMapLayer(layer, False)` + `layerTreeRoot().addLayer(...)` ile düzeltilerek yukarıdan aşağıya `1. Yaya yolları -> 2. Araç yolları -> 3. Kampüs binaları -> 4. Kampüs sınırı -> 5. OpenStreetMap altlık` sırası kesinleştirildi.
  - Veri setinin fiziksel saha doğrulamasının yapılmadığı `docs/VERI_KAYNAKLARI.md` belgesine açıkça işlendi.
- **TK-13 (Veri Koruyucu PostGIS UPSERT Aktarımı):** `scripts/load_gis_data.sh`, `TRUNCATE/DROP` yapmadan `ogr2ogr` staging tabloları + tek transaction `ON CONFLICT` UPSERT ile mevcut proje verilerini (`users`, `issues`, `building_id` ilişkileri) koruyarak hem `kampus360` hem `kampus360_test` veritabanlarına aktardı; ikinci çalıştırmada idempotent olduğu doğrulandı.

### 3. Test ve Doğrulama Sonuçları (Aşama 3)
- **GDAL/OGR Kalite Raporu (`esentepe_quality_report.json`):** Tüm 4 katman `EPSG:4326`, `0` geçersiz geometri, `0` boş geometri, `0` mükerrer `osm_id`.
- **QGIS 3.44.15 GEOS Doğrulaması (`qgis_validity_report.json`):** `campus_boundary` (1/1), `campus_buildings` (181/181), `campus_roads_vehicle` (102/102), `campus_roads_pedestrian` (62/62) geçerli.
- **PostGIS (`kampus360`) Doğrulaması:** `campuses` (1, `129.19 ha`), `campus_buildings` (181, `10.65 ha` taban alanı), `campus_roads` (164, `21.16 km` araç + `3.08 km` yaya); `kampus360_geoserver` salt okunur rolü 181 bina ve 164 yolu hatasız okudu.
- **`.venv/bin/pytest`:** **13/13 PASSED (`0.21s`)** (Aşama 3 için eklenen 3 yeni PostGIS veri kalitesi testi dâhil).
- **`.venv/bin/ruff check backend tests scripts/fetch_osm_campus.py scripts/prepare_campus_gpkg.py`:** **0 hata (`All checks passed!`)**.

---

## 2026-12-02 — Aşama 3 Yerel Commit ve Aşama 4: PostGIS Mekânsal Analizler ve GeoServer Entegrasyonu

### 1. Aşama 3 Düzeltmesi ve Yerel Commit
- `scripts/build_qgis_project.py` içindeki katman ağacı ekleme mantığı `addMapLayer(layer, False)` + `layerTreeRoot().addLayer(...)` olarak düzeltildi; `gis/qgis/kampus360_esentepe.qgz` içinde yukarıdan aşağıya `1. Yaya -> 2. Araç -> 3. Binalar -> 4. Sınır -> 5. OSM Altlık` sırası doğrulandı.
- Kullanıcı görsel kontrol sonucu ve veri setinde fiziksel saha doğrulaması yapılmadığı belgelendi.
- WSL Git üzerinden Aşama 3 için Türkçe mesajlı yerel commit (`7c2f5e0`, 14 dosya, push yok) atıldı.

### 2. PostGIS Mekânsal Analizler ve Kişisel Veriden Arındırılmış SQL VIEW'lar
- **TK-14 (Metrik Doğruluk):** Mesafe ve tampon bölge hesaplamalarında `EPSG:4326` derece birimi yerine `geom::geography` ve Sakarya bölgesi için metrik projeksiyon `EPSG:32636` (WGS 84 / UTM Zone 36N) kullanıldı (`db/migrations/003_spatial_analysis_views.sql`, `004_geoserver_boundary_view.sql`).
- Oluşturulan PostGIS fonksiyonları: `fn_is_point_in_campus`, `fn_find_nearest_building`, `fn_find_nearby_similar_issues`, `fn_issues_within_buffer`.
- Oluşturulan kişisel veriden (`user_id`, `email`, `full_name`, `password_hash`, `photo_path`, `title`, `description`) arındırılmış SQL VIEW'lar:
  - `vw_campus_boundary`, `vw_issues_public`, `vw_building_issue_stats`, `vw_issue_priority`, `vw_issue_buffers_30m`, `vw_issue_density_grid` (100 m × 100 m metrik ızgara), `vw_nearby_similar_pairs`.
- Açıklanabilir bakım önceliği skoru formülü (kategori + destek + 30 m yakın tekrar + açık kalma süresi) ve bunun resmî üniversite değerlendirmesi olmadığı `docs/MEKANSAL_ANALIZ_VE_QGIS_REHBERI.md` belgesinde QGIS 3.44.15 canlı sunum uygulama rehberiyle birlikte dokümante edildi.
- Analiz doğrulaması için 8 adet açıkça `is_synthetic = TRUE` ve `[SENTETİK TEST]` etiketli kayıt (`scripts/seed_synthetic_spatial_demo.py --seed`) eklendi (`--clean` ile tek komutla temizlenebilir).

### 3. GeoServer 2.28.6 Güvenlik, Ağ ve Yapılandırma Kayıtları
- **TK-15 (WSL2 NAT + Java IPv4 Dinleme Çözümü):** GeoServer 2.28.6 ilk başlatıldığında Java varsayılan çift yığınlı soketiyle `[::ffff:127.0.0.1]:8080` üzerinde dinlediğinden WSL içinden HTTP 302 alınsa da Windows tarayıcısından erişim reddedildi. `scripts/start_geoserver.sh` içine `-Djava.net.preferIPv4Stack=true` eklenerek bellek sınırı (`-Xms256m -Xmx512m`) ve yerel dinleme (`127.0.0.1:8080`) korunarak saf IPv4 (`127.0.0.1:8080`) dinlemesi ve Windows erişimi sağlandı; güvenlik duvarı ve WSL ağ ayarlarına dokunulmadı.
- **TK-16 (Yönetici Parolası ve WFS Kapsamı):**
  - Kullanıcı Windows tarayıcısı üzerinden GeoServer varsayılan yönetici parolasını değiştirdi, yeni kimlik bilgilerini `.env` (`chmod 600`) dosyasına ekledi.
  - İlk denemede global WFS servis düzeyi `BASIC` olarak ayarlanmıştı; kullanıcı onayı doğrultusunda global WFS ayarı şimdilik `BASIC` bırakıldı. `scripts/configure_geoserver.py` ise bundan sonraki çalışmalarda yalnızca `kampus360` workspace kapsamındaki `/services/wfs/workspaces/kampus360/settings` ucunu güncelleyecek şekilde sınırlandırıldı.
- `kampus360` workspace içinde salt okunur `kampus360_geoserver` rolüyle `kampus360_postgis` veri deposu, 8 SLD stili (`gis/styles/*.sld`) ve 8 kişisel veriden arındırılmış katman yayımlandı.

### 4. Doğrulama ve Test Sonuçları (Aşama 4)
- **`.venv/bin/pytest`:** **20/20 PASSED (`0.92s`)** (7 yeni PostGIS mekânsal analiz ve gizlilik testi dâhil; 30 m tampon alanı `~2808 m²` metrik doğrulandı).
- **`.venv/bin/ruff check`:** **0 hata (`All checks passed!`)**.
- **GeoServer Doğrulaması (`scripts/verify_geoserver.py`):**
  - WMS `GetCapabilities`: `HTTP 200`, `8/8` katman mevcut.
  - WMS `GetMap` (6 katman + SLD): `HTTP 200`, geçerli PNG (`162,443` bayt).
  - WFS `GetFeature` (GeoJSON, `8/8` katman): `vw_campus_boundary` (1), `campus_buildings` (181), `campus_roads` (164), `vw_issues_public` (8), `vw_building_issue_stats` (181), `vw_issue_priority` (7), `vw_issue_buffers_30m` (7), `vw_issue_density_grid` (168) — hiçbir katmanda yasaklı kişisel/hassas sütun yok.
  - `CQL_FILTER`: `status='open'` (5), `category_code='lighting'` (2), `priority_level='high'` (1), `open_issue_count > 0` (5); WMS `CQL_FILTER` PNG (`5,899` bayt).
  - WFS-T yazma (`Transaction Delete`): **`wfst_write_blocked = true`** (reddedildi).

---

## 2026-12-02 — Aşama 4 Yerel Commit ve Aşama 5: Backend REST API, Güvenlik ve Fotoğraf Yönetimi

### 1. Aşama 4 Yerel Commit ve Güvenlik Denetimi
- Tüm 59 çalışma dosyası ve önceki commit geçmişi gizli bilgi açısından denetlendi; `.env`, `.venv/`, `logs/`, `data/`, `uploads/` ve önbelleklerin tamamen hariç olduğu doğrulandı.
- Aşama 4 dosyaları WSL Git üzerinden yerel commit (`03e1506`, 20 dosya) olarak kaydedildi ve kullanıcı tarafından GitHub'a push edildi.

### 2. Geliştirilen Backend Bileşenleri (Ek Paket Kurulumu Yok)
- **TK-17 (Oturum + CSRF + RBAC Mimarisi):** `backend/app/security.py` ve `backend/app/routes/auth.py` ile `scrypt` parola özetleme, oturum sabitleme korumalı (`session.clear()`) `HttpOnly`/`SameSite=Lax` oturum çerezi, sabit süreli `X-CSRF-Token` doğrulaması ve `student`/`admin` RBAC dekoratörleri geliştirildi. Kurumsal doğrulama yapılmadığı için tüm kullanıcı yanıtlarında `account_verified_university: false` açıkça belirtildi; kayıt ucu istemciden gelen `role` alanını yoksayarak her zaman `student` atar.
- **TK-18 (Mevcut PostGIS Fonksiyonları ve Sentetik Veri Ayrımı):** `backend/app/routes/issues.py` ve `backend/app/routes/admin.py` doğrudan Aşama 4'te yazılan `fn_is_point_in_campus`, `fn_find_nearest_building`, `fn_find_nearby_similar_issues`, `fn_issues_within_buffer`, `vw_issue_priority` ve `vw_nearby_similar_pairs` nesnelerini kullanır. Tüm liste, istatistik ve karar destek uç noktaları varsayılan `include_synthetic=false` ile sentetik kayıtları gerçek verilerden ayırır.
- **TK-19 (Fotoğraf Güvenliği ve Erişim Kontrolü):** `backend/app/uploads.py` içinde Pillow ile gerçek görüntü doğrulaması (`JPEG`/`PNG`/`WEBP`), `MAX_IMAGE_PIXELS = 25,000,000`, `5 MB` boyut sınırı, `16x16`–`8000x8000` giriş çözünürlük kontrolü, `1600 px` üst sınır ölçekleme, saf piksel kopyasıyla tam EXIF/GPS temizliği ve `UUID` dosya adlandırma uygulandı. Fotoğraflar yalnız `GET /api/issues/<id>/photo` üzerinden girişli kullanıcılara (`rejected` durumda yalnız sahip/yönetici) `private, no-store` ve `nosniff` başlıklarıyla sunulur.
- **TK-20 (Salt Okunur GeoServer Proxy):** `backend/app/routes/geoserver_proxy.py` ile yalnızca 8 izinli `kampus360` katmanına, yalnız `GET` yöntemine ve doğrulanan `CQL_FILTER` ifadelerine izin veren yerel proxy geliştirildi (SSRF ve CORS risklerini ortadan kaldırır).
- Etkileşimli ve güvenli yerel yönetici oluşturma betiği (`scripts/create_admin.py`) ve kapsamlı API referansı (`docs/API_DOKUMANTASYONU.md`) eklendi.

### 3. Test ve Doğrulama Sonuçları (Aşama 5)
- **`.venv/bin/pytest`:** **28/28 PASSED** (mevcut 20 testin tamamı + 8 yeni kapsamlı API/güvenlik/EXIF/proxy testi).
- **`.venv/bin/ruff check`:** İlk koşumda 13 satır uzunluğu (`E501`) düzeltildi; son koşumda **0 hata (`All checks passed!`)**.
- **GeoServer Manuel Görsel Kontrolü (Kullanıcı):** GeoServer Web arayüzünde 8 katmanın tamamının listelendiği; tampon bölge (`vw_issue_buffers_30m`), 100 m yoğunluk ızgarası (`vw_issue_density_grid`) ve bakım önceliği (`vw_issue_priority`) katmanlarının OpenLayers önizlemesinde başarıyla görüntülendiği kullanıcı tarafından doğrulandı.
- Frontend geliştirmesine başlanmadı; yeni paket kurulmadı; onaysız commit/push yapılmadı.

---

## 2026-12-03 — Aşama 6.1: Tasarım Sistemi, Yerel Varlıklar, Ortak Bileşenler ve Sayfa İskeletleri

### 1. Tasarım Analizi ve Kayıt Altına Alınan Teknik Riskler
- `docs/UI_UX_TASARIM.md` şartnamesi mevcut mimari, PostGIS VIEW'ları ve REST API sözleşmeleriyle karşılaştırıldı.
- **Açık Teknik Risk (R-08 — Aşama 6.5 Öncesi Zorunlu Çözüm):** Mevcut toplulaştırılmış SQL VIEW'lar (`vw_building_issue_stats`, `vw_issue_density_grid`) ve alt sorgu içeren görünümler (`vw_issue_priority.nearby_open_count`, `vw_issue_buffers_30m.cluster_size`) gerçek ve sentetik kayıtları birlikte hesaplamaktadır. Aşama 6.5'te tüm analizlerde sentetik veri tutarlılığını garanti edecek çözüm (mevcut SQL VIEW'lar şimdilik değiştirilmeden) ayrı onay ile planlanıp test edilecektir.
- **İlgili Alt Aşamalara Kaydedilen İyileştirmeler:** `GET /api/issues` ve `GET /api/admin/issues` yanıtlarına geriye dönük uyumlu `total_count` alanı eklenmesi (Aşama 6.3/6.4); mevcut `gis/styles/*.sld` renkleri ile `UI_UX_TASARIM.md` §2.3/§5 önerileri arasındaki farkın karşılaştırmalı önizleme ile değerlendirilmesi (Aşama 6.3/6.5).

### 2. Geliştirilen Bileşenler ve Yerel Statik Varlıklar
- **TK-21 (CDN'siz Yerel Ön Yüz Varlıkları):** Resmî GitHub sürümlerinden edinildi ve `frontend/assets/vendor/LICENSES.md` içine kesin sürümleri, SHA-256 özetleri ve tam lisans metinleriyle kaydedildi:
  - OpenLayers `v10.11.0` (`ol.js`, `ol.css` — BSD-2-Clause)
  - Inter `v4.1` (`InterVariable.woff2` — SIL OFL 1.1, Türkçe latin-ext destekli)
  - Lucide Icons `1.87.0` (38 seçili çizgisel ikon -> `frontend/assets/icons/sprite.svg`, ISC License)
- **TK-22 (Tasarım Sistemi ve Kabuk):** Kurumsal mavi palet (`#142B49`, `#2563EB`, `#64748B`, `#E2E8F0`, `#F8FAFC`), 5 durum rozeti, sade/düz bileşenler ve 3 responsive kırılım (`>=1200px`, `768–1199px`, `<768px`) `frontend/assets/css/` (6 dosya) altında oluşturuldu.
- **TK-23 (Çekirdek JS ve Sunucu Tarafı Sayfa RBAC'ı):** `frontend/assets/js/` (`core/constants.js`, `core/api.js`, `core/auth.js`, `components/ui.js`, `components/nav.js`, `pages/shell.js`) XSS'e karşı `textContent` tabanlı güvenli DOM yardımcılarıyla geliştirildi. `backend/app/routes/frontend.py` ile 9 sayfa yolu ve `/assets/` statik sunumu eklendi; `/bildirimlerim` oturum kontrolüyle (`302`), `/yonetim*` sayfaları sunucu tarafı `admin` rol kontrolüyle (`302` anonim / `403` öğrenci / `200` yönetici) korundu.
- 9 semantik HTML5 sayfa iskeleti (`frontend/pages/*.html`) + `forbidden.html` / `not-found.html` sahte istatistik veya çalışıyormuş gibi gösterilen sahte işlev olmadan oluşturuldu.

### 3. Doğrulama Sonuçları (Aşama 6.1)
- **`.venv/bin/pytest`:** **33/33 PASSED** (28 mevcut backend testi + 5 yeni yetkili/yetkisiz/statik frontend testi).
- **`.venv/bin/ruff check`:** **0 hata (`All checks passed!`)**.
- **Canlı Sunucu ve Başlık Doğrulaması:** Flask yerel `127.0.0.1:5000` (IPv4) üzerinde başlatıldı; tüm herkese açık sayfalar, yerel CSS/JS/OpenLayers/Inter/SVG varlıkları `200 OK` ve güvenlik başlıklarıyla (`nosniff`, `SAMEORIGIN`, `Referrer-Policy`) doğrulandı.
- Onaysız commit/push yapılmadı; Aşama 6.2'ye geçilmedi.

### 4. Aşama 6.1 Görsel Revizyonu (Kullanıcı Tarayıcı İncelemesi Sonrası)
- **Ana Sayfa (`home.html`):** Giriş formu ana sayfadan kaldırıldı; sol bölümde kısa başlık, özlü açıklama ve "Kampüs Haritasını Keşfet" birincil aksiyonu, sağ bölümde açıkça etiketli düz temsili kartografik SVG önizlemesi, alt bölümde ise "1. Konumu Seç", "2. Sorunu Bildir", "3. Çözümü Takip Et" üç adımı konumlandırıldı. Durum rozeti örnekleri ana sayfadan kaldırıldı.
- **Giriş ve Kayıt (`login.html`, `register.html`):** İki bölümlü ortak kurumsal tasarım uygulandı (sol kurumsal lacivert `#142B49` marka ve tanıtım bölümü, sağ beyaz zemin üzerinde yumuşak `#CBD5E1` kenarlıklı `420 px` form alanı; mobilde sol bölüm gizlenir). Geçici aşama uyarıları sade `.stage-note` şeridine dönüştürüldü.
- **Kampüs Haritası (`map.html`, `map.css`, `tokens.css`):** Masaüstü sol bildirim paneli genişliği `352 px` (`320–360 px` aralığı, tablette `320 px`) yapıldı; kategori ve durum filtrelerine kalıcı kısa etiket ve genişlik verilerek metin kesilmesi giderildi.
- `docs/UI_UX_TASARIM.md` revizyon kararları ve `1920×1080` ana masaüstü inceleme ölçütüyle güncellendi.
- Revizyon sonrası 33/33 `pytest`, 0 hata `ruff` ve canlı `http://127.0.0.1:5000` HTTP kontrolleri yeniden doğrulandı; commit/push yapılmadı.
- **Onay ve Takip Kaydı:** Masaüstü tarayıcı tasarımı ve Aşama 6.1 teknik sonuçları kullanıcı tarafından onaylandı. `README.md` mevcut durum bilgisi güncellendi. Tamamlanmamış responsive tarayıcı kontrolleri (`1366×768`, tablet, `390 px`/`320 px` mobil) ile ana sayfadaki temsili kartografik SVG'nin Aşama 6.3'te gerçek kampüs verileriyle değiştirilmesi `docs/PROJE_DURUMU.md` takip listesine işlendi.


---

## 2026-12-03 — Aşama 6.2: Kimlik Doğrulama, Oturum Yönetimi ve Rol Bazlı Navigasyon

### 1. Yapılan Çalışmalar
- **TK-24 (Kayıt ve Giriş Akışları + Open-Redirect Koruması):**
  - `frontend/pages/login.html` ve `frontend/pages/register.html` üzerindeki geçici Aşama 6.1/6.2 şablon uyarıları ve `disabled` öznitelikleri kaldırıldı; tanıtım metinlerindeki teknik terimler sade kullanıcı Türkçesine uyarlandı; alan bazlı hata yuvaları (`aria-describedby`, `role="alert"`) eklendi.
  - `frontend/assets/js/pages/login.js` (`POST /api/auth/login`) ve `frontend/assets/js/pages/register.js` (`POST /api/auth/register`) geliştirildi: backend parola ve alan kurallarıyla uyumlu doğrulama, parola göster/gizle desteği, çift gönderim engeli ve yükleniyor durumu, Türkçe hata/başarı bildirimleri eklendi.
  - `frontend/assets/js/core/auth.js` içinde `loginUser`, `registerUser`, CSRF korumalı `logoutUser`, `buildLoginRedirectUrl` ve `resolveSafeNextUrl` uygulandı. `next` parametresi yalnızca uygulamanın izinli yerel yol listesiyle (`STUDENT_ALLOWED_NEXT`, `ADMIN_ALLOWED_NEXT`) doğrulanır; `//`, `://`, `\` veya harici adresler reddedilir.
- **TK-25 (Rol Bazlı Navigasyon, Kullanıcı Menüsü ve Oturum Sürekliliği):**
  - `frontend/assets/js/components/nav.js` güncellendi: oturumsuz (`Kampüs Haritası`, `Giriş Yap`, `Kayıt Ol`), öğrenci (`Kampüs Haritası`, `Bildirimlerim`, Aşama 6.3 bilgilendirmeli `Sorun Bildir`, kullanıcı menüsü, `Çıkış Yap`) ve yönetici (`Genel Bakış`, `Bildirim Yönetimi`, `Mekânsal Analiz`, `Bakım Öncelikleri`, `Kampüs Haritası`, kullanıcı menüsü, `Çıkış Yap`) görünümleri ayrıştırıldı.
  - `frontend/assets/js/pages/shell.js` tek seferlik `initShell()` başlatıcısına geçirildi; yönetici yan menüsüne `session` aktarımı, korumalı sayfalarda oturum düşmesi halinde `/giris?durum=oturum_bitti` yönlendirmesi ve ana sayfa (`home.html`) ikincil butonlarının oturuma göre güncellenmesi eklendi.
  - `frontend/assets/css/components.css`, `layout.css` ve `responsive.css` dosyalarına kullanıcı menüsü açılır penceresi, üst bildirim şeridi, `aria-invalid` form hata vurgusu ve mobil açılır menü kuralları eklendi.

### 2. Güvenlik ve Mimari Doğrulama
- Mevcut `HttpOnly`/`SameSite=Lax` oturum çerezi, bellek içi `X-CSRF-Token` ve sunucu tarafı RBAC kuralları korunmuştur; `localStorage`/`sessionStorage` ve kontrolsüz `innerHTML` kullanımı sıfırdır (otomatik testle denetlenmektedir).
- Mevcut backend API sözleşmeleri, SQL VIEW'lar, SLD stilleri ve GeoServer ayarları değiştirilmemiştir; açık riskler (`R-08`, `R-09`, `R-10`) korunmuştur.

### 3. Doğrulama Sonuçları (Aşama 6.2)
- **`.venv/bin/pytest -v`:** **37/37 PASSED** (önceki 33 test + 4 yeni Aşama 6.2 form, kayıt/giriş/oturum/RBAC/CSRF çıkış ve JS güvenlik değişmezleri testi; tümü izole `kampus360_test` veritabanında çalıştı).
- **`.venv/bin/ruff check backend tests scripts/create_admin.py`:** **0 hata (`All checks passed!`)**.
- **Canlı Sunucu HTTP Doğrulaması (`http://127.0.0.1:5000`):** `/`, `/giris`, `/kayit`, `/assets/js/pages/login.js`, `/assets/js/pages/register.js` (`200 OK`), `/bildirimlerim` ve `/yonetim` anonim erişimde `302 -> /giris`, `/api/auth/me` (`{"authenticated":false,"user":null}`).
- **Kullanıcı Tarayıcı Doğrulaması ve Onay:** Masaüstü tarayıcı üzerinden kayıt, giriş, rol bazlı yönlendirme, oturum sürekliliği, öğrenci erişim kısıtlamaları, yönetici navigasyonu ve çıkış işlemleri manuel olarak doğrulanmış; Aşama 6.2 teknik sonuçları ve mevcut masaüstü tasarımı onaylanmıştır. Yerel veritabanında manuel oluşturulan geliştirme hesapları korunmakta olup kimlik bilgileri dokümantasyona veya Git geçmişine eklenmemiştir.
- **Açık Bırakılan Kontroller:** Responsive genişlik kontrolleri (`1366×768`, tablet, `390 px`/`320 px` mobil), tarayıcı konsolu (DevTools) kontrolü ve diğer erişilebilirlik/ağ hata kontrolleri henüz gerçekleştirilmediği için `docs/PROJE_DURUMU.md` takip listesinde açık bırakılmıştır. `R-08`, `R-09` ve `R-10` teknik riskleri korunmuştur.


---

## 2026-12-03 — Aşama 6.3.1: Canlı Kampüs Haritası, Katman Yönetimi ve Ana Sayfa Gerçek Önizlemesi

### 1. Teknik Kararlar ve Yapılan Çalışmalar
- **TK-26 (Ortak OpenLayers Harita Mimarisi ve Eksen Sırası):**
  - Yönetici genel bakış ve mekânsal analiz ekranlarında da yeniden kullanılmak üzere `frontend/assets/js/map/` altında `campus-config.js`, `geoserver-layers.js`, `campus-map.js` ve `layer-panel.js` modülleri oluşturuldu.
  - Harita merkezi ve sınırı sabit koordinat yerine yalnızca `/api/campus/config` (`EPSG:4326` `[minLon, minLat, maxLon, maxLat]`) yanıtından alınıp `ol.proj.transformExtent(..., "EPSG:4326", "EPSG:3857")` ile dönüştürüldü.
  - Bina etiketlerinin (`campus_buildings.sld`, `MaxScaleDenominator: 12000`) karo sınırlarında kesilmemesi için GeoServer WMS katmanları `ImageWMS` (`VERSION: "1.3.0"`, `CRS: "EPSG:3857"`, `ratio: 1`, `hidpi: false`) ile aynı kökenli `/api/geoserver/wms` proxy'si üzerinden bağlandı.
- **TK-27 (Araç / Yaya Yolu Bağımsız CQL Katman Ayrımı ve SLD Uyumlu Lejant):**
  - `campus_roads` tablosundaki tüm 164 kayıtta `highway_type` alanının eksiksiz (0 NULL) olduğu doğrulandı. `campus_roads.sld` ile birebir uyumlu CQL filtreleriyle **Araç Yolları** (`highway_type NOT IN ('footway','pedestrian','path','steps','cycleway')`) ve **Yaya Yolları** (`highway_type IN ('footway','pedestrian','path','steps','cycleway')`) iki bağımsız katman olarak ayrıldı.
  - Mevcut `gis/styles/*.sld` dosyaları onaysız değiştirilmedi (`R-10` korundu); katman paneli ve harita lejantı canlı SLD renkleriyle (`#DC2626`, `#3B82F6`/`#1E3A8A`, `#D97706`, `#059669`) birebir eşleştirildi. İsimsiz 138 binaya uydurma isim verilmedi; sonraki alt aşama için boş `issuesOverlay` vektör katmanı hazırlandı ve katman panelinde henüz aktif olmadığı açıkça belirtildi.
- **TK-28 (Ana Sayfa Gerçek Esentepe Önizlemesi ve Çevrimdışı Dayanıklılık):**
  - `frontend/pages/home.html` içindeki Aşama 6.1 temsili SVG çizimi kaldırıldı; `frontend/assets/js/pages/home.js` ile `/api/campus/config` + `/api/geoserver/wfs` (`vw_campus_boundary`, `campus_roads`, `campus_buildings`) üzerinden gerçek Esentepe Kampüsü geometrilerini sahte işaretçi/istatistik olmadan çizen responsive OpenLayers önizlemesi eklendi.
  - `/harita` üzerinde harici OSM karoları yüklenemediğinde (internet kesintisi) uygulamanın bozulmaması, uyarı bandı göstererek yerel GeoServer kampüs katmanlarıyla çalışmaya devam etmesi sağlandı.

### 2. Doğrulama Sonuçları (Aşama 6.3.1)
- **`.venv/bin/pytest -v`:** **39/39 PASSED** (önceki 37 test + 2 yeni Aşama 6.3.1 testi: gerçek ana sayfa/harita varlık & güvenlik kontrolleri + canlı GeoServer WFS coğrafi örtüşme ve WMS 1.3.0 CQL PNG doğrulaması).
- **`.venv/bin/ruff check backend tests scripts/create_admin.py`:** **0 hata (`All checks passed!`)**.
- **Headless Chrome CDP Canlı Tarayıcı ve Responsive Doğrulaması (`http://127.0.0.1:5000`):**
  - `/harita` (`1920×1080`, `1366×768`, `900×1024`, `390×844`) ve `/` (`1920×1080`, `390×844`): **0 konsol hatası, 0 JS istisnası, yatay taşma yok (`scrollWidth === innerWidth`)**.
  - Ağ doğrulaması: `/api/campus/config`, 4 bağımsız `/api/geoserver/wms` katmanı (`/harita`) ve 3 `/api/geoserver/wfs` GeoJSON katmanı (`/`) `200 OK`; harita üzerinde GeoServer katmanlarının OSM altlığıyla birebir coğrafi örtüştüğü ekran görüntüleriyle teyit edildi.
  - Katman paneli etkileşimi (`pedestrianRoads` bağımsız gizleme/gösterme, `vehicleRoads` etkilenmeden açık), mobil Harita/Liste geçişi ve `*openstreetmap.org*` engelli çevrimdışı senaryoda uyarı şeridi + 4 yerel WMS katmanının kesintisiz çalışması doğrulandı.
- **Kullanıcı Tarayıcı Doğrulaması ve Onay (14 Manuel Kontrol):** Ana sayfada gerçek kampüs haritasının görüntülenmesi, Tam Haritayı Aç bağlantısı, kampüsün ilk açılışta haritaya tamamen sığması, yakınlaştırma/uzaklaştırma, harita sürükleme, kampüse yeniden odaklanma, katman paneli aç/kapa, kampüs sınırı / bina / araç yolları / yaya yolları bağımsız yönetimi, OSM altlığı kapatıldığında yerel katmanların korunması, yakınlaştırıldığında mevcut bina isimlerinin görünmesi ve dinamik ölçek çubuğu kullanıcı tarafından manuel olarak doğrulandı ve Aşama 6.3.1 onaylandı.
- **SLD ve Açık Kontroller Kaydı:** Mevcut SLD stilleri şimdilik korunmuştur (`R-10`); sorun bildirimleri katmanı eklendikten sonra harita okunabilirliği ve renk yoğunluğu tekrar değerlendirilecektir. Ekran bazlı tamamlanan ve henüz yapılmayan responsive/erişilebilirlik kontrolleri (`320 px` dar mobil, `/giris`/`/kayit`/`/bildirimlerim`/`/yonetim*` responsive ve konsol kontrolleri) `docs/PROJE_DURUMU.md` tablosunda açık bırakılmış, `R-08`, `R-09` ve `R-10` riskleri korunmuştur.


---

## 2026-12-03 — Aşama 6.3.2: Sorun Bildirme, Konum Seçimi ve Mekânsal Doğrulama

### 1. Teknik Kararlar ve Yapılan Çalışmalar
- **TK-29 (Harita Konum Seçimi ve Metrik Jeodezik 30 m Tampon):**
  - `frontend/assets/js/map/location-picker.js` oluşturuldu. Harita tıklamasından alınan `EPSG:3857` koordinatı `ol.proj.toLonLat` ile `EPSG:4326` `(lon, lat)` değerine dönüştürülür.
  - Web Mercator projeksiyonundaki enlem bozulmasından kaçınmak için 30 m görsel tampon halkası doğrudan Mercator birimiyle değil, küresel jeodezik `ol.geom.Polygon.circular([lon, lat], 30, 64)` ile üretilip `EPSG:3857`'ye dönüştürüldü. Kesin mesafe doğrulaması daima PostGIS `/api/issues/nearby` sonucuna dayanır.
  - Kampüs içi geçerli nokta (`#142B49` + beyaz halo + 30 m kesikli mavi halka), kampüs dışı geçersiz nokta (`#B91C1C` kırmızı işaretçi, tampontsuz) ve oluşturulan bildirim işaretçisi mevcut bina/yol sembolojisinden net biçimde ayrıştırıldı.
- **TK-30 (Yarış Koşulu Korumalı Mekânsal Doğrulama ve Sentetik Veri İncelemesi):**
  - `backend/app/routes/issues.py` ve `db/migrations/003_spatial_analysis_views.sql` (`fn_find_nearby_similar_issues`) incelendi: hem `GET /api/issues/nearby` (`WHERE (%s OR n.is_synthetic = FALSE)`, varsayılan `include_synthetic=False`) hem `POST /api/issues` (`WHERE n.is_synthetic = FALSE`) sentetik test kayıtlarını gerçek benzer bildirim uyarılarından dışlıyor; tutarsızlık bulunmadı ve otomatik testle doğrulandı.
  - `frontend/assets/js/map/issue-report.js` içinde her konum/kategori değişikliğinde önceki `/api/issues/nearby` isteğini iptal eden `AbortController` + monoton `nearbySeq` sıra kontrolü uygulandı; doğrulama tamamlanmadan veya konum kampüs dışındayken gönderim engellenir.
- **TK-31 (Form Paneli, Fotoğraf Önizleme ve Veri Kaybı Koruması):**
  - `frontend/assets/js/components/nav.js` ve `frontend/pages/map.html` üzerindeki "Sorun Bildir" butonları tek akışa bağlandı; oturumsuz kullanıcılar `/giris?next=%2Fharita` adresine yönlendirilir.
  - Mevcut sol panel (`352 px` masaüstü / `320 px` tablet) haritadan ayrılmadan form paneline dönüşür; mobilde önce harita konum seçimi açılır, nokta seçilince forma geçilir. Kategoriler `/api/campus/config`'den dinamik gelir; JPEG/PNG/WEBP ≤ 5 MB fotoğraf önizleme/kaldırma, çift gönderim engeli, `401/403/413/422/400`/ağ hata yönetimi, satır-içi iptal onayı + `beforeunload` veri kaybı koruması ve başarılı kayıt sonucu özeti eklendi.

### 2. Doğrulama Sonuçları (Aşama 6.3.2)
- **`.venv/bin/pytest -v` (izole `kampus360_test` DB):** **42/42 PASSED** (önceki 39 test + 3 yeni Aşama 6.3.2 testi: form/jeodezik `Polygon.circular`/`AbortController` değişmezleri; kampüs içi/dışı, en yakın bina, 30 m aynı kategori / farklı kategori / >30 m dışı / sentetik kayıt izolasyonu; oturumsuz `401`, CSRF'siz `403`, eksik alan `400`, sahte fotoğraf `400`, >5 MB `413`, fotoğraflı `multipart/form-data` kayıt `201` ve PostGIS `ST_X`/`ST_Y` koordinat doğrulaması).
- **`.venv/bin/ruff check backend tests scripts/create_admin.py`:** **0 hata (`All checks passed!`)**.
- **Headless Chrome CDP Tarayıcı Doğrulaması (`http://127.0.0.1:5000`, yerel geliştirme DB'sine yazmadan):**
  - Oturumsuz `Sorun Bildir` -> `/giris?next=%2Fharita` yönlendirmesi doğrulandı.
  - Kampüs içi tıklama (`40.742134, 30.331007`), jeodezik `buffer_30m` + `selected_point` çizimi, `En yakın bina: Sakarya Üniversitesi M2 Binası (13 m)` gösterimi, kategori değişiminde `/api/issues/nearby` yenilenmesi, kampüs dışı tıklamada gönderim engeli, iptal onay kutusu ve 0 konsol/JS hatası doğrulandı.
  - `1920×1080`, `1366×768`, `900×1024` ve `390×844` (mobil `map -> list` geçişi) ekranlarında yatay taşma yok (`overflowX: false`).
- **Kullanıcı Tarayıcı Doğrulaması ve Onay:** Fotoğraflı ve fotoğrafsız bildirim oluşturma, kampüs sınırı doğrulaması, otomatik bina eşleştirme, fotoğraf önizleme, kayıt sonrası işaretçi gösterimi ve 30 m benzer bildirim uyarısı kullanıcı tarafından manuel olarak doğrulanmış ve Aşama 6.3.2 onaylanmıştır.
- **Kapsam Notu ve Veri Hijyeni Takibi:** Sayfa yenilendiğinde daha önce oluşturulan bildirimlerin haritada kalıcı olarak yeniden yüklenmesi ve `Bildirimlerim` ekranının bağlanması Aşama 6.3.3 kapsamına alınmıştır. Manuel oluşturulan geliştirme test bildirimleri ve fotoğrafları sonraki aşamalarda doğrulama için şimdilik korunmakta olup (`uploads/issues/` Git dışındadır), ileride gerçek analiz sonuçlarını etkilememesi için kontrollü temizleme veya sentetik ayrıştırma gereksinimi `docs/PROJE_DURUMU.md` takip listesine işlenmiştir. Henüz yapılmayan manuel kontroller ile `R-08`, `R-09` ve `R-10` riskleri açık tutulmuştur.


---

## 2026-12-03 — Aşama 6.3.3: Canlı Bildirim Listesi, Kalıcı İşaretçiler, Detay, Destekleme ve Bildirimlerim

### 1. Teknik Kararlar ve Yapılan Çalışmalar
- **TK-32 (Tek Kaynaklı Kalıcı Harita İşaretçileri ve Çift Çizim Engeli):**
  - `frontend/assets/js/map/issues-layer.js` ile mevcut `issuesOverlay` vektör katmanı `/api/issues` verisine bağlandı (`EPSG:4326 -> EPSG:3857`); `vw_issues_public` WMS ile çift çizim yapılmaz. Yeni bildirim oluşturulduğunda geçici ayrı işaretçi eklenmek yerine `/api/issues` üzerinden tek kaynaktan yenileme yapılıp yeni kaydın detay çekmecesi açılır.
  - `UI_UX_TASARIM.md` §2.3 beş durum rengine ek olarak koyu dış kontur (`#0F172A`), beyaz halka (`#FFFFFF`), durum sembolü (`•`, `…`, `◆`, `✓`, `×`) ve seçili odak etiketi eklendi. Katman panelinde (`layer-panel.js`) `Sorun Bildirimleri` bağımsız açılır-kapanır katman haline getirildi ve 5 durum lejantı eklendi.
- **TK-33 (Canlı Liste, Yarış-Koşulsuz Filtreleme ve R-09 Sayfalama Stratejisi):**
  - `frontend/pages/map.html` ve `frontend/assets/js/pages/map.js` içinde kategori, durum ve adlandırılmış bina filtreleri `AbortController` + `listSeq` korumasıyla harita ve listeyi eş zamanlı güncelleyecek biçimde bağlandı.
  - Backend'e onaysız dokunmadan R-09 `total_count` eksikliğine karşı `limit = PAGE_SIZE + 1` (`51`) sorgusuyla sonraki sayfa varlığı tespit edilir; `count` değeri asla bütün veri kümesi toplamı gibi sunulmaz ve sayfa kapsamı kullanıcıya açıkça belirtilir.
- **TK-34 (Ortak Detay Çekmecesi, Destekleme ve Bildirimlerim):**
  - `frontend/assets/js/components/issue-detail.js` oluşturuldu: `/harita` üzerinde haritayı kapatmayan `372 px` sağ detay çekmecesi (mobilde alttan panel), kronolojik durum geçmişi zaman çizelgesi, yalnızca izinli `photo_url` üzerinden fotoğraf görüntüleme (oturumsuz/yetkisiz durumda fotoğraf isteği atılmaz), CSRF korumalı `POST/DELETE /api/issues/<id>/support` (reddedilmiş kayıtlarda engelli, hata hâlinde sayı bozulmaz) ve 30 m benzer bildirim uyarısından formu kaybetmeden mevcut kaydı inceleme/destekleme bağlantısı tamamlandı.
  - `frontend/pages/my-issues.html` ve `frontend/assets/js/pages/my-issues.js` ile `/bildirimlerim` ekranı `/api/issues/mine` üzerine bağlandı; masaüstü tablo + mobil kart görünümü, durum filtresi, doğru sonuç sayısı, detay/tarihçe/izinli fotoğraf ve `/harita?bildirim=<id>` derin bağlantılı `Haritada Göster` akışı eklendi.

### 2. Doğrulama Sonuçları (Aşama 6.3.3)
- **`.venv/bin/pytest -v` (izole `kampus360_test` DB):** **44/44 PASSED** (önceki 42 test + 2 yeni Aşama 6.3.3 testi: etkin filtre/Bildirimlerim işaretlemesi + sentetik dışlama, kategori/sayfalama, detay/tarihçe, fotoğraf erişim yetkisi, destekleme/tekrar/geri alma/reddedilmiş engel ve `Bildirimlerim` kullanıcı izolasyonu).
- **`.venv/bin/ruff check backend tests scripts/create_admin.py`:** **0 hata (`All checks passed!`)**.
- **Headless Chrome CDP Doğrulaması (`http://127.0.0.1:5000`, salt okunur — yerel geliştirme verileri korunmuştur):**
  - İlk açılış ve F5 yenileme sonrası mevcut 4 yerel bildirim hem listede hem haritada (`4/4`) yüklendi; `Sorun Bildirimleri` katmanı bağımsız açılıp kapandı; sağ detay çekmecesi (`372 px`) ve zaman çizelgesi açıldı; durum filtresi liste ve haritayı (`0/0`) eş zamanlı güncelledi; oturumsuzda `0` fotoğraf isteği, `0` konsol/JS hatası doğrulandı.
  - Responsive matrisi (`1920×1080`, `1366×768`, `900×1024`, `390×844` ve önceki aşamadan açık kalan **`320×568` dar mobil** — `/harita`, `/`, `/giris`, `/kayit`): tümünde `overflowX: false`.
- **Kullanıcı Tarayıcı Doğrulaması ve Onay (19 Manuel Kontrol):** Kalıcı harita işaretçileri, F5 sonrası kayıtların yeniden yüklenmesi, filtreleme, harita-liste-detay senkronizasyonu, fotoğraf görüntüleme, destekleme, desteği geri alma, 30 m benzer bildirim akışı ve `Bildirimlerim` sayfası kullanıcı tarafından 19 manuel kontrolle doğrulandı ve Aşama 6.3.3 onaylandı.
- **Sonraki Aşama Kararları (R-08, R-09, R-10 ve Örtüşen İşaretçiler):**
  - `R-09`: Aşama 6.4 başında `/api/issues` ve `/api/admin/issues` uç noktalarına geriye dönük uyumlu `total_count` eklenmesi ve frontend sayfalamasının buna göre güncellenmesi planlandı (henüz uygulanmadı).
  - `R-10`: Mevcut SLD renklerinin bildirim işaretçileriyle görsel rekabeti doğrulandı; önerilen nötr harita sembolojisi ayrı bir görsel revizyon olarak değerlendirilecek (SLD dosyalarına dokunulmadı).
  - Birbirine çok yakın veya aynı koordinattaki bildirim işaretçilerinin seçilebilirliği ileride değerlendirilmek üzere takip listesine alındı; `R-08` açık tutuldu.
  - Yerel geliştirme hesapları, 4 manuel test bildirimi ve 1 yüklenen fotoğraf korundu; henüz yapılmayan ekran bazlı responsive/erişilebilirlik kontrolleri açık bırakıldı.


---

## 2026-12-03 — R-10 Harita Sembolojisi Revizyonu (Yardımcı Kampüs Referans Katmanları)

### 1. Uygulanan Kartografik Değişiklikler
- **TK-35 (Onaylı Dengeli Kartografik Referans Paleti — SLD + GeoServer + Frontend Tutarlılığı):**
  - İlk aşamada denenen nötr gri paletin (`#CBD5E1`/`#94A3B8`/`#C4A47C`) kullanıcı incelemesinde özellikle ana sayfa önizlemesinde fazla soluk bulunması üzerine ilk canlı tasarım ile yüksek okunabilirlik arasında dengeli palete geçildi:
  - `gis/styles/campus_boundary.sld`: `#0F766E` koyu camgöbeği kesikli çizgi (`2.5 px`, `8 4`) ve `%4` (`0.04`) dolgu opaklığı.
  - `gis/styles/campus_buildings.sld`: `#A3B9D4` yumuşak çelik-mavi dolgu (`%85` / `0.85` opaklık) ve `#52769B` (`1.0 px`) kenarlık; `MaxScaleDenominator: 12000` ve beyaz halolu bina etiketi kuralları aynen korundu.
  - `gis/styles/campus_roads.sld`: Araç yolları `#C9A36A` (`2.4 px`), yaya yolları `#459B85` kesikli çizgi (`1.8 px`, `5 3`).
  - `scripts/configure_geoserver.py` ile GeoServer üzerinde yayımlanan canlı `kampus360:campus_boundary`, `kampus360:campus_buildings` ve `kampus360:campus_roads` stilleri güncellendi (WFS `BASIC` salt okunur güvenlik ayarı korundu).
  - Ana sayfa WFS kampüs önizlemesi (`frontend/assets/js/pages/home.js`) ile OpenLayers katman paneli ve harita lejantı (`frontend/assets/js/map/geoserver-layers.js`, `frontend/assets/css/map.css`) birebir aynı dengeli palete eşleştirildi; 5 bildirim durum rengi, sembolü ve seçili işaretçi davranışı değiştirilmedi.
- **R-10 Kapsamında Kalan (Dokunulmayan) Diğer SLD Farkları:**
  - `gis/styles/issues_public.sld` (`vw_issues_public`): `open` (`#DC2626`), `planned` (`#2563EB`), `rejected` (`#64748B`) renkleri `UI_UX_TASARIM.md` §2.3 paletiyle (`#2563EB`, `#8B5CF6`, `#EF4444`) farklıdır; öğrenci haritası vektör `issuesOverlay` kullandığından etkilenmez, ancak QGIS / yönetici WMS kullanımında Aşama 6.4/6.5 öncesinde değerlendirilmelidir.
  - `gis/styles/issue_buffers_30m.sld`: Kırmızı (`#EF4444`/`#B91C1C`) dolgu/çizgi ile §5 önerisi yarı saydam mavi (`#60A5FA`) arasında fark mevcuttur; Aşama 6.5 öncesinde değerlendirilmelidir.

### 2. Karşılaştırmalı Doğrulama ve Test Sonuçları
- **Öncesi / Sonrası Sabit Kamera Karşılaştırması (Headless Chrome CDP):** `1920×1080` genel görünüm, `[30.3292, 40.7418]` `zoom=17.3` yakın ölçek (bina isimleri + bildirim işaretçileri), OSM kapalı + katman paneli açık görünüm, ana sayfa WFS önizlemesi ve `390×844` mobil görünümde karşılaştırmalı doğrulama yapıldı: bildirim işaretçileri binalar ve yollardan net biçimde ayrıştı, bina isimleri korundu, **0 konsol hatası ve 0 JS istisnası** gözlendi.
- **`.venv/bin/pytest -v`:** **44/44 PASSED**.
- **`.venv/bin/ruff check backend tests scripts/create_admin.py`:** **0 hata (`All checks passed!`)**.
- **Kullanıcı Onayı ve Takip Kaydı:** R-10 kapsamında uygulanan dengeli kartografik renk paleti kullanıcı tarafından tarayıcı incelemesiyle onaylandı; yardımcı kampüs katmanlarının semboloji revizyonu tamamlandı olarak kapatıldı. Kalan iki SLD uyumu (`issues_public.sld` -> **Aşama 6.4**, `issue_buffers_30m.sld` -> **Aşama 6.5**), `R-08`, `R-09` ve örtüşen bildirim işaretçilerinin seçilebilirliği takip listesinde açık tutulmuştur. Veritabanı geometrileri, SQL VIEW'lar, kullanıcı hesapları, 4 manuel test bildirimi ve 1 yüklenen fotoğraf değiştirilmeden korundu.


---

## 2026-12-03 — Aşama 6.4: Yönetici Genel Bakış, Bildirim Yönetimi, R-09 Sayfalama ve `issues_public.sld` Tutarlılığı

### 1. Teknik Kararlar ve Yapılan Çalışmalar
- **TK-36 (R-09 Geriye Dönük Uyumlu Toplam Sayı, Sayfalama ve Deterministik Sıralama):**
  - `backend/app/routes/issues.py` (`GET /api/issues`) ve `backend/app/routes/admin.py` (`GET /api/admin/issues`) uç noktalarına aynı `WHERE` koşullarıyla ayrı `SELECT COUNT(*) AS total_count` sorgusu eklendi; mevcut `count` alanının dönen kayıt sayısı anlamı korundu.
  - `GET /api/admin/issues` uç noktasına doğrulanmış `limit` (`1..250`, varsayılan `250`), `offset` (`>= 0`), `date_from > date_to` doğrulaması (`400`) ve deterministik `id` tie-breaker'lı `sort` parametresi (`priority` [geriye dönük uyumlu varsayılan], `newest`, `oldest`) eklendi.
  - Öğrenci `/harita` sayfası (`frontend/assets/js/pages/map.js`) `limit = PAGE_SIZE` (`50`) ve gerçek `total_count` verisine geçirildi (`Gösterilen: 1–4 / Toplam 4 bildirim`).
- **TK-37 (Yönetici Genel Bakış, R-08 Şeffaflığı ve Ortak Harita Yeniden Kullanımı):**
  - `frontend/pages/admin-dashboard.html` ve `frontend/assets/js/pages/admin-dashboard.js` geliştirildi: `GET /api/admin/stats` verisinden 6 tıklanabilir KPI kartı, ek kütüphanesiz erişilebilir HTML/CSS kategori yatay çubuk grafiği (0 kayıtta yanıltıcı grafik çizmez), `LIMIT 25` sınırı açıkça belirtilen bina bazlı özet ve mevcut ortak OpenLayers modülleriyle (`campus-config.js`, `campus-map.js`, `layer-panel.js`, `issues-layer.js`) dengeli kartografik palette canlı kampüs haritası eklendi.
  - `R-08` (SQL VIEW sentetik veri tutarsızlığı) Aşama 6.5 öncesi açık tutulduğu için `vw_issue_priority` skorları doğrulanmış analiz sonucu olarak gösterilmedi; alt tablo açık şeffaflık notuyla `GET /api/admin/issues?sort=newest&limit=10` üzerinden **Son Bildirimler** görünümüne bağlandı.
- **TK-38 (Bildirim Yönetimi, Ortak Detay/Durum Güncelleme ve Sentetik Kapsam Anahtarı):**
  - `frontend/assets/js/components/issue-detail.js` bileşeni `mode: "admin"` seçeneğiyle genişletildi: 5 durum geçişi, 1000 karakterlik sayaçlı yönetici notu, kaydetmeden önce geçiş özeti, çift gönderim engeli, CSRF korumalı `PATCH /api/admin/issues/<id>/status` ve başarı sonrası detay/zaman çizelgesi/liste/harita/istatistik eşzamanlı güncellemesi.
  - `frontend/pages/admin-issues.html` ve `frontend/assets/js/pages/admin-issues.js` ile çoklu filtreleme, tarih doğrulaması, URL sorgu desteği (KPI kart bağlantılarıyla uyumlu), `AbortController` yarış-koşulu koruması, `total_count` sayfalaması ve mobil kart düzeni uygulandı.
  - Yönetici üst çubuğundaki `.scope-pill` bileşeni etkileşimli `#admin-synthetic-toggle` anahtarına dönüştürüldü (varsayılan kapalı, `localStorage`/`sessionStorage` kullanılmaz; URL + bellek içi durum yönetimi). Öğrenci haritasının varsayılan kapsamı etkilenmez.
- **TK-39 (R-10 `issues_public.sld` Durum Renk Eşitlemesi):**
  - `gis/styles/issues_public.sld` içindeki beş durum rengi `UI_UX_TASARIM.md` §2.3 paletine (`open: #2563EB`, `in_review: #F59E0B`, `planned: #8B5CF6`, `resolved: #10B981`, `rejected: #EF4444` açık kural) güncellendi; `scripts/configure_geoserver.py` ile canlı GeoServer'a yayımlandı. Yardımcı kampüs SLD'leri ve `issue_buffers_30m.sld` değiştirilmedi.

### 2. Doğrulama Sonuçları (Aşama 6.4)
- **`.venv/bin/pytest -v` (izole `kampus360_test` DB):** **46/46 PASSED** (önceki 44 test + 2 yeni Aşama 6.4 testi: R-09 `total_count`/sayfalama/deterministik sıralama/tarih doğrulaması/sentetik tutarlılığı/RBAC-CSRF-1000 karakter durum güncelleme ve öğrenciye yansıması + `/yonetim` ve `/yonetim/bildirimler` işaretlemesi, `issues_public.sld` 5 renk kontrolü ve canlı GeoServer `vw_issues_public` WMS PNG).
- **`.venv/bin/ruff check backend tests scripts/create_admin.py`:** **0 hata (`All checks passed!`)**.
- **Headless Chrome CDP Çoklu Çözünürlük Doğrulaması (Yerel geliştirme DB ve 4 manuel test kaydı korunmuştur):**
  - Canlı `http://127.0.0.1:5000/harita` (salt okunur): R-09 `"Gösterilen: 1–4 / Toplam 4 bildirim"`, 4 kart / 4 işaretçi, `overflow: false`, 0 konsol hatası.
  - İzole `kampus360_test` geçici test sunucusu üzerinde `/yonetim` ve `/yonetim/bildirimler`: 6 KPI, kategori çubuk grafiği, bina özeti, harita işaretçileri, sentetik toggle aç/kapa (`3 -> 5 -> 3`), KPI->filtreli liste geçişi, detay çekmecesi ve `open -> in_review` durum güncellemesinin aktif `Durum = Yeni` filtresinden kaydı otomatik çıkarması doğrulandı.
  - Görsel incelemede tespit edilen `.alert[hidden]` gizleme kuralı eksikliği (`components.css`), `sprite.svg` içinde bulunmayan `icon-triangle-alert` referansı (`icon-info` ile değiştirildi) ve boş filtrede gizli `tbody` temizliği düzeltilip yeniden doğrulandı.
  - Responsive matrisi (`1920×1080`, `1366×768`, `900×1024`, `390×844`, `320×568`): `/yonetim` ve `/yonetim/bildirimler` sayfalarının tüm çözünürlüklerinde `overflow: false`, **0 konsol hatası ve 0 JS istisnası**.
- **Kullanıcı Tarayıcı Doğrulaması ve Onay (18 Manuel Kontrol):** Yönetici genel bakış ekranı, istatistik kartları, kategori dağılımı, bina bazlı özet, kampüs haritası, bildirim yönetimi, filtreleme, durum güncelleme ve sentetik veri kapsamı işlevleri kullanıcı tarafından **18 manuel kontrol** ile incelenerek onaylandı; mevcut UI/UX tasarımının korunmasına karar verildi.
- **Kapanış ve Açık Takipler:** `R-09` (`total_count` ve sayfalama) kapatıldı; `R-10` kapsamında yardımcı kampüs katmanları ve `issues_public.sld` tamamlandı (`issue_buffers_30m.sld` Aşama 6.5 için açık bırakıldı); `R-08` (sentetik veri ve mekânsal analiz tutarlılığı), örtüşen bildirim işaretçilerinin seçilebilirliği, manuel geliştirme test verilerinin teslim öncesi temizlenmesi ve henüz yapılmayan klavye/ekran okuyucu/dokunmatik erişilebilirlik kontrolleri açık tutuldu. Mevcut geliştirme hesapları, bildirimler, durum geçmişleri ve yüklenen fotoğraf değiştirilmeden korundu; R-08 çözümüne ve Aşama 6.5'e geçilmedi.


---

## 2026-12-03 — Aşama 6.5.1: Mekânsal Analiz Altyapısı, R-08 Çözümü ve Analiz API'leri

### 1. Veri Koruma ve Geri Dönüş Hazırlığı
- Migration `005` uygulanmadan önce proje deposu dışındaki `0700` izinli yedekleme klasörüne `pg_dump -Fc` ile `kampus360` veritabanı yedeği ve GeoServer `kampus360` çalışma alanı arşivi alındı (`chmod 600`); yedek dosyaları Git dışında tutulmaktadır.
- Mevcut 8 kullanıcı hesabı, 4 manuel geliştirme bildirimi (teknik olarak `is_synthetic = false`, ancak gerçek kampüs saha verisi sayılmamaktadır), 8 sentetik test kaydı, 7 durum geçmişi ve `uploads/issues/` içindeki 1 fotoğraf değiştirilmeden korundu.

### 2. Teknik Kararlar ve Yapılan Çalışmalar
- **TK-40 (`005_r08_scoped_spatial_analysis.sql` — R-08 Çözümü ve PostgreSQL En Az Yetki Tasarımı):**
  - Mevcut `001`–`004` migration dosyalarına dokunulmadan 4 parametrik PostGIS analiz fonksiyonu (`fn_building_issue_stats(BOOLEAN)`, `fn_issue_density_grid(BOOLEAN)`, `fn_issue_priority(BOOLEAN)`, `fn_issue_buffers_30m(BOOLEAN)`) oluşturuldu. Tüm fonksiyonlar varsayılan `p_include_synthetic = FALSE` ile yalnızca gerçek kayıtları, `TRUE` ile gerçek + sentetik kayıtları birlikte toplulaştırma/komşuluk sayımı/skorlama öncesinde filtreler.
  - **Önemli PostgreSQL Güvenlik Bulgusu:** PostgreSQL, VIEW içinden çağrılan fonksiyonların `EXECUTE` yetkisini çağıran kullanıcı (`kampus360_geoserver`) adına denetlemektedir. GeoServer hesabına gereksiz fonksiyon çalıştırma yetkisi vermemek için 4 yeni fonksiyonda `PUBLIC` ve `kampus360_geoserver` için `EXECUTE` tamamen kaldırıldı; 4 analiz VIEW'ı (`vw_building_issue_stats`, `vw_issue_density_grid`, `vw_issue_priority`, `vw_issue_buffers_30m`) ise mevcut ad, sütun, veri tipi (`VARCHAR(N)` cast korumalı) ve `EPSG:4326` SRID değerleri korunarak doğrudan saf SQL (`is_synthetic = FALSE`) ile tanımlandı. `vw_*` ile `fn_*(FALSE)` birebir eşitliği otomatik `EXCEPT` sorgusuyla doğrulandı.
- **TK-41 (100 m Yoğunluk Izgarasında Kenar/Köşe Çift Sayımının Giderilmesi):**
  - `ST_SquareGrid(100.0, boundary_32636)` ile üretilen komşu hücrelerin ortak kenar ve köşelerine düşen bildirimlerin `ST_Intersects` nedeniyle 2–4 kez sayılması riski giderildi. `fn_issue_density_grid` ve `vw_issue_density_grid` içinde `EPSG:32636` uzayında `DISTINCT ON (issue_id)` kullanılarak önce `[i*100, (i+1)*100) × [j*100, (j+1)*100)` yarı-açık hücresi, kampüs sınırında kırpılmışsa en küçük `(grid_i, grid_j, cell_id)` hücresi seçilir.
- **TK-42 (Yönetici Analiz ve Karar Destek API Sözleşmeleri):**
  - Mevcut 4 yönetici API'si (`backend/app/routes/admin.py`) güncellendi: `GET /api/admin/issues` (`fn_issue_priority(include_synthetic)` ile kapsam-tutarlı `sort=priority`), `GET /api/admin/priority` (`fn_issue_priority`), `GET /api/admin/clusters` (geriye dönük uyumlu `LineString` GeoJSON ve uç koordinatları), `GET /api/admin/buffer-analysis` (`EPSG:32636` `buffer_geometry` `Polygon`, `area_m2`, `in_campus`, konumlu kayıtlar).
  - Aşama 6.5.2 için 4 yeni salt okunur analiz uç noktası eklendi (`@admin_required`, varsayılan `include_synthetic=false`, `EPSG:4326` GeoJSON `FeatureCollection`): `GET /api/admin/analysis/points` (`max_points: 5000` + açık `total_count`/`returned_count`/`truncated`), `GET /api/admin/analysis/density-grid`, `GET /api/admin/analysis/building-stats` ve `GET /api/admin/analysis/buffers`.
  - Bakım önceliği formülü (`priority_weight * 15`, `min(sup, 20) * 3`, `min(nearby, 10) * 8`, `min(open_days, 30)`, eşikler `110`/`65`) ve akademik karar destek uyarısı aynen korundu.

### 3. Doğrulama Sonuçları (Aşama 6.5.1)
- **Migration Doğrulaması:** `bash scripts/apply_migrations.sh` ile `kampus360_test` ve `kampus360` yükseltmesi ile ikinci çalıştırmada idempotent atlama doğrulandı; ayrıca `kampus360_test` üzerinde `BEGIN..ROLLBACK` transactional DDL ile sıfırdan `001 -> 002 -> 003 -> 004 -> 005` temiz kurulum hatasız geçti.
- **Canlı Geliştirme DB Kapsam Karşılaştırması (`kampus360` — 4 `is_synthetic=false` + 8 `is_synthetic=true` [1'i `resolved`]):**
  - `fn_building_issue_stats`: `FALSE -> 4` / `TRUE -> 12`; `fn_issue_density_grid`: `FALSE -> 4` / `TRUE -> 12`; `fn_issue_priority`: `FALSE -> 4` / `TRUE -> 11`; `fn_issue_buffers_30m`: `FALSE -> 4` / `TRUE -> 11`.
  - `kampus360_geoserver` rolüyle 4 analiz VIEW'ından `SELECT` -> tümü `4` (yalnız gerçek kapsam); doğrudan `fn_issue_priority(TRUE)` çağrısı `permission denied` ile engellendi.
- **GeoServer Doğrulaması (`scripts/verify_geoserver.py`):** 8/8 katman WMS `GetCapabilities`, WMS `GetMap` PNG, WFS GeoJSON, CQL filtreleri (`vw_issues_public` `is_synthetic=false`: 4, `vw_issue_priority`: 4, `vw_issue_buffers_30m`: 4, `vw_issue_density_grid` aktif: 3, `vw_building_issue_stats` aktif: 3), kişisel veri dışlama ve WFS-T yazma engeli (`wfst_write_blocked: true`) geçti.
- **`.venv/bin/pytest -v` (izole `kampus360_test` DB):** **52/52 PASSED** (46 mevcut + 6 yeni Aşama 6.5.1 bağımsız doğrulama testi — 4 analiz VIEW'ı ile `fn_*(FALSE)` için kalıcı sütun şeması, SRID/geçerlilik ve simetrik `EXCEPT` eşitlik regresyon testi dahil).
- **`.venv/bin/ruff check backend tests scripts/create_admin.py scripts/verify_geoserver.py`:** **0 hata (`All checks passed!`)**.
- **Kullanıcı Onayı ve Kapanış:** Aşama 6.5.1 teknik raporu, R-08 çözümü, `005` migration, yeni PostGIS fonksiyonları, yönetici analiz API'leri ve GeoServer salt okunur güvenlik yaklaşımı kullanıcı tarafından onaylandı. `R-08` kapatıldı; `R-10` kapsamında yalnızca `issue_buffers_30m.sld` Aşama 6.5.2'ye açık bırakıldı; örtüşen işaretçiler, erişilebilirlik ve manuel geliştirme test verilerinin teslim öncesi temizlenmesi takip listesinde korundu. Mevcut geliştirme verileri ve yerel yedekler korundu; Aşama 6.5.2 veya 6.5.3'e geçilmedi.


---

### 2026-12-03 — Aşama 6.5.2: İnteraktif Mekânsal Analiz Merkezi ve R-10 Tampon Bölge Sembolojisi
- **R-10 Tampon Bölge Sembolojisi (`gis/styles/issue_buffers_30m.sld`):**
  - Eski kırmızı alarm renkleri (`#EF4444` / `#B91C1C`) yerine onaylı yumuşak mavi tampon paletine geçildi: `cluster_size >= 2` için `#60A5FA` (`0.25` dolgu opaklığı) ve `#2563EB` (`2.2 px`) düz kenarlık; tekil kayıtlar (`cluster_size = 1`) için `#60A5FA` (`0.20` dolgu opaklığı) ve `#2563EB` (`1.6 px`, `5 3`) kesikli kenarlık.
  - Diğer SLD dosyalarına, dengeli kampüs renklerine ve durum renklerine dokunulmadı; `scripts/configure_geoserver.py` ile canlı GeoServer güncellenip `scripts/verify_geoserver.py` (8/8 katman) ile doğrulandı ve `R-10` kapatıldı.
- **İnteraktif Mekânsal Analiz Merkezi (`/yonetim/analiz`):**
  - `frontend/pages/admin-analysis.html`, `frontend/assets/js/map/analysis-layers.js`, `frontend/assets/js/pages/admin-analysis.js`, `frontend/assets/js/map/layer-panel.js`, `frontend/assets/css/map.css` ve `frontend/assets/css/responsive.css` ile 6 analiz ailesi tek etkin analiz disipliniyle uygulandı.
  - Tüm analizler Aşama 6.5.1 kapsam-doğru R-08 GeoJSON API'lerini tüketir; sentetik veri geçişi (`#admin-synthetic-toggle`, varsayılan `include_synthetic=false`) harita, özet ve seçimle anlık senkronize edilir.
  - Isı haritasında (`ol.layer.Heatmap`, eşit ağırlık) `5000` sınır/`truncated` uyarısı; 100 m ızgarada `density_level`, 0 kayıt / kapalı kayıt ayrımı ve kırpılmış hücre notu; bina analizinde çift çizimi önlemek için referans bina WMS katmanının otomatik gizlenip çıkışta geri yüklenmesi; tampon analizinde hazır 30 m (`cluster_size` merkez dahil, örtüşen alan toplanmaz notu) ve etkileşimli 5–300 m (`in_campus=false` uyarısı, tüm durumlar vs aktif durumlar kapsam notu); benzer çiftlerde `LineString` + çift/benzersiz sayı ve sentetik çift ayrımı; bakım önceliği haritasında 4 skor bileşeni, akademik karar destek uyarısı ve durum renklerinden farklılık notu eksiksiz eklendi.
  - Seçili bildirimler mevcut ortak `createIssueDetailPanel({ mode: "admin" })` çekmecesine bağlandı; yeni bağımlılık/framework, `localStorage`/`sessionStorage` ve `.innerHTML` kullanılmadı.
- **Doğrulama Sonuçları:**
  - `pytest` (`test_stage652_admin_analysis_markup_no_placeholders_and_buffer_sld` eklendi): **53/53 PASSED**.
  - `ruff check backend tests scripts/create_admin.py scripts/verify_geoserver.py`: **0 hata**.
  - `scripts/verify_geoserver.py`: **8/8 katman** doğrulandı.
  - İzole `kampus360_test` sunucusu üzerinde Headless Chrome CDP: 6 analiz ailesi gerçek ve sentetik kapsamlarda test edildi; `1920×1080`, `1366×768`, `900×1024`, `390×844` ve `320×568` çözünürlüklerinde yatay taşma `false` ve **0 konsol/JS hatası** doğrulandı; 6 analizin ayrı ekran görüntüleri görsel olarak incelendi; canlı `/harita` salt okunur regresyonu geçti. Mevcut geliştirme veritabanı kayıtlarına ve yedeklere dokunulmadı.
- **Aşama 6.5.2 Kapanış ve Kullanıcı Onayı:**
  - Kullanıcı 6 mekânsal analiz türünü tarayıcı üzerinden inceleyerek **20 maddelik manuel kontrol listesini** tamamladı ve mevcut Mekânsal Analiz Merkezi tasarımını, analiz işlevlerini, sentetik veri kapsamını ve `issue_buffers_30m.sld` tampon sembolojisini onayladı.
  - Bakım önceliği orta seviye metinleri SQL formülü ve eşiklerine dokunulmadan ondalıklı skorları doğru kapsayacak biçimde `65 ≤ skor < 110` olarak güncellendi (`admin-analysis.js`, `analysis-layers.js`, dokümantasyon).
  - Eksik uç durum kontrolleri tamamlandı: (1) Isı haritası `5000` kayıt sınırı ve `truncated: true` uyarısı hem yeni `pytest` regresyon testi (`test_stage652_analysis_points_truncation_and_priority_medium_label`) hem de izole Chrome CDP testiyle doğrulandı; (2) hızlı kapsam/filtre değişikliklerinde `AbortController` + `reqSeq` yarış koşulu koruması (eski isteğin iptal edilip son kapsamın korunması) Chrome CDP ile doğrulandı; (3) ağ hatası durumunda katmanların temizlenmesi, hata kutusu ve `Tekrar Dene` ile tam toparlanma Chrome CDP ile doğrulandı (0 konsol/JS hatası).
  - `R-08`, `R-09` ve `R-10` risklerinin kapanışı korundu. Analiz panelinin kaydırma ergonomisi, mesafe etiketlerinin bina isimleriyle örtüşmesi ve çok yakın/örtüşen işaretçilerin seçilebilirliği maddeleri erişilebilirlik ve teslim öncesi test verisi hijyeniyle birlikte Aşama 6.6 takip listesine işlendi.
  - Son doğrulama: **54/54 `pytest`**, `ruff check` **0 hata**, `verify_geoserver.py` **8/8 katman**; geliştirme verileri, fotoğraf ve yedekler korundu; Aşama 6.5.3'e geçilmeden WSL Git üzerinden yerel commit alındı.


---

### 2026-12-03 — Aşama 6.5.3: Bakım Öncelikleri ve Karar Destek Sistemi
- **Bakım Öncelikleri Ekranı (`/yonetim/oncelikler`):**
  - `frontend/pages/admin-priority.html`, `frontend/assets/js/pages/admin-priority.js`, `frontend/assets/css/components.css` ve `frontend/assets/css/responsive.css` ile `GET /api/admin/priority` verisine bağlı karar destek ekranı oluşturuldu.
  - 4 tıklanabilir KPI kartı (Toplam Aktif, Yüksek `skor ≥ 110`, Orta `65 ≤ skor < 110`, Düşük `skor < 65`), açılıp kapanabilen **"Skor Nasıl Hesaplanıyor?"** açıklaması (teorik maksimum `245`, 4 bileşen formülü ve akademik uyarı), 4 renkli açıklanabilir yatay skor çubukları (`#2563EB` Kategori, `#0D9488` Destek, `#8B5CF6` Yakın tekrar, `#D97706` Süre) + etiketli sayısal değerler, 5 filtre + sıralama + sayfalama (`15`/sayfa), **Genel Sıra (`Genel #N`)** korunumu, sentetik veri anahtarı, `AbortController` + `loadSeq` yarış koşulu koruması, sıfır kayıt ve ağ hatası/`Tekrar Dene` akışı eklendi.
  - Ortak `createIssueDetailPanel({ mode: "admin" })` çekmecesi bağlandı; durum güncellemesi sonrası yakın komşuluk skorları dahil tüm öncelik verisi yeniden yüklenir ve çözülen/reddedilen kayıtlar listeden çıkarılır.
- **Analiz Haritası ve Genel Bakış Entegrasyonu:**
  - `frontend/assets/js/pages/admin-analysis.js` üzerinde `?analysis=priority` ve doğrulanmış `issue_id` URL parametresi desteği eklendi; ilgili bildirim odaklanıp seçilir, geçersiz veya kapsam dışı/çözülmüş `issue_id` için uyarı gösterilir. Diğer 5 analiz türüne dokunulmadı.
  - `frontend/pages/admin-dashboard.html` ve `frontend/assets/js/pages/admin-dashboard.js` içindeki geçici R-08 bekleniyor notu kaldırıldı; mevcut **Son Bildirimler** tablosu korunarak en yüksek skorlu ilk 5 aktif bildirim için kompakt **Öncelikli Bakım Talepleri** bölümü ve **Tüm Bakım Önceliklerini Gör** bağlantısı eklendi.
- **Doğrulama Sonuçları:**
  - `pytest` (`test_stage653_admin_priority_markup_dashboard_and_deterministic_api` eklendi): **55/55 PASSED**.
  - `ruff check backend tests scripts/create_admin.py scripts/verify_geoserver.py`: **0 hata**.
  - `scripts/verify_geoserver.py`: **8/8 katman** doğrulandı.
  - İzole `kampus360_test` sunucusu üzerinde Headless Chrome CDP: KPI eşleşmesi, formül açıklaması, 4 skor bileşeni, filtre/arama/sıralama/sayfalama, `Genel #N` korunumu, sentetik kapsam, yarış koşulu, sıfır kayıt, ağ hatası/`Tekrar Dene`, durum güncelleme sonrası yenileme, `/yonetim/analiz?analysis=priority&issue_id=...` odaklama + geçersiz/çözülmüş uyarıları, `/yonetim` ilk 5 öncelikli talep ve 5 çözünürlükte (`1920×1080`, `1366×768`, `900×1024`, `390×844`, `320×568`) yatay taşma `false` + **0 konsol/JS hatası** doğrulandı; canlı geliştirme veritabanı, fotoğraf ve yedekler korundu.
- **2026-12-04 — Aşama 6.5.3 Kapanış ve Kullanıcı Onayı:**
  - Kullanıcı Bakım Öncelikleri ve Karar Destek Sistemi ekranını tarayıcı üzerinde inceleyerek sentetik veri kapsamı, skor hesaplama açıklaması, öncelik kartlarıyla filtreleme, haritada odaklanma, bildirim detay çekmecesi ve yönetici genel bakışındaki öncelikli bakım talepleri bölümü için **6 son manuel kontrolü** tamamladı ve mevcut tasarımı ile işlevleri onayladı.
  - `R-08`, `R-09` ve `R-10` risklerinin kapanışı korundu; Bakım Öncelikleri ekranındaki sıralama seçim kutusu (`#prio-f-sort`) metin kesilmesi sorunu mevcut erişilebilirlik, mobil/dokunmatik kullanım, örtüşen işaretçiler, analiz paneli ergonomisi, etiket çakışması ve teslim öncesi geliştirme verisi hijyeni takipleriyle birlikte Aşama 6.6 takip listesine işlendi.
  - Kapanış doğrulaması: **55/55 `pytest`**, `ruff check` **0 hata**, `verify_geoserver.py` **8/8 katman**; geliştirme veritabanı, fotoğraf ve yerel yedekler korundu; Aşama 6.6'ya geçilmeden WSL Git üzerinden yerel commit alındı.


---

### 2026-12-04 — Aşama 6.6: Responsive, Erişilebilirlik, Hata Durumları ve Son Entegrasyon Kontrolleri
- **Örtüşen İşaretçilerin Seçilebilirliği (`frontend/assets/js/map/overlap-picker.js`):**
  - Öğrenci (`/harita`), yönetici genel bakış (`/yonetim`) ve mekânsal analiz (`/yonetim/analiz`: `priority`, `buffer_preset`, `buffer_interactive_issue`, `clusters`) haritalarında aynı koordinattaki veya piksel yakınlığındaki (`<= 18 px`) birden fazla işaretçiye tıklandığında erişilebilir, klavye (`ArrowDown`/`ArrowUp`/`Escape`) ve dokunmatik (`44 px`) uyumlu seçim listesi açılır; tek kayıtta doğrudan detay açma korunur; gerçek geometriler ve PostGIS hesapları değiştirilmez.
  - Ekran yakınlığı sayısal rozetinin PostGIS 30 m benzerlik analizinden ayrı olduğu arayüzde açıkça belirtildi; konum seçimi ve etkileşimli tampon merkezi seçimiyle çakışma oluşturulmadı.
- **Etiket Okunabilirliği, Analiz Paneli Ergonomisi ve Genel Tutarlılık:**
  - `clusters` vektör katmanında `declutter: true` etkinleştirildi; mesafe etiketleri seçili çiftte yüksek kontrastlı beyaz kutu/kenarlıkla her zaman, seçili olmayan çiftlerde yalnızca yüksek yakınlaştırmada (`resolution <= 1.0`) gösterildi (WMS raster bina etiketleriyle çakışma yönetimindeki teknik sınır korundu).
  - `/yonetim/analiz` sol panelinde analiz açıklaması açılır/kapanır `<details>` içine alındı, **Seçili Nesne** kartı özetin üstüne taşındı ve nesne seçildiğinde görünür alana otomatik kaydırma eklendi.
  - `/yonetim/oncelikler` sıralama seçim kutusundaki (`#prio-f-sort`) metin kesilmesi giderildi; uzun bildirim başlıklarında kelime ortasından kırılma engellendi.
- **Erişilebilirlik ve WCAG AA Kontrast Ölçümleri:**
  - `tokens.css` güncellendi (`--color-muted: #526277`, `--color-control-border: #8292A7`, `--radius-pill: 999px`). Gerçek Chrome DOM kontrast ölçümleri: normal metin `13.98:1`, ikincil metin `6.23:1`, birincil buton `5.17:1`, uyarı kutusu `6.37:1`, durum rozeti `5.49:1`, öncelik rozeti `4.88:1`, form kontrol kenarlığı `3.17:1`.
  - `login.html` ve `register.html` başlık sırası (`<h1>` ilk başlık) düzeltildi; `issue-detail.js` ve `nav.js` odak/Escape dönüşleri, mobilde `44×44 px` dokunmatik hedefler ve OpenLayers `prefers-reduced-motion` desteği tamamlandı.
- **Doğrulama Sonuçları:**
  - `pytest` (`test_stage66_overlap_picker_accessibility_and_ui_consistency` eklendi): **56/56 PASSED**.
  - `ruff check`: **0 hata**, `scripts/verify_geoserver.py`: **8/8 katman**.
  - İzole `kampus360_test` üzerinde Headless Chrome CDP: **9 sayfa × 5 çözünürlük = 45 görünümde 0 yatay taşma**, **0 etiketlenmemiş buton/girdi**, **0 konsol/JS hatası**, CDP `Accessibility.getFullAXTree` (`106` düğüm örneklemi), zoom `19.5` aynı koordinatlı örtüşme seçimi testi geçti. Gerçek fiziksel cihaz ve NVDA/ekran okuyucu kontrolleri manuel kullanıcı doğrulamasına açık bırakıldı; 4 manuel geliştirme bildiriminin veri hijyeni Aşama 7'ye bırakıldı.
- **2026-12-04 — Aşama 6.6 Yönetici Paneli Yerleşim Revizyonu (Sabit Sol Menü + Sabit Üst Çubuk + Bağımsız Kaydırma):**
  - Ortak CSS üzerinden (`frontend/assets/css/layout.css`, `frontend/assets/css/responsive.css`, `frontend/assets/css/map.css`) dört yönetici ekranında (`/yonetim`, `/yonetim/bildirimler`, `/yonetim/analiz`, `/yonetim/oncelikler`) `.admin-shell` yüksekliği `100vh`/`100dvh` ile sınırlandı ve `html:has(.admin-shell)` / `body:has(.admin-shell)` ile dış kaydırma engellenerek çift scrollbar önlendi.
  - `.admin-sidebar` ekran boyunca sabitlenirken `.admin-nav` kısa ekranlarda bağımsız kaydırılabilir kılındı (`min-height: 0; overflow-y: auto;`); `Kampüs Haritası` ve `Çıkış Yap` düğmeleri en altta sürekli erişilebilir hâle getirildi.
  - `.admin-topbar` `position: sticky; top: 0; z-index: 40;` ile üstte sabitlendi; `.admin-workspace` bağımsız tek dikey kaydırma konteyneri olarak `.admin-content` ve `.site-footer` altbilgisini birlikte kaydıracak şekilde düzenlendi; öğrenci sayfaları etkilenmedi.
  - İzole `kampus360_test` üzerinde Headless Chrome CDP ile 4 yönetici sayfası × 5 çözünürlük (`1920×1080`, `1366×768`, `900×1024`, `390×844`, `320×568` = 20 kontrol) + kısa ekran (`1366×380`) + mobil hamburger/Escape/odak testi doğrulandı: en aşağı kaydırmada `topbarTopAfter === 0`, `sidebarTopAfter === 0`, `outerVerticalScroll === false`, `horizontalOverflow === false`, `0` konsol hatası; `56/56 pytest`, `ruff check` `0` hata ve GeoServer `8/8` geçti.
- **2026-12-04 — Aşama 6.6 Kapanış ve Kullanıcı Onayı:**
  - Kullanıcı Aşama 6.6 kapsamında yapılan tüm iyileştirmeleri ve yönetici paneli sabit sol menü + sabit üst çubuk + bağımsız sağ içerik kaydırma yerleşim revizyonunu onayladı; **Aşama 6 (6.1–6.6)** bütünüyle tamamlandı ve onaylandı.
  - `R-08`, `R-09` ve `R-10` risklerinin kapanışı korundu; yapılmayan fiziksel dokunmatik mobil cihaz ve manuel ekran okuyucu (NVDA / VoiceOver) kontrolleri açık tutuldu (tam WCAG AA uyumluluğu iddia edilmez); 4 manuel geliştirme test bildiriminin veri hijyeni Aşama 7'ye açık bırakıldı.
  - Kapanış doğrulaması: **56/56 `pytest`**, `ruff check` **0 hata**, `verify_geoserver.py` **8/8 katman**; geliştirme veritabanı, fotoğraf ve yerel yedekler korundu; Aşama 7'ye geçilmeden WSL Git üzerinden yerel commit alındı.


---

### 2026-12-08 — Aşama 7: Otomatik Testler, CI/CD, Operasyon Betikleri, Güvenlik ve Web CBS İyileştirmeleri
- **Operasyon Betikleri, Lint ve Veri Hijyeni:**
  - `scripts/start_all.sh`, `scripts/stop_all.sh` ve `scripts/check_status.sh` (LF, `+x`, PostgreSQL + GeoServer + Flask sağlık/PID/RSS MB kontrolü) eklendi.
  - `scripts/build_qgis_project.py` içindeki 2 adet `E501` uyarısı düzeltildi.
  - Yerel `kampus360` geliştirme veritabanındaki 4 manuel geliştirme testi (`id 9–12`) `is_synthetic = TRUE` olarak işaretlendi (`12` sentetik / `0` gerçek kayıt); `docs/VERI_KAYNAKLARI.md` ve `scripts/verify_geoserver.py` güncellendi.
- **Hız Sınırlandırma (`IOG-05`) ve GitHub Actions CI/CD:**
  - Harici bağımlılık eklemeden iş parçacığı güvenli kayan pencere hız sınırlandırıcı (`backend/app/rate_limit.py`) oluşturuldu; `POST /api/auth/register`, `POST /api/auth/login` ve kullanıcı bazlı `POST /api/issues` uç noktalarında `429` + `Retry-After` uygulandı (`TestingConfig`'de varsayılan kapalı, hız sınırı testlerinde açık).
  - `.github/workflows/ci.yml` eklendi (`postgis/postgis:16-3.4` servis konteyneri, `ruff check .`, `bash -n scripts/*.sh`, migration, `load_gis_data.sh all` ve `KAMPUS360_SKIP_LIVE_GEOSERVER=1 pytest`).
- **Web CBS İyileştirmeleri (WMS `GetFeatureInfo`, Opaklık Kontrolü, GeoJSON/CSV Dışa Aktarma `IG-01`):**
  - `/harita` üzerinde işaretçi dışındaki bir kampüs binasına tıklandığında `fetchWmsBuildingFeatureInfo` ile GeoServer WMS `GetFeatureInfo` (JSON) sorgusu yapılarak `#map-building-info` kartında bina adı/türü ve hızlı filtre butonu gösterilmesi sağlandı (`R-02` dürüstlük kuralı korunarak isimsiz binalar `İsimsiz OSM binası (#id)` olarak gösterilir).
  - `campus-map.js` (`setLayerOpacity`/`getLayerOpacity`) ve `layer-panel.js` ile katman kontrol panelindeki her katman için `%10–%100` opaklık kaydırıcısı eklendi.
  - `GET /api/admin/issues/export` (UTF-8 BOM + formül enjeksiyon korumalı CSV ve `EPSG:4326` GeoJSON) ile `/yonetim/bildirimler` (CSV + GeoJSON indirme) ve `/yonetim/analiz` (6 analiz ailesi için `buildExportFeatureCollection` GeoJSON indirme) eklendi.
- **Doğrulama Sonuçları:**
  - `pytest -v`: **61/61 PASSED** (`tests/test_stage7_finalization.py` dahil), `ruff check .`: **0 hata**, `bash -n scripts/*.sh`: **0 hata**, `scripts/verify_geoserver.py`: **8/8 katman + WMS `GetFeatureInfo`**, `./scripts/check_status.sh`: tüm servisler `[OK]`.
  - Kullanıcı onayı olmadan `git commit`/`git push` yapılmadı; Aşama 7 kullanıcı onayı ve Aşama 8 (Akademik Çıktılar, Canlı Sunum Hazırlığı) başlangıcı beklenmektedir.

---

### 2026-12-08 — Aşama 7 Yerel Commit (`e2b3ce4`) ve Bildirim Sahibi Düzenleme / Silme Revizyonu
- **Aşama 7 Commit:** Kullanıcı onayıyla Aşama 7 değişiklikleri WSL Git üzerinden yerel olarak commit edildi (`e2b3ce4`).
- **Bildirim Sahibi Düzenleme & Silme (`PATCH` / `DELETE /api/issues/<id>`):**
  - `backend/app/routes/issues.py` içinde yalnızca bildirim sahibinin `status = 'open'` durumundaki kendi bildirimini güncellemesi (`PATCH`, başlık/açıklama/kategori) ve kalıcı silmesi (`DELETE`, `issue_supports`/`issue_status_history` cascade + diskteki fotoğrafın `delete_stored_photo` ile temizlenmesi) eklendi; başka kullanıcılarda `403`, yönetici işlemine alınmış (`in_review`, `planned`, `resolved`, `rejected`) kayıtlarda `409 Conflict` döndürülür.
  - `frontend/assets/js/components/issue-detail.js`, `components.css`, `pages/my-issues.js` ve `pages/map.js` üzerinden satır-içi düzenleme formu, satır-içi onaylı silme (`role="alertdialog"`) ve liste/harita anlık senkronizasyonu bağlandı.
  - `docs/API_DOKUMANTASYONU.md` güncellendi; `tests/test_issue_owner_edit_delete.py` eklendi.
  - Doğrulama: **`64/64 pytest PASSED`**, `ruff check .` **0 hata**, `./scripts/check_status.sh` tüm servisler `[OK]`. Yerel commit (`6cc2303`) tamamlandı ve Aşama 8'e geçildi.

### 2026-12-08 — Aşama 8: Akademik Çıktılar, Canlı Sunum Hazırlığı ve 300 DPI Harita Çıktıları
- **Kapsam ve Hedef:** Ders sonu teslimi, canlı demo akışı ve 300 DPI akademik harita çıktıları tamamlandı; `kampus360` geliştirme veritabanı temiz durumda (`0` bildirim, `8` kullanıcı hesabı) korundu.
- **README ve Canlı Sunum Rehberi:**
  - `README.md` kurulum adımları, servis yönetimi (`start_all.sh`, `check_status.sh`, `stop_all.sh`), test/linter komutları, harita üretim betikleri ve güncel dokümantasyon diziniyle baştan güncellendi.
  - `docs/CANLI_SUNUM_REHBERI.md` hazırlandı: ön kontrol, test/demo hesapları, canlı oluştur-düzenle-sil akışı, yönetici durum güncelleme ve geri temizleme adımları belgelendi.
- **300 DPI Akademik Harita Çıktıları (`gis/exports/`):**
  - `scripts/export_qgis_maps.py` QGIS Masaüstü 3.44 / PyQGIS düzeni için eklendi; Windows Uygulama Denetimi ilkesi `qgis._core` DLL yüklemesini headless ortamda engellediği için harici bağımlılık eklemeden canlı GeoServer WMS (`EPSG:3857`, R-10 SLD, `dpi:240`) + geri alınan (`ROLLBACK`) test işlemiyle dışa aktarılan sentetik PostGIS GeoJSON katmanlarını birleştiren `scripts/export_cartographic_maps.py` geliştirildi.
  - `gis/exports/01_esentepe_calisma_alani.png` ve `gis/exports/02_ornek_mekansal_analiz_sentetik.png` (`3508×2480 px`, A4 yatay, 300 DPI) üretildi; her iki çıktı görsel olarak incelenerek başlık, koordinat gratikülü, metrik ölçek çubuğu, kuzey oku, R-10 SLD lejant, sentetik veri uyarı şeridi ve ODbL 1.0 kaynakçasının çakışmasız render edildiği doğrulandı.
- **Son Teslim Durumu:** Aşama 8 doğrulamaları tamamlandı ve kullanıcı onayıyla yerel `git commit` işlemi gerçekleştirilerek proje sunuma ve son teslime hazır hâle getirildi.

### 2026-12-09 — Oturum Zaman Aşımı ve Güvenlik Kaydı
- **Çift Oturum Zaman Aşımı (`config.py`, `security.py`, `routes/auth.py`):**
  - Sunucu tarafında varsayılan **30 dakika hareketsizlik** (`SESSION_IDLE_TIMEOUT_SECONDS=1800`) ve **8 saat mutlak süre** (`SESSION_ABSOLUTE_TIMEOUT_SECONDS=28800`) eklendi (`.env.example` ve `docs/API_DOKUMANTASYONU.md` güncellendi).
  - Giriş anında oturuma `login_at` ve `last_active_at` zaman damgaları yazılır; süresi dolan veya zaman damgasız eski oturum çerezleri `load_current_user()` tarafından otomatik temizlenir, korumalı uç noktalar `401` + `session_expired: true` döndürür, aktif kullanımda `last_active_at` kayan pencere olarak yenilenir.
- **Korumalı Sayfa Yönlendirmesi (`api.js`, `auth.js`, `shell.js`, `login.js`):**
  - `401 session_expired` yanıtında ve sekme uzun süre sonra tekrar görünür olduğunda (`visibilitychange`) `/bildirimlerim` ve `/yonetim*` sayfalarında kullanıcı *"Oturum süreniz doldu. Lütfen tekrar giriş yapın."* mesajıyla `/giris` ekranına yönlendirilir.
- **Doğrulama ve Kayıt Noktası:** `tests/test_session_timeout.py` (5 test) dahil **`70/70 pytest PASSED`**, `ruff check .` **0 hata**, `./scripts/check_status.sh` tüm servisler `[OK]`; UI/UX revizyonu öncesi temiz kayıt noktası oluşturuldu.

### 2026-12-09 — Arayüz (UI/UX) Sadeleştirme ve Modernizasyon Revizyonu (Paket 1–3)
- **Ortak Kabuk, Görsel Hiyerarşi ve Geri Bildirim (Paket 1 + 3):**
  - `frontend/assets/icons/sprite.svg` içine `icon-chevron-down` ve `icon-navigation` simgeleri eklendi; `frontend/assets/js/components/ui.js` içine `showToast()`, `createSkeletonRows()` ve `createSkeletonCards()` yardımcıları eklendi.
  - `frontend/assets/js/components/nav.js` üzerinden üst çubuktaki tekrarlayan hızlı çıkış butonu ve yönetici açılır menüsündeki yineleyen sayfa bağlantıları sadeleştirildi.
  - `tokens.css`, `components.css`, `layout.css`, `map.css` ve `responsive.css` dosyalarında sakin arayüz (quiet chrome), `tabular-nums`, toast bildirim yığını, iskelet yükleme animasyonları, katlanabilir kontrol panelleri ve overlay detay çekmecesi stilleri eklendi.
- **Yönetici Paneli Sadeleştirmesi (Paket 1):**
  - `/yonetim` (`admin-dashboard.html` / `admin-dashboard.js`): 4 odaklı KPI kartı ve çözüm oranı göstergesi, kompakt kapsam şeridi (`Gerçek` / `Gerçek + Test`) ve sekmeli `Öncelikli İlk 5 / Son Bildirimler` kartı düzenlendi.
  - `/yonetim/bildirimler` (`admin-issues.html` / `admin-issues.js`): hızlı durum sekmeleri, başlık/`#id` araması, katlanabilir ikincil filtre paneli, tek `Dışa Aktar ▾` açılır menüsü (CSV + GeoJSON) ve overlay detay çekmecesi eklendi.
  - `/yonetim/analiz` (`admin-analysis.html` / `admin-analysis.js`): 2 sütunlu analiz kartı seçicisi, varsayılan kapalı bilgi detayı ve haritayı `updateSize()` ile güncelleyen katlanabilir sol kontrol paneli eklendi.
  - `/yonetim/oncelik` (`admin-priority.html` / `admin-priority.js`): zorunlu akademik uyarıyı koruyan tek satırlık uyarı şeridi, katlanabilir ikincil filtreler ve birleşik `Öncelik Skoru` hücreli 7 sütunlu tablo uygulandı.
- **Öğrenci / Genel Kullanıcı Deneyimi (Paket 2):**
  - `/harita` (`map.html`, `map.js`, `issue-report.js`): ince altbilgi (`page-map`), tek üst çubuk birincil `+ Sorun Bildir` CTA'sı, daraltılabilir yan panel, arama + hızlı durum çipleri + katlanabilir ikincil filtreler, 2 sütunlu kategori çipleri, sürükle-bırak fotoğraf yükleme alanı ve Geolocation tabanlı `Konumuma Git` butonu eklendi.
  - `/bildirimlerim` (`my-issues.html` / `my-issues.js`) ve `/` (`home.html`): özet istatistik şeridi, yatay durum sekmeleri, overlay çekmece ve birleştirilmiş harita önizleme alt şeridi eklendi.
- **Doğrulama:** `tests/test_ui_redesign.py` (3 regresyon testi) ve güncellenen `tests/test_frontend_routes.py` dahil **`73/73 pytest PASSED`**, `ruff check .` **0 hata**; backend API uç noktaları ve veritabanı şeması değiştirilmedi.
