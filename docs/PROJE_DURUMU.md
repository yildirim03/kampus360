# Kampüs360 — Proje Durumu

**Son Güncelleme:** 2026-12-02  
**Aktif Aşama:** Aşama 5 — Backend REST API, Kimlik Doğrulama ve Fotoğraf Yönetimi (**Tamamlandı — Kullanıcı Onayı Bekleniyor**)  
**Sonraki Aşama:** Aşama 6 — Frontend Web CBS Uygulaması (Öğrenci ve Yönetici Panelleri)

---

## 1. Aşama İlerleme Tablosu

| Aşama | Başlık | Durum |
| :---: | :--- | :--- |
| **1** | Proje Başlangıcı, Ortam Doğrulama ve Dokümantasyon | Tamamlandı (`abcf408`) |
| **2** | Geliştirme Altyapısı, Klasör İskeleti, Veritabanı ve Güvenlik Temeli | Tamamlandı (`abcf408`) |
| **3** | Coğrafi Veri Temini, QGIS Doğrulaması ve PostGIS Aktarımı | Tamamlandı (`7c2f5e0`) |
| **4** | PostGIS Mekânsal Analizler, SQL VIEW'lar ve GeoServer Entegrasyonu | Tamamlandı (`03e1506`) |
| **5** | Backend REST API, Kimlik Doğrulama ve Fotoğraf Yönetimi | Tamamlandı (Onay bekleniyor) |
| **6** | Frontend Web CBS Uygulaması (Öğrenci ve Yönetici Panelleri) | Planlandı |
| **7** | Otomatik Testler, CI/CD, Başlatma Betikleri ve Doğrulama | Planlandı |
| **8** | Akademik Çıktılar, Canlı Sunum Hazırlığı ve Son Teslim | Planlandı |

---

## 2. Tamamlanan İşler (Aşama 5)

- [x] Kimlik doğrulama (`/api/auth/register`, `login`, `logout`, `me`), `scrypt` parola özetleme, `HttpOnly`/`SameSite=Lax` oturum, CSRF koruması ve RBAC (`student`/`admin`) geliştirildi (`backend/app/security.py`, `backend/app/routes/auth.py`).
- [x] Aktif kampüs yapılandırma ucu (`/api/campus/config`) ve sorun bildirimi API'leri (`/api/issues`, `mine`, `nearby`, `<id>`, `support`, `photo`) mevcut PostGIS fonksiyonları kullanılarak geliştirildi (`backend/app/routes/campus.py`, `backend/app/routes/issues.py`).
- [x] Pillow tabanlı güvenli fotoğraf doğrulama, EXIF/GPS temizleme, `5 MB` & `1600 px` sınırlandırma, `UUID` dosya adlandırma ve erişim kontrollü sunum (`backend/app/uploads.py`) geliştirildi ve doğrulandı.
- [x] Yönetici durum güncelleme + tarihçe, istatistikler, bakım önceliği, yakın benzer kümeler ve metrik tampon API'leri (`/api/admin/*`) sentetik kayıtları varsayılan olarak hariç tutacak biçimde geliştirildi (`backend/app/routes/admin.py`).
- [x] 8 izinli katmanla sınırlı, `CQL_FILTER` doğrulamalı, salt okunur GeoServer proxy (`/api/geoserver/wms`, `/api/geoserver/wfs`) geliştirildi ve canlı GeoServer üzerinde test edildi (`backend/app/routes/geoserver_proxy.py`).
- [x] Güvenli etkileşimli yönetici oluşturma betiği (`scripts/create_admin.py`) ve tam API dokümantasyonu (`docs/API_DOKUMANTASYONU.md`) oluşturuldu.
- [x] Tüm 28 otomatik test (`pytest`: 20 mevcut + 8 yeni) ve `ruff` (0 hata) başarıyla geçti.
- [x] Kullanıcı tarafından GeoServer Web arayüzünde 8 katmanın tamamının listelendiği; tampon bölge, yoğunluk ızgarası ve bakım önceliği katmanlarının OpenLayers önizlemesinde başarıyla görüntülendiği manuel olarak doğrulandı.

---

## 3. Aşama 6 İçin Bekleyen Kullanıcı Onayları ve Ön Koşullar

1. **Aşama 5 Çıktılarının Onayı ve Aşama 6'ya Geçiş İzni.**
2. **Aşama 6 Kapsamı (Frontend Web CBS Uygulaması — Öğrenci ve Yönetici Panelleri):**
   - HTML5, CSS3, yalın JavaScript (ES6+) ve OpenLayers ile tek kökenden (Flask üzerinden statik sunum — sıfır CORS) çalışan responsive Türkçe Web CBS arayüzü
   - **Öğrenci Paneli:** Kayıt/giriş, interaktif Esentepe Kampüsü haritası, GeoServer WMS/WFS katman yönetimi, haritadan konum seçme, 30 m benzer bildirim uyarısı, fotoğraf yükleyerek bildirim oluşturma, destekleme ve kendi bildirimlerinin durum geçmişini takip etme
   - **Yönetici Paneli:** Çoklu filtre + harita/CQL senkronizasyonu, durum güncelleme + not, kategori/bina istatistik grafikleri, yoğunluk haritası (OpenLayers Heatmap + 100 m ızgara), yakın benzer bildirim kümeleri ve açıklanabilir bakım önceliği tablosu (sentetik test verilerini aç/kapa anahtarı açıkça etiketli!)
   - Akademik pilot proje (resmî üniversite hizmeti değildir) bilgilendirmesi tüm ekranlarda görünür olacaktır.
3. *(İsteğe Bağlı)* Aşama 5 dosyaları için WSL Git üzerinden Türkçe yerel commit atılmasını ister misiniz? (Push yapmadan yalnız yerel commit veya henüz commit atmadan devam edilebilir.)

---

## 4. Açık Riskler ve Takip Listesi

| ID | Risk | Önem | Durum / Azaltma Planı |
| :---: | :--- | :---: | :--- |
| R-02 | Esentepe Kampüsü'nde 181 binanın 138'inde (%76.2) OSM bina adı eksik; saha doğrulaması yok | Orta | **Belgelendi** — Uydurma isim eklenmedi (`NULL`), arayüzde isimsiz binalar şeffafça gösterilecek |
| R-05 | Ön yüz (`:5000`) ile GeoServer (`:8080`) arası CORS | Orta | **Çözüldü** — İzinli katmanlarla sınırlı salt okunur `/api/geoserver/wms` ve `/api/geoserver/wfs` proxy'si tamamlandı |
| R-06 | Fotoğraf yükleme güvenliği (zararlı dosya, EXIF sızıntısı, disk dolması) | Yüksek | **Çözüldü** — Pillow doğrulama, EXIF/GPS temizliği, 5 MB & 1600 px sınırı, UUID adlandırma ve erişim kontrolü testlerle doğrulandı |
| R-07 | OpenLayers kütüphanesinin çevrimdışı/canlı sunum erişimi | Orta | **Aşama 6'da planlanacak** — Ücretsiz OpenLayers dağıtımı ve olası internet kesintisine karşı temiz yükleme stratejisi belirlenecek |
