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

Tüm analizler [db/migrations/003_spatial_analysis_views.sql](../db/migrations/003_spatial_analysis_views.sql), [004_geoserver_boundary_view.sql](../db/migrations/004_geoserver_boundary_view.sql) ve R-08 kapsam tutarlılığını sağlayan [005_r08_scoped_spatial_analysis.sql](../db/migrations/005_r08_scoped_spatial_analysis.sql) içinde tanımlıdır:

| Nesne Adı | Tür | Kapsam / PostGIS İşlemi | Amaç |
| :--- | :--- | :--- | :--- |
| `fn_is_point_in_campus` | Fonksiyon | `ST_Covers`, `ST_SetSRID`, `ST_MakePoint` | Bildirim konumunun aktif kampüs sınırı içinde olduğunu doğrulama |
| `fn_find_nearest_building` | Fonksiyon | `ST_Intersects`, `ST_DWithin(...::geography)`, `ST_Distance(...::geography)` | Bildirimin içinde bulunduğu (`inside`, 0 m) veya ≤ 50 m yakınındaki (`nearby`) en yakın kampüs binasını bulma |
| `fn_find_nearby_similar_issues` | Fonksiyon | `ST_DWithin(...::geography)`, `ST_Distance(...::geography)` | 30 m yarıçap içindeki aynı kategorili aktif (`open`, `in_review`, `planned`) bildirimleri tespit etme |
| `fn_issues_within_buffer` | Fonksiyon | `ST_Transform(..., 32636)`, `ST_Buffer`, `ST_Intersects`, `ST_Distance` | Seçilen nokta çevresinde belirtilen metre yarıçaplı tampon bölge içindeki tüm sorunları bulma |
| `fn_building_issue_stats(p_include_synthetic)` | Fonksiyon (R-08) | `FALSE`: yalnız gerçek / `TRUE`: gerçek + sentetik; `LEFT JOIN` + baskın kategori | Kapsam-doğru bina bazlı toplam, aktif, çözülen, destek sayısı ve baskın kategori (bildirimsiz binalar 0 değerle korunur) |
| `fn_issue_density_grid(p_include_synthetic)` | Fonksiyon (R-08) | `ST_SquareGrid(100.0, ...32636)` + `DISTINCT ON (issue_id)` deterministik tek-hücre ataması | 100 m × 100 m kırpılmış hücrelerde kenar/köşe çift sayımı olmadan kapsam-doğru yoğunluk analizi |
| `fn_issue_priority(p_include_synthetic)` | Fonksiyon (R-08) | `ST_DWithin(...::geography, 30.0)` (kendisi hariç, yalnız aynı kapsamda aktif kayıtlar) | Açıklanabilir bakım önceliği skoru ve sınıfı (`high`/`medium`/`low`; `resolved`/`rejected` hariç) |
| `fn_issue_buffers_30m(p_include_synthetic)` | Fonksiyon (R-08) | `ST_Buffer(..., 30.0)` (`EPSG:32636` -> `4326`), `cluster_size` (merkez dahil) | Aktif bildirimlerin 30 m metrik tampon poligonları (~2827 m²) ve kapsam-doğru küme büyüklüğü |
| `vw_campus_boundary` | SQL VIEW | `geometry(MultiPolygon, 4326)` | GeoServer için tek geometrili aktif kampüs sınırı |
| `vw_issues_public` | SQL VIEW | Satır bazlı (`is_synthetic` sütununu içerir; CQL ile filtrelenebilir) | Kişisel veriden arındırılmış kamusal sorun katmanı |
| `vw_building_issue_stats` | SQL VIEW (R-08) | Varsayılan `is_synthetic = FALSE` (`fn_building_issue_stats(FALSE)` eşleniği) | GeoServer/QGIS için gerçek veri kapsamlı bina bazlı istatistikler |
| `vw_issue_priority` | SQL VIEW (R-08) | Varsayılan `is_synthetic = FALSE` (`fn_issue_priority(FALSE)` eşleniği) | GeoServer/QGIS için gerçek veri kapsamlı bakım önceliği göstergesi |
| `vw_issue_buffers_30m` | SQL VIEW (R-08) | Varsayılan `is_synthetic = FALSE` (`fn_issue_buffers_30m(FALSE)` eşleniği) | GeoServer/QGIS için gerçek veri kapsamlı 30 m tampon bölgeler (`cluster_size` merkez dahil) |
| `vw_issue_density_grid` | SQL VIEW (R-08) | Varsayılan `is_synthetic = FALSE` (`fn_issue_density_grid(FALSE)` eşleniği) | GeoServer/QGIS için gerçek veri kapsamlı 100 m × 100 m yoğunluk ızgarası |
| `vw_nearby_similar_pairs` | SQL VIEW | `i1.id < i2.id`, aktif durumlar, ≤ 30 m, `has_synthetic` bayrağı | Tekrarsız (A-B / B-A olmadan) benzer aktif sorun çiftleri |

### 2.1. Veri Kapsamı, Aktif Durum ve Güvenlik Kuralları (R-08)

