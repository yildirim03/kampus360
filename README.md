<div align="center">

# Kampüs360

**Web CBS Tabanlı Kampüs Sorun Bildirim ve Mekânsal Karar Destek Sistemi**

[![Kampüs360 CI](https://github.com/yildirim03/kampus360/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/yildirim03/kampus360/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1-000000?logo=flask&logoColor=white)
![PostgreSQL PostGIS](https://img.shields.io/badge/PostgreSQL%2016-PostGIS%203.4-4169E1?logo=postgresql&logoColor=white)
![GeoServer](https://img.shields.io/badge/GeoServer-2.28-2E7D32)
![OpenLayers](https://img.shields.io/badge/OpenLayers-10-1F6B75)
![QGIS](https://img.shields.io/badge/QGIS-3.44-589632?logo=qgis&logoColor=white)
![OSM ODbL](https://img.shields.io/badge/Veri-OpenStreetMap%20(ODbL%201.0)-7EBC6F?logo=openstreetmap&logoColor=white)

[Özellikler](#temel-%C3%B6zellikler) · [Ekran Görüntüleri](#ekran-g%C3%B6r%C3%BCnt%C3%BCleri) · [Mimari](#sistem-mimarisi-ve-koordinat-sistemi-ak%C4%B1%C5%9F%C4%B1) · [Mekânsal Analizler](#mek%C3%A2nsal-analizler-ve-bak%C4%B1m-%C3%B6ncelik-modeli) · [Kurulum](#kurulum-%C3%A7al%C4%B1%C5%9Ft%C4%B1rma-ve-testler) · [Dokümantasyon](#dok%C3%BCmantasyon-haritas%C4%B1)

<br>

<img src="docs/images/student-map.png" alt="Kampüs360 Canlı Esentepe Kampüsü Web CBS Haritası" width="100%">

</div>

> [!NOTE]
> **Akademik Bilgilendirme:** Kampüs360, Sakarya Üniversitesi Bilgisayar Mühendisliği Bölümü *Coğrafi Bilgi Sistemlerine Giriş* dersi kapsamında geliştirilmiş açık kaynaklı bir **akademik pilot Web CBS uygulamasıdır**. Pilot çalışma bölgesi **Sakarya Üniversitesi Esentepe Kampüsü**dür. Üniversitenin resmî bir sistemiyle entegre edilmediği sürece resmî kurumsal hizmet niteliği taşımaz.

---

## Proje Özeti (Sayılarla Kampüs360)

Kampüs360, üniversite kampüslerindeki fiziksel ve altyapısal sorunların (bozuk kaldırım/rampa, aydınlatma arızası, internet kesintisi, erişilebilirlik engeli vb.) konum doğrulamalı olarak bildirilmesini, takip edilmesini ve PostGIS tabanlı mekânsal analizlerle bakım önceliklendirmesine karar desteği sağlanmasını amaçlar.

| Ölçüt | Doğrulanmış Kapsam |
| :--- | :--- |
| **Pilot Çalışma Alanı** | SAÜ Esentepe Kampüsü — **129,19 ha** doğrulanmış kampüs sınırı (`OSM way/216324005`) |
| **Vektör Referans Verisi** | **181** bina (`10,65 ha`, 43 adlandırılmış / 138 isimsiz) · **164** yol (`24,24 km`: 102 araç + 62 yaya) |
| **Harita Sunucusu (GeoServer)** | `kampus360` çalışma alanı · **8** yayınlanmış katman & **8** SLD stili (WMS / WFS / CQL) |
| **Mekânsal Analiz Merkezi** | **6** etkileşimli analiz ailesi · 4 bileşenli açıklanabilir bakım öncelik skoru · GeoJSON / CSV çıktı |
| **Test ve Kalite Güvencesi** | **73** otomatik `pytest` testi · `ruff` 0 lint hatası · GitHub Actions CI (`postgis:16-3.4`) |

---

## Temel Özellikler

### Öğrenci ve Kampüs Kullanıcısı Arayüzü (`/harita`, `/bildirimlerim`)
- **Canlı Web CBS Haritası:** OpenLayers 10 üzerinde OpenStreetMap altlığı, GeoServer `ImageWMS` katmanları (`CQL_FILTER` ile araç/yaya yolu ayrımı), bağımsız katman görünürlüğü ve `%10–%100` opaklık kontrolü.
- **WMS `GetFeatureInfo` Bina Sorgulama:** Haritada binalara tıklandığında bina adı, türü ve OSM kimliğiyle bilgi kartı açılır; tek tıkla o binaya ait bildirimler filtrelenebilir.
- **Konum Doğrulamalı Sorun Bildirimi:** Harita üzerinden konum seçildiğinde PostGIS `ST_Covers` (`fn_is_point_in_campus`) kampüs sınırı denetimi yapılır, `fn_find_nearest_building` ile en yakın bina eşleştirilir ve 30 m çevrede aynı kategoride açık benzer bildirim varsa kullanıcı uyarılır.
- **Güvenli Fotoğraf Yükleme:** Pillow ile gerçek görüntü başlığı doğrulaması, en fazla `5 MB` / `1600 px` yeniden ölçeklendirme, UUID dosya adı ve EXIF/GPS meta veri temizliği uygulanır.
- **Örtüşen İşaretçi Seçicisi & Bildirim Yönetimi:** Aynı noktaya veya ekranda `≤ 18 px` yakına düşen işaretçiler sayısal rozetle gruplanır (`overlap-picker`); kullanıcılar bildirimleri destekleyebilir ve yalnızca henüz `Yeni` (`open`) durumundaki kendi kayıtlarını düzenleyip (`PATCH`) silebilir (`DELETE`).

### Yönetici ve Karar Destek Paneli (`/yonetim`, `/yonetim/bildirimler`, `/yonetim/analiz`, `/yonetim/oncelikler`)
- **Yönetim & Rol Erişimi:** Yönetici hesabı hem yönetim panellerini kullanabilir hem de üst/yan menüden haritada sorun bildirebilir ve kendi bildirimlerini izleyebilir.
- **Bildirim Yönetimi ve Dışa Aktarma (`IG-01`):** Çoklu filtreleme, sunucu taraflı sayfalama (`R-09`), durum geçmişi kaydı (`issue_status_history`), UTF-8 BOM + formül korumalı **CSV** ve `EPSG:4326` **GeoJSON** indirme desteği.
- **İnteraktif Mekânsal Analiz Merkezi:** 6 analiz ailesinin tamamı (Isı Haritası, 100 m Izgara, Bina Analizi, 30 m ve 5–300 m Etkileşimli Tampon Bölge, ≤ 30 m Benzer Çiftler, Bakım Önceliği) haritada çizilir ve tek tıkla GeoJSON olarak indirilebilir.
- **Gerçek / Sentetik Veri Kapsam Ayrımı (`R-08`):** Öğrenci haritası varsayılan olarak yalnızca gerçek kayıtları (`is_synthetic = FALSE`) gösterirken yönetici ekranları `Gerçek` ve `Gerçek + Test` kapsamları arasında anlık geçiş yapar.

### Güvenlik ve Operasyon Altyapısı
- **En Az Yetkili Veritabanı Rolleri:** `kampus360_app` (uygulama), `kampus360_test_app` (yalnızca izole `kampus360_test`) ve `kampus360_geoserver` (yalnızca anonimleştirilmiş katmanlara salt okunur `SELECT`).
- **Salt Okunur GeoServer Proxy:** Tarayıcı doğrudan `:8080` portuna erişmez; `/api/geoserver/*` yalnızca izinli 8 katmana, yalnızca `GET` isteklerine (`WFS-T` kapalı) ve doğrulanmış `CQL_FILTER` ifadelerine izin verir.
- **Oturum, Kimlik ve Hız Güvenliği:** `scrypt` parola özeti, `HttpOnly` + `SameSite=Lax` + `X-CSRF-Token` koruması, **30 dk** hareketsizlik / **8 saat** mutlak oturum zaman aşımı ve kayan pencere hız sınırlandırma (`429 Retry-After`).

---

## Ekran Görüntüleri

> [!IMPORTANT]
> Aşağıdaki yönetici bildirim ve analiz ekranlarında görünen kayıtlar, uygulamanın mekânsal analiz ve karar destek özelliklerini göstermek amacıyla `is_synthetic = TRUE` bayrağıyla işaretlenmiş **sentetik demo verileridir**.

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/images/student-map.png" alt="Öğrenci Haritası ve WMS GetFeatureInfo" width="100%">
      <br><sub><b>Canlı Kampüs Haritası & WMS <code>GetFeatureInfo</code></b> — Katman kontrolü, lejant ve tek tıkla bina filtresi (<code>/harita</code>)</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/images/student-report-form.png" alt="Konum Seçimi ve Sorun Bildirim Formu" width="100%">
      <br><sub><b>Konum Seçimi ve Mekânsal Doğrulama</b> — PostGIS sınır onayı, bina eşleşmesi ve 30 m benzerlik kontrolü</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/images/admin-issues.png" alt="Yönetici Bildirim Yönetimi" width="100%">
      <br><sub><b>Yönetici Bildirim Yönetimi</b> — Kapsam anahtarı, durum filtreleri ve CSV/GeoJSON dışa aktarma (<i>Sentetik demo verisi</i>)</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/images/admin-analysis-priority.png" alt="Mekânsal Analiz Merkezi Bakım Önceliği" width="100%">
      <br><sub><b>Mekânsal Analiz Merkezi: Bakım Önceliği</b> — 4 bileşenli skor ayrıştırması (<i>Sentetik demo verisi</i>)</sub>
    </td>
  </tr>
</table>

<details>
<summary><b>Ek Analiz Görünümü:</b> ≤ 30 m Benzer Aktif Sorun Çiftleri (<i>Sentetik demo verisi</i>)</summary>
<br>
<p align="center">
  <img src="docs/images/admin-analysis-clusters.png" alt="Benzer Aktif Sorun Çiftleri Analizi" width="90%">
</p>
</details>

---

## Sistem Mimarisi ve Koordinat Sistemi Akışı

<p align="center">
  <img src="docs/images/architecture.png" alt="Kampüs360 Katmanlı Web CBS Sistem Mimarisi" width="100%">
</p>

### Koordinat Referans Sistemi (CRS) Stratejisi

| Aşama | Kullanılan CRS | Gerekçe |
| :--- | :--- | :--- |
| **Veri Depolama ve API Alışverişi** | `EPSG:4326` (WGS 84) | Ham GPS/harita koordinatları ve standart GeoJSON çıktısı için evrensel derece tabanlı referans. |
| **Nokta Mesafe & 30 m Yakınlık** | `geography` (WGS 84 Elipsoidi) | Sakarya enleminde iki nokta arası jeodezik uzaklığı doğrudan metre cinsinden hesaplar. |
| **Metrik Tampon & 100 m Izgara** | `EPSG:32636` (WGS 84 / UTM Zone 36N) | Sakarya bölgesi (~30.33° D) için uygun metrik projeksiyonda `ST_Buffer` ve `ST_SquareGrid` üretir. |
| **Web Harita Görselleştirmesi** | `EPSG:3857` (Web Mercator) | OpenLayers 10 görünümü ve OpenStreetMap altlık karolarıyla birebir hizalı sunum sağlar. |

---

## Mekânsal Analizler ve Bakım Öncelik Modeli

Yönetici panelindeki 6 analiz ailesi parametrik PostGIS SQL fonksiyonları ve görünümleriyle gerçek zamanlı hesaplanır:

| Analiz Ailesi | PostGIS Yöntemi | Açıklama |
| :--- | :--- | :--- |
| **Isı Haritası** | `ST_X` / `ST_Y` ağırlıklı nokta kümesi | Aktif ve tüm bildirim yoğunluğunun görsel sıcak nokta dağılımını üretir. |
| **100 m × 100 m Yoğunluk Izgarası** | `ST_SquareGrid(100.0)` (`EPSG:32636`) | Kampüsü 100 metrelik hücrelere böler; sınır noktasındaki çift sayımı önlemek için tek-hücre ataması uygular. |
| **Bina Bazlı Tematik Analiz** | `LEFT JOIN buildings` + `ST_Covers` | Açık/toplam bildirim sayısına göre binaları tematik olarak renklendirir (`building_issue_stats`). |
| **Tampon Bölge Analizi** | `ST_Buffer(..., 'quad_segs=16')` (`EPSG:32636`) | Hazır 30 m bildirim tamponları ve haritada tıklanan merkez için etkileşimli `5–300 m` metrik etki alanı analizi sunar. |
| **Benzer Sorun Çiftleri (≤ 30 m)** | `ST_DWithin(geom::geography, ..., 30.0)` | Aynı kampüste, aynı kategoride ve `≤ 30 m` mesafedeki aktif bildirim çiftlerini birleştirir. |
| **Bakım Önceliği Haritası** | 4 bileşenli kural tabanlı skorlama | Açık/işlemdeki bildirimleri etki ve aciliyet sınıfına göre sıralar. |

**Açıklanabilir Öncelik Skoru Formülü (Maksimum 245 Puan):**

```text
Toplam Skor = Kategori Ağırlığı (katsayı × 15, maks 75)
            + Destek Skoru     (min(destek_sayısı, 20) × 3, maks 60)
            + Yakın Tekrar     (min(30 m aynı kategori komşu, 10) × 8, maks 80)
            + Açık Kalma Süresi(min(geçen_gün, 30), maks 30)
```

> Sınıflandırma eşikleri: **Yüksek (`≥ 110`)** · **Orta (`65–109`)** · **Düşük (`< 65`)**. Bu skor bir **akademik karar destek göstergesidir**; resmî bakım önceliği veya otomatik iş emri yerine geçmez.

---

## Teknoloji Yığını ve Dizin Yapısı

| Katman | Teknoloji | Görev |
| :--- | :--- | :--- |
| **Ön Yüz (Web CBS)** | HTML5, CSS3, yalın ES6+ JS, OpenLayers 10 | Rol bazlı arayüz, yerel altlık/vektör harita, layer/opaklık yönetimi |
| **Arka Yüz (REST API)** | Python 3.12, Flask 3.1.3 | Oturum/RBAC, CSRF, rate limit, EXIF temizleme, GeoServer proxy |
| **Konumsal Veritabanı** | PostgreSQL 16 + PostGIS 3.4 | Şema, GIST indeksler, 7 SQL `VIEW`, 7 PostGIS analiz fonksiyonu |
| **Harita Sunucusu** | GeoServer 2.28.6 | WMS (`GetMap`, `GetFeatureInfo`), WFS, CQL filtreleme ve SLD stilleri |
| **Masaüstü CBS & ETL** | QGIS 3.44, GDAL/OGR 3.8 | OpenStreetMap veri doğrulama, `.gpkg` üretimi ve kartografik haritalar |
| **Kalite & Otomasyon** | `pytest`, `ruff`, GitHub Actions CI, Bash | 73 otomatik test, lint, CI veritabanı hattı ve operasyon betikleri |

```text
kampus360/
├── backend/                 # Flask uygulama fabrikası, RBAC, CSRF, rate limit ve REST uç noktaları
├── frontend/                # HTML5/CSS3/ES6+ sayfaları, OpenLayers 10 modülleri ve yerel vendor varlıkları
├── db/migrations/           # Sürümlü PostgreSQL/PostGIS şema, yetki ve R-08 analiz migration'ları
├── gis/
│   ├── processed/           # Doğrulanmış esentepe_kampus.gpkg ve kalite/meta raporları
│   ├── qgis/                # QGIS 3.44 masaüstü projesi (kampus360_esentepe.qgz)
│   ├── styles/              # 8 adet GeoServer SLD stil dosyası
│   └── exports/             # 300 DPI A4 yatay akademik harita çıktıları
├── scripts/                 # Kurulum, servis yönetimi, GeoServer, QGIS ve sentetik veri betikleri
├── tests/                   # 73 otomatik birim, API, güvenlik, CRS ve PostGIS analiz testi
├── docs/                    # Mimari, veri kaynakları, API, UI/UX, sunum ve analiz dokümantasyonu
└── .github/workflows/       # PostgreSQL 16 + PostGIS 3.4 üzerinde çalışan GitHub Actions CI hattı
```

---

## Kurulum, Çalıştırma ve Testler

### Günlük Çalıştırma (WSL Ubuntu 24.04)

```bash
cd ~/kampus360

# PostgreSQL kontrolü + GeoServer + Flask API tek komutla başlatma
./scripts/start_all.sh

# Servis sağlığı, HTTP durumu, PID ve bellek kullanımı
./scripts/check_status.sh

# Uygulama servislerini (Flask + GeoServer) temiz durdurma
./scripts/stop_all.sh
```

- **Web Uygulaması:** `http://127.0.0.1:5000`
- **GeoServer Paneli:** `http://127.0.0.1:8080/geoserver`

<details>
<summary><b>İlk Kurulum (Sıfırdan Ortam Hazırlama) ve İsteğe Bağlı Sentetik Demo Verisi</b></summary>

```bash
cd ~/kampus360

# 1. Python sanal ortamı ve bağımlılıklar
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt -r backend/requirements-dev.txt

# 2. PostgreSQL + PostGIS güvenli kurulumu (3 en az yetkili rol, kampus360 + kampus360_test, .env)
sudo service postgresql start
sudo bash scripts/setup_postgres.sh

# 3. Şema ve PostGIS analiz migration'ları
bash scripts/apply_migrations.sh all

# 4. SAÜ Esentepe coğrafi verilerinin PostGIS'e aktarımı
bash scripts/load_gis_data.sh all

# 5. GeoServer çalışma alanı, datastore, 8 katman ve 8 SLD kurulumu
./scripts/start_geoserver.sh
.venv/bin/python scripts/configure_geoserver.py

# 6. İlk yönetici hesabını oluşturma (etkileşimli parola girişi)
.venv/bin/python scripts/create_admin.py
```

İsteğe bağlı olarak mekânsal analiz ve sunum provası için `is_synthetic = TRUE` bayraklı demo verilerini yükleyebilir veya temizleyebilirsiniz:

```bash
.venv/bin/python scripts/seed_synthetic_spatial_demo.py --seed
.venv/bin/python scripts/seed_synthetic_spatial_demo.py --clean
```

</details>

### Otomatik Testler, Lint ve GeoServer Doğrulaması

```bash
cd ~/kampus360

# Kod stili / lint (0 hata)
.venv/bin/ruff check .

# Kabuk betikleri sözdizimi kontrolü
for f in scripts/*.sh; do bash -n "$f"; done

# İzole kampus360_test veritabanında tam otomatik test paketi
.venv/bin/pytest -v

# Canlı GeoServer WMS / WFS / CQL_FILTER / GetFeatureInfo / WFS-T engel doğrulaması
.venv/bin/python scripts/verify_geoserver.py
```

---

## QGIS Projesi ve 300 DPI Kartografik Haritalar

Masaüstü CBS incelemesi için [`gis/qgis/kampus360_esentepe.qgz`](gis/qgis/kampus360_esentepe.qgz) projesi ve doğrulanmış [`gis/processed/esentepe_kampus.gpkg`](gis/processed/esentepe_kampus.gpkg) veri paketi hazırlanmıştır. A4 yatay `300 DPI` (`3508×2480 px`) harita çıktıları [`scripts/export_cartographic_maps.py`](scripts/export_cartographic_maps.py) ve [`scripts/export_qgis_maps.py`](scripts/export_qgis_maps.py) ile üretilmektedir:

<table>
  <tr>
    <td width="50%" align="center">
      <img src="gis/exports/01_esentepe_calisma_alani.png" alt="SAÜ Esentepe Kampüsü Çalışma Alanı Haritası" width="100%">
      <br><sub><b>Çalışma Alanı Haritası</b> — Doğrulanmış kampüs sınırı, 181 bina ve 164 yol (<code>01_esentepe_calisma_alani.png</code>)</sub>
    </td>
    <td width="50%" align="center">
      <img src="gis/exports/02_ornek_mekansal_analiz_sentetik.png" alt="Örnek PostGIS Mekânsal Analiz Haritası (Sentetik)" width="100%">
      <br><sub><b>Örnek PostGIS Mekânsal Analiz Haritası</b> — 100 m ızgara, 30 m tampon ve benzer çiftler (<i>Sentetik test verisi</i>)</sub>
    </td>
  </tr>
</table>

---

## Dokümantasyon Haritası

| Belge | İçerik |
| :--- | :--- |
| [Sistem Mimarisi](docs/MIMARI.md) | 3 katmanlı mimari, veritabanı şeması, CRS politikası ve güvenlik tasarımı |
| [Mekânsal Analiz ve QGIS Rehberi](docs/MEKANSAL_ANALIZ_VE_QGIS_REHBERI.md) | PostGIS analiz sorguları, 4 bileşenli öncelik modeli ve QGIS adımları |
| [Veri Kaynakları](docs/VERI_KAYNAKLARI.md) | OpenStreetMap veri temini, kalite raporları ve `R-02` doğrulama sınırı |
| [REST API Dokümantasyonu](docs/API_DOKUMANTASYONU.md) | Kimlik doğrulama, sorun bildirimi, yönetici analizi, dışa aktarma ve GeoServer proxy |
| [UI/UX Tasarım Şartnamesi](docs/UI_UX_TASARIM.md) | Kurumsal mavi tasarım sistemi, erişilebilirlik ve ekran düzen kuralları |
| [Canlı Sunum ve Demo Rehberi](docs/CANLI_SUNUM_REHBERI.md) | Zamanlı canlı demo akışı, kesinti yedek planı ve savunma soruları |
| [Genel Analiz ve Geliştirme Raporu](docs/GENEL_ANALIZ_VE_GELISTIRME_RAPORU.md) | Ders hedefleri, tarayıcı/PostGIS doğrulamaları ve mühendislik değerlendirmesi |
| [Test Planı](docs/TEST_PLANI.md) | Birim, entegrasyon, Web CBS ve kullanıcı kabul test stratejisi |
| [Proje Planı](docs/PROJE_PLANI.md) · [Gereksinimler](docs/GEREKSINIMLER.md) | Aşama kırılımı, bağımlılıklar ve MVP / gelecek kapsam tanımları |
| [Proje Durumu](docs/PROJE_DURUMU.md) · [Geliştirme Günlüğü](docs/GELISTIRME_GUNLUGU.md) | Aşama bazlı ilerleme durumu ve kronolojik teknik karar kayıtları |

---

## Lisans ve Veri Atıfı

- Coğrafi altlık ve vektör verileri **OpenStreetMap** katkıcılarına (`© OpenStreetMap contributors`, [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)) atıfla kullanılmaktadır.
- Ön yüzde gömülü açık kaynaklı varlıkların (OpenLayers, Inter, Lucide) lisans metinleri [`frontend/assets/vendor/LICENSES.md`](frontend/assets/vendor/LICENSES.md) dosyasında yer almaktadır.
