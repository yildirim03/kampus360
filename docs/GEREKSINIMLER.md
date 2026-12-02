# Kampüs360 — Sistem Gereksinimleri ve Kapsam Tanımı

## 1. Kapsam Sınıflandırması

Projenin akademik teslim takviminde gerçekçi, eksiksiz ve yüksek kalitede tamamlanabilmesi için gereksinimler üç seviyeye ayrılmıştır:

1. **Zorunlu (MVP — İlk Sürüm):** Canlı sunum ve akademik teslim için eksiksiz çalışması gereken temel çekirdek.
2. **İsteğe Bağlı (İkinci Öncelik):** MVP tamamlandıktan sonra zaman ve kaynak elverirse eklenecek zenginleştirmeler.
3. **Gelecek Sürümler (Kapsam Dışı / Uzun Vadeli):** İlk sürümde yalnızca mimari uyumluluğu hazırlanan, kodlaması sonraki sürümlere bırakılan özellikler.

---

## 2. İşlevsel Gereksinimler

### 2.1. Zorunlu Gereksinimler (MVP — İlk Sürüm)

#### A. Kimlik Doğrulama ve Roller
- **GR-01:** Öğrenci rolüyle hesap oluşturma (ad-soyad, e-posta, parola) ve güvenli giriş/çıkış yapabilme.
- **GR-02:** Yönetici rolüyle giriş yapabilme ve rol tabanlı erişim kontrolü (RBAC); öğrenci kullanıcılar yönetici uç noktalarına ve paneline erişememelidir.
- **GR-03:** Parolalar düz metin saklanmamalı, güçlü özetleme algoritmasıyla korunmalıdır.

#### B. Öğrenci Paneli ve Harita Etkileşimi
- **GR-04:** SAÜ Esentepe Kampüsü'ne odaklanmış interaktif OpenLayers haritası görüntüleme.
- **GR-05:** Harita katmanlarını açıp kapatabilme (altlık harita, kampüs sınırı, binalar, yollar, sorun bildirimleri).
- **GR-06:** Harita üzerine tıklayarak sorun konumu seçme; seçilen konumun kampüs sınırı içinde olduğunun doğrulanması.
- **GR-07:** Kategori (ör. Kaldırım/Yol, Aydınlatma, İnternet/Wi-Fi, Erişilebilirlik, Temizlik/Çevre, Bina/Altyapı, Diğer), başlık, açıklama ve isteğe bağlı fotoğraf (1 adet, güvenli format ve boyut sınırlı) ile sorun bildirimi oluşturma.
- **GR-08:** Konum seçildiğinde belirli yarıçap içinde (ör. 30 m) aynı kategoride açık bir bildirim varsa kullanıcıyı uyarma ve yeni bildirim yerine mevcut bildirimi desteklemeye yönlendirme.
- **GR-09:** Mevcut bildirimleri harita üzerinde (duruma/kategoriye göre sembolleştirilmiş) ve liste halinde görüntüleme; bir bildirime tıklayarak fotoğraf, açıklama, ilgili bina ve güncel durumunu inceleme.
- **GR-10:** Mevcut bir bildirimi kullanıcı başına bir kez destekleyebilme (ve desteği geri alabilme).
- **GR-11:** Kullanıcının kendi oluşturduğu bildirimleri ve durum geçmişini (`Yeni`, `İnceleniyor`, `Planlandı`, `Çözüldü`, `Reddedildi`) takip edebilmesi.

#### C. Yönetici Paneli ve Mekânsal Karar Destek
- **GR-12:** Tüm bildirimleri durum, kategori, bina ve tarih aralığına göre listeleme ve filtreleme; filtre sonuçlarını harita ile eşzamanlı güncelleme (GeoServer CQL filtresi veya API/WFS filtresi).
- **GR-13:** Bildirim durumunu güncelleme ve yönetici açıklama notu ekleme; her durum değişikliğinin tarihçe tablosuna işlenmesi.
- **GR-14:** Kategori, durum ve bina bazında özet istatistikler ve grafikler görüntüleme.
- **GR-15:** Sorun yoğunluk haritası (OpenLayers Heatmap) görüntüleme ve kategori/duruma göre süzebilme.
- **GR-16:** PostGIS tampon bölge/mesafe analiziyle tespit edilen benzer ve yakın bildirim kümelerini görüntüleme.
- **GR-17:** Bakım önceliğini destekleyen açıklanabilir öncelik skoru ve sıralaması görüntüleme (destek sayısı, açık kalma süresi, yakın tekrar yoğunluğu ve kategori öncelik katsayısı bileşenleriyle).

#### D. CBS, Konumsal Veritabanı ve Harita Servisleri
- **GR-18:** SAÜ Esentepe Kampüsü için kampüs sınırı, bina poligonları ve yol ağının QGIS ve GDAL/OGR ile hazırlanıp doğrulanarak PostGIS'e aktarılması.
- **GR-19:** PostGIS üzerinde mekânsal analizler:
  - Kampüs sınırı kapsama kontrolü (`ST_Contains`)
  - Bina içi veya en yakın bina ilişkilendirme (`ST_Intersects` / `ST_DWithin` / KNN `<->`)
  - Yakın/benzer bildirim mesafe ve tampon bölge sorgusu (`ST_DWithin` / `ST_Buffer`)
  - En az 3 amaca yönelik SQL `VIEW` (ör. bildirim detay/bina görünümü, bina bazlı özet görünümü, bakım önceliği görünümü)
