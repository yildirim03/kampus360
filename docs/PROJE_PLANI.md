# Kampüs360 — Proje Planı ve Yol Haritası

## 1. Planlama Yaklaşımı

Kampüs360, bireysel olarak geliştirilebilir, her aşamada test edilebilir, akademik rapora dönüştürülebilir ve sınıfta canlı sunulabilir biçimde **8 aşamalı** olarak planlanmıştır. Her aşama net ön koşullara (bağımlılıklara), teslimatlara, kabul kriterlerine ve doğrulama yöntemlerine sahiptir. Bir aşama doğrulanıp onaylanmadan sonraki aşamaya geçilmez.

---

## 2. Aşama Özeti ve Bağımlılık Zinciri

```text
[Aşama 1: Başlangıç & Dokümantasyon]
                 │
                 ▼
[Aşama 2: Altyapı, DB Şeması & Güvenlik Temeli]
                 │
                 ▼
[Aşama 3: Coğrafi Veri Temini, QGIS Doğrulaması & PostGIS Aktarımı]
                 │
                 ▼
[Aşama 4: PostGIS Mekânsal Analizler, SQL VIEW & GeoServer Servisleri]
                 │
                 ▼
[Aşama 5: Flask REST API, Kimlik Doğrulama & Fotoğraf Yönetimi]
                 │
                 ▼
[Aşama 6: OpenLayers Web CBS Arayüzü (Öğrenci & Yönetici Panelleri)]
                 │
                 ▼
[Aşama 7: Otomatik Testler, CI/CD, Başlatma Betikleri & Güvenlik Doğrulaması]
                 │
                 ▼
[Aşama 8: Akademik Çıktılar, Canlı Sunum Hazırlığı & Son Teslim]
```

---

## 3. Ayrıntılı Aşama Planı

### Aşama 1 — Proje Başlangıcı, Ortam Doğrulama ve Dokümantasyon
- **Bağımlılıklar:** Yok (başlangıç aşaması).
- **Görevler:**
  - Çalışma dizini, Windows ve WSL araçları, PostgreSQL/PostGIS, GDAL ve GeoServer erişilebilirliğinin salt okunur doğrulanması.
  - Teknik risklerin ve eksik sistem bileşenlerinin belirlenmesi.
  - Temel proje dokümanlarının (`AGENTS.md`, `README.md`, `.gitignore` ve `docs/*`) oluşturulması.
  - MVP, isteğe bağlı ve gelecek sürüm kapsamının netleştirilmesi.
- **Teslimatlar:** 10 temel doküman ve yapılandırma dosyası + ortam doğrulama raporu.
- **Kabul Kriterleri:**
  - Tüm ortam bulguları gerçek çıktılara dayalı olarak belgelenmiş olmalı.
  - Çelişkisiz dokümantasyon yapısı kurulmuş olmalı.
  - Uygulama kodlamasına başlanmamış ve onaysız Git işlemi yapılmamış olmalı.
- **Test / Doğrulama Yöntemi:** Dosya varlığı, UTF-8/LF biçimi, içerik bütünlüğü ve dokümanlar arası tutarlılık kontrolü.

---

### Aşama 2 — Geliştirme Altyapısı, Klasör İskeleti, Veritabanı ve Güvenlik Temeli
- **Bağımlılıklar:** Aşama 1 onayı; WSL üzerinde `python3.12-venv` kurulumu ve Python bağımlılık listesi için kullanıcı onayı.
- **Görevler:**
  - Proje klasör yapısının oluşturulması (`backend/`, `frontend/`, `db/`, `gis/`, `scripts/`, `tests/`, `uploads/`).
  - WSL üzerinde yalıtılmış Python sanal ortamı (`.venv`) kurulması ve `requirements.txt` / `requirements-dev.txt` dosyalarının tanımlanması.
  - PostgreSQL üzerinde `kampus360` veritabanı ve en az yetkili uygulama rolünün oluşturulması; `postgis` eklentisinin etkinleştirilmesi.
  - Çoklu kampüs destekli ilişkisel + konumsal SQL şema betiklerinin (`db/migrations/` veya numaralı `db/sql/` betikleri) yazılması.
  - `.env.example` dosyasının hazırlanması, Flask uygulama fabrikası (`create_app`), yapılandırma yönetimi ve `/api/health` uç noktasının oluşturulması.
