# Kampüs360 — Proje Durumu

**Son Güncelleme:** 2026-12-03  
**Aktif Aşama:** Aşama 6.1 — Tasarım Sistemi, Ortak Bileşenler, Sayfa İskeletleri ve Yerel Statik Sunum (**Tamamlandı ve Onaylandı**)  
**Sonraki Aşama:** Aşama 6.2 — Kayıt, Giriş, Çıkış, Oturum ve Rol Bazlı Navigasyon (**Onay Bekliyor**)

---

## 1. Aşama İlerleme Tablosu

| Aşama | Başlık | Durum |
| :---: | :--- | :--- |
| **1** | Proje Başlangıcı, Ortam Doğrulama ve Dokümantasyon | Tamamlandı (`abcf408`) |
| **2** | Geliştirme Altyapısı, Klasör İskeleti, Veritabanı ve Güvenlik Temeli | Tamamlandı (`abcf408`) |
| **3** | Coğrafi Veri Temini, QGIS Doğrulaması ve PostGIS Aktarımı | Tamamlandı (`7c2f5e0`) |
| **4** | PostGIS Mekânsal Analizler, SQL VIEW'lar ve GeoServer Entegrasyonu | Tamamlandı (`03e1506`) |
| **5** | Backend REST API, Kimlik Doğrulama ve Fotoğraf Yönetimi | Tamamlandı (`31e83ce`) |
| **6.1** | Tasarım Tokenları, Yerel Varlıklar, Ortak Bileşenler ve Sayfa İskeletleri | Tamamlandı (Onaylandı) |
| **6.2** | Kayıt, Giriş, Çıkış, Oturum ve Rol Bazlı Navigasyon | Planlandı (Onay bekliyor) |
| **6.3** | Öğrenci Haritası, Liste, Detay, 30 m Uyarısı, Bildirim/Destek ve Bildirimlerim | Planlandı |
| **6.4** | Yönetici Genel Bakış ve Bildirim Yönetimi | Planlandı |
| **6.5** | Mekânsal Analiz Merkezi ve Bakım Öncelikleri | Planlandı |
| **6.6** | Responsive, Erişilebilirlik, Hata Durumları ve Son Entegrasyon Kontrolleri | Planlandı |
| **7** | Otomatik Testler, CI/CD, Başlatma Betikleri ve Doğrulama | Planlandı |
| **8** | Akademik Çıktılar, Canlı Sunum Hazırlığı ve Son Teslim | Planlandı |

---

## 2. Tamamlanan İşler (Aşama 6.1)

- [x] Onaylı yerel ön yüz statik varlıkları resmî sürümlerinden edinildi (`OpenLayers v10.11.0`, `Inter v4.1 InterVariable.woff2`, `Lucide 1.87.0` 38 seçili SVG ikon -> `sprite.svg`) ve tam lisans metinleriyle `frontend/assets/vendor/LICENSES.md` dosyasına kaydedildi.
- [x] Kurumsal mavi tasarım sistemi (`tokens.css`–`responsive.css`) ve çekirdek JS modülleri (`constants.js`, `api.js`, `auth.js`, `ui.js`, `nav.js`, `shell.js`) oluşturuldu.
- [x] 9 sayfa iskeleti ile `forbidden.html` / `not-found.html` oluşturuldu ve kullanıcı geri bildirimi doğrultusunda görsel olarak revize edildi (giriş formsuz harita önizlemeli ana sayfa + 3 adım, iki bölümlü lacivert/beyaz giriş-kayıt ekranları, `352 px` kesintisiz filtreli harita sol paneli).
- [x] Flask aynı kökenli frontend sunumu ve sunucu tarafı RBAC erişim kontrolü (`backend/app/routes/frontend.py`) ile başlatma/durdurma betikleri (`scripts/start_backend.sh`, `stop_backend.sh`) eklendi.
- [x] `pytest` (33/33 geçti: 28 backend + 5 frontend yetki/statik testi) ve `ruff` (0 hata) doğrulandı; masaüstü tarayıcı tasarımı ve teknik sonuçlar kullanıcı tarafından onaylandı.

---

## 3. Açık Takip Listesi ve Planlanan Geçişler

- [ ] **Responsive Tarayıcı Kontrolleri (Aşama 6.6'ya kadar takip edilecek):** `1366×768` dizüstü masaüstü, tablet (~`900 px`), `390 px` ve `320 px` mobil genişliklerinde gerçek tarayıcı görsel doğrulamaları henüz tamamlanmamıştır.
- [ ] **Ana Sayfa Harita Önizlemesinin Gerçek Kampüs Verilerine Geçişi (Aşama 6.3):** Ana sayfadaki (`frontend/pages/home.html`) temsili kartografik SVG önizlemesi, Aşama 6.3'te gerçek SAÜ Esentepe Kampüsü verileriyle (yerel GeoServer / OpenLayers veya doğrulanmış kampüs geometrisiyle) değiştirilecektir.
- [ ] **Aşama 6.2 Başlangıç Onayı:** Kayıt, giriş, çıkış, oturum yenileme, CSRF akışı ve rol bazlı yönlendirme uygulaması için kullanıcı onayı beklenmektedir.

---

## 4. Açık Riskler ve Kayıtlı İyileştirmeler

| ID | Risk / İyileştirme | Önem | Hedef Alt Aşama / Azaltma Planı |
| :---: | :--- | :---: | :--- |
| **R-08** | **Toplulaştırılmış SQL VIEW'larda sentetik veri tutarsızlığı:** `vw_building_issue_stats`, `vw_issue_density_grid` ile `vw_issue_priority.nearby_open_count` ve `vw_issue_buffers_30m.cluster_size` alt sorguları gerçek ve sentetik kayıtları birlikte hesaplıyor; API'nin varsayılan `include_synthetic=false` kapsamıyla eşleşmiyor | **Yüksek** | **Aşama 6.5 Öncesi Zorunlu** — Mevcut SQL VIEW'lar şimdilik değiştirilmedi; 6.5 uygulamasından önce tüm analizlerde kapsam tutarlılığını garanti eden çözüm planlanıp test edilecek |
| **R-09** | `GET /api/issues` ve `GET /api/admin/issues` yanıtlarında `total_count` eksikliği | Orta | **Aşama 6.3 / 6.4** — Sayfalama doğruluğu için geriye dönük uyumlu `total_count` alanı eklenmesi değerlendirilecek |
| **R-10** | Mevcut `gis/styles/*.sld` renkleri ile `UI_UX_TASARIM.md` §2.3/§5 durum ve harita paleti farkı | Orta | **Aşama 6.3 / 6.5** — Mevcut SLD'lere dokunulmadı; gerekirse karşılaştırmalı önizleme ile onay alınacak |
| **R-02** | Esentepe Kampüsü'nde 181 binanın 138'inde (%76.2) OSM bina adı eksik; saha doğrulaması yok | Orta | **Belgelendi** — Arayüzde uydurma isim kullanılmayacak |
| **R-07** | Çevrimdışı / internet kesintisinde ön yüz ve harita çalışabilirliği | Düşük | **Azaltıldı** — OpenLayers, Inter ve SVG ikonları yerel sunuluyor; 6.3'te OSM kesintisinde yerel GeoServer yedek gösterimi test edilecek |