- **GR-20:** GeoServer üzerinde `kampus360` çalışma alanı ile WMS ve WFS servislerinin yayımlanması, SLD stillendirme ve `CQL_FILTER` desteğinin aktif olması.

---

### 2.2. İsteğe Bağlı Gereksinimler (İkinci Öncelik — Zaman Kalırsa)

- **IG-01:** Yönetici panelinden filtrelenmiş sorun listesini CSV veya GeoJSON olarak dışa aktarma.
- **IG-02:** Bir bildirim için birden fazla fotoğraf (en fazla 3 adet) yükleyebilme ve çözüm sonrası yönetici fotoğrafı ekleyebilme.
- **IG-03:** Harita üzerinde tarayıcı konum servisiyle (`Geolocation API`) kullanıcının bulunduğu noktaya odaklanma (HTTPS / localhost destekli).
- **IG-04:** Bildirimlere temel yorum/ek bilgi ekleme.
- **IG-05:** Zaman aralığına göre (haftalık/aylık) sorun trend grafiği.
- **IG-06:** Erişilebilirlik sorunları için haritada en yakın engelsiz/ana yol mesafesi (`ST_Distance`) gösterimi.

---

### 2.3. Gelecek Sürümler (İlk Sürüm Kapsamı Dışında)

- **GS-01:** Birden fazla üniversite/kampüsün arayüzden dinamik olarak eklenmesi ve yönetilmesi (ilk sürümde yalnızca veritabanı ve yapılandırma altyapısı hazırlanır).
- **GS-02:** Üniversite tek oturum açma (SSO / `@sakarya.edu.tr` kurumsal kimlik doğrulama) entegrasyonu.
- **GS-03:** E-posta, SMS veya mobil anlık bildirimler.
- **GS-04:** Yapay zekâ destekli otomatik fotoğraf sınıflandırma veya görsel hasar tespiti.
- **GS-05:** Doğal mobil uygulama (Android/iOS) ve çevrimdışı bildirim kuyruklama.
- **GS-06:** Belediye veya üniversite Yapı İşleri bakım-onarım ERP/iş emri sistemleriyle çift yönlü entegrasyon.

---

## 3. İşlevsel Olmayan Gereksinimler

### 3.1. Güvenlik
- **IOG-01:** Tüm veritabanı sorguları parametreli çalıştırılmalı, SQL enjeksiyonuna karşı korunmalıdır.
- **IOG-02:** Kullanıcı girdileri XSS'e karşı güvenli işlenmeli; ön yüzde `innerHTML` yerine güvenli DOM metin atamaları (`textContent`) tercih edilmelidir.
- **IOG-03:** Yüklenen fotoğraflar boyut (varsayılan üst sınır 5 MB), izinli tür (`JPEG`, `PNG`, `WEBP`) ve gerçek görüntü bütünlüğü açısından doğrulanmalı; EXIF/GPS metaverileri kaydedilmeden önce temizlenmelidir.
- **IOG-04:** Hassas yapılandırmalar (DB parolası, Flask gizli anahtarı, GeoServer bilgileri) yalnızca `.env` dosyasında tutulmalıdır.
- **IOG-05:** Giriş ve bildirim oluşturma uç noktalarında temel hız sınırlandırma / kötüye kullanım koruması öngörülmelidir.

### 3.2. Performans ve Kaynak Verimliliği
- **IOG-06:** Tüm geometri sütunlarında `GIST` konumsal indeks bulunmalıdır.
- **IOG-07:** Yerel geliştirme ortamında GeoServer bellek kullanımı sınırlandırılmalı (`-Xms256m -Xmx512m` veya gerekirse en fazla `-Xmx768m`), arka planda gereksiz servis çalıştırılmamalıdır.
- **IOG-08:** Harita açılış ve standart API yanıt süreleri yerel ortamda 1 saniyenin altında hedeflenir.

### 3.3. Kullanılabilirlik ve Erişilebilirlik
- **IOG-09:** Tüm arayüz metinleri, hata mesajları, harita lejantı ve tarih biçimleri anlaşılır Türkçe olmalıdır.
- **IOG-10:** Arayüz masaüstü (1366x768 ve üzeri) ve mobil tarayıcılarda bozulmadan çalışmalıdır.
- **IOG-11:** Uygulamanın pilot akademik proje olduğu ve resmî üniversite hizmeti olmadığı arayüzde açıkça belirtilmelidir.

### 3.4. Sürdürülebilirlik ve Akademik Raporlanabilirlik
- **IOG-12:** Kod tabanı modüler olmalı; yeni bir geliştirici yalnızca `README.md` ve `docs/` belgeleriyle sistemi kurup çalıştırabilmelidir.
- **IOG-13:** Tüm sentetik/test verileri gerçek veriden açıkça ayrılmalıdır.
- **IOG-14:** Ücretli hiçbir harici servis veya anahtar gerektirmeden tamamen yerel/açık kaynak yığınla çalışmalıdır.