- **Teslimatlar:** Çalışan boş iskelet, PostgreSQL/PostGIS şeması, `.env.example`, ilk `pytest` altyapısı.
- **Kabul Kriterleri:**
  - `SELECT PostGIS_Full_Version();` `kampus360` veritabanında hatasız dönmeli.
  - Şema betikleri temiz bir veritabanında hatasız ve tekrar uygulanabilir olmalı.
  - `/api/health` uç noktası veritabanı bağlantısını doğrulayıp `200 OK` döndürmeli.
  - Kaynak kodda hiçbir parola/gizli anahtar bulunmamalı.
- **Test / Doğrulama Yöntemi:** Şema kurulum betiği çalıştırma, `psql` tablo/indeks doğrulaması, `pytest` sağlık kontrolü testi.

---

### Aşama 3 — Coğrafi Veri Temini, QGIS Doğrulaması ve PostGIS Aktarımı
- **Bağımlılıklar:** Aşama 2 tamamlanması ve internet üzerinden OpenStreetMap verilerinin indirilmesi.
- **Görevler:**
  - SAÜ Esentepe Kampüsü için OpenStreetMap üzerinden kampüs sınırı, bina poligonları ve kampüs içi yol ağının ücretsiz kaynaklardan (Overpass API / GeoJSON) temin edilmesi.
  - Verilerin QGIS 3.44 üzerinde açılıp incelenmesi: koordinat referans sistemi (EPSG:4326 depolama + metrik hesaplama için EPSG:32636 / `geography` veya EPSG:3857 görselleştirme), geometri geçerliliği (`ST_IsValid`), eksik/hatalı bina adları, kampüs dışı taşmaların temizlenmesi.
  - Temizlenen verilerin standart GeoPackage (`.gpkg`) olarak `gis/` altında saklanması ve `ogr2ogr` ile PostGIS tablolarına (`campuses`, `campus_buildings`, `campus_roads`) aktarılması.
  - Konumsal indekslerin (`GIST`) oluşturulması ve veri kalitesi raporunun `docs/VERI_KAYNAKLARI.md` içine işlenmesi.
- **Teslimatlar:** Doğrulanmış Esentepe Kampüsü GeoPackage dosyaları, tekrarlanabilir aktarım betiği (`scripts/load_gis_data.sh`), PostGIS'te dolu mekansal katmanlar.
- **Kabul Kriterleri:**
  - Tüm geometrilerde `ST_IsValid(geom) = TRUE` olmalı.
  - Kampüs sınırı, bina ve yol katmanları Esentepe Kampüsü koordinat aralığında doğru örtüşmeli.
  - Veri eksiklikleri (varsa isimsiz binalar vb.) gizlenmeden açıkça belgelenmeli.
- **Test / Doğrulama Yöntemi:** PostGIS geometri geçerlilik, SRID, kayıt sayısı ve mekânsal kapsam (`ST_Extent`) sorguları; QGIS görsel doğrulaması.

---

