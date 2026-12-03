# Kampüs360 — Proje Durumu

**Son Güncelleme:** 2026-12-03  
**Aktif Aşama:** Aşama 6.3.2 — Sorun Bildirme, Konum Seçimi ve Mekânsal Doğrulama (**Tamamlandı ve Onaylandı**)  
**Sonraki Aşama:** Aşama 6.3.3 — Canlı Bildirim Listesi, Detay, Destekleme ve Bildirimlerim (**Onay Bekliyor**)

---

## 1. Aşama İlerleme Tablosu

| Aşama | Başlık | Durum |
| :---: | :--- | :--- |
| **1** | Proje Başlangıcı, Ortam Doğrulama ve Dokümantasyon | Tamamlandı (`abcf408`) |
| **2** | Geliştirme Altyapısı, Klasör İskeleti, Veritabanı ve Güvenlik Temeli | Tamamlandı (`abcf408`) |
| **3** | Coğrafi Veri Temini, QGIS Doğrulaması ve PostGIS Aktarımı | Tamamlandı (`7c2f5e0`) |
| **4** | PostGIS Mekânsal Analizler, SQL VIEW'lar ve GeoServer Entegrasyonu | Tamamlandı (`03e1506`) |
| **5** | Backend REST API, Kimlik Doğrulama ve Fotoğraf Yönetimi | Tamamlandı (`31e83ce`) |
| **6.1** | Tasarım Tokenları, Yerel Varlıklar, Ortak Bileşenler ve Sayfa İskeletleri | Tamamlandı (`2788450`) |
| **6.2** | Kayıt, Giriş, Çıkış, Oturum ve Rol Bazlı Navigasyon | Tamamlandı (`d6a320b`) |
| **6.3.1** | Canlı Kampüs Haritası, Katman Yönetimi ve Gerçek Kampüs Önizlemesi | Tamamlandı (`c518121`) |
| **6.3.2** | Sorun Bildirme, Konum Seçimi, Kampüs Kontrolü ve 30 m Benzer Sorun Uyarısı | Tamamlandı (Onaylandı) |
| **6.3.3** | Canlı Bildirim Listesi, Detay, Destekleme ve Bildirimlerim | Planlandı (Onay bekliyor) |
| **6.4** | Yönetici Genel Bakış ve Bildirim Yönetimi | Planlandı |
| **6.5** | Mekânsal Analiz Merkezi ve Bakım Öncelikleri | Planlandı |
| **6.6** | Responsive, Erişilebilirlik, Hata Durumları ve Son Entegrasyon Kontrolleri | Planlandı |
| **7** | Otomatik Testler, CI/CD, Başlatma Betikleri ve Doğrulama | Planlandı |
| **8** | Akademik Çıktılar, Canlı Sunum Hazırlığı ve Son Teslim | Planlandı |

---

## 2. Tamamlanan İşler (Aşama 6.3.2)

