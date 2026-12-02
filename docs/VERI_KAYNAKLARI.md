# Kampüs360 — Coğrafi Veri Kaynakları ve Doğrulama Planı

> **Doğrulama Durumu Uyarısı:** Bu aşamada (Aşama 1) henüz hiçbir coğrafi veri indirilmemiş ve doğrulanmamıştır. Sakarya Üniversitesi Esentepe Kampüsü verilerinin OpenStreetMap'te eksiksiz veya güncel olduğu **varsayılmamaktadır**. Tüm katmanlar Aşama 3'te indirilecek, QGIS 3.44 ve PostGIS ile kapsamlı kalite kontrolünden geçirilecek ve tespit edilen eksiklikler bu belgede şeffaf biçimde raporlanacaktır.

---

## 1. Hedef Çalışma Alanı

- **Pilot Bölge:** Sakarya Üniversitesi Esentepe Kampüsü (Serdivan / Sakarya)
- **Yaklaşık Konum:** 40.74° Kuzey, 30.33° Doğu çevresi (kesin kapsama kutusu / bounding box Aşama 3'te OpenStreetMap ve uydu/altlık kontrolüyle doğrulanacaktır).
- **Bağımsızlık İlkesi:** Tüm coğrafi veriler önceki CBS ödevlerinden bağımsız olarak, sıfırdan ve tekrarlanabilir yöntemle temin edilecektir.

---

## 2. Planlanan Coğrafi Veri Katmanları

| Katman | Geometri Türü | Planlanan Kaynak | Öncelik | Doğrulama Durumu |
| :--- | :--- | :--- | :--- | :--- |
| Kampüs Sınırı (`campuses`) | `MultiPolygon` | OpenStreetMap (`amenity=university` / kampüs poligonu) | Zorunlu | Henüz doğrulanmadı |
| Kampüs Binaları (`campus_buildings`) | `MultiPolygon` | OpenStreetMap (`building=*`) | Zorunlu | Henüz doğrulanmadı |
| Kampüs İçi Yollar (`campus_roads`) | `MultiLineString` | OpenStreetMap (`highway=*`) | Zorunlu | Henüz doğrulanmadı |
| Harita Altlığı (Basemap) | Karo (Tile / XYZ) | OpenStreetMap Standart Karo Servisi | Zorunlu | Çevrimiçi test edilecek |
| Kampüs Önemli Noktaları (POI — durak, otopark vb.) | `Point` | OpenStreetMap | İsteğe Bağlı | Henüz doğrulanmadı |

---

## 3. Veri Temin Yöntemi (Ücretsiz ve Açık Kaynak)

1. **Overpass API (Ücretsiz, Anahtarsız):** Esentepe Kampüsü kapsama kutusu için `amenity=university`, `building`, `highway` sorgularıyla ham verilerin çekilmesi.
2. **QGIS 3.44 Doğrulama ve Düzenleme:**
   - Ham verilerin QGIS'te altlık harita üzerinde görsel olarak karşılaştırılması.
   - Kampüs sınırı poligonu eksik veya kaba ise QGIS sayısallaştırma araçlarıyla dikkatlice düzeltilmesi (yapılan manuel düzenlemeler kayıt altına alınacaktır).
   - Kampüs sınırıyla kesişen binaların ve yolların kesilmesi/filtrelenmesi (`clip` / `extract by location`).
   - Eksik bina adlarının (`name` boş olan poligonlar) tespit edilip raporlanması; doğrulanabilen fakülte/idari bina adlarının öznitelik tablosuna işlenmesi, doğrulanamayanların "İsimsiz Bina / Doğrulanmadı" biçiminde açıkça bırakılması.
3. **GDAL/OGR (`ogr2ogr` 3.8.4) ile PostGIS Aktarımı:**
   - QGIS'te temizlenen katmanların `gis/processed/esentepe_kampus.gpkg` (GeoPackage) dosyasında toplanması.
   - `ogr2ogr` kullanılarak tekrarlanabilir betikle PostGIS tablolarına (`EPSG:4326`) aktarılması.

---

## 4. Kalite Kontrol ve Doğrulama Ölçütleri (Aşama 3)

Her veri katmanı PostGIS'e aktarılmadan önce ve aktarıldıktan sonra aşağıdaki kontrollerden geçirilecektir:

1. **Koordinat Sistemi Doğrulaması:** Tüm katmanların `EPSG:4326` olarak depolandığı (`ST_SRID(geom) = 4326`) ve koordinatların Sakarya/Esentepe sınırları içinde yer aldığı doğrulanacaktır.
2. **Geometri Geçerliliği:**
   - QGIS `Check Validity` aracı ve PostGIS `ST_IsValid(geom)` sorgusu çalıştırılacaktır.
   - Geçersiz geometriler (kendini kesen poligonlar vb.) `ST_MakeValid` veya QGIS ile düzeltilecek, düzeltme kayıtları tutulacaktır.
3. **Boş ve Tekrarlayan Kayıt Kontrolü:** `NULL` veya boş geometri (`ST_IsEmpty`) içeren kayıtlar elenecek; yinelenen OSM nesneleri temizlenecektir.
4. **Öznitelik Bütünlüğü:** Bina sayıları, adı dolu/boş bina oranları, yol uzunlukları ve toplam kampüs alanı ölçülüp bu belgeye eklenecektir.
5. **Topolojik Tutarlılık:** Binaların kampüs sınırı içinde yer aldığı, yol ağının kampüs sınırıyla uyumlu olduğu görsel ve sorgusal olarak kontrol edilecektir.

---

## 5. Sentetik / Test Verileri Politikası

- Sorun bildirimleri (`issues`) başlangıçta gerçek kullanıcı verisi içermeyecektir.
- Geliştirme, otomatik test ve canlı sınıf sunumu için oluşturulacak örnek bildirimler:
  - Veritabanında `is_synthetic = TRUE` bayrağıyla işaretlenecektir.
  - Başlık veya etiket düzeyinde test/örnek veri olduğu açıkça belirtilecektir.
  - Gerçek öğrenci şikâyeti veya kurumsal bakım kaydı olarak sunulmayacaktır.
- Test fotoğrafları olarak telifsiz veya yerel olarak üretilmiş yer tutucu/örnek görseller kullanılacak, kişisel veri (yüz, plaka vb.) içermeyecektir.

---

## 6. Lisans ve Atıf

- **OpenStreetMap Verileri:** Open Database License (**ODbL**) kapsamında kullanılır.
- **Zorunlu Atıf:** Hem harita arayüzünde (OpenLayers attribution bileşeninde) hem de proje dokümantasyonunda `© OpenStreetMap contributors` atfı yer alacaktır.
- **Ücretli Veri / API Kullanımı:** Yoktur.

---

## 7. Veri Envanteri (Aşama 3 Sonrasında Doldurulacaktır)

| Katman | Kayıt Sayısı | Geçerli Geometri Oranı | Adı Dolu Kayıt Oranı | İndirme Tarihi | Notlar |
| :--- | :---: | :---: | :---: | :---: | :--- |
| Kampüs Sınırı | *Bekliyor* | *Bekliyor* | *Bekliyor* | *Bekliyor* | Aşama 3'te doldurulacak |
| Kampüs Binaları | *Bekliyor* | *Bekliyor* | *Bekliyor* | *Bekliyor* | Aşama 3'te doldurulacak |
| Kampüs Yolları | *Bekliyor* | *Bekliyor* | *Bekliyor* | *Bekliyor* | Aşama 3'te doldurulacak |
