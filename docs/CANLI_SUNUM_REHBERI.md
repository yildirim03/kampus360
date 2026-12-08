# Kampüs360 — Canlı Sınıf Sunumu ve Demo Rehberi

Bu rehber, **Kampüs360** (Web CBS Tabanlı Kampüs Sorun Bildirim ve Mekânsal Karar Destek Sistemi) projesinin **8–10 dakikalık canlı sınıf sunumunda** hatasız, akıcı ve dersin Web CBS kazanımlarını doğrudan gösterecek şekilde sunulması için hazırlanmıştır.

> **Akademik Statü Uyarısı:** Kampüs360, Sakarya Üniversitesi Esentepe Kampüsü için geliştirilmiş bir **akademik pilot proje**dir. Resmî üniversite hizmeti değildir ve resmî kimlik doğrulaması içermez.

---

## 1. Sunum Öncesi 5 Dakikalık Kontrol Listesi

1. **WSL Ubuntu terminalini açın ve tüm servisleri tek komutla başlatın:**
   ```bash
   cd ~/kampus360
   sudo service postgresql start
   ./scripts/start_all.sh
   ./scripts/check_status.sh
   ```
   Beklenen çıktı: PostgreSQL (`127.0.0.1:5432`), GeoServer (`127.0.0.1:8080`) ve Flask API (`127.0.0.1:5000`) için üç satırda da `[OK]`.
2. **İsteğe bağlı sentetik analiz demo verisi:**
   - Mekânsal Analiz Merkezi'nde (`/yonetim/analiz`) ısı haritası, 100 m ızgara, 30 m tampon ve öncelik skorunu dolu göstermek isterseniz sunum öncesinde:
     ```bash
     .venv/bin/python scripts/seed_synthetic_spatial_demo.py --seed
     ```
   - Sunum sonrası veritabanını tekrar temiz hâle döndürmek için:
     ```bash
     .venv/bin/python scripts/seed_synthetic_spatial_demo.py --clean
     ```
3. **Tarayıcıda hazırlanacak sekmeler:**
   - Sekme 1: `http://localhost:5000/` (F12 Geliştirici Araçları → **Network** sekmesi açık)
   - Sekme 2: `http://localhost:8080/geoserver` (GeoServer çalışma alanı ve `kampus360` katmanları)
4. **Windows QGIS 3.44.15'te açık olacak proje:**
   - `gis/qgis/kampus360_esentepe.qgz` (ve önceden hazırlanmış salt okunur `kampus360_geoserver` PostGIS + WMS/WFS bağlantıları).

---

## 2. Zamanlı Canlı Demo Akışı (Toplam ~10 Dakika)

### Bölüm 1 — Problem Tanımı ve 3 Katmanlı Web CBS Mimarisi (1 dk)
- **Mesaj:** Kampüs içi fiziksel altyapı sorunlarının konum tabanlı toplanması ve bakım önceliklendirmesi için **3 katmanlı açık kaynaklı Web CBS mimarisi** kuruldu:
  1. **Veri Katmanı:** PostgreSQL 16 + PostGIS 3.4.2 (`EPSG:4326` depolama, `geography` ve `EPSG:32636` UTM 36N metrik hesaplama, `GIST` indeksler, 7 SQL `VIEW`, 3 ayrı en az yetkili rol).
  2. **Harita ve Uygulama Katmanı:** GeoServer 2.28.6 (`kampus360` workspace, 8 katman, 8 SLD, WMS/WFS/CQL) + Flask REST API (kimlik doğrulama, CSRF, RBAC, EXIF temizleyen yükleme, salt okunur GeoServer proxy).
  3. **İstemci Katmanı:** OpenLayers 10 + HTML5/CSS3/ES6+ (öğrenci haritası ve yönetici karar destek merkezi) + Windows QGIS 3.44.15.

