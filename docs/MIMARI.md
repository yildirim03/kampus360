# Kampüs360 — Sistem Mimarisi

## 1. Mimari Yaklaşım

Kampüs360, **yalın, katmanlı ve açık kaynaklı bir Web CBS mimarisi** benimser. Aşırı karmaşık mikroservis veya ağır derleme zincirlerinden kaçınılır; tüm bileşenler yerel Linux (WSL Ubuntu 24.04) ortamında düşük bellek tüketimiyle çalışacak biçimde tasarlanır.

Sistem, ilk sürümde yalnızca **Sakarya Üniversitesi Esentepe Kampüsü** ile çalışacak olsa da veri tabanı şeması ve yapılandırma katmanı **çoklu kampüs (`campus_id`)** desteğine hazır olarak kurgulanır.

---

## 2. Yüksek Seviye Sistem Mimarisi

```text
+-------------------------------------------------------------------+
|                     İSTEMCİ (Web Tarayıcısı)                      |
|   HTML5 / CSS3 / Yalın JavaScript (ES6+) / OpenLayers Harita      |
|        [ Öğrenci Paneli ]            [ Yönetici Paneli ]          |
+---------------------+-------------------------------+-------------+
                      | HTTP / JSON (REST)            | HTTP (WMS/WFS/CQL)
                      v                               v
+--------------------------------------+   +------------------------+
|       ARKA YÜZ (Flask REST API)      |   |   GeoServer 2.28.6     |
|  - Kimlik Doğrulama & RBAC           |   |   (OpenJDK 17, :8080)  |
|  - Bildirim CRUD & Destekleme        |   |  - Workspace: kampus360|
|  - Fotoğraf Doğrulama & EXIF Temizl. |   |  - WMS (GetMap/Info)   |
|  - Mekânsal Analiz & İstatistik API  |   |  - WFS (GeoJSON)       |
|  - İsteğe bağlı GeoServer Proxy      |   |  - CQL_FILTER & SLD    |
+----------+------------------+--------+   +-----------+------------+
           |                  |                        |
           | Yerel Disk       | SQL / PostGIS (:5432)  | JDBC / PostGIS
           v                  v                        v
+------------------+   +--------------------------------------------+
| Yerel Dosya Sist.|   |       PostgreSQL 16.15 + PostGIS 3.4.2     |
|  uploads/issues/ |   |  - İlişkisel tablolar (users, issues, ...) |
|  (UUID adlar,    |   |  - Konumsal tablolar (campuses, buildings, |
|   EXIF temiz)    |   |    roads) + GIST indeksler                 |
+------------------+   |  - Mekânsal SQL VIEW'ları                  |
                       +----------------------+---------------------+
                                              ^
                                              | ogr2ogr (GDAL 3.8.4)
                       +----------------------+---------------------+
                       |     Coğrafi Veri Hazırlama (Çevrimdışı)    |
                       |   OpenStreetMap -> QGIS 3.44 -> GeoPackage |
                       +--------------------------------------------+
```

---

## 3. Planlanan Klasör Yapısı

Aşama 2 itibarıyla oluşturulacak hedef dizin yapısı:

```text
kampus360/
├── AGENTS.md                 # Proje çalışma ve geliştirme talimatları
├── README.md                 # Genel tanıtım ve kurulum özeti
├── .gitignore                # Git hariç tutma kuralları
├── .env.example              # Gizli bilgi içermeyen örnek yapılandırma
├── docs/                     # Proje planı, mimari, veri, test ve günlük belgeleri
├── backend/                  # Flask REST API uygulaması
│   ├── app/
│   │   ├── __init__.py       # Uygulama fabrikası (create_app)
│   │   ├── config.py         # Ortam değişkeni tabanlı yapılandırma
│   │   ├── db.py             # PostgreSQL bağlantı havuzu ve yardımcı işlevler
│   │   ├── auth/             # Kayıt, giriş, oturum ve RBAC katmanı
│   │   ├── issues/           # Bildirim CRUD, destekleme, yakın bildirim kontrolü
│   │   ├── spatial/          # PostGIS analiz sorguları ve istatistikler
│   │   ├── admin/            # Yönetici işlemleri ve karar destek uç noktaları
│   │   └── uploads/          # Güvenli fotoğraf doğrulama, EXIF temizleme ve sunum
│   ├── requirements.txt
│   └── requirements-dev.txt
├── frontend/                 # Statik Web CBS arayüzü (Flask veya hafif statik sunum)
│   ├── index.html            # Ana sayfa / harita görünümü
│   ├── admin.html            # Yönetici karar destek paneli (veya tek sayfa görünüm)
│   ├── css/
│   ├── js/
│   │   ├── api.js            # REST API istemci katmanı
│   │   ├── map.js            # OpenLayers harita, WMS/WFS, Heatmap, CQL yönetimi
│   │   ├── student.js        # Öğrenci bildirim ve takip akışı
│   │   └── admin.js          # Yönetici filtreleme, durum güncelleme, grafikler
│   └── assets/
├── db/
│   └── migrations/           # Numaralı SQL şema, indeks ve VIEW betikleri
├── gis/
│   ├── qgis/                 # QGIS proje dosyaları (.qgz) ve harita düzenleri
│   ├── processed/            # Doğrulanmış kampüs GeoPackage (.gpkg) dosyaları
│   └── styles/               # GeoServer SLD stil dosyaları
├── scripts/                  # Kurulum, veri yükleme, başlatma/durdurma, sentetik test verisi
├── tests/                    # Birim, API entegrasyon ve PostGIS mekânsal testleri
└── uploads/                  # Yerel fotoğraf depolama (Git'e dahil edilmez)
```