- [x] Üst navigasyondaki (`frontend/assets/js/components/nav.js`) ve sol paneldeki (`frontend/pages/map.html`) "Sorun Bildir" butonları aynı işlevsel akışa bağlandı; oturumsuz kullanıcılar güvenli biçimde `/giris?next=%2Fharita` adresine yönlendirilir.
- [x] Harita konum seçimi ve metrik tampon modülü (`frontend/assets/js/map/location-picker.js`) oluşturuldu: `EPSG:3857 -> EPSG:4326` dönüşümü, bina/yol sembolojisinden ayırt edilebilen seçili nokta ve kampüs dışı uyarı işaretçisi, Web Mercator bozulması olmadan küresel jeodezik `ol.geom.Polygon.circular([lon, lat], 30, 64)` rehber çemberi ve oluşturulan bildirim işaretçisi.
- [x] Sorun bildirme form paneli ve mekânsal doğrulama (`frontend/assets/js/map/issue-report.js`, `pages/map.js`, `map.css`, `responsive.css`) eklendi:
  - `/api/campus/config` üzerinden dinamik kategoriler (sabit liste yok); başlık, açıklama, konum ve isteğe bağlı tek fotoğraf (`JPEG`, `PNG`, `WEBP`, ≤ 5 MB, önizleme ve kaldırma).
  - `/api/issues/nearby` ile `AbortController` + sıra numarası korumalı yarış-koşulsuz kampüs içi/dışı doğrulama, uydurma isim olmadan en yakın bina bilgisi, 30 m aynı kategorideki benzer açık bildirim uyarısı (sentetik kayıtların karışmadığı backend + testlerle doğrulandı; yeni bildirim engellenmez, destekleme altyapı kancası 6.3.3 için hazır).
  - `POST /api/issues` (fotoğraflı `multipart/form-data` / fotoğrafsız JSON, bellek içi CSRF), çift gönderim engeli, `401/403/413/422/400`/ağ hata yönetimi, yanlışlıkla veri kaybına karşı onay çubuğu + `beforeunload` koruması ve başarılı kayıt sonucu kartı.
- [x] Doğrulama tamamlandı: `pytest` (**42/42 PASSED**, izole `kampus360_test` DB'de kampüs içi/dışı, en yakın bina, 30 m benzer uyarı, sentetik izolasyonu, fotoğraflı/fotoğrafsız kayıt ve PostGIS koordinat doğrulaması dahil), `ruff check` (**0 hata**) ve headless Chrome CDP (`1920×1080`, `1366×768`, `900×1024`, `390×844` mobil akış, 0 konsol/JS hatası, yatay taşma yok, yerel geliştirme DB'sine kayıt yazılmadı).
- [x] Kullanıcı tarayıcı incelemesiyle manuel doğrulama tamamlandı ve Aşama 6.3.2 onaylandı: fotoğraflı ve fotoğrafsız bildirim oluşturma, kampüs sınırı doğrulaması, otomatik bina eşleştirme, fotoğraf önizleme, kayıt sonrası işaretçi gösterimi ve 30 m benzer bildirim uyarısı doğrulandı.

---

## 3. Ekran Bazlı Tarayıcı / Responsive Durumu ve Açık Takip Listesi

| Ekran | Tamamlanan Doğrulamalar | Henüz Yapılmayan / Açık Kontroller |
| :--- | :--- | :--- |
| **Ana Sayfa (`/`)** | Masaüstü kullanıcı manuel incelemesi (`1920×1080`), headless Chrome (`1920×1080`, `390×844`, 0 konsol hatası, yatay taşma yok) | `1366×768`, tablet (~`900 px`), `320 px` dar mobil, klavye/ekran okuyucu erişilebilirlik |
| **Kampüs Haritası (`/harita` — 6.3.1 + 6.3.2)** | 6.3.1 14 manuel kontrol; 6.3.2 manuel doğrulama (fotoğraflı/fotoğrafsız kayıt, kampüs sınırı, bina eşleştirme, fotoğraf önizleme, kayıt sonrası işaretçi, 30 m benzer uyarı) + headless Chrome (`1920×1080`, `1366×768`, `900×1024`, `390×844`, 0 konsol hatası) | Manuel geçersiz dosya/boyut ve veri kaybı iptal onayı testi, oturumsuz yönlendirme manuel kontrolü, `320 px` dar mobil, gerçek dokunmatik cihaz testi, klavye/erişilebilirlik |
| **Giriş (`/giris`) ve Kayıt (`/kayit`)** | Masaüstü manuel kayıt/giriş/doğrulama akışı (Aşama 6.2) | `1366×768`, tablet (~`900 px`), `390 px` ve `320 px` mobil, DevTools konsol ve klavye/erişilebilirlik |
| **Bildirimlerim (`/bildirimlerim`) ve Yönetim (`/yonetim*`)** | Masaüstü manuel oturum/rol/navigasyon/çıkış kontrolleri (Aşama 6.2) | İçerik entegrasyonu (6.3.3 / 6.4 / 6.5) sonrası tüm responsive genişlikler, DevTools konsol ve erişilebilirlik |

