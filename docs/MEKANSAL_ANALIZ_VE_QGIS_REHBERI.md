# Kampüs360 — Mekânsal Analizler, Öncelik Modeli ve QGIS Uygulama Rehberi

Bu belge, Kampüs360 sisteminde **PostGIS 3.4.2** ile gerçekleştirilen mekânsal analizleri, açıklanabilir bakım önceliği skorunun matematiksel gerekçesini ve **QGIS 3.44.15** üzerinde canlı sunumda gösterilebilecek adım adım mekânsal analiz uygulamalarını dokümante eder.

---

## 1. Koordinat Sistemi ve Metrik Doğruluk İlkesi

- Tüm coğrafi veriler web standartlarına (GeoJSON, OpenStreetMap, WFS) doğrudan uyum için **`EPSG:4326` (WGS 84)** olarak saklanır.
- **Kritik CBS Kuralı:** `EPSG:4326` birim olarak **derece** kullanır; bu nedenle mesafe ve tampon bölge hesaplamalarında `EPSG:4326` değerleri **asla metre olarak kullanılmaz**.
- Tüm metrik hesaplamalar:
  - Nokta-nokta ve nokta-poligon mesafe/yakınlık sorgularında PostGIS **`geography`** türü (`geom::geography` — WGS 84 elipsoidi üzerinde gerçek metre),
  - Tampon bölge (`ST_Buffer`) ve metrik yoğunluk ızgarası (`ST_SquareGrid`) işlemlerinde Sakarya bölgesi için uygun metrik projeksiyon **`EPSG:32636` (WGS 84 / UTM Zone 36N)** üzerinden gerçekleştirilip sonuç `EPSG:4326`'ya dönüştürülür.

---

## 2. PostGIS Mekânsal Analiz Fonksiyonları ve SQL VIEW'lar

Tüm analizler [db/migrations/003_spatial_analysis_views.sql](../db/migrations/003_spatial_analysis_views.sql) ve [004_geoserver_boundary_view.sql](../db/migrations/004_geoserver_boundary_view.sql) içinde tanımlıdır:

| Nesne Adı | Tür | Kullanılan PostGIS Fonksiyonları | Amaç |
| :--- | :--- | :--- | :--- |
| `fn_is_point_in_campus` | Fonksiyon | `ST_Covers`, `ST_SetSRID`, `ST_MakePoint` | Bildirim konumunun aktif kampüs sınırı içinde olduğunu doğrulama |
| `fn_find_nearest_building` | Fonksiyon | `ST_Intersects`, `ST_DWithin(...::geography)`, `ST_Distance(...::geography)` | Bildirimin içinde bulunduğu (`inside`, 0 m) veya ≤ 50 m yakınındaki (`nearby`) en yakın kampüs binasını bulma |
| `fn_find_nearby_similar_issues` | Fonksiyon | `ST_DWithin(...::geography)`, `ST_Distance(...::geography)` | 30 m yarıçap içindeki aynı kategorili açık bildirimleri tespit etme (mükerrer bildirimi önleme) |
| `fn_issues_within_buffer` | Fonksiyon | `ST_Transform(..., 32636)`, `ST_Buffer`, `ST_Intersects`, `ST_Distance` | Seçilen nokta çevresinde belirtilen metre yarıçaplı tampon bölge içindeki tüm sorunları bulma |
| `vw_campus_boundary` | SQL VIEW | `geometry(MultiPolygon, 4326)` | GeoServer için tek geometrili aktif kampüs sınırı |
| `vw_issues_public` | SQL VIEW | `geometry(Point, 4326)` | Kişisel veriden (`user_id`, `email`, `full_name`, `photo_path`, `title`, `description`) arındırılmış kamusal sorun harita katmanı |
| `vw_building_issue_stats` | SQL VIEW | `LEFT JOIN` + `FILTER` + `MultiPolygon` | Bina bazında toplam/açık/çözülmüş bildirim sayısı, toplam destek ve baskın kategori |
| `vw_issue_priority` | SQL VIEW | `ST_DWithin(...::geography, 30.0)` | Açık bildirimler için açıklanabilir bakım önceliği skoru ve sınıfı (`high`/`medium`/`low`) |
| `vw_issue_buffers_30m` | SQL VIEW | `ST_Transform(..., 32636)`, `ST_Buffer(..., 30.0)`, `ST_Transform(..., 4326)` | Açık bildirimlerin 30 m metrik etki/benzerlik tampon poligonları (~2827 m²) |
| `vw_issue_density_grid` | SQL VIEW | `ST_SquareGrid(100.0, ...)`, `ST_Intersection`, `ST_Intersects` | Kampüsü 100 m × 100 m metrik karelere bölen mekânsal sorun yoğunluk analizi |
| `vw_nearby_similar_pairs` | SQL VIEW | `ST_DWithin(...::geography, 30.0)`, `ST_Distance` | Yönetici paneli için ≤ 30 m mesafedeki benzer açık sorun çiftleri |

