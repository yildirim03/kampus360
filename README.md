# Kampüs360

**Web CBS Tabanlı Kampüs Sorun Bildirim ve Mekânsal Karar Destek Sistemi**

Kampüs360, üniversite kampüslerindeki fiziksel ve altyapısal sorunların (bozuk kaldırım, aydınlatma arızası, internet erişim problemi, erişilebilirlik engeli vb.) harita tabanlı olarak bildirilmesini, takip edilmesini ve mekânsal analizlerle bakım-onarım önceliklendirmesine destek sağlanmasını amaçlayan açık kaynaklı bir Web CBS uygulamasıdır.

> **Akademik Bilgilendirme:** Bu proje, Sakarya Üniversitesi Bilgisayar Mühendisliği Bölümü Coğrafi Bilgi Sistemleri dersi final projesi kapsamında geliştirilmiştir. Pilot çalışma bölgesi **Sakarya Üniversitesi Esentepe Kampüsü**dür. Üniversitenin resmî bir sistemiyle entegrasyon yapılmadığı sürece resmî kurumsal hizmet niteliği taşımaz.

---

## Temel Özellikler

- **Öğrenci / Kampüs Kullanıcısı Tarafı:**
  - Canlı OpenLayers kampüs haritası (`/harita`): OSM altlık, GeoServer `ImageWMS` (`CQL_FILTER` ile araç/yaya yolu ayrımı), katman görünürlüğü ve `%10–%100` opaklık kontrolü, `GeoServer WMS GetFeatureInfo` ile harita üzerinde bina sorgulama
  - Harita üzerinden konum seçerek fotoğraf (Pillow doğrulaması + EXIF temizleme), kategori ve açıklama ile sorun bildirimi oluşturma (`POST /api/issues`)
  - PostGIS kampüs sınırı doğrulaması (`ST_Covers`), otomatik en yakın bina eşleştirme (`fn_find_nearest_building`) ve 30 m benzer bildirim uyarısı
  - Mevcut bildirimleri harita (ekran yakınlığı rozetli örtüşen işaretçi seçicisiyle) ve liste üzerinde görüntüleme, destekleme/desteği geri alma ve `Bildirimlerim` (`/bildirimlerim`) takibi
  - Yalnızca bildirim sahibinin henüz işleme alınmamış (`Yeni` / `open`) bildirimini düzenleme (`PATCH /api/issues/<id>`) ve kalıcı olarak silme (`DELETE /api/issues/<id>`)
- **Yönetici / Karar Destek Tarafı:**
  - Çoklu filtreli ve sayfalı Bildirim Yönetimi (`/yonetim/bildirimler`), durum güncelleme (`issue_status_history`), UTF-8 BOM + formül korumalı **CSV** ve `EPSG:4326` **GeoJSON dışa aktarma (`IG-01`)**
  - **İnteraktif Mekânsal Analiz Merkezi** (`/yonetim/analiz`): 6 analiz ailesi (Isı Haritası, `EPSG:32636` 100 m × 100 m Yoğunluk Izgarası, Bina Bazlı Tematik Analiz, 30 m ve Etkileşimli 5–300 m Tampon Bölge, ≤ 30 m Benzer Sorun Çiftleri, Bakım Önceliği Haritası) + her analiz için **GeoJSON dışa aktarma**
  - **Bakım Öncelikleri ve Karar Destek** (`/yonetim/oncelikler`): 4 bileşenli açıklanabilir skor (`Kategori + Destek + Yakın Tekrar + Süre`) ve sentetik veri kapsam ayrımı (`R-08`)
