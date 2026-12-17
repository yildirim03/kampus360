# Kampüs360 — Genel Analiz ve Geliştirme Raporu

**İnceleme tarihi:** 10 Aralık 2026  
**Pilot alan:** Sakarya Üniversitesi Esentepe Kampüsü  
**Genel değerlendirme:** 84/100

Kampüs360, kampüsteki fiziksel sorunları haritada bildirme ve bakım işlerini önceliklendirme amacına uygun bir Web CBS projesidir. En güçlü yanı, konumu iş kararında kullanmasıdır. Kampüs sınırı bildirimin kabulünü, yakınlık benzer bildirim uyarısını, mekânsal dağılım ise yöneticinin bakım kararını etkiliyor. Teslim öncesi en önemli iki teknik iş, çakışan binalarda doğru bilgi kartını göstermek ve eşzamanlı işlemlerde bildirim geçmişini korumaktır.

## 1. Ders hedefleri ve güçlü yönler

Konu seçimi serbesttir ve kampüs bakım senaryosu için öğretim elemanından onay alınmıştır. Değerlendirmede final yönergesindeki beklentiler esas alınmıştır. Ders paketindeki afet toplanma alanı örneği puanlamaya dahil edilmemiştir.

| Ders beklentisi | Projede görülen karşılık | Teslimi güçlendirecek kanıt |
|---|---|---|
| Geçerli, yaygın etkisi olan problem | Kaldırım, rampa, aydınlatma ve bina sorunları öğrenci ile bakım ekibini aynı süreçte buluşturuyor. | Tek bir erişilebilirlik bildiriminin konum seçiminden bakım kararına kadar izini göster. |
| Grafik ve mekânsal anlatım | Katman görünürlüğü ve opaklık, lejant, ısı haritası, tematik bina ve ızgara gösterimleri var. | Aynı bölgenin iki analizini yan yana yorumla. Hangi gösterimin hangi soruyu yanıtladığını açıkla. |
| Mekânsal analiz ve CBS yazılımı | QGIS projesi, GeoPackage, PostGIS sorguları, GeoServer WMS/WFS servisleri ve OpenLayers arayüzü birlikte kullanılıyor. | Bir binayı haritada sorgulayıp özniteliklerini göster, ardından yakın bildirimlerin bakım önceliğini nasıl etkilediğini açıkla. |
| Konumsal veritabanı ve disiplinlerarası çalışma | Geometri, kampüs sınırı, kategoriler, destekler ve durum geçmişi ilişkisel olarak tutuluyor. Bakım önceliği kategori, destek, yakın tekrar ve açık kalma süresiyle açıklanabiliyor. | Öncelik puanının bakım ekibine nasıl yardımcı olduğunu ve hangi saha bilgisinin ayrıca gerektiğini belirt. |

Mimari ders projesinin ölçeğine uygun. Flask modülleri, sürümlü veritabanı değişiklikleri ve ayrı test veritabanı bakımı kolaylaştırıyor. Güvenlikte sunucu tarafında rol denetimi, CSRF kontrolü, scrypt parola özetleme ve fotoğrafların EXIF/GPS içeriğini temizleyerek yeniden kodlanması güçlü tercihler. Öğrenci arayüzünde 390 piksel genişlikte harita/liste geçişi, filtre paneli ve girişe yönlendirme çalıştı. Mevcut ön yüz teknolojileriyle aşağıdaki düzeltmeler yapılabilir.

## 2. Canlı tarayıcı ve mekânsal analiz sonuçları

**Canlı kampüs haritası.** Chrome’da kampüs sınırı, binalar, araç yolları ve yaya yolları dört ayrı WMS görüntüsü olarak çizildi. WFS üzerinden 1 kampüs sınırı, 181 bina, 102 araç yolu ve 62 yaya yolu doğrulandı. Bina katmanı kapatıldığında aynı noktaya tıklamak bilgi sorgusu göndermedi. Süleyman Demirel Kütüphanesi ile Sanat, Tasarım ve Mimarlık Fakültesi doğru ad ve OSM kimliğiyle açıldı. Her ikisinde de “Bu binayı filtrele” doğru binayı seçti. Fen Edebiyat Fakültesi’ndeki tekrarlanabilir istisna aşağıda açıklanmıştır.

