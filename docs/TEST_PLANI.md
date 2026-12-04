# Kampüs360 — Test ve Doğrulama Planı

## 1. Test Yaklaşımı

Kampüs360'ta testler yalnızca proje sonunda değil, **her geliştirme aşamasının ayrılmaz bir parçası** olarak yürütülür. Amaç; veritabanı şemasının, mekânsal sorguların, GeoServer servislerinin, REST API güvenliğinin ve kullanıcı arayüzünün hatasız ve tekrarlanabilir biçimde çalıştığını kanıtlamaktır.

---

## 2. Test Katmanları ve Araçlar

| Test Türü | Kapsam | Araçlar | Hedef Aşama |
| :--- | :--- | :--- | :--- |
| Ortam ve Yapılandırma Doğrulaması | Servis erişimi, sürüm uyumu, dosya/izin kontrolü | Bash, `psql`, `gdalinfo`, `curl` | Aşama 1–2 |
| Veritabanı ve Şema Testleri | Tablo, kısıt, indeks, tekrar uygulanabilirlik | `psql`, `pytest` | Aşama 2 |
| Coğrafi Veri Kalite Testleri | `ST_IsValid`, SRID, bbox, öznitelik bütünlüğü | QGIS 3.44, PostGIS SQL | Aşama 3 |
| PostGIS Mekânsal Analiz Testleri | `ST_Contains`, `ST_DWithin`, KNN bina eşleşme, `VIEW` çıktıları | `pytest` + test DB | Aşama 4 |
| GeoServer Servis Testleri | WMS `GetMap`, `GetFeatureInfo`, WFS `GetFeature`, `CQL_FILTER` | `curl`, `pytest` | Aşama 4 |
| Backend Birim ve Entegrasyon Testleri | Auth, RBAC, CRUD, destekleme, fotoğraf yükleme, öncelik/istatistik API | `pytest`, Flask Test Client | Aşama 5 |
| Güvenlik Testleri | SQLi, yetkisiz erişim (401/403), sahte görsel/EXIF temizleme, boyut sınırı | `pytest` | Aşama 5 & 7 |
| Ön Yüz ve Uçtan Uca (E2E) Senaryolar | Öğrenci ve yönetici akışları, harita katmanları, heatmap, mobil görünüm | Tarayıcı manuel senaryo kontrol listesi | Aşama 6 & 8 |
| Sürekli Entegrasyon (CI) | Her PR/push için lint + PostGIS üzerinde otomatik `pytest` | GitHub Actions | Aşama 7 |

---

## 3. Kritik Test Senaryoları

### 3.1. Coğrafi Veri ve PostGIS Testleri
- **TS-CBS-01:** Tüm kampüs sınırı, bina ve yol geometrileri `ST_IsValid = TRUE` ve `SRID = 4326` döndürmelidir.
- **TS-CBS-02:** Esentepe Kampüsü sınırı içindeki bir test noktası `ST_Contains` kontrolünden geçmeli; kampüs dışındaki (ör. ilçe merkezi veya başka şehir) bir nokta reddedilmelidir.
- **TS-CBS-03:** Bir bina poligonu içine veya yakınına düşen bildirim otomatik olarak doğru `building_id` ile ilişkilendirilmelidir.
- **TS-CBS-04:** Aynı kategoride ve 30 m yarıçap içindeki iki açık bildirim yakın/benzer bildirim sorgusunda eşleşmeli; 30 m dışındaki veya farklı kategorideki bildirimler eşleşmemelidir.
- **TS-CBS-05:** Bakım önceliği `VIEW`'ı, daha yüksek destek sayısına ve daha uzun açık kalma süresine sahip bildirimi üst sırada döndürmelidir.

### 3.2. GeoServer Servis Testleri
- **TS-GS-01:** `GetCapabilities` isteği `kampus360` çalışma alanı katmanlarını listelemelidir.
- **TS-GS-02:** `WMS GetMap` isteği `200 OK` ve `image/png` içerik türü döndürmelidir.
- **TS-GS-03:** `WFS GetFeature` (`outputFormat=application/json`) geçerli GeoJSON `FeatureCollection` döndürmelidir.
- **TS-GS-04:** `CQL_FILTER=status='open'` parametresi yalnızca açık bildirimleri döndürmelidir.