- **Aktif / Açık Bildirim Tanımı:** Mekânsal analizlerde, komşuluk hesabında (`nearby_open_count`, `cluster_size`), benzer çiftlerde ve bakım önceliğinde aktif bildirimler yalnızca `open`, `in_review` ve `planned` durumlarıdır; `resolved` ve `rejected` kayıtlar hariç tutulur.
- **`vw_issues_public` ile Analiz VIEW'larının Kapsam İlişkisi:** `vw_issues_public` satır bazlı olduğundan hem gerçek (`is_synthetic = false`) hem sentetik (`is_synthetic = true`) kayıtları taşır ve GeoServer/QGIS'te `is_synthetic=false` filtresiyle süzülebilir. Buna karşılık toplulaştırılmış veya komşuluk hesaplı dört analiz VIEW'ı (`vw_building_issue_stats`, `vw_issue_density_grid`, `vw_issue_priority`, `vw_issue_buffers_30m`) toplama sonrası CQL ile yeniden hesaplanamayacağı için varsayılan olarak **yalnızca gerçek kayıtları (`is_synthetic = FALSE`)** içerir. Bu nedenle `vw_issues_public` katmanı analiz VIEW'larıyla karşılaştırılırken `is_synthetic=false` filtresi uygulanmalıdır.
- **Tampon `cluster_size` Kuralı:** `fn_issue_buffers_30m` ve `vw_issue_buffers_30m` içindeki `cluster_size` değerine merkez bildirim dahildir (tek başına aktif kayıt = `1`, 30 m içinde 1 benzer aktif komşu varsa = `2`). `fn_issue_priority.nearby_open_count` ise merkez bildirimin **kendisini hariç tutar** (tek başına aktif kayıt = `0`).
- **Izgara Sınırında Çift Sayım Engeli:** `fn_issue_density_grid` ve `vw_issue_density_grid` içinde `EPSG:32636` uzayında `DISTINCT ON (issue_id)` ile önce yarı-açık `[i*100, (i+1)*100) × [j*100, (j+1)*100)` hücresi, kampüs sınırında kırpılmışsa en küçük `(grid_i, grid_j, cell_id)` hücresi seçilerek her bildirimin deterministik biçimde yalnızca bir hücrede sayılması garanti edilir.
- **En Az Yetki ve GeoServer Kısıtı:** `fn_building_issue_stats`, `fn_issue_density_grid`, `fn_issue_priority` ve `fn_issue_buffers_30m` fonksiyonlarında `PUBLIC` ve `kampus360_geoserver` rollerinin `EXECUTE` yetkisi kaldırılmıştır. GeoServer yalnızca izinli 8 katman/VIEW üzerinden salt okunur `SELECT` yapar; yönetici API'leri ise gerçek + sentetik kapsamı (`include_synthetic=true`) yetkili uygulama rolü (`kampus360_app`) aracılığıyla bu fonksiyonlardan okur.
- **Yedekleme ve Geri Dönüş Yöntemi:** Şema/migration değişiklikleri öncesinde proje deposu dışındaki `0700` izinli bir dizine (ör. `~/kampus360_backups/`) `pg_dump -Fc` biçiminde veritabanı yedeği ve GeoServer çalışma alanı arşivi alınır (`chmod 600`); gerektiğinde `pg_restore` veya `003`/`004` VIEW tanımlarıyla güvenli geri dönüş sağlanır. Yedek dosyaları asla Git deposuna eklenmez.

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

### Uygulama 5 — QGIS'te Sentetik Akademik Sunum Verisiyle Güvenli Gösterim
- `vw_building_issue_stats`, `vw_issue_density_grid`, `vw_issue_priority` ve `vw_issue_buffers_30m` görünümleri R-08 kapsamında varsayılan olarak yalnızca gerçek kayıtları (`is_synthetic = FALSE`) döndürür; `kampus360_geoserver` rolüne parametrik analiz fonksiyonlarını çalıştırma yetkisi verilmez.
- Akademik sunumda sentetik test verileriyle (`is_synthetic = TRUE`) birlikte analiz katmanlarını QGIS'te göstermek için iki güvenli yöntem kullanılır:
  1. **Yönetici Analiz API GeoJSON Çıktısı (Önerilen):** Yönetici oturumu ile `/api/admin/analysis/building-stats?include_synthetic=true`, `/density-grid?include_synthetic=true`, `/buffers?include_synthetic=true` veya `/points?include_synthetic=true` uç noktalarından alınan standart `EPSG:4326` GeoJSON çıktısını QGIS'e geçici vektör katmanı olarak yüklemek (her yanıt `scope: "real_and_synthetic"` bilgisi taşır).
  2. **QGIS Katman Filtresi (`vw_issues_public`):** Salt okunur `kampus360_geoserver` bağlantısıyla eklenen `vw_issues_public` katmanına `"is_synthetic" = true` veya `"is_synthetic" = false` filtresi uygulayarak gerçek/sentetik ayrımını canlı göstermek. (Yerel geliştirme veritabanındaki 4 manuel test bildiriminin teknik olarak `is_synthetic = false` olduğu, ancak gerçek kampüs saha verisi olarak değerlendirilmediği sunumda açıkça belirtilir.)