- **CBS, Güvenlik ve Operasyon Altyapısı:**
  - OpenStreetMap tabanlı doğrulanmış GeoPackage (`gis/processed/esentepe_kampus.gpkg`), QGIS 3.44 projesi (`gis/qgis/kampus360_esentepe.qgz`) ve 300 DPI harita çıktıları (`gis/exports/`)
  - GeoServer 2.28 (`kampus360` workspace, 8 katman, 8 SLD) ve Flask üzerinde salt okunur, katman whitelist'li, `CQL_FILTER` doğrulamalı GeoServer proxy
  - 3 ayrı en az yetkili PostgreSQL rolü, `HttpOnly` + CSRF oturum güvenliği, kayan pencere hız sınırlandırma (`IOG-05`), `pytest` otomatik test paketi ve GitHub Actions CI

---

## Teknoloji Yığını

| Katman | Teknoloji |
| :--- | :--- |
| Ön Yüz (Web CBS) | HTML5, CSS3, yalın JavaScript (ES6+), OpenLayers 10 |
| Arka Yüz (REST API) | Python 3.12, Flask |
| Konumsal Veritabanı | PostgreSQL 16 + PostGIS 3.4 |
| Harita Sunucusu | GeoServer 2.28 (WMS, WFS, CQL, SLD) |
| Coğrafi Veri Hazırlama | QGIS 3.44, GDAL/OGR 3.8 |
| Coğrafi Veri Kaynağı | OpenStreetMap (ODbL 1.0) |
| Test ve DevOps | `pytest`, `ruff`, GitHub Actions CI, Bash operasyon betikleri |

---

## Kurulum ve Çalıştırma Rehberi (WSL Ubuntu 24.04)

### 1. İlk Kurulum (Bir Kez)

```bash
cd ~/kampus360

# Python sanal ortamı ve bağımlılıklar
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt -r backend/requirements-dev.txt

# PostgreSQL + PostGIS güvenli kurulumu (3 rol, kampus360 + kampus360_test, .env)
sudo service postgresql start
sudo bash scripts/setup_postgres.sh

# Şema ve PostGIS analiz migration'ları
bash scripts/apply_migrations.sh all

# SAÜ Esentepe coğrafi verilerinin PostGIS'e aktarımı
bash scripts/load_gis_data.sh all

# GeoServer çalışma alanı, datastore, 8 katman ve 8 SLD kurulumu
./scripts/start_geoserver.sh
.venv/bin/python scripts/configure_geoserver.py

# İlk yönetici hesabını oluşturma (etkileşimli parola girişi)
.venv/bin/python scripts/create_admin.py
```

### 2. Günlük Çalıştırma, Durum Kontrolü ve Durdurma

```bash
cd ~/kampus360

# Tüm servisleri tek komutla başlat (PostgreSQL kontrolü + GeoServer + Flask)
./scripts/start_all.sh

# Sağlık, HTTP, PID ve RAM kullanımını kontrol et
./scripts/check_status.sh

# Uygulama servislerini (Flask + GeoServer) temiz kapat
./scripts/stop_all.sh
```

- **Web Uygulaması:** `http://127.0.0.1:5000`
- **GeoServer Paneli:** `http://127.0.0.1:8080/geoserver`

### 3. İsteğe Bağlı Sentetik Demo Verisi

Sunum veya mekânsal analiz provası için `is_synthetic = TRUE` bayraklı örnek kayıtları yüklemek veya temizlemek için:

```bash
.venv/bin/python scripts/seed_synthetic_spatial_demo.py --seed
.venv/bin/python scripts/seed_synthetic_spatial_demo.py --clean
```

---

## Otomatik Testler, Lint ve GeoServer Doğrulaması

```bash
cd ~/kampus360

# Kod stili / lint (0 hata)
.venv/bin/ruff check .

# Kabuk betikleri sözdizimi kontrolü
bash -n scripts/*.sh

# İzole kampus360_test veritabanında tam otomatik test paketi
.venv/bin/pytest -v

# Canlı GeoServer WMS / WFS / CQL_FILTER / GetFeatureInfo / WFS-T engel doğrulaması
.venv/bin/python scripts/verify_geoserver.py
```

