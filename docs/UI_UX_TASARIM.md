# Kampüs360 — UI/UX Tasarım Şartnamesi

**Tarih:** 03.12.2026  
**Kapsam:** Aşama 6 — Frontend Web CBS uygulaması  
**Durum:** Kurumsal mavi palet ve referans yönü kullanıcı tarafından seçildi; ayrıntılı uygulama kararları aşağıda önerilen standartlardır ve uygulamaya geçiş onayına tabidir.  
**Pilot alan:** Sakarya Üniversitesi Esentepe Kampüsü

## 1. Amaç ve kapsam

Kampüs360, kampüs kullanıcılarının fiziksel ve altyapısal sorunları konumsal olarak bildirmelerini, mevcut bildirimleri desteklemelerini ve çözüm sürecini takip etmelerini sağlayan; yöneticilerin ise mekânsal analizlerle bakım-onarım kararlarını destekleyen bir Web CBS uygulamasıdır.

Arayüz gerçek, çalışır bir akademik ürün olarak geliştirilecektir. Harita dekoratif bir bileşen değil, öğrenci ve yönetici iş akışlarının merkezidir. İlk sürüm yalnızca Esentepe Kampüsü'nü kapsar. Uygulama resmî üniversite hizmeti olarak sunulmayacaktır.

Bu şartname görsel ve etkileşimsel tasarımı belirler. `AGENTS.md`, `GEREKSINIMLER.md`, `PROJE_PLANI.md`, `MIMARI.md` ve `API_DOKUMANTASYONU.md` kapsam ve teknik sözleşme bakımından esas alınır. Çelişki bulunursa uygulamadan önce kullanıcıya bildirilir; API veya güvenlik kuralları tasarım uğruna değiştirilmez.

### 1.1 Tasarım referansları