### 3.3. REST API ve Güvenlik Testleri
- **TS-API-01:** Yeni öğrenci kaydı, giriş, oturum doğrulama (`/api/auth/me`) ve çıkış akışı çalışmalıdır.
- **TS-API-02:** Öğrenci rolündeki kullanıcı `/api/admin/*` uç noktalarına eriştiğinde `403 Forbidden`, giriş yapmamış kullanıcı `401 Unauthorized` almalıdır.
- **TS-API-03:** Aynı kullanıcı aynı bildirimi iki kez desteklemeye çalıştığında mükerrer kayıt oluşmamalıdır.
- **TS-API-04:** Desteklenmeyen dosya türü (`.exe`, `.html`, `.svg`, veya `.jpg` uzantılı metin dosyası) ve 5 MB üzeri dosya yüklemesi `400`/`413` ile reddedilmelidir.
- **TS-API-05:** EXIF GPS metaverisi içeren örnek JPEG yüklendiğinde kaydedilen dosyadan EXIF bilgisinin tamamen silindiği doğrulanmalıdır.
- **TS-API-06:** Yönetici durum güncellediğinde `issue_status_history` tablosuna eski durum, yeni durum, yönetici kimliği ve zaman damgası yazılmalıdır.

### 3.4. Uçtan Uca Kullanıcı Kabul Senaryoları
- **TS-E2E-01 (Öğrenci Akışı):** Kayıt → Giriş → Haritada Esentepe Kampüsü içinde konum seçme → Kategori/açıklama/fotoğraf ile bildirim gönderme → Haritada yeni işaretçiyi görme → Başka bildirimi destekleme → Kendi bildirim durumunu izleme.
- **TS-E2E-02 (Yakın Bildirim Uyarısı):** Mevcut açık bir bildirime 15 m mesafede aynı kategoride konum seçildiğinde uyarının gösterilmesi ve mevcut bildirime yönlendirme.
- **TS-E2E-03 (Yönetici Akışı):** Yönetici girişi → Kategori ve durum filtresi uygulama → Haritanın filtrelenmesi → Yoğunluk haritasını (Heatmap) açma → Yakın bildirim kümesini inceleme → Öncelik tablosunu görme → Bir bildirimi `İnceleniyor` / `Çözüldü` durumuna güncelleme → Öğrenci ekranında güncel durumun yansıması.

---

## 4. Test Veritabanı ve Rol Yalıtımı

- Otomatik testler (`pytest`) asla geliştirme/proje veritabanına (`kampus360`) bağlanmaz; ayrı bir test veritabanı (`kampus360_test`) ve yalnızca bu veritabanına erişebilen ayrı bir PostgreSQL rolü (`kampus360_test_app`, farklı rastgele parola) ile yürütülür.
- `tests/conftest.py` içinde hem veritabanı adı (`kampus360_test`) hem rol adı (`kampus360_test_app`) için güvenlik bariyeri bulunur.
- `tests/test_schema.py` içinde `kampus360_test_app`, `kampus360_app` ve `kampus360_geoserver` rollerinin en az yetki bayrakları ve veritabanı erişim izolasyonu (`kampus360_test_app`'in `kampus360`'a gerçek bağlantı denemesinde reddedilmesi dahil) otomatik olarak doğrulanır.
- Test verileri ile gerçek veriler hiçbir aşamada birbirine karıştırılmaz.

---

## 5. Test Sonuçlarının Kayıt Altına Alınması

Her aşama sonunda çalıştırılan test komutları, geçen/kalan test sayıları ve varsa karşılaşılan hatalar ile çözümleri `docs/GELISTIRME_GUNLUGU.md` ve `docs/PROJE_DURUMU.md` belgelerine tarihli olarak işlenir.


---

## 7. Aşama 6.6 Otomatik ve Manuel Doğrulama Özeti (2026-12-04)

- **Otomatik Testler (`pytest`):** 56/56 test geçti (`test_stage66_overlap_picker_accessibility_and_ui_consistency` ile 9 sayfanın `lang="tr"`, `skip-link`, tek `<h1>` hiyerarşisi, SVG sprite ikon bütünlüğü, örtüşme seçicisi ve kontrast tokenları regresyon kapsamına alındı).
- **Headless Chrome CDP 9×5 Matrisi (İzole `kampus360_test`):** Tüm 9 sayfa × 5 çözünürlük (`1920×1080`, `1366×768`, `900×1024`, `390×844`, `320×568` = 45 görünüm) için **0 yatay taşma**, **0 konsol/JS hatası**, **0 etiketsiz görünür buton/form alanı** ve gerçek DOM kontrast ölçümleri (`body 13.98:1`, `muted 6.23:1`, `btn-primary 5.17:1`, `control-border 3.17:1`) doğrulandı.
- **Açık Manuel Doğrulama Alanları:** Headless mobil emülasyon gerçek fiziksel dokunmatik cihaz testi yerine geçmez; gerçek ekran okuyucu (NVDA/VoiceOver) ve fiziksel telefon/tablet kontrolleri kullanıcı manuel doğrulama listesinde açık tutulur.
