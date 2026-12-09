# Kampüs360 — REST API Dokümantasyonu

Tüm uç noktalar `/api/` öneki altındadır ve UTF-8 Türkçe JSON döndürür (fotoğraf ve WMS PNG yanıtları hariç).

> **Akademik Bilgilendirme:** Kampüs360, Sakarya Üniversitesi Esentepe Kampüsü için geliştirilen akademik bir Web CBS pilot uygulamasıdır. Resmî üniversite kimlik doğrulaması veya kurumsal hizmet niteliği taşımaz; kullanıcılar "doğrulanmış SAÜ öğrencisi" olarak değil kayıtlı pilot kullanıcı (`account_verified_university: false`) olarak işlenir.

---

## 1. Güvenlik, Oturum ve CSRF Kuralları

- **Oturum Çerezi:** Sunucu imzalı `HttpOnly`, `SameSite=Lax` Flask oturum çerezi kullanılır; kayıt ve giriş sırasında oturum yenilenerek oturum sabitleme (`session fixation`) engellenir.
- **Oturum Zaman Aşımı:** Sunucu tarafında varsayılan **30 dakika hareketsizlik** (`SESSION_IDLE_TIMEOUT_SECONDS=1800`) ve **8 saat mutlak süre** (`SESSION_ABSOLUTE_TIMEOUT_SECONDS=28800`) uygulanır. Süresi dolan veya zaman damgası eksik çerezler otomatik temizlenir; korumalı uç noktalar `401` + `session_expired: true` döndürür ve korumalı sayfalarda kullanıcı `/giris` ekranına yönlendirilir.
- **CSRF Koruması:** Giriş gerektiren tüm durum değiştiren isteklerde (`POST`, `PATCH`, `DELETE`) `X-CSRF-Token` başlığı zorunludur. Geçerli anahtar `/api/auth/login`, `/api/auth/register` veya `/api/auth/me` yanıtındaki `csrf_token` alanından alınır. Eksik veya geçersiz anahtar `403 Forbidden` döndürür.
- **Sentetik Veri Ayrımı:** `GET /api/issues`, `GET /api/admin/issues`, `GET /api/admin/stats`, `GET /api/admin/priority`, `GET /api/admin/clusters`, `GET /api/admin/buffer-analysis` ve tüm `GET /api/admin/analysis/*` uç noktaları varsayılan olarak **`include_synthetic=false`** (`scope: "real_only"`) ile yalnızca gerçek bildirimleri değerlendirir. Sentetik test kayıtları yalnızca `?include_synthetic=true` (`scope: "real_and_synthetic"`) ile açıkça talep edilirse dahil edilir; R-08 çözümüyle toplulaştırma, komşuluk sayımı (`nearby_open_count`, `cluster_size`) ve yoğunluk ızgarası da seçilen kapsamdan hesaplanır.
- **Kişisel Veri Koruması:** Kamusal bildirim listesi, detay ve GeoServer proxy uç noktaları başka kullanıcıların e-posta adreslerini, tam adlarını veya parola özetlerini asla döndürmez.
- **Hız Sınırlandırma (`IOG-05`):** Kimlik doğrulama (`POST /api/auth/register`, `POST /api/auth/login` — varsayılan `15 istek / 60 sn`) ve sorun bildirme (`POST /api/issues` — varsayılan `10 istek / 60 sn`) uç noktalarında kayan pencere hız sınırlandırma uygulanır; sınır aşımında `429 Too Many Requests` ve `Retry-After` başlığı döndürülür.

---

## 2. Sistem ve Kampüs Uç Noktaları

| Yöntem | Uç Nokta | Yetki | CSRF | Açıklama |
| :--- | :--- | :---: | :---: | :--- |
| `GET` | `/api/health` | Herkese açık | Hayır | Uygulama, PostgreSQL bağlantısı, PostGIS sürümü ve migration sayısı (`200` / `503`) |
| `GET` | `/api/campus/config` | Herkese açık | Hayır | Aktif kampüs (`sau_esentepe`), merkez/bbox, aktif kategoriler, adlandırılmış binalar ve resmî statü uyarısı |

---

## 3. Kimlik Doğrulama Uç Noktaları (`/api/auth`)

| Yöntem | Uç Nokta | Yetki | CSRF | Açıklama |
| :--- | :--- | :---: | :---: | :--- |
| `POST` | `/api/auth/register` | Herkese açık | Hayır | Yeni hesap oluşturur (her zaman `student` rolü; parola ≥ 8 karakter + harf + rakam, `scrypt` özetli, hız sınırlı) (`201` / `400` / `409` / `429`) |
| `POST` | `/api/auth/login` | Herkese açık | Hayır | E-posta ve parola ile oturum açar, yeni `csrf_token` döndürür (hız sınırlı) (`200` / `401` / `429`) |
| `POST` | `/api/auth/logout` | Girişli | **Evet** | Aktif oturumu kapatır (`200`) |
| `GET` | `/api/auth/me` | Herkese açık | Hayır | Oturum durumunu, kullanıcı özetini ve aktif `csrf_token`'ı döndürür (`200`) |