---

## 3. Açıklanabilir Bakım Önceliği Skoru Modeli

> **Resmî Statü Uyarısı:** Bu skorlama modeli yalnızca **akademik mekânsal karar destek göstergesi** olarak tasarlanmıştır. Sakarya Üniversitesi'nin resmî bir bakım-onarım değerlendirmesi, iş emri sıralaması veya kurumsal kararı **değildir**.

Açık bildirimler (`open`, `in_review`, `planned`) için şeffaf ve bileşenlerine ayrıştırılabilir dört faktörlü doğrusal ağırlıklandırma kullanılır (`vw_issue_priority`):

$$\text{Öncelik Skoru} = S_{\text{kategori}} + S_{\text{destek}} + S_{\text{yakın tekrar}} + S_{\text{süre}}$$

| Bileşen | Formül | Aralık | Akademik Gerekçe |
| :--- | :--- | :---: | :--- |
| **Kategori Ağırlığı** (`category_score`) | `priority_weight × 15` | `15 – 75` | Güvenlik ve erişilebilirlik kritikliği (Aydınlatma & Erişilebilirlik: `5`, Kaldırım/Yol & Bina: `4`, Wi-Fi & Temizlik: `3`, Diğer: `2`) |
| **Topluluk Desteği** (`support_score`) | `MIN(support_count, 20) × 3` | `0 – 60` | Birden fazla öğrencinin aynı sorundan etkilendiğini yansıtır; aşırı oylamanın diğer faktörleri ezmesini önlemek için `20` ile üst sınırlıdır |
| **Yakın Mekânsal Tekrar** (`nearby_repeat_score`) | `MIN(nearby_open_count, 10) × 8` | `0 – 80` | 30 m tampon içinde aynı kategoride başka açık bildirimlerin kümelenmesi bölgesel altyapı problemine işaret eder |
| **Açık Kalma Süresi** (`age_score`) | `MIN(open_days, 30) × 1` | `0 – 30` | Uzun süredir bekleyen sorunların görünürlüğünü artırır; `30` gün ile üst sınırlanarak denge korunur |

**Öncelik Sınıfları:**
- **`high` (Yüksek Öncelik):** `priority_score >= 110`
- **`medium` (Orta Öncelik):** `65 <= priority_score < 110`
- **`low` (Düşük Öncelik):** `priority_score < 65`

---

## 4. QGIS 3.44.15 Mekânsal Analiz Uygulama Rehberi (Canlı Sunum İçin)

Sınıfta canlı sunum sırasında **Windows QGIS 3.44.15** üzerinde PostGIS + GeoServer entegrasyonunu ve mekânsal analizleri adım adım göstermek için aşağıdaki 4 somut uygulamayı kullanabilirsiniz:

### Ön Hazırlık: PostGIS Bağlantısı (Salt Okunur Güvenli Bağlantı)
1. QGIS 3.44.15'i açın -> **Katman (Layer) → Katman Ekle (Add Layer) → PostGIS Katmanları Ekle (Add PostGIS Layers)** -> **Yeni (New)**.
2. Bilgileri girin: Ad `Kampüs360 (Salt Okunur)`, Sunucu `127.0.0.1`, Port `5432`, Veritabanı `kampus360`, kullanıcı olarak `.env` içindeki `kampus360_geoserver` (salt okunur rol — proje verisini bozma riski sıfırdır).
3. `public` şeması altından `vw_campus_boundary`, `campus_buildings`, `campus_roads`, `vw_issues_public`, `vw_building_issue_stats`, `vw_issue_priority`, `vw_issue_buffers_30m` ve `vw_issue_density_grid` katmanlarını haritaya ekleyin.