**Analizlerin sınandığı veri.** İnceleme sırasında canlı veritabanında bildirim sayısı sıfırdı. Yönetici arayüzü, ayrı bir geçici veritabanında projenin sekiz sentetik bildirimiyle normal giriş akışı kullanılarak Chrome’da denendi. Altı analiz isteği HTTP 200 döndürdü ve analiz sayfasında JavaScript hatası gözlenmedi. Aşağıdaki sayılar yalnızca bu test verisine aittir.

| Yönetici analizi | Doğrulanan sonuç |
|---|---|
| Isı haritası | Sentetik kapsam kapalıyken boş durum gösterildi. Kapsam açıldığında 8 nokta haritaya alındı. |
| 100 m yoğunluk ızgarası | 168 hücrenin 6’sı doluydu. Toplam 8 bildirimin 7’si aktifti. |
| Bina analizi | 181 binadan 5’inde bildirim vardı. Binalara bağlanan toplam 8 kayıt sayıldı. |
| 30 m tampon | 7 aktif tampon oluştu. Dördünde merkez dahil en az 2 bildirim vardı. |
| Yakın çiftler | 15,2 m ve 15,6 m uzaklıkta iki benzer çift gösterildi. |
| Bakım önceliği | 7 aktif kayıt sıralandı. En yüksek puan 116, sınıf dağılımı 1 yüksek, 4 orta ve 2 düşüktü. |

Ayrı bir API/PostGIS kontrolünde bilinen uzaklıklardaki üç test noktası için tampon yarıçapı 5, 30 ve 100 metreye çıkarıldı. Kapsanan kayıt sayısı sırasıyla 1, 2 ve 3 oldu. Bu kontrol yarıçap hesabını, sekiz kayıtlı tarayıcı kontrolü ise yönetici ekranındaki gösterimi doğruladı.

## 3. Hatalar ve düzeltme öncelikleri

Önem sırası etkiyi ve sorunun ortaya çıkma koşulunu birlikte dikkate alır. “Tarayıcıda doğrulandı” kullanıcı akışında tekrarlanan davranışı, “kod incelemesi” ise kaynak kodda saptanan koşulu belirtir.