- [ ] **Kayıtlı Bildirimlerin Kalıcı Yüklenmesi ve Bildirimlerim Ekranı (Aşama 6.3.3):** Aşama 6.3.2 kapsamında sayfa yenilendiğinde önceki bildirimler haritada henüz yeniden yüklenmemektedir. Aşama 6.3.3'te `GET /api/issues` üzerinden tüm kayıtlı bildirimlerin haritada kalıcı işaretçilerle ve sol listede gösterilmesi, detay/destekleme akışı ve `/bildirimlerim` ekranının çalışır hâle getirilmesi sağlanacaktır.
- [ ] **Manuel Geliştirme Test Bildirimlerinin Veri Hijyeni (Analiz / Teslim Öncesi):** Aşama 6.3.2 tarayıcı incelemesi sırasında yerel veritabanında oluşturulan manuel test bildirimleri ve fotoğrafları sonraki alt aşamalarda doğrulama için şimdilik korunmaktadır; ileride gerçek yönetici istatistikleri ve mekânsal analiz sonuçlarını etkilememesi için kontrollü temizleme veya `is_synthetic=true` olarak ayrıştırma yapılacaktır.
- [ ] **Aşama 6.3.3 Başlangıç Onayı:** Canlı bildirim listesi, harita işaretçilerinin kalıcı gösterimi, detay, destekleme ve `Bildirimlerim` ekranı geliştirmesi için kullanıcı onayı beklenmektedir.

---

## 4. Açık Riskler ve Kayıtlı İyileştirmeler

| ID | Risk / İyileştirme | Önem | Hedef Alt Aşama / Azaltma Planı |
| :---: | :--- | :---: | :--- |
| **R-08** | **Toplulaştırılmış SQL VIEW'larda sentetik veri tutarsızlığı:** `vw_building_issue_stats`, `vw_issue_density_grid` ile `vw_issue_priority.nearby_open_count` ve `vw_issue_buffers_30m.cluster_size` alt sorguları gerçek ve sentetik kayıtları birlikte hesaplıyor; API'nin varsayılan `include_synthetic=false` kapsamıyla eşleşmiyor | **Yüksek** | **Aşama 6.5 Öncesi Zorunlu** — Mevcut SQL VIEW'lar şimdilik değiştirilmedi; 6.5 uygulamasından önce tüm analizlerde kapsam tutarlılığını garanti eden çözüm planlanıp test edilecek |
| **R-09** | `GET /api/issues` ve `GET /api/admin/issues` yanıtlarında `total_count` eksikliği | Orta | **Aşama 6.3 / 6.4** — Sayfalama doğruluğu için geriye dönük uyumlu `total_count` alanı eklenmesi değerlendirilecek |
| **R-10** | Mevcut `gis/styles/*.sld` renkleri ile `UI_UX_TASARIM.md` §2.3/§5 durum ve harita paleti farkı | Orta | **Aşama 6.3.2–6.3.3 Sonrası Yeniden Değerlendirme** — Mevcut SLD stilleri şimdilik korunuyor; sorun bildirimleri katmanı eklendikten sonra harita okunabilirliği ve renk yoğunluğu tekrar değerlendirilip gerekirse onay alınacak |
| **R-02** | Esentepe Kampüsü'nde 181 binanın 138'inde (%76.2) OSM bina adı eksik; saha doğrulaması yok | Orta | **Belgelendi** — Arayüzde uydurma isim kullanılmayacak |
| **R-07** | Çevrimdışı / internet kesintisinde ön yüz ve harita çalışabilirliği | Düşük | **Azaltıldı** — OpenLayers, Inter ve SVG ikonları yerel sunuluyor; 6.3'te OSM kesintisinde yerel GeoServer yedek gösterimi test edilecek |
