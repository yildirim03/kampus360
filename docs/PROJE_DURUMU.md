# Kampüs360 — Proje Durumu

**Son Güncelleme:** 2026-12-03  
**Aktif Aşama:** R-10 Harita Sembolojisi Revizyonu — Yardımcı Kampüs Katmanları (**Tamamlandı ve Onaylandı**)  
**Sonraki Aşama:** Aşama 6.4 — Yönetici Genel Bakış ve Bildirim Yönetimi (**Onay Bekliyor**)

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
| **6.3.2** | Sorun Bildirme, Konum Seçimi, Kampüs Kontrolü ve 30 m Benzer Sorun Uyarısı | Tamamlandı (`d6ea7be`) |
| **6.3.3** | Canlı Bildirim Listesi, Detay, Destekleme ve Bildirimlerim | Tamamlandı (Onaylandı) |
| **6.4** | Yönetici Genel Bakış ve Bildirim Yönetimi | Planlandı (Onay bekliyor) |
| **6.5** | Mekânsal Analiz Merkezi ve Bakım Öncelikleri | Planlandı |
| **6.6** | Responsive, Erişilebilirlik, Hata Durumları ve Son Entegrasyon Kontrolleri | Planlandı |
| **7** | Otomatik Testler, CI/CD, Başlatma Betikleri ve Doğrulama | Planlandı |
| **8** | Akademik Çıktılar, Canlı Sunum Hazırlığı ve Son Teslim | Planlandı |

---

## 2. Tamamlanan İşler (Aşama 6.3.3)