### Uygulama 1 — Metrik 30 m Tampon Bölge ve Benzer Sorun Kümeleme Görselleştirmesi
- **Amaç:** Aynı kategoride birbirine yakın (≤ 30 m) tekrarlayan sorunların mekânsal örtüşmesini göstermek.
- **Adımlar:**
  1. Katmanlar panelinde `vw_issues_public` ve `vw_issue_buffers_30m` katmanlarını açın.
  2. Alternatif olarak QGIS üzerinde sıfırdan tampon oluşturmak için: **Vektör (Vector) → Coğrafi İşlem Araçları (Geoprocessing Tools) → Tampon (Buffer)** aracını açın; önce katmanı **Vektör → Veri Yönetim Araçları → Katmanı Yeniden Projeksiyonla (Reproject Layer)** ile `EPSG:32636` (UTM 36N) sistemine çevirip **Mesafe (Distance): `30 metre`** vererek gerçek metrik tampon üretimini canlı gösterin.
  3. Kütüphane ve Mühendislik Fakültesi çevresinde kesişen sentetik tampon halkalarını yakınlaştırıp `cluster_size = 2` özniteliğini **Nesneleri Tanımla (Identify Features)** aracıyla gösterin.

### Uygulama 2 — Bina Bazlı Sorun İstatistikleri (Tematik Haritalama)
- **Amaç:** Hangi fakülte/idari binalarda daha fazla açık sorun biriktiğini görselleştirmek.
- **Adımlar:**
  1. `vw_building_issue_stats` katmanına sağ tıklayın -> **Özellikler (Properties) → Semboloji (Symbology)**.
  2. Üstten **Dereceli (Graduated)** seçin, Değer (Value) alanına `open_issue_count` atayın, renk rampası olarak `Reds` seçip **Sınıflandır (Classify)** düğmesine basın.
  3. Öznitelik tablosunu açıp `open_issue_count` sütununu büyükten küçüğe sıralayın; açık sorun bulunan binaları ve `dominant_category_code` değerini sunun.

### Uygulama 3 — 100 m × 100 m Yoğunluk Izgarası ve Isı Haritası (Heatmap) Karşılaştırması
- **Amaç:** PostGIS tarafındaki metrik ızgara yoğunluk analizi ile QGIS istemci tarafı yoğunluk görselleştirmesini birlikte göstermek.
- **Adımlar:**
  1. `vw_issue_density_grid` katmanını açın; `density_level` (`low`/`medium`/`high`) sütununa göre **Kategorize Edilmiş (Categorized)** semboloji uygulayıp `none` sınıfının işaretini kaldırın.
  2. Ek karşılaştırma için `vw_issues_public` katmanını çoğaltın (sağ tık → **Katmanı Çoğalt / Duplicate Layer**), **Semboloji → Isı Haritası (Heatmap)** seçin, Yarıçapı `100` Harita Birimi (proje `EPSG:3857` iken metreye yakın ölçek) ve renk rampasını `Magma` veya `Reds` yapın.

### Uygulama 4 — GeoServer WMS / WFS Canlı Servisinin QGIS'te Açılması
- **Amaç:** GeoServer üzerinden yayımlanan WMS (SLD stilli) ve WFS servislerinin standart OGC protokolleriyle harici CBS yazılımlarınca tüketilebildiğini kanıtlamak.
- **Adımlar:**
  1. **Katman → Katman Ekle → WMS/WMTS Katmanı Ekle** -> **Yeni** -> URL: `http://127.0.0.1:8080/geoserver/kampus360/wms` -> **Bağlan**.
  2. `vw_issue_priority` veya `vw_issues_public` katmanını ekleyin; GeoServer SLD stillerinin doğrudan yüklendiğini gösterin.
  3. Aynı şekilde **WFS / OGC API - Features Katmanı Ekle** -> URL: `http://127.0.0.1:8080/geoserver/kampus360/wfs` ile öznitelik tablosunun açıldığını, ancak `users`/`email`/`photo_path` gibi hiçbir kişisel bilginin yer almadığını ve WFS'nin salt okunur olduğunu gösterin.
