# Kampüs360 — Proje Durumu

**Son Güncelleme:** 2026-12-02  
**Aktif Aşama:** Aşama 4 — PostGIS Mekânsal Analizler, SQL VIEW'lar ve GeoServer Entegrasyonu (**Tamamlandı — Kullanıcı Onayı Bekleniyor**)  
**Sonraki Aşama:** Aşama 5 — Backend REST API, Kimlik Doğrulama ve Fotoğraf Yönetimi

---

## 1. Aşama İlerleme Tablosu

| Aşama | Başlık | Durum |
| :---: | :--- | :--- |
| **1** | Proje Başlangıcı, Ortam Doğrulama ve Dokümantasyon | Tamamlandı (`abcf408`) |
| **2** | Geliştirme Altyapısı, Klasör İskeleti, Veritabanı ve Güvenlik Temeli | Tamamlandı (`abcf408`) |
| **3** | Coğrafi Veri Temini, QGIS Doğrulaması ve PostGIS Aktarımı | Tamamlandı (`7c2f5e0`) |
| **4** | PostGIS Mekânsal Analizler, SQL VIEW'lar ve GeoServer Entegrasyonu | Tamamlandı (Onay bekleniyor) |
| **5** | Backend REST API, Kimlik Doğrulama ve Fotoğraf Yönetimi | Planlandı |
| **6** | Frontend Web CBS Uygulaması (Öğrenci ve Yönetici Panelleri) | Planlandı |
| **7** | Otomatik Testler, CI/CD, Başlatma Betikleri ve Doğrulama | Planlandı |
| **8** | Akademik Çıktılar, Canlı Sunum Hazırlığı ve Son Teslim | Planlandı |

---

## 2. Tamamlanan İşler (Aşama 4)

- [x] `db/migrations/003_spatial_analysis_views.sql` ve `004_geoserver_boundary_view.sql` ile 4 PostGIS mekânsal analiz fonksiyonu ve 7 kişisel veriden arındırılmış SQL VIEW oluşturuldu; `kampus360` ve `kampus360_test` veritabanlarına idempotent uygulandı.
- [x] Mesafe ve tampon bölge hesaplamaları metrik doğrulukla (`geography` ve `EPSG:32636` UTM Zone 36N) uygulandı (`30 m` tampon alanı `2808.0 m²`).
- [x] Açıklanabilir bakım önceliği modeli ve QGIS 3.44.15 canlı sunum mekânsal analiz rehberi (`docs/MEKANSAL_ANALIZ_VE_QGIS_REHBERI.md`) hazırlandı.
- [x] 8 adet açıkça işaretli `[SENTETİK TEST]` bildirimiyle (`scripts/seed_synthetic_spatial_demo.py`) tüm PostGIS görünümleri ve GeoServer servisleri doğrulandı.
- [x] GeoServer 2.28.6 bellek sınırlı (`-Xms256m -Xmx512m`) ve saf IPv4 (`-Djava.net.preferIPv4Stack=true`, `127.0.0.1:8080`) başlatma/durdurma betikleri hazırlandı; kullanıcı tarafından varsayılan yönetici parolası değiştirildi.
- [x] `kampus360` workspace, `WFS=BASIC` (salt okunur), salt okunur `kampus360_geoserver` PostGIS veri deposu, 8 SLD stili (`gis/styles/*.sld`) ve 8 anonim harita katmanı yayımlandı (`scripts/configure_geoserver.py`).
- [x] WMS (`GetCapabilities`, `GetMap` PNG), WFS (GeoJSON), `CQL_FILTER`, kişisel veri sıfır sızıntı ve WFS-T yazma engeli doğrulandı (`scripts/verify_geoserver.py`).
- [x] `pytest` (20/20 geçti) ve `ruff` (0 hata) doğrulamaları tamamlandı.

---

## 3. Aşama 5 İçin Bekleyen Kullanıcı Onayları ve Ön Koşullar

1. **Aşama 4 Çıktılarının Onayı ve Aşama 5'e Geçiş İzni.**
2. **Aşama 5 Kapsamı (Backend REST API, Kimlik Doğrulama ve Fotoğraf Yönetimi):**
   - Öğrenci kayıt/giriş/çıkış ve yönetici RBAC (`HttpOnly`, `SameSite=Lax` oturum çerezi + CSRF koruması, Werkzeug parola özetleme)
   - Sorun bildirimi CRUD (otomatik kampüs sınırı kontrolü, en yakın bina eşleştirme, 30 m benzer sorun uyarısı), destekleme ve yönetici durum güncelleme + tarihçe kaydı
   - Pillow ile güvenli fotoğraf yükleme (gerçek biçim doğrulama, EXIF/GPS temizleme, 5 MB ve boyut sınırı, UUID adlandırma, güvenli sunum)
   - Yönetici karar destek API uç noktaları (`/api/admin/stats`, `/api/admin/priority`, `/api/admin/clusters`, `/api/geoserver/...` salt okunur proxy değerlendirmesi)
   - Ek yeni sistem paketi veya Python kütüphanesi gerekmemektedir (mevcut `Flask`, `Werkzeug`, `psycopg`, `Pillow` yeterlidir).
3. *(İsteğe Bağlı)* Aşama 4 dosyaları için yeni yerel commit atılmasını ister misiniz? (Onay verilmedikçe commit/push yapılmaz.)

---

## 4. Açık Riskler ve Takip Listesi

| ID | Risk | Önem | Durum / Azaltma Planı |
| :---: | :--- | :---: | :--- |
| R-02 | Esentepe Kampüsü'nde 181 binanın 138'inde (%76.2) OSM bina adı eksik; saha doğrulaması yok | Orta | **Belgelendi** — Uydurma isim eklenmedi (`NULL`), saha doğrulaması sınırı açıkça raporlandı |
| R-04 | Windows QGIS'te `\\wsl.localhost` üzerinden `.gpkg` kilidi | Orta | **Çözüldü** — Yerel NTFS kopya veya doğrudan PostGIS/GeoServer WMS-WFS bağlantısı belgelendi |
| R-05 | Ön yüz (`:5000`) ile GeoServer (`:8080`) arası CORS | Orta | **Planlandı** — Aşama 5'te Flask üzerinden yalnızca izinli katmanlara yönelik salt okunur WMS/WFS proxy uç noktasıyla güvenli ve CORS'suz çözülecek |
| R-06 | Fotoğraf yükleme güvenliği (zararlı dosya, EXIF sızıntısı, disk dolması) | Yüksek | **Aşama 5'te uygulanacak** — Pillow doğrulama, EXIF temizleme, boyut/çözünürlük sınırı ve UUID dosya adlandırma |