### Bölüm 2 — Canlı Harita, WMS vs WFS, Opaklık ve `GetFeatureInfo` (2 dk)
1. `http://localhost:5000/` ana sayfasında GeoServer **WFS** (`vw_campus_boundary`, `campus_buildings`, `campus_roads`) ile yüklenen gerçek Esentepe Kampüsü önizlemesini gösterin.
2. `http://localhost:5000/harita` ekranına geçin ve **F12 → Network** sekmesinde ince istemci (**WMS** PNG `ImageWMS` + `CQL_FILTER` ile araç/yaya yolu ayrımı) ile **WFS/REST** vektör akışını vurgulayın.
3. Sağ üstteki **Katmanlar** panelini açın:
   - `Yaya Yolları` katmanını açıp kapatarak GeoServer `CQL_FILTER` farkını gösterin.
   - `OpenStreetMap Altlık` opaklığını `%50`'ye düşürerek yerel kampüs katmanlarının nasıl öne çıktığını gösterin.
4. Haritada boş bir binaya (ör. `Sakarya Üniversitesi Mühendislik Fakültesi`) tıklayın:
   - Sağ alt köşede değil sol altta açılan **GeoServer WMS `GetFeatureInfo`** bina kartını ve tek tıkla **Bu binayı filtrele** özelliğini gösterin.

### Bölüm 3 — Öğrenci Sorun Bildirme, Mekânsal Doğrulama ve Düzenleme/Silme (2 dk)
1. Öğrenci hesabıyla giriş yapın ve **+ Sorun Bildir** akışını başlatın:
   - Önce kampüs dışına tıklayın → PostGIS `fn_is_point_in_campus` (`ST_Covers`) kontrolünün gönderimi engellediğini gösterin.
   - Kampüs içinde bir bina yakınına tıklayın → `fn_find_nearest_building` ile otomatik bina eşleşmesini ve 30 m çevrede aynı kategoride açık kayıt varsa `fn_find_nearby_similar_issues` uyarısını gösterin.
2. Başlık, kategori, açıklama (ve isteğe bağlı fotoğraf) ile bildirimi gönderin.
3. `/bildirimlerim` sayfasında yeni bildirimi açın; henüz `Yeni` (`open`) durumundayken **Düzenle** ve **Sil** işlemlerinin çalıştığını, yönetici işlemine alındıktan sonra kilitlendiğini belirtin.

### Bölüm 4 — Yönetici Karar Destek ve 6 Mekânsal Analiz (2.5 dk)
1. Yönetici hesabıyla `/yonetim` genel bakış ve `/yonetim/bildirimler` ekranlarını gösterin:
   - Çoklu filtreleme, sayfalama, **CSV / GeoJSON Dışa Aktarma (`IG-01`)** butonları ve durum güncelleme (`issue_status_history`).
2. `/yonetim/analiz` (**Mekânsal Analiz Merkezi**) ekranında **Sentetik test verisi** anahtarını açarak 6 analiz ailesini sırayla gösterin:
   - **Isı haritası** (`ol.layer.Heatmap`),
   - **100 m × 100 m yoğunluk ızgarası** (`EPSG:32636` `ST_SquareGrid` + tek-hücre ataması),
   - **Bina bazlı tematik analiz**,
   - **Tampon bölge** (hazır 30 m + haritaya tıklayarak etkileşimli 5–300 m metrik tampon),
   - **Benzer sorun çiftleri (≤ 30 m)**,
   - **Bakım önceliği haritası** ve **GeoJSON İndir**.
3. `/yonetim/oncelikler` ekranında 4 bileşenli açıklanabilir skor çubuklarını (`Kategori + Destek + Yakın Tekrar + Süre`, maksimum `245`, resmî iş emri değil akademik karar destek göstergesi) gösterin.

### Bölüm 5 — Uçtan Uca Birlikte Çalışabilirlik: Web → PostGIS → GeoServer → QGIS (1.5 dk)
1. Web arayüzünden oluşturulan son bildirimin PostGIS'te saklandığını ve GeoServer WMS/WFS üzerinden anında yayınlandığını vurgulayın.
2. Windows **QGIS 3.44.15** penceresine geçin:
   - `http://127.0.0.1:8080/geoserver/kampus360/wms` ve `/wfs` katmanlarını yenileyerek (veya `/yonetim/analiz`'den indirilen GeoJSON'u sürükleyip bırakarak) webde oluşturulan bildirimin masaüstü CBS'te birebir göründüğünü kanıtlayın.
   - `kampus360_geoserver` rolünün yalnızca anonimleştirilmiş katmanlara salt okunur eriştiğini (`users`, `email`, `photo_path` yok; `WFS-T` kapalı) gösterin.