---

## 4. Konumsal Veritabanı Tasarımı (PostgreSQL + PostGIS)

### 4.1. Koordinat Referans Sistemi (CRS) Stratejisi
- **Depolama CRS:** `EPSG:4326` (WGS 84 — enlem/boylam). GeoJSON, OpenStreetMap, WFS ve web istemcileriyle doğrudan uyumludur.
- **Metrik Hesaplamalar:** Mesafe (`ST_Distance`, `ST_DWithin`), tampon bölge (`ST_Buffer`) ve alan hesaplamaları PostGIS `geography` dönüşümü (`geom::geography`) veya Türkiye/Sakarya bölgesi için uygun metrik projeksiyon (`EPSG:32636` — WGS 84 / UTM Zone 36N) üzerinden **metre** cinsinden yapılır.
- **Harita Görselleştirme:** OpenLayers harita görünümü OSM altlık haritasıyla tam uyum için `EPSG:3857` (Web Mercator) projeksiyonunda çalışır; GeoServer WMS/WFS katmanları gerekli dönüşümü otomatik yapar.

### 4.2. Temel Tablolar (Taslak Şema — Aşama 2'de Netleştirilecek)

| Tablo | Açıklama | Konumsal Sütun |
| :--- | :--- | :--- |
| `campuses` | Üniversite kampüs tanımları (ad, kısa kod, varsayılan merkez, yakınlaştırma, aktiflik) | `boundary_geom` (`MultiPolygon, 4326`), `center_geom` (`Point, 4326`) |
| `campus_buildings` | Kampüs binaları (OSM ID, bina adı, kullanım türü, kampüs ilişkisi) | `geom` (`MultiPolygon, 4326`) |
| `campus_roads` | Kampüs içi araç ve yaya yolları (OSM ID, yol adı, yol sınıfı) | `geom` (`MultiLineString, 4326`) |
| `users` | Öğrenci ve yönetici hesapları (`id`, `full_name`, `email`, `password_hash`, `role`, `campus_id`, `created_at`) | — |
| `issue_categories` | Sorun kategorileri (`code`, `name`, `priority_weight`, `color_hex`, `is_active`) | — |
| `issues` | Sorun bildirimleri (`id`, `campus_id`, `user_id`, `category_id`, `building_id`, `title`, `description`, `status`, `photo_path`, `is_synthetic`, `created_at`, `updated_at`) | `geom` (`Point, 4326`) |
| `issue_supports` | Bildirim destek kayıtları (`issue_id`, `user_id`, `created_at`; benzersiz `(issue_id, user_id)` kısıtı) | — |
| `issue_status_history` | Durum değişiklik günlüğü (`issue_id`, `old_status`, `new_status`, `changed_by`, `note`, `changed_at`) | — |

> **Önemli Tasarım Ayrıntısı:** `issues.is_synthetic` (`BOOLEAN DEFAULT FALSE`) alanı, geliştirme ve sunum testlerinde üretilen sentetik kayıtların gerçek kayıtlardan veri tabanı düzeyinde açıkça ayrılmasını sağlar.