---

## 7. Web CBS İnteraktif Mekânsal Analiz Merkezi (`/yonetim/analiz` — Aşama 6.5.2)

Yönetici panelindeki Mekânsal Analiz Merkezi, aynı anda yalnızca bir tematik analiz katmanını etkin tutar ve tüm hesaplamaları Aşama 6.5.1'de oluşturulan kapsam-doğru (`include_synthetic=false|true`) PostGIS analiz API'leri üzerinden gerçekleştirir (GeoServer analiz VIEW'ları yanlış kapsamda kullanılmaz).

| Analiz Ailesi | Amaç | Veri Kaynağı (API) | Parametreler | CRS / Hesap | Yöntemsel Sınırlama ve Yorumlama Notu |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1. Isı Haritası** | Sorun bildirimlerinin göreli görsel yoğunluğunu göstermek | `GET /api/admin/analysis/points` | `status`, `category_code`, `include_synthetic` | API `EPSG:4326` → OpenLayers `EPSG:3857` (`ol.layer.Heatmap`) | Varsayılan eşit ağırlıklıdır; metrekare başına kesin yoğunluk veya istatistiksel risk hesabı değildir. Üst sınır `5000` noktadır; `truncated=true` durumunda kullanıcıya kırpılma uyarısı gösterilir. |
| **2. 100 m × 100 m Yoğunluk Izgarası** | Kampüs içinde metrik 100 m hücre bazlı bildirim yoğunluğunu ölçmek | `GET /api/admin/analysis/density-grid` | `only_non_empty`, `include_synthetic` | Hesap `EPSG:32636`, sunum `EPSG:4326` → `EPSG:3857` | Sınır kenarındaki kampüs poligonuna kırpılmış hücreler tam `10.000 m²` değildir. Kenar/köşe üzerindeki noktalar `DISTINCT ON (issue_id)` ile tek hücreye atanır. `0` kayıtlı hücreler veri yoktan ayrı gösterilir. |
| **3. Bina Bazlı Tematik Analiz** | Binaları eşleşen toplam bildirim sayısına göre sınıflandırmak | `GET /api/admin/analysis/building-stats` | `only_with_issues`, `include_synthetic` | Depolama/sunum `EPSG:4326` → `EPSG:3857` | Açık alanlardaki bina eşleşmesiz bildirimler bina toplamlarına dahil edilmez. İsimsiz OSM binalarına tahminî ad üretilmez (`İsimsiz OSM binası (#id)`). Çift çizimi önlemek için referans bina WMS katmanı bu analizde otomatik gizlenir. |
| **4. Tampon Bölge (Hazır 30 m & Etkileşimli 5–300 m)** | Sabit 30 m aktif sorun tamponlarını ve isteğe bağlı merkez çevresi yarıçap analizini görmek | `GET /api/admin/analysis/buffers` (Mod A) ve `GET /api/admin/buffer-analysis` (Mod B) | Mod A: `category_code`, `min_cluster_size`; Mod B: `lon`, `lat`, `radius_m` (`5–300`), `include_synthetic` | Metrik tampon `EPSG:32636`, mesafe `geography`, sunum `EPSG:4326` → `EPSG:3857` | Mod A yalnız aktif (`open`/`in_review`/`planned`) kayıtları kapsar, `cluster_size` merkez bildirimi içerir ve örtüşen tampon alanları toplanmaz. Mod B tüm durumları (çözülen/reddedilen dahil) kapsar; kampüs dışı merkezlerde `in_campus=false` uyarısı gösterilir. `issue_buffers_30m.sld` ile aynı `#60A5FA`/`#2563EB` paleti kullanılır. |
| **5. Benzer Sorun Çiftleri (≤ 30 m)** | Aynı kategoride 30 m içinde tekrarlanan aktif bildirim çiftlerini tespit etmek | `GET /api/admin/clusters` | `include_synthetic` | Mesafe `geography`, `LineString` `EPSG:4326` → `EPSG:3857` | Yalnızca aktif bildirimler eşleştirilir (`A-B` / `B-A` tekrarı yoktur). Bir bildirim birden fazla çiftte yer alabileceğinden çift sayısı ile benzersiz bildirim sayısı ayrı raporlanır; sentetik içeren çiftler kesikli turuncu çizgiyle ayrıştırılır. |
| **6. Bakım Önceliği Haritası** | Aktif bildirimlerin açıklanabilir 4 bileşenli bakım önceliği skorunu haritada incelemek | `GET /api/admin/priority` | `include_synthetic` | Konum `EPSG:4326` → `EPSG:3857` | Çözülen ve reddedilen kayıtlar hariçtir. Sınıflar (`high >= 110`, `medium: 65 ≤ skor < 110`, `low < 65`) bildirim durum renklerinden farklıdır. Akademik karar destek göstergesidir; resmî bakım önceliği veya otomatik iş emri değildir. |
