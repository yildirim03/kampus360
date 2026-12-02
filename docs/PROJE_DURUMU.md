# Kampüs360 — Proje Durumu

**Son Güncelleme:** 2026-12-02  
**Aktif Aşama:** Aşama 3 — Coğrafi Veri Temini, QGIS Doğrulaması ve PostGIS Aktarımı (**Tamamlandı — Kullanıcı Onayı Bekleniyor**)  
**Sonraki Aşama:** Aşama 4 — PostGIS Mekânsal Analizler, SQL VIEW'lar ve GeoServer Entegrasyonu

---

## 1. Aşama İlerleme Tablosu

| Aşama | Başlık | Durum |
| :---: | :--- | :--- |
| **1** | Proje Başlangıcı, Ortam Doğrulama ve Dokümantasyon | Tamamlandı (Onaylandı, `abcf408`) |
| **2** | Geliştirme Altyapısı, Klasör İskeleti, Veritabanı ve Güvenlik Temeli | Tamamlandı (Onaylandı, `abcf408`) |
| **3** | Coğrafi Veri Temini, QGIS Doğrulaması ve PostGIS Aktarımı | Tamamlandı (Onay bekleniyor) |
| **4** | PostGIS Mekânsal Analizler, SQL VIEW'lar ve GeoServer Entegrasyonu | Planlandı |
| **5** | Backend REST API, Kimlik Doğrulama ve Fotoğraf Yönetimi | Planlandı |
| **6** | Frontend Web CBS Uygulaması (Öğrenci ve Yönetici Panelleri) | Planlandı |
| **7** | Otomatik Testler, CI/CD, Başlatma Betikleri ve Doğrulama | Planlandı |
| **8** | Akademik Çıktılar, Canlı Sunum Hazırlığı ve Son Teslim | Planlandı |

---

## 2. Tamamlanan İşler (Aşama 3)

- [x] Aşama 1 ve Aşama 2 dosyaları WSL Git üzerinden ilk yerel commit (`abcf408`, 32 dosya, push yok) olarak kaydedildi.
- [x] Resmî OpenStreetMap API v0.6 üzerinden yalnızca SAÜ Esentepe Kampüsü bbox verisi (`1.73 MB`, `way/216324005`) ücretsiz ve tekrarlanabilir biçimde indirildi (`scripts/fetch_osm_campus.py`).
- [x] Veriler temizlenip kampüs sınırına kırpılarak `gis/processed/esentepe_kampus.gpkg` (`EPSG:4326`, 4 katman: sınır 1, bina 181, araç yolu 102, yaya yolu 62) üretildi ve doğrulandı (`scripts/prepare_campus_gpkg.py`).
- [x] Gerçek QGIS 3.44.15 PyQGIS motoruyla GEOS geçerlilik doğrulaması (`%100` geçerli) yapıldı ve yukarıdan aşağıya doğru sıralanmış (`Yaya -> Araç -> Binalar -> Sınır -> OSM Altlık`) `gis/qgis/kampus360_esentepe.qgz` projesi üretildi; Windows QGIS 3.44.15 masaüstü arayüzünde kullanıcı tarafından görsel kontrolü doğrulandı (fiziksel saha doğrulaması yapılmamıştır).
- [x] Mevcut verilere zarar vermeyen idempotent `ogr2ogr` + `ON CONFLICT` UPSERT betiği (`scripts/load_gis_data.sh`) ile `kampus360` ve `kampus360_test` PostGIS veritabanlarına aktarım tamamlandı.
- [x] PostGIS doğrulamaları, `kampus360_geoserver` salt okunur okuma kontrolü, `pytest` (13/13 geçti) ve `ruff` (0 hata) tamamlandı.
- [x] `docs/VERI_KAYNAKLARI.md`, `docs/GELISTIRME_GUNLUGU.md` ve `docs/PROJE_DURUMU.md` güncellendi.

---

## 3. Aşama 4 İçin Bekleyen Kullanıcı Onayları ve Ön Koşullar

1. **Aşama 3 Çıktılarının Onayı ve Aşama 4'e Geçiş İzni.**
2. *(Önerilen Kullanıcı Doğrulaması)* Windows QGIS 3.44.15 arayüzünde `kampus360_esentepe.qgz` projesinin veya PostGIS katmanlarının görsel kontrolü.
3. **Aşama 4 Hazırlığı (GeoServer 2.28.6):** `~/geoserver` servisinin yerel `127.0.0.1:8080` üzerinde bellek sınırlı (`-Xms256m -Xmx512m`) olarak başlatılması, `kampus360` workspace / PostGIS veri deposunun (`kampus360_geoserver` salt okunur rolüyle) yapılandırılması ve kişisel veriden arındırılmış SQL `VIEW` katmanlarının WMS/WFS/CQL/SLD ile yayımlanması.
4. *(İsteğe Bağlı)* Aşama 3 dosyaları için yeni yerel commit atılıp atılmayacağı (onay verilmedikçe commit/push yapılmaz).

---

## 4. Açık Riskler ve Takip Listesi

| ID | Risk | Önem | Durum / Azaltma Planı |
| :---: | :--- | :---: | :--- |
| R-02 | Esentepe Kampüsü'nde 181 binanın 138'inde (%76.2) OSM bina adı eksik | Orta | **Belgelendi** — Uydurma isim eklenmedi (`NULL`); kullanıcı QGIS'te isterse yalnızca kesin bildiği/doğruladığı bina adlarını daha sonra güncelleyebilir |
| R-03 | Genel Overpass API uç noktalarında yoğunluk (`502` / zaman aşımı) | Düşük | **Azaltıldı** — Resmî OSM API v0.6 birincil kaynak, Overpass aynaları yedek yapıldı |
| R-04 | Windows QGIS'te `\\wsl.localhost` (WSL2 9P) üzerinden `.gpkg` açıldığında SQLite `database is locked` hatası | Orta | **Belgelendi & Çözüldü** — Yerel NTFS kopya ile `.qgz` açma veya doğrudan PostGIS (`127.0.0.1:5432`) bağlantısı kullanılacak |
| R-05 | GeoServer ile Flask arası CORS/proxy ve bellek tüketimi | Orta | **Açık** — Aşama 4'te ele alınacak |
| R-06 | Öğrenci fotoğraf yüklemelerinde güvenlik | Yüksek | **Açık** — Aşama 5'te ele alınacak |