### 4.3. Uygulanan PostGIS Analiz Fonksiyonları ve SQL `VIEW` Yapıları (`003`, `004`, `005`)
1. **`vw_issues_public`:** Kişisel veriden arındırılmış satır bazlı sorun katmanı (`is_synthetic` sütunuyla CQL filtrelemeye açık).
2. **`fn_building_issue_stats(p_include_synthetic)` / `vw_building_issue_stats`:** Bina poligonlarıyla birleştirilmiş kapsam-doğru toplam, aktif, çözülen bildirim sayısı, toplam destek ve baskın kategori (VIEW varsayılan olarak `is_synthetic = FALSE` döndürür; bildirimsiz binalar sıfır değerlerle korunur).
3. **`fn_issue_density_grid(p_include_synthetic)` / `vw_issue_density_grid`:** `EPSG:32636` üzerinde 100 m × 100 m kampüs sınırına kırpılmış ızgara; kenar/köşe çift sayımını önleyen deterministik tek-hücre ataması (`DISTINCT ON (issue_id)`).
4. **`fn_issue_priority(p_include_synthetic)` / `vw_issue_priority`:** Aktif bildirimler (`open`, `in_review`, `planned`) için açıklanabilir bakım önceliği skoru (`category_score = priority_weight * 15`, `support_score = MIN(support_count, 20) * 3`, `nearby_repeat_score = MIN(nearby_open_count, 10) * 8`, `age_score = MIN(open_days, 30)`; eşikler `high >= 110`, `medium >= 65`, `low < 65`). `nearby_open_count` kendisini hariç tutarak yalnızca seçilen kapsamdaki aynı kampüs/kategori aktif kayıtları (≤ 30 m `geography`) sayar.
5. **`fn_issue_buffers_30m(p_include_synthetic)` / `vw_issue_buffers_30m`:** Aktif bildirimlerin `EPSG:32636` 30 m metrik tampon poligonları ve merkez dahil kapsam-doğru `cluster_size` değeri.
6. **`vw_nearby_similar_pairs`:** `i1.id < i2.id` koşuluyla tekrarsız ≤ 30 m benzer aktif sorun çiftleri (`has_synthetic` bayrağıyla).
7. **Fonksiyon Erişim Kısıtı:** Dört parametrik analiz fonksiyonunda `PUBLIC` ve `kampus360_geoserver` için `EXECUTE` yetkisi kaldırılmıştır; GeoServer yalnızca izinli 8 VIEW/tablo üzerinden salt okunur `SELECT` yapar, yönetici analiz API'leri (`kampus360_app`) parametrik kapsamı güvenli biçimde sorgular.

---

## 5. GeoServer ve OpenLayers Entegrasyonu

- **GeoServer Çalışma Alanı:** `kampus360`
- **Veri Deposu:** PostgreSQL/PostGIS (`kampus360` veritabanına salt okuma ağırlıklı veya yetkisi sınırlı bağlantı)
- **Yayımlanacak Katmanlar:**
  - `kampus360:campuses` (WMS) — Kampüs sınırı
  - `kampus360:campus_buildings` (WMS / WFS) — Kampüs binaları
  - `kampus360:campus_roads` (WMS) — Kampüs yolları
  - `kampus360:vw_issues_detailed` (WMS + WFS + `CQL_FILTER`) — Sorun bildirimleri
  - `kampus360:vw_building_issue_stats` (WMS) — Bina bazlı sorun yoğunluğu
- **CQL Filtreleme:** Yönetici ve öğrenci arayüzlerinde durum (`status='open'`), kategori (`category_code='lighting'`) veya bina (`building_id=12`) bazlı dinamik katman filtreleme.
- **OpenLayers Katman Yönetimi:**
  - Altlık: OpenStreetMap (`ol/source/OSM`)
  - Vektör / WMS katman geçişi, katman görünürlüğü ve opaklık denetimi
  - Yoğunluk Haritası: WFS GeoJSON veya API GeoJSON kaynağından beslenen `ol/layer/Heatmap`
- **CORS / Proxy Stratejisi:** GeoServer yerel olarak `:8080` portunda, Flask `:5000` portunda çalışacaktır. Tarayıcı kaynaklı CORS karmaşasını azaltmak ve GeoServer'ı dışa kapalı tutmak için Flask üzerinden hafif, yalnızca izinli WMS/WFS uç noktalarına yönelik salt okunur bir proxy (`/api/geoserver/...`) veya GeoServer Jetty CORS yapılandırması Aşama 4'te değerlendirilip tek bir tutarlı yaklaşıma bağlanacaktır.

---

## 6. REST API Tasarım İlkeleri