---

## 4. Sorun Bildirimi, Destekleme ve Fotoğraf Uç Noktaları (`/api/issues`)

| Yöntem | Uç Nokta | Yetki | CSRF | Açıklama |
| :--- | :--- | :---: | :---: | :--- |
| `GET` | `/api/issues` | Herkese açık | Hayır | Bildirim listesi (`status`, `category_code`, `building_id`, `include_synthetic`, `limit` 1–200, `offset` ≥ 0); deterministik sıralama (`created_at DESC, id DESC`), dönen `count` ve filtrelenmiş toplam `total_count` |
| `GET` | `/api/issues/mine` | Girişli | Hayır | Yalnızca oturum açmış kullanıcının kendi oluşturduğu bildirimler |
| `GET` | `/api/issues/nearby` | Herkese açık | Hayır | `lon`, `lat`, `category_code`, `radius_m` (5–200, varsayılan 30) ile kampüs içi kontrolü (`fn_is_point_in_campus`), en yakın bina (`fn_find_nearest_building`) ve benzer açık bildirim uyarısı (`fn_find_nearby_similar_issues`) |
| `POST` | `/api/issues` | Girişli | **Evet** | Yeni bildirim oluşturur (`application/json` veya `multipart/form-data` + opsiyonel `photo`, hız sınırlı). Kampüs dışı konum `422` ile reddedilir; otomatik bina eşleşmesi ve 30 m benzer bildirim bilgisi döner (`201` / `429`) |
| `GET` | `/api/issues/<id>` | Herkese açık | Hayır | Bildirim detayı ve anonimleştirilmiş durum geçmişi (`status_history`) (`200` / `404`) |
| `PATCH` | `/api/issues/<id>` | Sahibi (`open`) | **Evet** | Bildirim sahibinin yalnızca `open` durumundaki bildirim başlığını, açıklamasını ve kategorisini güncellemesi; başka kullanıcıya `403`, işlem görmüş kayda `409` döner (`200`) |
| `DELETE` | `/api/issues/<id>` | Sahibi (`open`) | **Evet** | Bildirim sahibinin yalnızca `open` durumundaki bildirimini (destekler, durum geçmişi ve varsa yüklenen fotoğraf dosyası dahil) kalıcı olarak silmesi; başka kullanıcıya `403`, işlem görmüş kayda `409` döner (`200`) |
| `POST` | `/api/issues/<id>/support` | Girişli | **Evet** | Bildirimi kullanıcı başına en fazla bir kez destekler (`201` yeni / `200` zaten destekli) |
| `DELETE` | `/api/issues/<id>/support` | Girişli | **Evet** | Kullanıcının kendi desteğini geri alır (`200`) |
| `GET` | `/api/issues/<id>/photo` | **Girişli** | Hayır | Güvenli fotoğraf sunumu (`Cache-Control: private, no-store`, `X-Content-Type-Options: nosniff`). `rejected` durumundaki bildirimlerin fotoğrafını yalnızca sahibi ve yönetici görebilir (`401` / `403` / `404`) |

### Fotoğraf Yükleme Güvenlik Sınırları (`POST /api/issues`)
- **İzinli Gerçek Biçimler:** `JPEG`, `PNG`, `WEBP` (dosya uzantısına değil Pillow gerçek görüntü doğrulamasına bakılır).
- **Boyut ve Çözünürlük:** En fazla `5 MB` (`413`), minimum `16×16 px`, maksimum giriş `8000×8000 px`, `MAX_IMAGE_PIXELS = 25,000,000`. En uzun kenarı `1600 px` üzerindeki görseller otomatik ölçeklenir.
- **Metaveri Temizleme:** Tüm EXIF, GPS koordinatı, kamera/cihaz bilgisi ve gömülü metaveriler yeniden piksel kodlamasıyla tamamen silinir.
- **Dosya Adlandırma:** Kullanıcı dosya adı kullanılmaz; rastgele `UUID` adıyla yalıtılmış `uploads/issues/` dizinine kaydedilir.

---

## 5. Yönetici ve Mekânsal Karar Destek Uç Noktaları (`/api/admin`)

Tüm `/api/admin/*` uç noktaları **`admin` rolü** gerektirir (anonim -> `401`, `student` -> `403`).