| Referans | Alınacak yaklaşım | Alınmayacak yaklaşım |
| --- | --- | --- |
| [Felt](https://felt.com/) | Harita merkezli düzen, katman kontrolleri, ayrıntı panelleri | Ücretli servis veya birebir arayüz kopyası |
| [Tabler](https://preview.tabler.io/) | Kurumsal yönetim ekranları, filtreler, tablolar ve tutarlı bileşenler | Hazır temanın tamamını veya bağımlılıklarını doğrudan projeye eklemek |
| [FixMyStreet](https://www.fixmystreet.com/) | Konum seçme, sorun bildirme, destekleme ve takip akışı | Harici bildirim servisi veya birebir marka/tasarım kopyası |
| [OpenLayers örnekleri](https://openlayers.org/en/latest/examples/) | WMS/WFS, vektör katmanları, ısı haritası ve etkileşimler için teknik referans | Mevcut teknoloji yığınını değiştirmek |

## 2. Tasarım sistemi

### 2.1 Renk paleti — Kurumsal mavi (onaylı)

| CSS değişkeni | Renk | Kullanım |
| --- | --- | --- |
| `--color-brand` | `#142B49` | Yönetici menüsü, kurumsal kimlik, koyu vurgu |
| `--color-primary` | `#2563EB` | Birincil butonlar, bağlantılar, aktif seçim |
| `--color-muted` | `#64748B` | İkincil metinler, yardımcı ikonlar |
| `--color-border` | `#E2E8F0` | Panel ve tablo ayraçları |
| `--color-background` | `#F8FAFC` | Sayfa zemini |

Aşağıdaki destekleyici renkler uygulama önerisidir:

| CSS değişkeni | Renk | Kullanım |
| --- | --- | --- |
| `--color-surface` | `#FFFFFF` | Kart, panel, form |
| `--color-text` | `#1E293B` | Birincil metin |
| `--color-primary-hover` | `#1D4ED8` | Birincil buton hover |
| `--color-primary-soft` | `#EFF6FF` | Seçili satır, aktif filtre zemini |
| `--color-focus` | `#2563EB` | Klavye odak halkası |
| `--color-control-border` | `#64748B` | Görünürlüğü kenarlığa bağlı giriş kontrolleri |
| `--color-danger` | `#B91C1C` | Hata ve yıkıcı işlemler |

```css
:root {
  --color-brand: #142B49;
  --color-primary: #2563EB;
  --color-muted: #64748B;
  --color-border: #E2E8F0;
  --color-background: #F8FAFC;
  --color-surface: #FFFFFF;
  --color-text: #1E293B;
  --color-primary-hover: #1D4ED8;
  --color-primary-soft: #EFF6FF;
  --color-focus: #2563EB;
  --color-control-border: #64748B;
  --color-danger: #B91C1C;
  --font-family: Inter, system-ui, -apple-system, "Segoe UI", sans-serif;
  --radius-sm: 4px;
  --radius-md: 8px;
  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-5: 24px;
  --space-6: 32px;
}
```

Renkler ortak CSS değişkenlerinden alınmalı; her sayfada yeniden tanımlanmamalıdır. Açık tema kullanılacaktır. Koyu mod, tema seçici, gradient dekorasyon, cam efekti, yoğun gölge ve gereksiz animasyon ilk sürüm kapsamına alınmayacaktır. Analitik harita renk geçişleri bu dekorasyon yasağının dışındadır.

### 2.2 Tipografi, boşluk ve ikonlar

- Önerilen yazı tipi: Inter; Türkçe karakter desteği ve sistem yazı tipi yedeği zorunlu. Harici font indirme/ekleme için önce onay alınır. Onay yoksa sistem yazı tipleri kullanılır.
- Sayfa başlığı: 24–28 px / 600–700; bölüm başlığı: 18–20 px / 600; kart başlığı: 14–16 px / 600; gövde: 14–16 px / 400; yardımcı metin: 12–13 px. Gövde satır yüksekliği yaklaşık 1.5.
- Boşluk sistemi: 4, 8, 12, 16, 24, 32 px. Standart kart ve kontrol köşesi 8 px; küçük bileşenler 4 px.
- Standart buton ve giriş yüksekliği yaklaşık 40 px; mobil dokunma hedefleri tercihen en az 44 × 44 px.
- İkonlar sade, çizgisel ve tutarlı olmalıdır. Lucide önerilen stil/kütüphanedir; yerel kullanım ve yeni bağımlılık için onay gerekir. Emoji, işlevsel ikon yerine kullanılmaz.
- Kartlarda hafif kenarlık; gölge yalnızca açılır panel, menü ve benzeri yükseltilmiş yüzeylerde gerektiğinde kullanılır.

### 2.3 Bildirim durumları

Durum adları API sözleşmesindeki değerlere bağlanır. Önceki önerilen canlı renkler harita/ikon vurgusunda kullanılabilir; metin rozetlerinde okunabilir koyu tonlar ve açık zemin kullanılır.

| API değeri | Türkçe etiket | Vurgu/işaretçi | Rozet metni | Rozet zemini | İkon önerisi |
| --- | --- | --- | --- | --- | --- |
| `open` | Yeni | `#2563EB` | `#1D4ED8` | `#DBEAFE` | Daire/nokta |
| `in_review` | İnceleniyor | `#F59E0B` | `#92400E` | `#FEF3C7` | İnceleme |
| `planned` | Planlandı | `#8B5CF6` | `#6D28D9` | `#EDE9FE` | Takvim |
| `resolved` | Çözüldü | `#10B981` | `#166534` | `#DCFCE7` | Onay |
| `rejected` | Reddedildi | `#EF4444` | `#B91C1C` | `#FEE2E2` | Çarpı |

Harita işaretçisi, tablo ve detay ekranında aynı durum anlamı korunur. Durum yalnız renkle aktarılmaz; etiket, ikon veya erişilebilir açıklama eşlik eder. Bakım önceliği ile bildirim durumu farklı kavramlardır; öncelik göstergesi ayrı lejant ve açıklama kullanır.

## 3. Bilgi mimarisi ve navigasyon

Aşağıdaki adresler önerilen frontend sayfa yollarıdır; mevcut `/api/*` uç noktalarıyla karıştırılmaz. Flask ile aynı kökenden statik sunum yapılır. URL düzeni mevcut uygulama yapısına göre onaylı biçimde uyarlanabilir.

| Sayfa | Önerilen yol | Erişim |
| --- | --- | --- |
| Ana sayfa | `/` | Herkese açık |
| Giriş | `/giris` | Herkese açık |
| Kayıt | `/kayit` | Herkese açık |
| Kampüs haritası | `/harita` | Açık bildirimleri inceleme herkese açık; bildirim/destek için oturum |
| Bildirimlerim | `/bildirimlerim` | Oturum açmış kullanıcı |
| Yönetici genel bakış | `/yonetim` | Yönetici |
| Bildirim yönetimi | `/yonetim/bildirimler` | Yönetici |
| Mekânsal analiz | `/yonetim/analiz` | Yönetici |
| Bakım öncelikleri | `/yonetim/oncelikler` | Yönetici |

Kayıt her zaman `student` rolüyle gerçekleşir; yönetici rolü seçimi sunulmaz. Giriş sonrası öğrenci haritaya, yönetici yönetim genel bakışına yönlendirilir. Kullanıcının gerçek rolü `/api/auth/me` üzerinden doğrulanır. Menü gizleme tek başına yetkilendirme değildir; yönetici API'lerindeki RBAC korunur.

### 3.1 Öğrenci navigasyonu

Üst çubuk: Kampüs360 markası, Kampüs Haritası, Bildirimlerim, Sorun Bildir, kullanıcı hesabı/çıkış. Oturumsuz kullanıcılarda giriş ve kayıt bağlantıları gösterilir. Etkin sayfa açıkça belirtilir.

### 3.2 Yönetici navigasyonu

Lacivert sol menü: Genel Bakış, Bildirim Yönetimi, Mekânsal Analiz, Bakım Öncelikleri, Sorun Bildir kısayolu (`/harita?bildir=1`), Kampüs Haritası bağlantısı, Çıkış. Üst çubukta ve `/harita` ekranında yönetici kullanıcılar da `+ Sorun Bildir` eylemiyle saha bildirimi oluşturabilir ve kullanıcı menüsünden `Bildirimlerim` ekranına erişebilir. Üst çubukta ekran başlığı/breadcrumb, kullanıcı hesabı ve gerektiğinde veri kapsamı bilgisi bulunur. Sol menü masaüstünde yaklaşık 220–240 px; küçük ekranlarda açılır menü olur.

Tüm ekranlarda okunabilir şekilde **“Akademik pilot proje · Resmî üniversite hizmeti değildir.”** bilgisi gösterilir. Üniversitenin resmî marka varlıkları, resmî entegrasyon veya yetki izlenimi oluşturacak biçimde kullanılmaz.

## 4. Ekran tasarımları ve etkileşimler

### 4.1 Ana sayfa, giriş ve kayıt

Amaç, kullanıcıyı mümkün olan en kısa yoldan haritaya veya oturum açmaya ulaştırmaktır. Uzun pazarlama sayfası, otomatik animasyon ve gereksiz dekoratif kartlar kullanılmaz.

```text
┌──────────────────────────────────────────────────────────────┐
│ Kampüs360                  Kampüs Haritası | Giriş | Kayıt   │
├───────────────────────────────┬──────────────────────────────┤
│ Kampüs sorunlarını haritada   │  SAÜ Esentepe Kampüsü        │
│ bildir, çözümü takip et.      │  [Gerçek Esentepe Kampüsü    │
│                               │   OpenLayers/WFS Önizlemesi  │
│ Kısa proje açıklaması         │   — Tam Haritayı Aç]         │
│ [Kampüs Haritasını Keşfet]    │                              │
├───────────────────────────────┴──────────────────────────────┤
│ 1. Konumu Seç     | 2. Sorunu Bildir    | 3. Çözümü Takip Et │
├──────────────────────────────────────────────────────────────┤
│ Akademik pilot proje · Resmî üniversite hizmeti değildir.    │
└──────────────────────────────────────────────────────────────┘
```

- **Ana sayfa (Aşama 6.1 revizyonu + Aşama 6.3.1 canlı önizleme):** Giriş formu ana sayfada yer almaz; giriş ve kayıt kendi ekranlarında yapılır. Sol bölümde kısa başlık, özlü açıklama ve “Kampüs Haritasını Keşfet” ana eylemi; sağ bölümde `/api/campus/config` ve `/api/geoserver/wfs` üzerinden gerçek SAÜ Esentepe Kampüsü sınırı, binaları ve yollarını sahte işaretçi veya istatistik olmadan gösteren responsive OpenLayers harita önizlemesi ile “Tam Haritayı Aç” bağlantısı; alt bölümde “1. Konumu Seç”, “2. Sorunu Bildir”, “3. Çözümü Takip Et” üç adımı yer alır. Durum rozeti örnekleri ana sayfada değil gerçek bildirim ekranlarında gösterilir.
- **Giriş ve kayıt (Aşama 6.1 revizyonu):** Ortak iki bölümlü modern düzen kullanılır; sol bölüm kurumsal lacivert (`#142B49`) zemin üzerinde marka kimliği ve kısa proje tanıtımı, sağ bölüm beyaz zemin üzerinde yumuşak kenarlıklı (`#CBD5E1`) ortalanmış form alanı içerir. Mobilde sol bölüm gizlenerek doğrudan form gösterilir.
- Giriş: e-posta, parola, parola görünürlüğü kontrolü, giriş butonu.
- Kayıt: ad-soyad, e-posta, parola; API'nin en az 8 karakter, harf ve rakam koşulu görünür biçimde belirtilir.
- Alan etiketleri kalıcıdır; yalnız placeholder kullanılmaz. Hatalar ilgili alanın yakınında Türkçe gösterilir. Gönderim sırasında tekrar istek engellenir.
- SSO, parola sıfırlama ve e-posta doğrulama gibi mevcut API'de karşılığı olmayan işlevler aktif özellik olarak gösterilmez.

### 4.2 Öğrenci — Kampüs haritası

```text
┌──────────────────────────────────────────────────────────────┐
│ Kampüs360 | Kampüs Haritası | Bildirimlerim | + Sorun Bildir │
├───────────────────┬──────────────────────────────────────────┤
│ Kampüs bildirimleri│                                          │
│ Kategori ▾ Durum ▾│        İnteraktif OpenLayers haritası    │
│ ┌───────────────┐ │                                          │
│ │ Bildirim kartı│ │    •           •         [Katmanlar]     │
│ └───────────────┘ │             •            [+] [−]         │
│ ┌───────────────┐ │     Kampüs sınırı / binalar / yollar      │
│ │ Bildirim kartı│ │                                          │
│ └───────────────┘ │    Seçimde ayrıntı paneli açılır           │
│ Sonuç / sayfalama │    Lejant | Ölçek | Veri atfı              │
├───────────────────┴──────────────────────────────────────────┤
│ Akademik pilot proje · Resmî üniversite hizmeti değildir.    │
└──────────────────────────────────────────────────────────────┘
```

- Harita masaüstünde ana içerik alanının yaklaşık %65–75'ini kaplar. Liste paneli masaüstünde 320–360 px aralığında (uygulamada 352 px, tablette 320 px) tutulur; kategori ve durum filtrelerinde metin kesilmeyecek biçimde kalıcı kısa etiket ve yeterli alan sağlanır. Ayrıntı paneli açıldığında haritayı tamamen kapatmaz. Dar ekranda ikinci bir sürekli yan panel açılmaz.
- İlk açılışta `/api/campus/config` üzerinden kampüs merkezi ve bbox alınır, kampüs görünümüne sığdırılır. Kategoriler ve adlandırılmış binalar aynı uç noktadan alınır.
- Katmanlar: altlık, kampüs sınırı, binalar, yollar, sorun bildirimleri. Katman kontrolü, yakınlaştırma, kampüse dönme, ölçek, lejant ve atıf bulunur.
- Liste: başlık, kategori, durum, bina/konum bilgisi, tarih ve API sağlıyorsa destek sayısı. Fotoğraf erişim kurallarına uyulur. Bina adı yoksa “İsimsiz bina” veya “Bina bilgisi bulunamadı” gösterilir; isim uydurulmaz.
- Kategori, durum ve gerektiğinde bina filtreleri API sorgularıyla uyumlu çalışır. Liste ve harita aynı filtre/veri kapsamını yansıtır. Sonuç sayfalaması tüm veri kapsamını yanlış temsil etmemelidir.
- Liste öğesi seçildiğinde haritadaki ilgili işaretçi vurgulanır; işaretçi seçildiğinde liste/detay eşleşir. Seçim, hover ve klavye odağı birbirinden ayırt edilir.
- Detay paneli: başlık, kategori, durum, açıklama, tarihçe, ilgili bina, erişim izni olan fotoğraf ve destekleme/geri alma kontrolü.
- Oturum açmamış kullanıcı bildirimleri inceleyebilir; yazma işlemlerinde girişe yönlendirilir. Giriş gerektiren fotoğraf görüntüleme istekleri oturum yokken yapılmaz. Reddedilen kayıt fotoğrafı için mevcut sahip/yönetici kuralına uyulur.

#### Sorun bildirme akışı

```text
Sorun Bildir → Haritada konum seç → Kategori seç
       → Kampüs kontrolü + 30 m benzer bildirim sorgusu
       → Benzer kayıt varsa: incele / destekle / yeni bildirime devam et
       → Başlık + açıklama + isteğe bağlı fotoğraf
       → Gönder → Başarı → Oluşturulan bildirimin detayı
```

1. Kullanıcı “Sorun Bildir” butonunu seçer; harita konum seçme moduna geçer, kısa talimat gösterilir ve iptal edilebilir.
2. Seçilen nokta bir işaretçi ile gösterilir. Harita koordinatları API'ye uygun `lon`, `lat` değerlerine dönüştürülür (EPSG:4326; eksen sırası karıştırılmaz).
3. Kategori seçildiğinde `/api/issues/nearby` ile kampüs içi kontrolü, ilgili/en yakın bina ve 30 m içinde aynı kategorideki benzer açık bildirimler sorgulanır. Konum/kategori değişirse sonuç yenilenir; eski yanıtlar yeni seçim üzerine yazılmaz.
4. Kampüs dışı nokta seçildiyse gönderim engellenir ve kullanıcı yeni konum seçmeye yönlendirilir. Sunucu doğrulaması her durumda geçerlidir.
5. Benzer kayıt bulunursa kullanıcı mevcut kaydı inceleyebilir ve destekleyebilir. Uyarı, geçerli yeni bildirimi zorunlu olarak engellemez.
6. Başlık, açıklama, kategori ve isteğe bağlı tek fotoğraf alınır. İzinli formatlar JPEG, PNG, WEBP; en fazla 5 MB. Önizleme ve kaldırma bulunur. Sunucu tarafındaki gerçek dosya doğrulaması, EXIF temizleme ve boyut sınırları korunur.
7. `POST /api/issues` ile gönderilir; fotoğraf varsa `multipart/form-data` kullanılır. Başarıda harita ve liste güncellenir, bildirim detayı açılır. Hata halinde form verileri mümkün olduğunca korunur.
8. Kullanıcı formu kapatırken kaydedilmemiş değişiklik varsa uyarılır. Arayüz, sunucu onayı olmadan bildirim oluşturuldu mesajı vermez.

### 4.3 Öğrenci — Bildirimlerim

Kullanıcının kendi bildirimlerine odaklanan ayrı ekran. Masaüstünde tablo veya kompakt liste; mobilde kart düzeni.

- Veri kaynağı: `/api/issues/mine`; detay ve tarihçe için `/api/issues/<id>`.
- Her kayıtta başlık, kategori, durum, tarih ve mevcutsa bina bilgisi; detayda açıklama, izinli fotoğraf ve kronolojik durum geçmişi.
- Durum filtresi, sonuç sayısı ve haritada gösterme bağlantısı.
- Hiç bildirim yoksa açıklayıcı boş durum ve “Sorun Bildir” eylemi.
- Düzenleme, silme veya yeniden açma gibi mevcut API'de bulunmayan işlemler eklenmez.

### 4.4 Yönetici — Genel bakış

```text
┌──────────────┬───────────────────────────────────────────────┐
│ Kampüs360    │ Genel bakış                 Veri kapsamı      │
│              ├───────────────────────────────────────────────┤
│ Genel bakış  │ Toplam  | Yeni | İnceleniyor | Planlandı     │
│ Bildirimler  │ Çözüldü | Reddedildi                          │
│ Analiz       ├──────────────────────────┬────────────────────┤
│ Öncelikler   │ Kampüs haritası          │ Kategori dağılımı  │
│              │ ve sorun konumları       │ Yatay çubuk grafik │
│              ├──────────────────────────┴────────────────────┤
│ Çıkış        │ Öncelikli bakım talepleri / son bildirimler   │
└──────────────┴───────────────────────────────────────────────┘
```

- Üst bölümde toplam ve beş durumun sayıları gösterilir; yerleşim ekran genişliğine uyarlanır. “Yeni” ile tüm çözülmemiş durumlar birbirine karıştırılmaz.
- Harita genel görünümü, kategori dağılımı, bina bazlı özet ve öncelikli bakım talepleri gösterilir. Öncelik kartı/tablosu gerçek `/api/admin/priority` yanıtına dayanır.
- Grafiklerde okunabilir etiketler, değerler ve metinsel/tablosal alternatif bulunur; büyük dekoratif donut grafikler zorunlu değildir. Gereksiz grafik kütüphanesi eklenmez.
- Veri: `/api/admin/stats`, `/api/admin/issues`, `/api/admin/priority` ve gerekli harita katmanları.
- Sayılar API üzerinden hesaplanmış değerlere dayanır. Veri yoksa 0 veya açıklayıcı boş durum; servis hatası varsa “Veri alınamadı” ve yeniden deneme gösterilir. Hata durumu sıfır kayıt gibi gösterilmez.
- Sentetik veri kapsamı anahtarı varsayılan kapalıdır; açık olduğunda görünür “Sentetik test verileri dahil” ibaresi bulunur. Tüm ilgili bileşenler aynı kapsamı kullanmalıdır.

### 4.5 Yönetici — Bildirim yönetimi

- Üst bölümde durum, kategori, bina, başlangıç ve bitiş tarihi filtreleri ile “Filtreleri temizle”. Tarih aralığı doğrulanır. Veri kapsamı anahtarı burada da görünür.
- Masaüstünde harita ile eşzamanlı tablo veya genişliği değişebilen iki panel; mobilde liste ve harita arasında geçiş. Satır/işaretçi seçimi karşılıklı vurgulanır.
- Tablo sütunları: başlık, kategori, durum, bina, tarih ve API sağlıyorsa destek sayısı. Genişlik yetmezse önemsiz sütunlar detayda gösterilir.
- Detay panelinde bildirim açıklaması, fotoğraf, konum, durum geçmişi ve yönetici durum güncelleme formu bulunur.
- `PATCH /api/admin/issues/<id>/status` ile mevcut durum değerlerinden biri ve API sözleşmesine uygun yönetici notu gönderilir. Geçerli durum geçişleri sunucu kurallarına bırakılır; yetkisiz veya başarısız işlemler başarı olarak gösterilmez.
- Başarılı işlem sonrası ilgili satır, harita ve tarihçe yenilenir. Reddetme gibi sonuç doğuran işlem açık etiket ve gerektiğinde onayla sunulur.
- Filtreleme `/api/admin/issues` ile yapılır; harita CQL/WFS veya API tabanlı vektör filtresiyle aynı sonucu yansıtmalıdır. CQL değerleri izinli alan ve doğrulanmış seçeneklerden oluşturulur.

### 4.6 Yönetici — Mekânsal analiz merkezi

```text
┌──────────────┬───────────────────────────────────────────────┐
│ Yönetim      │ Mekânsal analiz      [Sentetik veri: kapalı]  │
├──────────────┼──────────────────┬────────────────────────────┤
│ Menü         │ Analiz türü      │                            │
│              │ ○ Isı haritası  │     Büyük CBS haritası      │
│              │ ○ 100 m ızgara  │                            │
│              │ ○ Bina analizi  │     Analiz katmanları       │
│              │ ○ Tampon bölge  │                            │
│              │ ○ Benzer çiftler│     Lejant / ölçek          │
│              │ ○ Öncelik       │                            │
│              │ Parametreler    │                            │
│              │ Analiz özeti    │                            │
└──────────────┴──────────────────┴────────────────────────────┘
```

Her analizde amacın kısa açıklaması, kullanılan veri kapsamı, ilgili parametreler, lejant ve sonuç özeti bulunur. Varsayılan olarak bir ana analiz seçilir; uyumsuz tematik katmanlar üst üste açılarak okunabilirlik bozulmaz. Altlık ve referans katmanlar kontrol edilebilir.

| Analiz | Kullanıcı etkileşimi | Veri/teknik karşılık |
| --- | --- | --- |
| Isı haritası | Kategori/durum filtresi, yoğunluk lejantı | OpenLayers Heatmap; ilgili kapsamda filtreli sorun noktaları |
| 100 m yoğunluk ızgarası | Hücre seçimi, mevcutsa hücre istatistiği | `vw_issue_density_grid` |
| Bina analizi | Bina poligonu seçimi, mevcut istatistiği inceleme | `vw_building_issue_stats` |
| 30 m hazır tampon bölgeler | Katmanı aç, sorun çevresini incele | `vw_issue_buffers_30m` |
| Etkileşimli tampon analizi | Haritadan merkez seç, 5–300 m yarıçap belirle, analiz et | `/api/admin/buffer-analysis` |
| Yakın benzer bildirimler | Benzer çifti seç, konumları ve mevcut mesafe bilgisini incele | `/api/admin/clusters` (`vw_nearby_similar_pairs`, en fazla 30 m) |
| Bakım önceliği | Öncelik işaretçilerini seç, açıklayıcı skor bileşenlerini incele | `/api/admin/priority`, `vw_issue_priority` |

Tampon analizi varsayılanı 30 m olarak önerilir. Yarıçap metre cinsinden belirtilir; sonuçlar sunucunun metrik analizine dayanır. Ekran pikseli veya derece cinsinden mesafe gerçek metre gibi sunulmaz. Yoğunluk ızgarası sayısal hücre dağılımı, ısı haritası ise görsel yoğunluk gösterimidir; ikisi aynı analiz olarak adlandırılmaz.

Sentetik veri ayrımı tüm analizlerde korunur. GeoServer katmanlarında sentetik verinin nasıl dışlandığı mevcut VIEW ve proxy davranışı incelenerek doğrulanmalıdır. Katman kapsamı API ile güvenli biçimde eşleştirilemiyorsa yanlış analizi göstermemek, ilgili sınırlamayı belgelemek ve çözüm için onay istemek gerekir. Toplulaştırılmış VIEW'larda nokta filtresinin kendiliğinden doğru yeniden hesaplama sağladığı varsayılmaz.

### 4.7 Yönetici — Bakım öncelikleri

- `/api/admin/priority` verisine dayalı skor sıralaması ve konumsal bağlantı.
- Sıra, bildirim, kategori, konum/bina, durum ve mevcut skor alanları. Kullanıcı ilgili bildirimi haritada ve detay panelinde açabilir.
- Skor açıklamasında destek sayısı, açık kalma süresi, yakın tekrar yoğunluğu ve kategori katsayısının mevcut modeldeki rolü anlatılır. Sayısal ağırlıklar ve skor bileşenleri dokümantasyon/API ile doğrulanmadan uydurulmaz.
- “Akademik karar destek göstergesi; resmî bakım önceliği değildir.” ibaresi gösterilir. Skor otomatik iş emri veya kesin güvenlik riski olarak yorumlanmaz.
- Öncelik etiketleri için yeni eşik uydurulmaz. Mevcut modelde sınıflandırma yoksa sayısal skor ve sıralama gösterilir.

## 5. Kartografik tasarım

Uygulamanın kurumsal mavi paleti ve coğrafi analiz sembolojisi ayrı tasarlanır. Harita altlığı sade; tematik katmanlar okunaklı olmalıdır. R-10 harita sembolojisi revizyonu kapsamında yardımcı kampüs referans katmanları (`b59208b`), `issues_public.sld` beş durum rengi (`fe9cadf`) ve `issue_buffers_30m.sld` yumuşak mavi tampon paleti (`#60A5FA` / `#2563EB`, Aşama 6.5.2) GeoServer'a yayımlanarak tüm SLD dosyalarıyla tam tutarlılık sağlanmıştır.

| Katman | Onaylı / Önerilen renk ve biçim |
| --- | --- |
| Kampüs sınırı *(onaylandı)* | `#0F766E`, kesikli belirgin çizgi (`2.5 px`, `8 4`), `%4` dolgu opaklığı |
| Binalar *(onaylandı)* | `#A3B9D4` (`%85` opaklık) yumuşak çelik-mavi poligon, `#52769B` (`1.0 px`) kenarlık |
| Araç yolları *(onaylandı)* | `#C9A36A`, sıcak toprak-kum çizgi (`2.4 px`) |
| Yaya yolları *(onaylandı)* | `#459B85`, yumuşak yeşil-camgöbeği kesikli çizgi (`1.8 px`, `5 3`) |
| Bildirim noktaları | Durum paleti; kontrastlı kontur ve seçili işaretçi vurgusu |
| Tampon bölgeler *(uygulandı — 6.5.2)* | `#60A5FA` (%20–25 yarı saydam dolgu), `#2563EB` kenarlık (`cluster_size >= 2` düz `2.2 px`, tekil kesikli `1.6 px`) |
| Bina istatistikleri / yoğunluk ızgarası | Düşükten yükseğe sıralı renk ölçeği; sıfır ve veri yok ayrı |
| Isı haritası | Açık sarı → turuncu → koyu kırmızı; düşükten yüksek yoğunluğa |
| Bakım önceliği | Mevcut skor aralığına uygun sıralı semboloji ve açıklayıcı lejant |

### 5.1 Mevcut GeoServer katmanları

Çalışma alanı: `kampus360`.

| Katman | Kullanım |
| --- | --- |
| `vw_campus_boundary` | Kampüs sınırı |
| `campus_buildings` | Bina poligonları |
| `campus_roads` | Araç ve yaya yolları |
| `vw_issues_public` | Anonim sorun bildirimleri |
| `vw_building_issue_stats` | Bina bazlı sorun istatistikleri |
| `vw_issue_priority` | Bakım önceliği göstergesi |
| `vw_issue_buffers_30m` | 30 m tampon bölgeler |
| `vw_issue_density_grid` | 100 m yoğunluk ızgarası |

- WMS/WFS yalnız mevcut `/api/geoserver/wms` ve `/api/geoserver/wfs` proxy'leri üzerinden tüketilir. Tarayıcıya GeoServer yönetici bilgileri verilmez.
- WMS görüntüsü ve vektör etkileşimi için WFS veya ilgili API, gereksinime uygun seçilir. WFS yanıt biçimi, özellik alanları ve CRS doğrulanır. WMS GetFeatureInfo gerektiğinde mevcut izinlerle kullanılır.
- Aynı sorun noktası iki farklı katmandan üst üste çizilmez. Referans katmanlar altta; analiz dolguları onların üzerinde; seçili noktalar ve etkileşimler en üstte olur.
- Harita görünüm CRS'si EPSG:3857 olabilir; API koordinatları EPSG:4326 olarak dönüştürülür. WMS sürümü ve eksen sırası doğrulanır.
- Yakınlaştırma seviyesine göre bina etiketleri ve ayrıntılar sadeleştirilir. Eksik bina isimleri tahmin edilmez (proje durum kaydında 181 binanın 138'inin OSM adı eksik olarak belgelenmiştir).
- Lejant, ölçek, veri kaynağı ve `© OpenStreetMap contributors` atfı uygun biçimde görünür kalır. Altlık servisi kullanılıyorsa kullanım koşullarına uyulur; izinsiz toplu karo indirme yapılmaz.
- İnternet yokken harici altlık yüklenemese de yerel GeoServer kampüs sınırı, bina ve yol katmanlarıyla temel gösterim çalışmalıdır. OpenLayers ve diğer gerekli statik dosyalar için yerel dağıtım önerilir; ekleme öncesi sürüm, lisans ve yöntem onaylanır.

## 6. Responsive tasarım ve erişilebilirlik

| Genişlik | Önerilen düzen |
| --- | --- |
| ≥ 1200 px | Tam masaüstü düzeni; `100vh`/`100dvh` sınırlı `.admin-shell`, ekran boyunca sabit sol menü (`.admin-nav` kısa ekranlarda bağımsız kayar; `Kampüs Haritası` ve `Çıkış Yap` altta sürekli erişilebilir), `position: sticky` sabit `.admin-topbar` ve sağ içerik ile akademik altbilgiyi tek dikey scrollbar ile kaydıran bağımsız `.admin-workspace` |
| 768–1199 px | Daraltılabilir sabit çekmece sol menü (`100vh`/`100dvh`, `Escape`/backdrop/odak dönüşlü), sabit `.admin-topbar`, harita ve detay panelleri gerektiğinde üst üste |
| < 768 px | Mobil menü; tek ana panel; harita/liste geçişi; alttan açılan detay/form; `100dvh` ile sanal klavye ve dinamik görünüm yüksekliğine uyumlu tek kaydırma alanı |

- Ana masaüstü tasarım incelemesi 1920×1080 çözünürlüğünde yapılır; 1366×768 masaüstü, tablet (~900 px) ve 390 px civarı mobil görünümler öncelikli responsive kontrol boyutlarıdır. 320 px genişlik de kontrol edilir.
- Öğrencide “Sorun Bildir” eylemi mobilde kolay ulaşılabilir; harita ile form birbirini engellemez. Yönetici tablolarında gerektiğinde kontrollü yatay kaydırma veya kart düzeni kullanılır.
- WCAG AA hedeflenir: normal metinde en az 4.5:1, büyük metinde en az 3:1 kontrast; gerekli kontrol sınırları ve grafik işaretlerinde 3:1 hedefi. Bu değerler gerçek arayüz üzerinde ölçülür; şartname tek başına uygunluk sertifikası değildir.
- Klavye ile gezinme, belirgin odak, anlamlı başlık hiyerarşisi, form label'ları, ikon butonlarında erişilebilir ad, modal açılış/kapanışında odak yönetimi, Escape ile kapatma ve `aria-live` durum mesajları sağlanır.
- Harita işaretçilerindeki bilgiler liste ve detay ekranından da erişilebilir olmalıdır. Hareket azaltma tercihi (`prefers-reduced-motion`) dikkate alınır.
- Mobil formda klavye açıldığında temel eylemler erişilebilir kalmalıdır. Renk tek bilgi taşıyıcısı olmamalıdır.

## 7. Ortak bileşenler ve sistem durumları

| Bileşen | Davranış |
| --- | --- |
| Birincil buton | Mavi zemin, beyaz metin; hover, focus, loading ve disabled durumları |
| İkincil buton | Beyaz yüzey, belirgin kenarlık; açıklayıcı metin/ikon |
| Yıkıcı eylem | Kırmızı vurgu; işlemin sonucunu açıkça anlatır |
| Form alanı | Kalıcı etiket, gerekli alan bilgisi, yardımcı metin, alan bazlı hata |
| Filtre | Seçili değer, temizleme, tutarlı harita/liste kapsamı |
| Durum rozeti | Ortak renk ve Türkçe etiket eşlemesi |
| Bildirim kartı / tablo | Tutarlı alan sırası; seçili satır, klavye odağı ve detay erişimi |
| Detay paneli | Kapatılabilir; mobilde alt panel/tam ekran; odak yönetimi |
| Harita kontrolü | Açıklayıcı ikon etiketi, seçili/kapalı durum, erişilebilir düğme |
| Geri bildirim | Başarı, uyarı ve hata mesajı; kritik hata yalnız kısa toast ile kaybolmaz |

Her API kullanan ekran aşağıdaki durumları ayrı ayrı ele alır:

- Yükleniyor: iskelet veya kısa yükleme göstergesi; eski veri varsa güncelleme durumu belli olur.
- Boş sonuç: “Bu filtrelere uygun bildirim bulunamadı.” ve filtre temizleme.
- Gerçek kayıt yok: açıklayıcı boş durum; sahte sayı veya grafik kullanılmaz.
- Ağ/sunucu hatası: anlaşılır açıklama ve yeniden deneme; harita/liste uyumsuz kalırsa kullanıcıya gösterilir.
- Oturum yok/sona ermiş: girişe yönlendirme; güvenli yazma işlemi tekrar otomatik gönderilmez.
- Yetki yok: 403 mesajı ve uygun ekrana dönme.
- Geçersiz veri: alan bazlı uyarı; form korunur.
- Fotoğraf mevcut değil/erişim yok: tarafsız yer tutucu; hassas bilgi açığa çıkarılmaz.

## 8. API entegrasyonu ve güvenlik

Mevcut REST API sözleşmesindeki alan isimleri, yanıt şekilleri ve hata kodları doğrudan okunarak uygulanır. Şartname yeni bir API sözleşmesi oluşturmaz.

| İşlev | Uç nokta |
| --- | --- |
| Sağlık kontrolü | `GET /api/health` |
| Kampüs ve kategoriler | `GET /api/campus/config` |
| Kayıt/giriş/çıkış/oturum | `/api/auth/register`, `/login`, `/logout`, `/me` (`/api/auth` altında) |
| Bildirim listeleme/oluşturma | `GET/POST /api/issues` |
| Kendi bildirimleri | `GET /api/issues/mine` |
| Yakın bildirim ve konum kontrolü | `GET /api/issues/nearby` |
| Detay / fotoğraf | `GET /api/issues/<id>`, `GET /api/issues/<id>/photo` |
| Destekleme / geri alma | `POST/DELETE /api/issues/<id>/support` |
| Yönetici filtreleme | `GET /api/admin/issues` |
| Durum güncelleme | `PATCH /api/admin/issues/<id>/status` |
| Özet istatistik | `GET /api/admin/stats` |
| Öncelik | `GET /api/admin/priority` |
| Yakın benzer çiftler | `GET /api/admin/clusters` |
| Tampon analizi | `GET /api/admin/buffer-analysis` |
| Harita servisleri | `GET /api/geoserver/wms`, `GET /api/geoserver/wfs` |

- Flask ile aynı köken; gereksiz CORS açılmaz. Merkezi `fetch` yardımcı modülü durum kodu, güvenli JSON işleme ve hata mesajlarını yönetir.
- Oturum HttpOnly/SameSite=Lax çereziyle korunur. `csrf_token` giriş/kayıt/`me` yanıtından alınır ve oturum gerektiren durum değiştiren isteklere `X-CSRF-Token` olarak eklenir. Token mümkün olduğunca bellekte tutulur; parola/kimlik bilgisi tarayıcı depolamasına yazılmaz.
- Kullanıcı girdileri `textContent` ve güvenli DOM yöntemleriyle gösterilir; kontrolsüz `innerHTML` kullanılmaz. Gizli veri, ham hata izi ve iç sunucu bilgileri arayüze taşınmaz.
- Sentetik kayıtlar varsayılan hariç tutulur; yönetici açıkça seçerse `include_synthetic=true` kullanılır. Harita, istatistik ve tablo kapsamı eşleşmeden analiz sonucu sunulmaz.
- Fotoğraf sınırları ve erişim kuralları sunucu tarafından uygulanmaya devam eder. Arayüz doğrulaması güvenlik sınırı değildir.
- Ücretli API, abonelik, zorunlu CDN, yeni framework, gizli anahtar veya gerçek kullanıcı bilgisi kaynak koda eklenmez. Yeni kütüphane ve kurulumlar kullanıcı onayına tabidir.

## 9. Önerilen frontend organizasyonu

Mevcut HTML5/CSS3/yalın JavaScript (ES6+) / OpenLayers ve Flask mimarisi korunacaktır. Aşağıdaki dizin yapısı öneridir; mevcut Flask uygulama fabrikası ve statik servis düzeni incelenerek kesinleştirilir.

```text
frontend/
  pages/
    home.html
    login.html
    register.html
    map.html
    my-issues.html
    admin-dashboard.html
    admin-issues.html
    admin-analysis.html
    admin-priority.html
  assets/
    css/
      tokens.css
      base.css
      components.css
      layout.css
      map.css
      responsive.css
    js/
      core/          # API, oturum, CSRF, hata yönetimi
      components/    # Ortak UI bileşenleri
      map/           # OpenLayers, katman, projeksiyon, seçim
      pages/         # Sayfa bazlı denetleyiciler
    icons/
    vendor/          # Yalnız onaylı ve lisansı belgelenmiş dağıtımlar
```

Gereksiz sayfa çoğaltma ve büyük tek JavaScript dosyasından kaçınılır. Ortak CSS, navigasyon, durum eşlemesi, API istemcisi ve harita yardımcıları tekrar kullanılmalıdır. Geçici prototip için sentetik veri gerekiyorsa ayrı ve açıkça etiketli tutulur; teslim edilen arayüz gerçek backend ile çalışır.

## 10. Aşama 6 uygulama sırası (önerilen onay kapıları)

| Alt aşama | Çıktı | Kontrol |
| --- | --- | --- |
| 6.1 | Tasarım tokenları, ortak bileşenler, öğrenci/yönetici sayfa iskeletleri ve statik sunum | Tarayıcıda görsel onay, yeni bağımlılıkların belirlenmesi |
| 6.2 | Kayıt, giriş, çıkış, oturum, rol bazlı navigasyon | Geçerli/geçersiz giriş ve rol kontrolü |
| 6.3.1 | Canlı kampüs haritası, GeoServer WMS/WFS katmanları, katman paneli ve ana sayfa gerçek önizlemesi | Canlı harita, coğrafi örtüşme ve çevrimdışı dayanıklılık onayı (tamamlandı) |
| 6.3.2 | Sorun bildirme, haritada konum seçimi, kampüs kontrolü ve 30 m benzer sorun uyarısı | Gerçek API ile konum/kategori doğrulama ve bildirim oluşturma (tamamlandı) |
| 6.3.3 | Canlı bildirim listesi, filtreleme, detay, destekleme ve Bildirimlerim ekranı | Liste-harita senkronizasyonu, destekleme ve tarihçe (tamamlandı) |
| 6.4 | Yönetici genel bakış, bildirim yönetimi, R-09 sayfalama ve `issues_public.sld` uyumu | Filtre/harita senkronizasyonu, durum güncelleme, tarihçe ve R-08 şeffaflığı (tamamlandı ve onaylandı; mevcut UI/UX tasarımı korunur) |
| 6.5.1 | Mekânsal analiz altyapısı, R-08 çözümü ve yönetici analiz API'leri | `005` migration, 4 parametrik PostGIS fonksiyonu, VIEW eşitliği ve 52/52 test (tamamlandı — `b2c8f52`) |
| 6.5.2 | İnteraktif Mekânsal Analiz Merkezi (`/yonetim/analiz`) ve R-10 `issue_buffers_30m.sld` | 6 analiz ailesi, dinamik lejant, etkileşimli metrik tampon, veri kapsamı, 20 manuel kontrol ve 5 çözünürlük doğrulaması (tamamlandı — `741900b`) |
| 6.5.3 | Bakım Öncelikleri (`/yonetim/oncelikler`), genel bakış ilk 5 talep ve harita odaklama | 4 özet kartı, açıklanabilir 4 bileşenli skor çubukları, filtre/arama/sayfalama, `issue_id` odaklama, 6 manuel kontrol ve 5 çözünürlük doğrulaması (tamamlandı — `7d914b6`) |
| 6.6 | Responsive, erişilebilirlik, hata durumları ve entegrasyon kontrolleri | Örtüşen işaretçi seçicisi, etiket okunabilirliği, analiz paneli ergonomisi, ortak sabit yönetici yerleşim mimarisi, 9×5 responsive, DOM kontrast ve klavye/odak doğrulaması (tamamlandı ve onaylandı; fiziksel cihaz ve ekran okuyucu testleri açık bırakıldı, tam WCAG AA uyumluluğu iddia edilmez) |

Her alt aşama sonunda değişen dosyalar, uygulanan kararlar, test çıktıları ve açık sorunlar raporlanır. Kullanıcı onayı olmadan bir sonraki alt aşamaya geçilmemesi önerilir. Aşama 7 ve 8 ayrı proje aşamaları olarak korunur. `AGENTS.md` uyarınca onaysız commit, push, merge veya yeni paket kurulumu yapılmaz.

## 11. Aşama 6 kabul kontrol listesi

### Görsel ve kullanım

- [ ] Kurumsal mavi palet ortak tokenlardan uygulanıyor.
- [ ] Öğrenci ve yönetici ekranları aynı tasarım dilini paylaşıyor; harita ana işlev olarak öne çıkıyor.
- [ ] Türkçe metinler, durum adları, tarih biçimleri ve akademik pilot proje açıklaması tutarlı.
- [ ] 1366×768, tablet ve mobil genişliklerde temel akışlar kullanılabilir.
- [ ] Klavye odağı, form etiketleri, erişilebilir kontrol adları ve kontrastlar kontrol edildi.
- [ ] Yüklenme, boş veri, hata ve yetkisiz erişim durumları test edildi.

### Öğrenci iş akışı

- [ ] Kayıt/giriş/çıkış ve oturum kontrolü gerçek API ile çalışıyor.
- [ ] Kampüs haritası doğru konuma açılıyor; referans katmanlar açılıp kapanabiliyor.
- [ ] Liste, işaretçi ve detay seçimleri eşleşiyor; filtreler tutarlı.
- [ ] Kampüs dışı nokta reddediliyor; 30 m benzer sorun uyarısı gösteriliyor.
- [ ] Fotoğraflı/fotoğrafsız bildirim, destekleme ve desteği geri alma çalışıyor.
- [ ] Bildirimlerim ekranı kullanıcının kendi kayıtlarını ve tarihçeyi gösteriyor.

### Yönetici ve CBS

- [ ] Öğrenci rolü yönetici API ve ekran işlevlerine erişemiyor.
- [ ] İstatistikler gerçek yanıtlarla eşleşiyor; durumlar doğru sınıflandırılıyor.
- [ ] Yönetici filtreleri harita ve listeye tutarlı biçimde uygulanıyor.
- [ ] Durum güncelleme ve yönetici notu tarihçeye doğru yansıyor.
- [ ] Isı haritası, 100 m ızgara, bina istatistikleri, tampon analizi, benzer çiftler ve bakım önceliği görüntülenebiliyor.
- [ ] Etkileşimli tampon analizi metre cinsinden çalışıyor; sonuç sunucu ile doğrulandı.
- [ ] Sentetik veri varsayılan hariç; açık olduğunda görünür biçimde işaretli ve ilgili bileşenler eş kapsamlı.
- [ ] Harita lejantları, koordinat dönüşümü ve OSM atıfları doğrulandı.
- [ ] İnternet kesintisinde yerel kampüs katmanlarının temel gösterimi kontrol edildi.

### Teknik ve teslim öncesi

- [ ] Mevcut backend testleri ve Ruff kontrolü yeniden çalıştırıldı; gerçek sonuçlar kaydedildi.
- [ ] CSRF, RBAC, fotoğraf yetkileri ve XSS'e karşı güvenli DOM kullanımı doğrulandı.
- [ ] Tarayıcı konsolunda işlevleri engelleyen hata yok; başarısız API istekleri düzgün ele alınıyor.
- [ ] Yeni bağımlılıklar varsa onay, sürüm ve lisans bilgileri belgelendi.
- [ ] README, `docs/PROJE_DURUMU.md` ve `docs/GELISTIRME_GUNLUGU.md` gerçek ilerlemeye göre güncellendi. README'deki eski Aşama 1 durumu giderildi.
- [ ] Kullanıcı görsel/işlevsel çıktıları onayladı; Aşama 7'ye geçiş ayrı onaya bırakıldı.

## 12. Karar ve sınırlama kaydı

**Kesinleşen:** Kurumsal mavi ana palet; Felt + Tabler + FixMyStreet referans yönü; mevcut teknoloji yığınının korunması; gerçek CBS işlevlerine odaklanma.

**Önerilen, uygulamaya geçiş onayı bekleyen:** Inter ve Lucide kullanımı, destekleyici renkler, 8 px köşe ve boşluk sistemi, önerilen sayfa yolları/dizin yapısı, wireframe'ler, harita sembolojisi ve 6.1–6.6 alt aşama ayrımı. Yeni kütüphane veya SLD değişikliği ayrıca onaylanmalıdır.

**Kapsam dışında:** Zorunlu MVP dışındaki CSV/GeoJSON dışa aktarma, çoklu fotoğraf, tarayıcı konumu, yorumlar, trend grafikleri ve erişilebilir yol mesafesi analizleri ancak MVP tamamlandıktan sonra değerlendirilir. SSO, SMS/e-posta/push bildirimleri, AI sınıflandırma, native mobil uygulama ve ERP entegrasyonu gelecek sürüm kapsamındadır.

**Doğrulama notu:** Şartname daha önce incelenen GitHub README, AGENTS, proje durum kaydı, gereksinimler ve API dokümantasyonu ile konuşmada seçilen tasarım yönüne dayanır. Çalışan frontend henüz oluşturulmamıştır. Wireframe'ler gerçek veri gösterimi değildir. API yanıt alanları, mevcut SLD sembolojisi, sentetik veri filtrelerinin katman bazında etkisi ve canlı performans uygulama sırasında doğrulanacaktır. Bu belge testlerin çalıştırıldığı veya erişilebilirlik uygunluğunun ölçüldüğü anlamına gelmez.