### Bölüm 6 — Güvenlik, Veri Dürüstlüğü ve Otomatik Test Özeti (1 dk)
- 3 ayrı veritabanı rolü (`kampus360_app`, `kampus360_test_app`, `kampus360_geoserver`), CSRF + `HttpOnly` oturum, Pillow EXIF temizleme, hız sınırlandırma (`IOG-05`), `is_synthetic` ayrımı, `R-02` isimsiz binalar dürüstlüğü, **64/64 `pytest`**, `ruff check` **0 hata** ve GitHub Actions CI ile kapanışı yapın.

---

## 3. Kesinti ve Hata Yedek Planları

| Durum | Belirti | Anında Çözüm / Yedek Plan |
| :--- | :--- | :--- |
| **İnternet kesintisi** | OpenStreetMap dış karoları yüklenmiyor | Uygulama otomatik çevrimdışı uyarı bandı gösterir; yerel `OpenLayers` (`assets/vendor/ol/`) ve yerel GeoServer WMS kampüs sınırı/bina/yol katmanlarıyla sunum kesintisiz devam eder. Harita altlığındaki `OpenStreetMap Altlık` kutusunu kapatabilirsiniz. |
| **GeoServer (8080) durdu** | Haritada WMS katmanı görünmüyor | Terminalde `./scripts/start_geoserver.sh && ./scripts/check_status.sh` çalıştırın (~5 sn). Süre yetmezse `gis/exports/` altındaki **300 DPI QGIS harita çıktılarını** (`01_esentepe_calisma_alani.png`, `02_ornek_mekansal_analiz_sentetik.png`) ve `gis/qgis/kampus360_esentepe.qgz` projesini gösterin. |
| **WSL / PostgreSQL durdu** | Uygulama `503` veya bağlantı hatası veriyor | Ubuntu terminalinde `sudo service postgresql start && ./scripts/start_all.sh` komutunu çalıştırın. |
| **Sentetik veriler görünmüyor** | `/yonetim/analiz` boş görünüyor | Sağ üstteki `Sentetik test verisi` anahtarının açık olduğunu doğrulayın; veritabanı temizlendiyse `.venv/bin/python scripts/seed_synthetic_spatial_demo.py --seed` çalıştırın. |

---

## 4. Muhtemel Jüri / Ders Soruları ve Kısa Yanıtlar

- **Neden mesafe ve tampon hesabında doğrudan `EPSG:4326` kullanmadınız?**  
  `EPSG:4326` derece birimindedir; Sakarya enleminde boylam ve enlem dereceleri eşit metre değildir. Bu yüzden depolama `EPSG:4326`, nokta mesafeleri WGS 84 elipsoidi üzerinde `geom::geography`, 30 m tampon (`ST_Buffer`) ve 100 m ızgara (`ST_SquareGrid`) işlemleri Sakarya bölgesi için uygun metrik projeksiyon olan `EPSG:32636` (UTM Zone 36N) üzerinden yapılıp sunum için `EPSG:3857`'ye aktarılır.
- **Neden tarayıcı doğrudan GeoServer `:8080` portuna bağlanmıyor?**  
  CORS karmaşasını ortadan kaldırmak, GeoServer'ı dış ağa kapalı tutmak ve yalnızca izinli 8 anonimleştirilmiş katmana (`ALLOWED_LAYERS`), yalnızca `GET` isteklerine (`WFS-T` kapalı) ve doğrulanmış `CQL_FILTER` ifadelerine izin veren Flask salt okunur proxy katmanı (`/api/geoserver/*`) üzerinden güvenlik sağlamak için.
- **Neden 181 binanın 138'inde isim yazmıyor (`İsimsiz OSM binası`)?**  
  OpenStreetMap'te %76.2 oranında `name` etiketi eksiktir (`R-02`). Veri dürüstlüğü ilkesi gereği saha doğrulaması olmadan tahminî bina adı üretilmemiştir.
- **Dersin senaryosundaki gibi QGIS'ten doğrudan veritabanına yazılabilir mi?**  
  Mimaride yazma işlemleri doğrulama (kampüs sınırı, EXIF temizleme, durum geçmişi, kullanıcı sahipliği) için Flask REST API üzerinden yapılır; QGIS ve GeoServer en az yetkili `kampus360_geoserver` rolüyle salt okunur bağlanarak canlı analiz ve birlikte çalışabilirlik sağlar.