- [x] Kalıcı harita işaretçileri katmanı (`frontend/assets/js/map/issues-layer.js`) mevcut `issuesOverlay` vektör katmanı üzerinden tek kaynak olarak bağlandı; `/api/issues` üzerinden gelen kayıtlar ilk açılışta, F5 sonrasında ve yeni kayıt oluşturulduğunda çift işaretçi oluşturmadan `EPSG:4326 -> EPSG:3857` dönüşümüyle çizilir. `UI_UX_TASARIM.md` §2.3 beş durum rengine ek olarak koyu dış kontur, beyaz halka, durum sembolü ve seçili odak etiketi eklendi; katman panelinden (`layer-panel.js`) `Sorun Bildirimleri` bağımsız açılıp kapatılabilir.
- [x] Canlı bildirim listesi ve filtreleme (`frontend/pages/map.html`, `frontend/assets/js/pages/map.js`, `map.css`) `352 px` sol panelde etkinleştirildi: kategori, durum ve bina filtreleri `AbortController` yarış-koşulu korumasıyla harita ve listeyi eş zamanlı günceller; R-09 `total_count` eksikliğine karşı `limit = PAGE_SIZE + 1` ile sonraki sayfa tespiti yapılır ve sayfadaki kayıt sayısı asla toplam veri kümesi gibi sunulmaz.
- [x] Ortak Bildirim Detay Paneli (`frontend/assets/js/components/issue-detail.js`, `components.css`) oluşturuldu: `/harita` üzerinde haritayı kapatmadan sağdan açılan `372 px` çekmece (mobilde alttan panel), `GET /api/issues/<id>`, kronolojik durum geçmişi zaman çizelgesi, yalnızca izinli `photo_url` ile fotoğraf görüntüleme, CSRF korumalı `POST/DELETE /api/issues/<id>/support` destekleme/geri alma ve 30 m benzer bildirim uyarısından formu kaybetmeden mevcut kaydı inceleme/destekleme akışı eklendi.
- [x] `/bildirimlerim` ekranı (`frontend/pages/my-issues.html`, `frontend/assets/js/pages/my-issues.js`) `/api/issues/mine` ile bağlandı: yalnızca oturum açmış kullanıcının kayıtları, durum filtresi, doğru sonuç sayısı, masaüstü tablo + mobil kart düzeni, detay/tarihçe/izinli fotoğraf ve `/harita?bildirim=<id>` derin bağlantılı `Haritada Göster` akışı eklendi.
- [x] Doğrulama tamamlandı: `pytest` (**44/44 PASSED**, izole `kampus360_test` DB'de liste/filtre/sayfalama, detay/tarihçe, fotoğraf yetkisi, destekleme/geri alma/reddedilmiş engel ve `Bildirimlerim` kullanıcı izolasyonu dahil), `ruff check` (**0 hata**) ve headless Chrome CDP (`1920×1080`, `1366×768`, `900×1024`, `390×844` ve önceki aşamadan açık kalan **`320×568` dar mobil** dahil tüm ekranlarda `overflowX: false`, 0 konsol/JS hatası, oturumsuz 0 fotoğraf isteği).
- [x] Kullanıcı tarayıcı incelemesiyle **19 manuel kontrol** başarıyla tamamlandı ve Aşama 6.3.3 onaylandı: kalıcı harita işaretçileri, F5 sonrası kayıtların yeniden yüklenmesi, filtreleme, harita-liste-detay senkronizasyonu, fotoğraf görüntüleme, destekleme, desteği geri alma, 30 m benzer bildirim akışı ve `Bildirimlerim` sayfası doğrulandı.
- [x] **R-10 Yardımcı Referans Katmanları Dengeli Semboloji Revizyonu (Tamamlandı ve Onaylandı):** `gis/styles/campus_boundary.sld` (`#0F766E`, `%4`), `campus_buildings.sld` (`#A3B9D4` `%85` / `#52769B`), `campus_roads.sld` (`#C9A36A` araç / `#459B85` kesikli yaya) ve GeoServer üzerinde yayımlanan canlı stiller güncellendi; ana sayfa WFS önizlemesi (`home.js`), OpenLayers katman paneli ve harita lejantı (`geoserver-layers.js`, `map.css`) birebir eşleştirildi. Bildirimlerin 5 durum rengi/sembolü korundu; öncesi/nötr/dengeli sabit kamera karşılaştırması ve kullanıcı tarayıcı incelemesiyle onaylandı (`44/44 pytest`, `0 ruff`, `0 konsol hatası`).

---

## 3. Ekran Bazlı Tarayıcı / Responsive Durumu ve Açık Takip Listesi

| Ekran | Tamamlanan Doğrulamalar | Henüz Yapılmayan / Açık Kontroller |
| :--- | :--- | :--- |
| **Ana Sayfa (`/`)** | Masaüstü kullanıcı manuel incelemesi (`1920×1080`), headless Chrome (`1920×1080`, `390×844`, `320×568`, 0 konsol hatası, yatay taşma yok) | `1366×768`, tablet (~`900 px`), klavye/ekran okuyucu erişilebilirlik |
| **Kampüs Haritası (`/harita` — 6.3.1–6.3.3)** | 6.3.1 (14), 6.3.2 ve 6.3.3 (19) kullanıcı manuel doğrulamaları; headless Chrome (`1920×1080`, `1366×768`, `900×1024`, `390×844`, `320×568` 0 taşma, 0 konsol hatası, çevrimdışı OSM kesintisi, oturumsuz 0 foto isteği) | Gerçek dokunmatik cihaz testi, klavye/ekran okuyucu erişilebilirlik |
| **Bildirimlerim (`/bildirimlerim`)** | Masaüstü kullanıcı manuel doğrulaması (19 kontrol kapsamı: liste, durum filtresi, detay/tarihçe, izinli fotoğraf, `Haritada Göster`), otomatik kullanıcı izolasyonu testi (`pytest`) | `1366×768`, tablet (~`900 px`), `390 px` ve `320 px` mobil responsive + DevTools konsol ve klavye/erişilebilirlik |
| **Giriş (`/giris`) ve Kayıt (`/kayit`)** | Masaüstü manuel kayıt/giriş (Aşama 6.2), headless Chrome `320×568` dar mobil (0 taşma) | `1366×768`, tablet (~`900 px`), `390 px`, klavye/erişilebilirlik |
| **Yönetim (`/yonetim*`)** | Masaüstü manuel oturum/rol/navigasyon/çıkış kontrolleri (Aşama 6.2) | İçerik entegrasyonu (Aşama 6.4 / 6.5) sonrası tüm responsive genişlikler, DevTools konsol ve erişilebilirlik |

- [ ] **Manuel Geliştirme Test Bildirimlerinin Veri Hijyeni (Analiz / Teslim Öncesi):** Yerel geliştirme veritabanındaki 4 manuel test bildirimi ve 1 yüklenen fotoğraf sonraki aşamalarda doğrulama için şimdilik korunmaktadır (`uploads/issues/` Git dışındadır); ileride gerçek yönetici istatistikleri ve mekânsal analiz sonuçlarını etkilememesi için kontrollü temizleme veya `is_synthetic=true` olarak ayrıştırma yapılacaktır.
- [ ] **Çok Yakın / Örtüşen Bildirim İşaretçilerinin Seçilebilirliği (İleri Değerlendirme):** Birbirine çok yakın veya aynı koordinattaki bildirim işaretçilerinin haritada kolayca seçilebilmesi (ör. tıklamada çoklu seçim listesi veya yakın nokta ayrıştırma) ilerleyen aşamalarda değerlendirilecektir.
- [ ] **Aşama 6.4 Başlangıç Onayı ve R-09 Planı:** Aşama 6.4 başında `/api/issues` ve `/api/admin/issues` uç noktalarına geriye dönük uyumlu `total_count` eklenmesi (R-09) ve yönetici genel bakış / bildirim yönetimi ekranlarının geliştirilmesi için kullanıcı onayı beklenmektedir.

---

## 4. Açık Riskler ve Kayıtlı İyileştirmeler

| ID | Risk / İyileştirme | Önem | Hedef Alt Aşama / Azaltma Planı |
| :---: | :--- | :---: | :--- |
| **R-08** | **Toplulaştırılmış SQL VIEW'larda sentetik veri tutarsızlığı:** `vw_building_issue_stats`, `vw_issue_density_grid` ile `vw_issue_priority.nearby_open_count` ve `vw_issue_buffers_30m.cluster_size` alt sorguları gerçek ve sentetik kayıtları birlikte hesaplıyor; API'nin varsayılan `include_synthetic=false` kapsamıyla eşleşmiyor | **Yüksek** | **Aşama 6.5 Öncesi Zorunlu** — Mevcut SQL VIEW'lar şimdilik değiştirilmedi; 6.5 uygulamasından önce tüm analizlerde kapsam tutarlılığını garanti eden çözüm planlanıp test edilecek |
| **R-09** | `GET /api/issues` ve `GET /api/admin/issues` yanıtlarında `total_count` eksikliği | Orta | **Aşama 6.4 Başı Planlandı** — `/api/issues` ve `/api/admin/issues` uç noktalarına geriye dönük uyumlu `total_count` eklenmesi ve frontend sayfalamasının buna göre güncellenmesi kararlaştırıldı (henüz uygulanmadı) |
| **R-10** | Mevcut `gis/styles/*.sld` renkleri ile `UI_UX_TASARIM.md` §2.3/§5 durum ve harita paleti farkı | Düşük (Kısmen Çözüldü) | **Yardımcı Kampüs Katmanları Tamamlandı (Onaylandı); 2 SLD Takibi Açık** — `campus_boundary.sld`, `campus_buildings.sld` ve `campus_roads.sld` onaylı dengeli kartografik palete geçirildi. Kalan iki uyumsuzluk planlı takip kapsamındadır: `issues_public.sld` durum renkleri **Aşama 6.4** kapsamında, `issue_buffers_30m.sld` tampon bölge renk uyumu **Aşama 6.5** kapsamında değerlendirilecek |
| **R-02** | Esentepe Kampüsü'nde 181 binanın 138'inde (%76.2) OSM bina adı eksik; saha doğrulaması yok | Orta | **Belgelendi** — Arayüzde uydurma isim kullanılmayacak |
| **R-07** | Çevrimdışı / internet kesintisinde ön yüz ve harita çalışabilirliği | Düşük | **Azaltıldı** — OpenLayers, Inter ve SVG ikonları yerel sunuluyor; 6.3'te OSM kesintisinde yerel GeoServer yedek gösterimi test edilecek |