| Yöntem | Uç Nokta | Yetki | CSRF | Açıklama |
| :--- | :--- | :---: | :---: | :--- |
| `GET` | `/api/admin/issues` | Yönetici | Hayır | Çoklu filtreli (`status`, `category_code`, `building_id`, `date_from`, `date_to`, `include_synthetic`), sayfalı (`limit` 1–250, `offset` ≥ 0) ve sıralamalı (`sort`: `priority` [varsayılan], `newest`, `oldest` + `id` tie-breaker) bildirim listesi; dönen `count` ve filtrelenmiş toplam `total_count` (`date_from > date_to` -> `400`). `priority_score`/`priority_level` ve `sort=priority` aktif `include_synthetic` kapsamıyla `fn_issue_priority` üzerinden hesaplanır |
| `GET` | `/api/admin/issues/export` | Yönetici | Hayır | Filtrelenmiş bildirimleri (`status`, `category_code`, `building_id`, `date_from`, `date_to`, `include_synthetic`, `sort`, en fazla 5000 kayıt) `format=csv` (UTF-8 BOM + formül enjeksiyon korumalı) veya `format=geojson` (`EPSG:4326` `FeatureCollection`) olarak indirir (`200` / `400`) |
| `PATCH` | `/api/admin/issues/<id>/status` | Yönetici | **Evet** | Bildirim durumunu (`open`, `in_review`, `planned`, `resolved`, `rejected`) günceller ve `issue_status_history` kaydı ekler (`200`) |
| `GET` | `/api/admin/stats` | Yönetici | Hayır | Durum, kategori ve bina bazında özet istatistikler (varsayılan `include_synthetic=false`) |
| `GET` | `/api/admin/priority` | Yönetici | Hayır | `fn_issue_priority(include_synthetic)` üzerinden kapsam-tutarlı açıklanabilir bakım önceliği sıralaması (`campus_code`, `scope`, `total_count`, `score_breakdown`; resmî üniversite değerlendirmesi değildir) |
| `GET` | `/api/admin/clusters` | Yönetici | Hayır | `vw_nearby_similar_pairs` üzerinden ≤ 30 m benzer aktif sorun çiftleri; geriye dönük uyumlu `location_1`, `location_2`, `status_1`, `status_2`, `color_hex` ve `EPSG:4326` `LineString` `geometry` alanlarını içerir |
| `GET` | `/api/admin/buffer-analysis` | Yönetici | Hayır | `lon`, `lat`, `radius_m` (5–300 m) parametreleriyle `EPSG:32636` metrik tampon analizi (`fn_issues_within_buffer`); `buffer_geometry` (`EPSG:4326` GeoJSON `Polygon`), `area_m2`, `in_campus`, `scope`, `total_count` ve konumlu bildirim listesi döner |
| `GET` | `/api/admin/analysis/points` | Yönetici | Hayır | Isı haritası ve nokta analizleri için kapsam-doğru `EPSG:4326` GeoJSON `FeatureCollection` (`include_synthetic`, `status` [`all`/`active`/durum], `category_code`, `building_id`, `date_from`, `date_to`). Üst sınır `5000`; `total_count`, `returned_count` ve `truncated` açıkça döndürülür |
| `GET` | `/api/admin/analysis/density-grid` | Yönetici | Hayır | `fn_issue_density_grid(include_synthetic)` üzerinden 100 m × 100 m (`EPSG:32636` kırpılmış) yoğunluk ızgarası `EPSG:4326` GeoJSON `FeatureCollection` (`only_non_empty` opsiyonel, `summary` özet metrikleri) |
| `GET` | `/api/admin/analysis/building-stats` | Yönetici | Hayır | `fn_building_issue_stats(include_synthetic)` üzerinden tüm kampüs binalarının (0 değerli binalar dahil; `only_with_issues` opsiyonel) `EPSG:4326` GeoJSON `FeatureCollection` ve `summary` istatistikleri |
| `GET` | `/api/admin/analysis/buffers` | Yönetici | Hayır | `fn_issue_buffers_30m(include_synthetic)` üzerinden aktif bildirimlerin 30 m metrik tampon poligonları (`EPSG:4326` GeoJSON `FeatureCollection`; `category_code`, `min_cluster_size` ≥ 1, `cluster_size_includes_self: true`, `area_m2`, `center`) |

---

## 6. Salt Okunur GeoServer Proxy Uç Noktaları (`/api/geoserver`)

| Yöntem | Uç Nokta | Yetki | Açıklama |
| :--- | :--- | :---: | :--- |
| `GET` | `/api/geoserver/wms` | Herkese açık | Yalnızca izinli 8 `kampus360` katmanı ve güvenli `CQL_FILTER` ile salt okunur WMS proxy (`GetMap`, `GetFeatureInfo`, `GetLegendGraphic`, `GetCapabilities`) |
| `GET` | `/api/geoserver/wfs` | Herkese açık | Yalnızca izinli 8 `kampus360` katmanı ve güvenli `CQL_FILTER` ile salt okunur WFS proxy (`GetFeature`, `DescribeFeatureType`, `GetCapabilities`) |

- **İzinli 8 Katman:** `vw_campus_boundary`, `campus_buildings`, `campus_roads`, `vw_issues_public`, `vw_building_issue_stats`, `vw_issue_priority`, `vw_issue_buffers_30m`, `vw_issue_density_grid`.
- **Engellenen İstekler:** Liste dışı katman veya başka workspace (`403`), `POST`/`Transaction` yazma denemeleri (`405`/`403`), tehlikeli SQL/komut içeren `CQL_FILTER` (`400`), kapalı GeoServer (`502`).