| Önem ve kanıt | Bulgu ve etkisi | Düzeltme ve kabul ölçütü |
|---|---|---|
| **Yüksek · kod incelemesi** | **Bildirim durumu eşzamanlı işlemlerde korunmuyor.** Sahip düzenleme veya silme öncesinde kaydın açık olduğunu okuyor. Sonraki yazma yalnız kimlikle yapılıyor. Arada yönetici kaydı işleme alırsa bildirim ve geçmişi silinebilir. İki yöneticinin güncellemesi de önceki durumu yanlış kaydedebilir. `backend/app/routes/issues.py:696,732,819,844`, `backend/app/routes/admin.py:436,446,453` | Kontrol ve yazmayı koşullu SQL veya satır kilidiyle aynı işlemde güvenceye al. İki bağlantılı testte işleme alınmış kayıt korunmalı ve geçmiş gerçek durum sırasını göstermeli. |
| **Yüksek · tarayıcı ve PostGIS ile doğrulandı** | **Fen Edebiyat Fakültesi’nde yanlış bina kartı açılıyor.** Aynı noktaya iki tıklamada da 169 numaralı fakülte yerine “İsimsiz OSM binası (#83)” geldi. İsimsiz poligonun yaklaşık 3.149 m²’lik alanı fakültenin içinde kalıyor. İstemci tek sonuç istiyor. Kullanıcı fakülteyi karttan filtreleyemiyor. `frontend/assets/js/map/geoserver-layers.js:299` | Birden çok eşleşmeyi al. Adlandırılmış binayı öne çıkar ve diğer eşleşmeleri seçilebilir göster. Aynı noktadan fakülte adına ve doğru bina filtresine erişilebildiğini test et. İki kaydı birleştirmeden önce OSM nesnelerinin anlamını kontrol et. |
| **Orta · kod incelemesi** | **Metin araması yalnız açık sayfada çalışıyor.** Öğrenci ekranında 50, yönetici ekranında 20 kaydın dışındaki eşleşme için “bulunamadı” gösterilebiliyor. Öğrenci harita işaretçileri ve yönetici dışa aktarımı metin aramasıyla aynı kapsamı kullanmıyor. `frontend/assets/js/pages/map.js:301,483,559`, `frontend/assets/js/pages/admin-issues.js:243,470` | Aramayı sunucuda sayfalama öncesi uygula. Sonraki sayfadaki bilinen bir kayıt aranarak liste, sayaç, harita ve dışa aktarımın aynı sonucu verdiği doğrulanmalı. |
| **Orta · kod incelemesi** | **Dışa aktarma işleyicileri birikiyor.** CSV ve GeoJSON düğmelerine sayfa açılışında ve her liste yenilemesinde ayrı işleyiciler ekleniyor. Tek tıklama birden çok istek başlatabilir. `frontend/assets/js/pages/admin-issues.js:440,523,716,771` | Ortak dışa aktarma işleyicisini başlangıçta bir kez bağla. Birkaç filtre ve sayfa değişiminden sonra tek tıklama tek indirme isteği üretmeli. |
| **Orta · servis başlatılırken doğrulandı** | **Eski Flask süreç kaydı yanlış “çalışıyor” sonucu verebiliyor.** İncelemede PID başka bir sürece aitti ve 5000 portu kapalıydı. Eski çalışma zamanı kaydı temizlenince Flask başarıyla başladı. `scripts/start_backend.sh`, `scripts/check_status.sh` | PID ile birlikte süreç kimliğini ve HTTP sağlık yanıtını denetle. Eski PID başka sürece aitken başlatma testi, o süreci etkilemeden Flask’ı ayağa kaldırmalı. |

## 4. CBS, güvenlik ve bakım eksikleri

| Öncelik | Değerlendirme | Önerilen iyileştirme |
|---|---|---|
| **Orta · CBS yorumlama** | **Bina içi ve bina çevresi aynı toplama giriyor.** En yakın bina 50 metre içinde bulunursa yalnızca bina kimliği saklanıyor. 102 araç yolundan alınan birer temsili noktanın 81’i bina dışında, fakat en yakın binaya en fazla 50 m uzaklıktaydı. Bunlar gerçek arıza kayıtları değildir. `backend/app/routes/issues.py:450,494` | Eşleşme türü ve mesafesini sakla. Yöneticiye “bina içinde” ve “bina çevresinde” sayılarını ayrı göster. O zamana kadar mevcut metriği “bina ve yakın çevresi” olarak adlandır. |
| **Orta · gizlilik** | **“Yönetici Notu” herkese açık geçmişte yer alıyor.** Alanın adı, özel müdahale notu girilebileceği izlenimi veriyor. Gerçek bir kişisel veri ifşası gözlenmedi. `frontend/assets/js/components/issue-detail.js:808`, `backend/app/routes/issues.py:647,662` | Formu “Herkese açık durum açıklaması” olarak etiketle. İç yazışma gerekiyorsa ayrı alan ve erişim kuralı tanımla. |
| **Orta · dış erişime açıldığında** | Giriş ve kayıt hız sınırı, güvenilir vekil kontrolü olmadan iletilmiş istemci adresine dayanıyor. `backend/app/rate_limit.py:66` | Varsayılan olarak bağlantı adresini kullan. Vekil başlıklarını yalnız tanımlı altyapıdan kabul et. |
| **Orta · tekrarlanabilirlik** | Kurulum önceden hazır bir GeoServer ve haricen tanımlanmış yönetici parolası varsayıyor. CI gerçek PostGIS kullanıyor ancak canlı GeoServer hizalama ve nesne sorgusu kontrolleri atlanıyor. `README.md`, `scripts/configure_geoserver.py:263`, `tests/test_frontend_routes.py:405` | Temiz kurulum önkoşullarını tamamla. Sunum öncesi tek bir kabul senaryosu çalıştır: katmanları çiz, bilinen binayı sorgula, sentetik kapsamda bir analizi doğrula. |
| **Orta · erişilebilirlik** | Bildirim konumu seçimi haritanın tıklama olayına bağlı. Servis kesintisinde ana sayfa öğrenciden GeoServer’ı kontrol etmesini istiyor. `frontend/assets/js/map/location-picker.js:108`, `frontend/assets/js/pages/home.js:155` | Klavyeyle “Harita merkezini seç” eylemi sun. Kesintide mevcut kampüs haritasının tarihli önizlemesini ve listeye geçişi göster. |
| **Düşük · veri kalitesi** | Geometriler geçerli, ancak 181 binanın 138’inin adı yok ve fiziksel saha doğrulaması yapılmamış. Bir binanın yaklaşık 33,8 m²’si kampüs sınırı dışında kalıyor. Sınır kontrolü temsili noktayı esas alıyor. `docs/VERI_KAYNAKLARI.md:35`, `tests/test_gis_data.py:80` | Sınırı kesen ve birbiriyle örtüşen bina sayısını kalite raporuna ekle. Özellikle erişilebilirlik bildirimlerinde 10–15 konumu sahada doğrulayarak eşleşme hatasını ölç. |
| **Düşük · veri hacmi arttığında** | Yakın çiftler sorgusu tüm sonuçları belleğe alıyor. Birbirine 30 m mesafede 100 aktif, aynı kategorideki kayıt en fazla 4.950 çift üretebilir. GeoServer vekili de yanıtın tamamını belleğe alıyor. Pilotta yük kaynaklı bir gecikme ölçülmedi. `backend/app/routes/admin.py:706,710`, `backend/app/routes/geoserver_proxy.py:132` | Temsili hacimde yanıt süresini ve boyutunu ölç. İhtiyaca göre görünür harita alanıyla sorgula, kayıt ve görüntü boyutlarını sınırla, sabit referans katmanları için önbellekleme değerlendir. |
| **Düşük · bakım** | CI içindeki `bash -n scripts/*.sh` çağrısı yalnız ilk betiği denetliyor. Yönetici bildirim ekranındaki tekrarlı dışa aktarma kodu, sayfa modülünün büyümesinin somut bir etkisi. `.github/workflows/ci.yml:50`, `frontend/assets/js/pages/admin-issues.js:468,716` | CI’da her betiği ayrı denetle. Kod sadeleştirmesine aynı davranışın iki yerde uygulandığı bölümlerden başla. |

## 5. Teslim ve geliştirme sırası

1. **Sunum öncesi:** GeoServer ve Flask sağlık kontrolünü yap. Kütüphaneyi sorgula, bina filtresini uygula ve önceden hazırlanmış sentetik veriyle altı analizden birini göster. Kayıt bulunmayan veritabanında “sentetikleri dahil et” seçeneği tek başına örnek üretmez.
2. **İlk düzeltmeler:** Çakışan bina sorgusu ve eşzamanlı durum değişikliği için tekrarlanabilir testler ekle. Ardından sayfalar arası arama ve tek tıklamada tek dışa aktarım davranışlarını düzelt.
3. **Akademik rapor:** Seçilen problem, veri kaynağı, saha doğrulama sınırı, koordinat sistemi, 30 ve 50 m eşiklerinin gerekçesi ile bir karar örneğini birlikte anlat. Farklı eşiklerin aynı örnekte sonucu nasıl değiştirdiğini göster. Sınıf sunumu ve SABİS’e rapor yüklenmesi ayrı teslim adımlarıdır.
4. **Pilot kullanım öncesi:** Bina içi/çevresi ayrımını, herkese açık not etiketini ve klavyeyle konum seçimini tamamla. Hız sınırı ve servis kapasitesini hedef dağıtım ortamında doğrula.

## 6. Puan ve doğrulama sınırı

| Ölçüt | Puan |
|---|---:|
| CBS yetenekleri, mekânsal analiz ve veri kalitesi | 23/25 |
| Mimari, backend ve kod kalitesi | 17/20 |
| Frontend, kullanıcı deneyimi ve erişilebilirlik | 16/20 |
| Güvenlik ve veri bütünlüğü | 13/15 |
| Test, kurulum ve tekrarlanabilirlik | 8/10 |
| Performans ve ölçeklenebilirlik | 7/10 |
| **Toplam** | **84/100** |

Bu puan üniversite projesi ölçeğinde yapılan mühendislik değerlendirmesidir. Kod ve veri modeli incelemesine ek olarak gerçek Chrome, WMS/WFS yanıtları, salt okunur PostGIS sorguları, seçili pytest kontrolleri, Ruff ve 10 Bash betiğinin ayrı sözdizimi kontrolleri kullanıldı. Tam pytest paketi, eşzamanlılık deneyi, yük testi ve fiziksel saha ölçümü bu incelemede yapılmadı. Geçici analiz ortamı kapatıldı. İnceleme kapsamında canlı bildirim verisine yazılmadı.