- Tüm API uç noktaları `/api/` öneki altındadır ve JSON döndürür.
- **Kimlik Doğrulama:** `HttpOnly`, `SameSite=Lax` çerezli güvenli oturum (Flask session) veya imzalı token yaklaşımı. Yalınlık ve XSS karşısında daha yüksek tarayıcı güvenliği için **sunucu imzalı `HttpOnly` oturum çerezi + CSRF koruması** (aynı kökenden sunulan Flask+Frontend yapısında) öncelikli tercih olarak değerlendirilir; Aşama 2'de kesinleştirilir.
- **Başlıca Uç Nokta Grupları:**
  - `/api/health` — Uygulama ve DB sağlık kontrolü
  - `/api/auth/register`, `/api/auth/login`, `/api/auth/logout`, `/api/auth/me`
  - `/api/campus/config` — Aktif kampüs kapsamı, merkez koordinatı, kategoriler
  - `/api/issues` (`GET`, `POST`), `/api/issues/<id>` (`GET`), `/api/issues/<id>/support` (`POST`, `DELETE`), `/api/issues/nearby` (`GET`)
  - `/api/uploads/<filename>` (`GET`) — Güvenli fotoğraf sunumu
  - `/api/admin/issues` (`GET`, `total_count`/sayfalama/`sort`), `/api/admin/issues/<id>/status` (`PATCH`), `/api/admin/stats`, `/api/admin/priority`, `/api/admin/clusters`, `/api/admin/buffer-analysis`
  - `/api/admin/analysis/points`, `/api/admin/analysis/density-grid`, `/api/admin/analysis/building-stats`, `/api/admin/analysis/buffers` (yönetici RBAC, `EPSG:4326` GeoJSON, kapsam-doğru R-08)

---

## 7. Güvenlik Mimarisi

1. **Kimlik ve Yetki:** `student` ve `admin` rolleri sunucu tarafında her istekte doğrulanır. İlk yönetici hesabı kaynak koda sabit şifre yazılmadan yalnızca kurulum betiği / ortam değişkeni üzerinden oluşturulur.
2. **Dosya Yükleme Güvenliği:**
   - İzin verilen biçimler: Yalnızca `JPEG`, `PNG`, `WEBP`.
   - Dosya uzantısına güvenilmez; görsel Pillow ile açılıp doğrulanır ve yeniden kaydedilerek EXIF (konum/cihaz bilgisi) ile olası gömülü zararlı içerikler temizlenir.
   - Maksimum dosya boyutu: `5 MB` (`MAX_CONTENT_LENGTH` Flask seviyesinde zorunlu).
   - Dosyalar yalnızca `UUID` tabanlı adlarla `uploads/issues/` dizinine kaydedilir; kullanıcıdan gelen dosya adı kullanılmaz.
3. **Veritabanı Güvenliği ve Rol İzolasyonu:**
   - Tüm sorgular `psycopg` parametreli sorgularıyla yazılır; `CQL_FILTER` parametreleri whitelist doğrulamasından geçirilir.
   - Üç ayrı en az yetkili PostgreSQL rolü (`NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION`) ve birbirinden farklı kriptografik rastgele parolalar kullanılır:
     - `kampus360_app`: Yalnızca `kampus360` veritabanına erişir (`kampus360_test` erişimi yoktur).
     - `kampus360_test_app`: Yalnızca `kampus360_test` veritabanına erişir (`kampus360` erişimi yoktur).
     - `kampus360_geoserver`: Yalnızca `kampus360` veritabanındaki kamusal coğrafi tablolara ve kişisel veriden arındırılmış SQL `VIEW`'lara salt okunur (`SELECT`) erişir (`users`, `issues`, `issue_supports`, `issue_status_history` ve `kampus360_test` erişimi kesinlikle yoktur).
   - PostgreSQL yalnızca yerel arayüzde (`localhost`/`127.0.0.1`) dinler; parolalar hiçbir zaman komut satırı argümanlarına yazılmaz (`stdin` / geçici `0600` `PGPASSFILE` kullanılır) ve `.env` dosyası `umask 077` / `chmod 600` korumasıyla tutulur.
4. **Ön Yüz Güvenliği:** Kullanıcı metinleri DOM'a `textContent` ile basılır; güvenlik başlıkları (`X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`) yanıt başlıklarına eklenir.

---

## 8. Çalışma Ortamı ve Kaynak Yönetimi

- **WSL / Windows İş Bölümü:**
  - **WSL Ubuntu 24.04:** PostgreSQL 16 + PostGIS 3.4, GeoServer 2.28, Flask API (`.venv`), GDAL/OGR, Git, `pytest`, başlatma/durdurma betikleri.
  - **Windows:** VS Code, QGIS 3.44 (veri inceleme, doğrulama, harita kompozisyonu), Web tarayıcısı (`http://localhost:5000`).
- **Bellek ve Disk Disiplini:**
  - WSL mevcut kullanılabilir belleği ~6.7 GiB olup rahat çalışma alanı sunar; yine de GeoServer `JAVA_OPTS="-Xms256m -Xmx512m"` ile sınırlandırılarak sistem belleğinin gereksiz tüketilmesi önlenir.
  - Yüklenen görseller yeniden boyutlandırma üst sınırı (ör. en uzun kenar 1600 px) ile disk tasarrufu sağlar.
