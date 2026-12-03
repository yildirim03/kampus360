# Kampüs360 — Proje Durumu

**Son Güncelleme:** 2026-12-03  
**Aktif Aşama:** Aşama 6.2 — Kayıt, Giriş, Çıkış, Oturum ve Rol Bazlı Navigasyon (**Tamamlandı ve Onaylandı**)  
**Sonraki Aşama:** Aşama 6.3 — Öğrenci Haritası, Liste, Detay, 30 m Uyarısı, Bildirim/Destek ve Bildirimlerim (**Onay Bekliyor**)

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
| **6.2** | Kayıt, Giriş, Çıkış, Oturum ve Rol Bazlı Navigasyon | Tamamlandı (Onaylandı) |
| **6.3** | Öğrenci Haritası, Liste, Detay, 30 m Uyarısı, Bildirim/Destek ve Bildirimlerim | Planlandı |
| **6.4** | Yönetici Genel Bakış ve Bildirim Yönetimi | Planlandı |
| **6.5** | Mekânsal Analiz Merkezi ve Bakım Öncelikleri | Planlandı |
| **6.6** | Responsive, Erişilebilirlik, Hata Durumları ve Son Entegrasyon Kontrolleri | Planlandı |
| **7** | Otomatik Testler, CI/CD, Başlatma Betikleri ve Doğrulama | Planlandı |
| **8** | Akademik Çıktılar, Canlı Sunum Hazırlığı ve Son Teslim | Planlandı |

---

## 2. Tamamlanan İşler (Aşama 6.2)

- [x] Kayıt ekranı (`/kayit` — `frontend/pages/register.html`, `frontend/assets/js/pages/register.js`) `POST /api/auth/register` uç noktasına bağlandı; ad soyad (2–120), e-posta ve backend parola kuralları (8–128 karakter, en az 1 harf ve 1 rakam), parola göster/gizle, alan bazlı Türkçe doğrulama, çift gönderim engeli, yalnız `student` rolü ve kayıt sonrası `/harita` yönlendirmesi uygulandı.
- [x] Giriş ekranı (`/giris` — `frontend/pages/login.html`, `frontend/assets/js/pages/login.js`) `POST /api/auth/login` uç noktasına bağlandı; `401` ve ağ/sunucu hata mesajları, parola göster/gizle, yükleniyor durumu, `student -> /harita`, `admin -> /yonetim` yönlendirmesi ve open-redirect korumalı sıkı yerel yol doğrulaması (`resolveSafeNextUrl`) eklendi.
- [x] Merkezi oturum yönetimi (`frontend/assets/js/core/auth.js`, `shell.js`) `/api/auth/me` ile sayfa yenilemede oturumu korur; CSRF anahtarı yalnızca bellekte tutulur (`localStorage`/`sessionStorage` kullanılmaz); korumalı sayfalarda oturum düşmesi halinde `/giris?durum=oturum_bitti&next=...` yönlendirmesi yapılır.
- [x] Rol bazlı navigasyon (`frontend/assets/js/components/nav.js`, `components.css`, `layout.css`, `responsive.css`) oturumsuz, öğrenci ve yönetici rolleri için ayrı ayrı güncellendi; erişilebilir kullanıcı menüsü, yönetici yan menüsü çıkışı ve CSRF korumalı `POST /api/auth/logout` entegre edildi. Öğrencideki "Sorun Bildir" düğmesi Aşama 6.3'e kadar işlevsel olmadığını açıkça bildirir.
- [x] `tests/test_frontend_routes.py` Aşama 6.2 uçtan uca akış ve JS güvenlik değişmezleri testleriyle genişletildi; `pytest` (**37/37 PASSED**), `ruff check` (**0 hata**) ve yerel canlı HTTP kontrolleri (`http://127.0.0.1:5000`) doğrulandı.
- [x] Masaüstü tarayıcı üzerinden manuel doğrulama tamamlandı ve onaylandı: kayıt, giriş, rol bazlı yönlendirme, oturum sürekliliği, öğrenci erişim kısıtlamaları, yönetici navigasyonu ve çıkış işlemleri doğrulandı.

---

## 3. Açık Takip Listesi ve Planlanan Geçişler

- [ ] **Responsive, Tarayıcı Konsolu ve Diğer Kontroller (Aşama 6.6'ya kadar takip edilecek):** `1366×768` dizüstü masaüstü, tablet (~`900 px`), `390 px` ve `320 px` mobil genişliklerdeki responsive tarayıcı kontrolleri, tarayıcı geliştirici konsolu (DevTools) kontrolü, klavye erişilebilirlik incelemesi ve ağ/hata senaryosu manuel testleri henüz gerçekleştirilmemiştir.
- [ ] **Ana Sayfa Harita Önizlemesinin Gerçek Kampüs Verilerine Geçişi (Aşama 6.3):** Ana sayfadaki (`frontend/pages/home.html`) temsili kartografik SVG önizlemesi, Aşama 6.3'te gerçek SAÜ Esentepe Kampüsü verileriyle değiştirilecektir.
- [ ] **Aşama 6.3 Başlangıç Onayı:** Öğrenci haritası, katmanlar, bildirim oluşturma/destekleme, 30 m benzer sorun uyarısı ve Bildirimlerim ekranı geliştirmesi için kullanıcı onayı beklenmektedir.

---

## 4. Açık Riskler ve Kayıtlı İyileştirmeler

| ID | Risk / İyileştirme | Önem | Hedef Alt Aşama / Azaltma Planı |
| :---: | :--- | :---: | :--- |
| **R-08** | **Toplulaştırılmış SQL VIEW'larda sentetik veri tutarsızlığı:** `vw_building_issue_stats`, `vw_issue_density_grid` ile `vw_issue_priority.nearby_open_count` ve `vw_issue_buffers_30m.cluster_size` alt sorguları gerçek ve sentetik kayıtları birlikte hesaplıyor; API'nin varsayılan `include_synthetic=false` kapsamıyla eşleşmiyor | **Yüksek** | **Aşama 6.5 Öncesi Zorunlu** — Mevcut SQL VIEW'lar şimdilik değiştirilmedi; 6.5 uygulamasından önce tüm analizlerde kapsam tutarlılığını garanti eden çözüm planlanıp test edilecek |
| **R-09** | `GET /api/issues` ve `GET /api/admin/issues` yanıtlarında `total_count` eksikliği | Orta | **Aşama 6.3 / 6.4** — Sayfalama doğruluğu için geriye dönük uyumlu `total_count` alanı eklenmesi değerlendirilecek |
| **R-10** | Mevcut `gis/styles/*.sld` renkleri ile `UI_UX_TASARIM.md` §2.3/§5 durum ve harita paleti farkı | Orta | **Aşama 6.3 / 6.5** — Mevcut SLD'lere dokunulmadı; gerekirse karşılaştırmalı önizleme ile onay alınacak |
| **R-02** | Esentepe Kampüsü'nde 181 binanın 138'inde (%76.2) OSM bina adı eksik; saha doğrulaması yok | Orta | **Belgelendi** — Arayüzde uydurma isim kullanılmayacak |
| **R-07** | Çevrimdışı / internet kesintisinde ön yüz ve harita çalışabilirliği | Düşük | **Azaltıldı** — OpenLayers, Inter ve SVG ikonları yerel sunuluyor; 6.3'te OSM kesintisinde yerel GeoServer yedek gösterimi test edilecek |