GitHub Actions iş akışı [`.github/workflows/ci.yml`](.github/workflows/ci.yml), her `push` ve `pull_request` işleminde `postgis/postgis:16-3.4` üzerinde `ruff check .`, `bash -n scripts/*.sh`, migration, GIS aktarımı ve `pytest` adımlarını otomatik çalıştırır.

---

## QGIS Projesi ve Akademik Harita Çıktıları

- **QGIS Masaüstü Projesi:** `gis/qgis/kampus360_esentepe.qgz` (`scripts/build_qgis_project.py`)
- **300 DPI Akademik Harita Çıktıları (A4 Yatay, `3508×2480 px`):**
  - `gis/exports/01_esentepe_calisma_alani.png` — SAÜ Esentepe Kampüsü Çalışma Alanı Haritası
  - `gis/exports/02_ornek_mekansal_analiz_sentetik.png` — Örnek PostGIS Mekânsal Analiz Haritası (`[SENTETİK TEST VERİSİ]`)
- **Üretim Betikleri:**
  - `scripts/export_cartographic_maps.py` — Canlı GeoServer WMS (`EPSG:3857`, `FORMAT_OPTIONS=dpi:240`) + geçici PostGIS GeoJSON katmanlarıyla Ubuntu/WSL ortamında doğrudan çalışan kartografik PNG üreticisi
  - `scripts/export_qgis_maps.py` — QGIS Masaüstü Python konsolu / PyQGIS 3.44 düzenleyici betiği (`QGIS 3.44` DLL politikası kısıtlı olmayan sistemlerde)

WSL ortamında harita çıktılarını yeniden üretmek için:

```bash
.venv/bin/python scripts/export_cartographic_maps.py --synthetic-dir <geojson_klasoru>
```

---

## Proje Dokümantasyonu

Projenin tüm planlama, mimari, veri, test ve sunum belgeleri `docs/` klasöründe tutulmaktadır:

- [Canlı Sunum ve Demo Rehberi](docs/CANLI_SUNUM_REHBERI.md) — Zamanlı sunum senaryosu, F12 WMS/WFS demosu, kesinti yedek planı ve jüri Q&A
- [Proje Planı](docs/PROJE_PLANI.md) — Aşamalar, bağımlılıklar ve kabul kriterleri
- [Gereksinimler](docs/GEREKSINIMLER.md) — MVP, isteğe bağlı ve gelecek sürüm kapsamı
- [Sistem Mimarisi](docs/MIMARI.md) — Bileşen diyagramı, veritabanı, CBS ve güvenlik tasarımı
- [UI/UX Tasarım Şartnamesi](docs/UI_UX_TASARIM.md) — Kurumsal mavi tasarım sistemi, bilgi mimarisi ve ekran kuralları
- [REST API Dokümantasyonu](docs/API_DOKUMANTASYONU.md) — Kimlik doğrulama, sorun bildirimi, yönetici karar destek, dışa aktarma ve GeoServer proxy uç noktaları
- [Mekânsal Analiz ve QGIS Rehberi](docs/MEKANSAL_ANALIZ_VE_QGIS_REHBERI.md) — PostGIS analizleri, öncelik modeli ve QGIS canlı sunum adımları
- [Veri Kaynakları](docs/VERI_KAYNAKLARI.md) — Coğrafi veri kaynakları, kalite kontrol ve doğrulama durumu
- [Test Planı](docs/TEST_PLANI.md) — Birim, entegrasyon, CBS ve kullanıcı kabul test stratejisi
- [Geliştirme Günlüğü](docs/GELISTIRME_GUNLUGU.md) — Oturum bazlı çalışma kayıtları ve teknik kararlar
- [Proje Durumu](docs/PROJE_DURUMU.md) — Güncel aşama, tamamlanan adımlar ve açık riskler

---

## Lisans ve Veri Atıfı

- Harita altlık ve vektör verileri OpenStreetMap katkıcılarına (`© OpenStreetMap contributors`, ODbL 1.0) atıfla kullanılmaktadır.