### Aşama 4 — PostGIS Mekânsal Analizler, SQL VIEW'lar ve GeoServer Entegrasyonu
- **Bağımlılıklar:** Aşama 3 tamamlanması.
- **Görevler:**
  - PostGIS mekânsal analiz fonksiyonları ve SQL `VIEW` yapılarının oluşturulması:
    - Bildirimin kampüs sınırı içinde olup olmadığını doğrulama (`ST_Contains`)
    - En yakın bina / içinde bulunduğu bina ilişkilendirme (`ST_Intersects`, `ST_DWithin`, `<->` KNN)
    - Tampon bölge (`ST_Buffer` / `ST_DWithin` metre cinsinden) ile benzer/yakın bildirim tespiti
    - Bina bazında ve kategori bazında yoğunluk / özet `VIEW`'ları
    - Bakım önceliği skoru `VIEW`'ı (destek sayısı + açık kalma süresi + yakın tekrar sayısı + kategori ağırlığı)
  - GeoServer 2.28 üzerinde `kampus360` çalışma alanı (workspace), PostGIS veri deposu (datastore) ve katmanların (kampüs sınırı, binalar, yollar, sorun bildirimleri ve analiz `VIEW`'ları) yayımlanması.
  - SLD stillendirme dosyalarının hazırlanması ve `gis/styles/` altına kaydedilmesi.
  - WMS (`GetMap`, `GetFeatureInfo`), WFS (`GetFeature` GeoJSON) ve `CQL_FILTER` sorgularının doğrulanması.
  - GeoServer CORS ve bellek ayarlarının (`-Xms256m -Xmx512m` aralığında) belgelenmesi ve doğrulanması.
- **Teslimatlar:** SQL analiz ve `VIEW` betikleri, SLD stilleri, GeoServer kurulum/yapılandırma dokümantasyonu ve doğrulama betiği.
- **Kabul Kriterleri:**
  - WMS `GetMap` geçerli PNG harita döndürmeli; WFS `GetFeature` geçerli GeoJSON döndürmeli.
  - `CQL_FILTER` ile kategori, durum ve bina bazında filtreleme doğru sonuç vermeli.
  - PostGIS analiz sorguları kontrollü test noktalarıyla beklenen mesafe, bina eşleşmesi ve yakın bildirim sonuçlarını üretmeli.
- **Test / Doğrulama Yöntemi:** `curl` ile WMS/WFS/CQL HTTP testleri, `pytest` ile PostGIS mekânsal analiz testleri.

---

### Aşama 5 — Backend REST API, Kimlik Doğrulama ve Fotoğraf Yönetimi
- **Bağımlılıklar:** Aşama 4 tamamlanması.
- **Görevler:**
  - Kullanıcı kayıt, giriş, çıkış ve oturum/token doğrulama uç noktaları (`student`, `admin` rolleri).
  - Sorun bildirimi API'leri: oluşturma (kampüs sınırı kontrolü + otomatik bina ilişkilendirme + yakın bildirim kontrolü), listeleme, detay, filtreleme, destekleme (oy verme / geri alma).
  - Güvenli fotoğraf yükleme ve servis etme: dosya uzantısı + gerçek dosya imzası (Pillow doğrulaması), boyut sınırı (ör. 5 MB), EXIF/GPS metaveri temizleme, UUID dosya adı, path traversal koruması.
  - Yönetici API'leri: bildirim durumu güncelleme (durum geçmişi kaydıyla), yönetici notu ekleme, istatistikler (kategori, durum, bina bazında), öncelik sıralaması ve yakın/benzer bildirim kümeleri.
  - İstemci tarafı için güvenli GeoServer proxy veya yapılandırılmış servis uç noktası bilgisi.
- **Teslimatlar:** Çalışan Flask REST API, OpenAPI/uç nokta dokümantasyonu, fotoğraf işleme modülü.
- **Kabul Kriterleri:**
  - Yetkisiz kullanıcı yönetici uç noktalarına eriştiğinde `401`/`403` dönmeli.
  - Kampüs sınırı dışındaki koordinatlar reddedilmeli (`400`/`422`).
  - Geçersiz dosya biçimi veya sahte uzantılı dosya yüklemesi reddedilmeli.
  - Tüm API uç noktaları tutarlı JSON yanıtı ve uygun HTTP durum kodları üretmeli.
- **Test / Doğrulama Yöntemi:** Kapsamlı `pytest` API entegrasyon ve güvenlik test paketi.

---

### Aşama 6 — Frontend Web CBS Uygulaması (Öğrenci ve Yönetici Panelleri)
- **Bağımlılıklar:** Aşama 5 tamamlanması.
- **Görevler:**
  - OpenLayers tabanlı ana harita bileşeni: OSM altlık haritası, GeoServer WMS/WFS katmanları (kampüs sınırı, binalar, yollar, bildirimler), katman açma/kapatma ve opaklık yönetimi, lejant ve ölçek çubuğu.
  - **Öğrenci Arayüzü:** Kayıt/giriş formu, haritadan tıklayarak konum seçme, yakın benzer bildirim uyarısı, kategori/açıklama/fotoğraf ile bildirim oluşturma, bildirimleri haritada tıklayıp detay görme, destekleme ve kendi bildirimlerinin durum geçmişini takip etme.
  - **Yönetici Arayüzü:** Çoklu filtreli (kategori, durum, bina, tarih) bildirim listesi + harita senkronizasyonu (CQL filtreleme destekli), durum güncelleme ve açıklama ekleme, kategori/bina istatistik grafikleri, sorun yoğunluk haritası (OpenLayers Heatmap katmanı), benzer/yakın bildirim grupları görünümü ve bakım önceliği tablosu.
  - **Aşama 6.5 Alt Kırılımı:**
    - `6.5.1` *(Tamamlandı — `b2c8f52`)*: Mekânsal analiz altyapısı, `005` migration ile R-08 sentetik veri tutarlılığı çözümü ve yönetici analiz API'leri (`points`, `density-grid`, `building-stats`, `buffers`, güncellenen `priority`/`clusters`/`buffer-analysis`/`issues`).
    - `6.5.2` *(Tamamlandı — `741900b`)*: İnteraktif Mekânsal Analiz Merkezi (`/yonetim/analiz` — 6 analiz ailesi, etkileşimli metrik tampon, kapsam senkronizasyonu) ve R-10 `issue_buffers_30m.sld` renk uyumu.
    - `6.5.3` *(Tamamlandı — `7d914b6`)*: Bakım Öncelikleri ve Karar Destek Sistemi (`/yonetim/oncelikler`, `/yonetim` ilk 5 öncelikli talep bölümü ve `/yonetim/analiz?analysis=priority&issue_id=...` odaklama entegrasyonu).
    - `6.6` *(Tamamlandı ve Onaylandı)*: Örtüşen işaretçi seçicisi, harita etiket okunabilirliği, analiz paneli ergonomisi, `#prio-f-sort` düzeltmesi, ortak sabit yönetici paneli yerleşim mimarisi (`100vh`/`100dvh` sabit sol menü + sabit üst çubuk + bağımsız sağ kaydırma), 9×5 responsive doğrulama ve WCAG AA kontrast/klavye/odak iyileştirmeleri.
  - Akademik sorumluluk/pilot proje uyarısının arayüz altbilgisinde açıkça yer alması.
- **Teslimatlar:** Responsive, sade, erişilebilir Türkçe Web CBS arayüzü.
- **Kabul Kriterleri:**
  - Öğrenci uçtan uca kayıt → giriş → haritadan konum seçme → fotoğraf yükleme → bildirim oluşturma → destekleme akışını tamamlayabilmeli.
  - Yönetici uçtan uca filtreleme → yoğunluk haritası açma → benzer bildirim görme → durum güncelleme → istatistik inceleme akışını tamamlayabilmeli.
  - Mobil ve masaüstü ekran genişliklerinde kullanılabilir olmalı.
- **Test / Doğrulama Yöntemi:** Manuel senaryo testleri, tarayıcı konsolu/ağ hatası sıfırlık kontrolü, API-arayüz uçtan uca doğrulama.

---

### Aşama 7 — Otomatik Testler, CI/CD, Başlatma Betikleri ve Doğrulama
- **Bağımlılıklar:** Aşama 6 tamamlanması.
- **Görevler:**
  - Gerçekçi fakat açıkça **`[TEST VERİSİ]`** olarak etiketlenmiş sentetik kampüs sorun verisi oluşturucu betik (`scripts/seed_test_data.py`).
  - WSL ortamı için tek komut kurulum, başlatma, durdurma ve durum kontrolü betikleri (`scripts/start_all.sh`, `scripts/stop_all.sh`, `scripts/check_status.sh`).
  - GitHub Actions CI iş akışı (`.github/workflows/ci.yml`): kod biçim/lint kontrolü ve PostgreSQL+PostGIS servis konteyneri ile otomatik `pytest` çalıştırma.
  - Güvenlik, performans (RAM/disk izleme) ve hata dayanıklılığı (GeoServer kapalıyken zarif uyarı vb.) doğrulamaları.
- **Teslimatlar:** Çalışan CI iş akışı, operasyon betikleri, test raporu özeti.
- **Kabul Kriterleri:**
  - Tüm otomatik testler yerel ortamda yeşil geçmeli.
  - Başlatma ve durdurma betikleri temiz çalışmalı; GeoServer bellek sınırı aşılmamalı.
  - CI yapılandırması geçerli YAML ve ücretsiz GitHub Actions runner uyumlu olmalı.
- **Test / Doğrulama Yöntemi:** Tam test paketi koşumu, baştan kurulum provası, kaynak kullanımı ölçümü.

---

### Aşama 8 — Akademik Çıktılar, Canlı Sunum Hazırlığı ve Son Teslim
- **Bağımlılıklar:** Aşama 7 tamamlanması.
- **Görevler:**
  - QGIS üzerinden yüksek çözünürlüklü akademik harita çıktıları (kampüs çalışma alanı haritası, örnek sorun dağılımı/yoğunluk haritası — test verisi olduğu belirtilerek).
  - Canlı sınıf sunumu için adım adım demo senaryosu ve olası bağlantı kesintisi için yedek plan.
  - `README.md`, kurulum kılavuzu ve tüm `docs/` belgelerinin son sürümle tam uyumlu hâle getirilmesi.
- **Teslimatlar:** Sunum demo rehberi, QGIS harita çıktıları, son doğrulanmış proje sürümü.
- **Kabul Kriterleri:**
  - Tüm akademik gereksinimler (gerçek problem, QGIS+WebGIS, mekânsal analiz, konumsal DB, görselleştirme, canlı sunum) eksiksiz karşılanmış olmalı.
  - Proje baştan sona sıfır hata ile canlı demo yapılabilir durumda olmalı.
- **Test / Doğrulama Yöntemi:** Baştan sona zamanlı canlı sunum provası ve son teslim kontrol listesi.
