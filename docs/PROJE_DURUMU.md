# Kampüs360 — Proje Durumu

**Son Güncelleme:** 2026-12-02  
**Aktif Aşama:** Aşama 2 — Geliştirme Altyapısı, Klasör İskeleti, Veritabanı ve Güvenlik Temeli (**Tamamlandı — Kullanıcı Onayı Bekleniyor**)  
**Sonraki Aşama:** Aşama 3 — Coğrafi Veri Temini, QGIS Doğrulaması ve PostGIS Aktarımı

---

## 1. Aşama İlerleme Tablosu

| Aşama | Başlık | Durum |
| :---: | :--- | :--- |
| **1** | Proje Başlangıcı, Ortam Doğrulama ve Dokümantasyon | Tamamlandı (Onaylandı) |
| **2** | Geliştirme Altyapısı, Klasör İskeleti, Veritabanı ve Güvenlik Temeli | Tamamlandı (Onay bekleniyor) |
| **3** | Coğrafi Veri Temini, QGIS Doğrulaması ve PostGIS Aktarımı | Planlandı |
| **4** | PostGIS Mekânsal Analizler, SQL VIEW'lar ve GeoServer Entegrasyonu | Planlandı |
| **5** | Backend REST API, Kimlik Doğrulama ve Fotoğraf Yönetimi | Planlandı |
| **6** | Frontend Web CBS Uygulaması (Öğrenci ve Yönetici Panelleri) | Planlandı |
| **7** | Otomatik Testler, CI/CD, Başlatma Betikleri ve Doğrulama | Planlandı |
| **8** | Akademik Çıktılar, Canlı Sunum Hazırlığı ve Son Teslim | Planlandı |

---

## 2. Tamamlanan İşler

### Aşama 1
- [x] Çalışma ortamı (Windows + WSL Ubuntu 24.04.5 LTS) ve araç sürümleri doğrulandı.
- [x] `AGENTS.md` tek yetkili kural dosyası ve tüm temel proje dokümanları oluşturuldu.

### Aşama 2
- [x] WSL üzerinde `python3.12-venv` kuruldu, `.venv` oluşturuldu ve tüm onaylı Python bağımlılıkları kurulup kesin sürümleri (`requirements.txt`, `requirements-dev.txt`, `requirements.lock`) sabitlendi.
- [x] Proje klasör iskeleti, `.env.example` ve `pyproject.toml` oluşturuldu.
- [x] Üç ayrı en az yetkili PostgreSQL rolü (`kampus360_app`, `kampus360_test_app`, `kampus360_geoserver`), ayrı `kampus360` ve `kampus360_test` veritabanları ve PostGIS 3.4.2 eklentisi güvenli kurulum betiğiyle (`scripts/setup_postgres.sh`) oluşturuldu.
- [x] Numaralı SQL şema/yetki betikleri (`001_initial_schema.sql`, `002_geoserver_readonly_grants.sql`) ve idempotent migration betiği (`scripts/apply_migrations.sh`) her iki veritabanına başarıyla uygulandı.
- [x] Flask uygulama fabrikası (`create_app`), yapılandırma, DB katmanı ve `/api/health` uç noktası geliştirildi ve canlı HTTP üzerinden (`200 OK`) doğrulandı.
- [x] `pytest` (10/10 geçti), `ruff` (0 hata) ve uçtan uca veritabanı rol/gizlilik izolasyonu doğrulamaları tamamlandı.
- [x] Salt okunur OSM ön kontrolünde `Sakarya Üniversitesi` (`way/216324005`) kaydının mevcut olduğu doğrulandı.

---

## 3. Aşama 3 İçin Bekleyen Kullanıcı Onayları ve Ön Koşullar

1. **Aşama 2 Çıktılarının Onayı ve Aşama 3'e Geçiş İzni.**
2. **Coğrafi Veri Temini Yöntemi Onayı:** Esentepe Kampüsü kampüs sınırı, bina ve yol verilerinin OpenStreetMap'ten (Overpass API / yedek ayna veya QGIS QuickOSM / Geofabrik ücretsiz Türkiye verisi üzerinden) indirilip Windows QGIS 3.44 ile görsel/topolojik doğrulama yapılması ve `ogr2ogr` ile `kampus360` PostGIS veritabanına aktarılması.
3. *(İsteğe Bağlı)* Aşama 1 + Aşama 2 dosyaları için WSL Git üzerinden ilk yerel commit atılmasını ister misiniz? (Onay verilmedikçe commit/push yapılmaz.)

---

## 4. Açık Riskler ve Takip Listesi

| ID | Risk | Önem | Durum / Azaltma Planı |
| :---: | :--- | :---: | :--- |
| R-01 | WSL'de `python3.12-venv` ve `pip` eksikti | Yüksek | **Çözüldü** (Aşama 2'de kuruldu ve `.venv` doğrulandı) |
| R-02 | Esentepe Kampüsü OSM verilerinde eksik bina adları veya kaba kampüs sınırı olabilir | Yüksek | **Açık** — Aşama 3'te QGIS 3.44 ile görsel/topolojik doğrulama yapılacak, eksikler raporlanacak |
| R-03 | Genel Overpass API uç noktalarında yoğunluk (`502` / zaman aşımı) yaşanabiliyor | Orta | **Yeni (Aşama 2 Ön Kontrolü)** — Aşama 3'te tekrar deneme, yedek Overpass aynası veya QGIS/Geofabrik ücretsiz Türkiye verisi alternatifi kullanılacak |
| R-04 | Windows Git üzerinden WSL dizininde `dubious ownership` hatası | Orta | **Kontrol Altında** — Tüm Git işlemleri WSL Git ile yürütülüyor |
| R-05 | GeoServer ile Flask arası CORS/proxy ve bellek tüketimi | Orta | **Açık** — Aşama 4'te `JAVA_OPTS` bellek sınırı ve kontrollü proxy/CORS uygulanacak |
| R-06 | Öğrenci fotoğraf yüklemelerinde güvenlik (zararlı dosya, EXIF sızıntısı, disk dolması) | Yüksek | **Açık** — Aşama 5'te Pillow doğrulama, EXIF temizleme, boyut sınırı ve UUID dosya adlandırma uygulanacak |
