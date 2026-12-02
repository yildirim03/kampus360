# Kampüs360 — Proje Geliştirme ve Çalışma Talimatları

Bu dosya, **Kampüs360** (Web CBS Tabanlı Kampüs Sorun Bildirim ve Mekânsal Karar Destek Sistemi) projesinin tek yetkili çalışma rehberidir. Tüm geliştiriciler ve otomasyon araçları bu kurallara uymalıdır.

## 1. Proje Özeti ve Kapsam

- **Proje Adı:** Kampüs360
- **Akademik Başlık:** Web CBS Tabanlı Kampüs Sorun Bildirim ve Mekânsal Karar Destek Sistemi
- **Pilot Bölge:** Sakarya Üniversitesi Esentepe Kampüsü (ilk sürüm yalnızca bu kampüsü kapsar; veri modeli ve yapılandırma ileride başka üniversitelere uyarlanabilir biçimde tasarlanır).
- **Resmî Statü Sınırı:** Üniversitenin resmî bir sistemiyle entegrasyon yapılmadığı sürece uygulama hiçbir ekranda veya dokümanda "resmî üniversite hizmeti" olarak tanıtılamaz.
- **Durum:** Gerçek, teslim edilecek akademik ürün geliştirilir. Demo, geçici şablon veya önceki CBS ödevlerine bağımlı içerik oluşturulmaz.

## 2. Çalışma Ortamı ve Komut Sınırları

- **Proje Kök Dizini (WSL):** `/home/batuhan/kampus360`
- **Proje Kök Dizini (Windows UNC):** `\\wsl.localhost\Ubuntu-24.04\home\batuhan\kampus360`
- **Windows Araçları:** VS Code, Git (2.56.1), Python 3.13.17, QGIS 3.44.15 (`C:\Program Files\QGIS 3.44.15`).
- **WSL (Ubuntu 24.04.5 LTS) Araçları:** Git (2.43.0), PostgreSQL 16.15 (port `5432`), PostGIS 3.4.2, GDAL/OGR 3.8.4, OpenJDK 17, GeoServer 2.28.6 (`~/geoserver`, `http://localhost:8080/geoserver`), Python 3.12.3.
- **Ortam Kuralı:**
  - Git işlemleri, veritabanı yönetimi, GDAL/OGR komutları, GeoServer ve backend (Flask) çalıştırma işlemleri **WSL Ubuntu** ortamında yürütülmelidir (Windows Git üzerinden WSL dizininde sahiplik uyarısı ve CRLF uyumsuzluğu oluşur).
  - Masaüstü coğrafi veri inceleme, doğrulama ve kartografik çıktı işlemleri **Windows QGIS 3.44.15** ile yapılır.
  - Tüm metin dosyaları UTF-8 kodlamasıyla ve Linux satır sonu (`LF`) ile kaydedilmelidir.

## 3. Teknoloji Yığını (Onaylı Başlangıç Tercihi)

Gerekçe sunulup kullanıcı onayı alınmadan aşağıdaki yığın değiştirilmez:

- **Frontend:** HTML5, CSS3, yalın JavaScript (ES6+), OpenLayers
- **Backend:** Python, Flask REST API
- **Veritabanı:** PostgreSQL 16 + PostGIS 3.4
- **Harita Sunucusu:** GeoServer 2.28 (WMS, WFS, CQL, SLD)
- **Coğrafi Veri Hazırlama:** QGIS 3.44 ve GDAL/OGR 3.8
- **Coğrafi Veri Kaynağı:** OpenStreetMap (ücretsiz, açık veri)
- **Fotoğraf Depolama:** Yerel dosya sistemi (doğrulanmış ve yalıtılmış `uploads/` dizini)
- **DevOps:** Git, GitHub Actions, otomatik testler (`pytest`), yerel kurulum ve başlatma betikleri

## 4. Zorunlu Geliştirme Kuralları

1. **Dil:** Tüm iletişim, dokümantasyon, arayüz metinleri ve günlük kayıtları Türkçe olmalıdır (teknik standart terimler ve kod tanımlayıcıları tutarlı İngilizce/standart biçimde yazılabilir).
2. **Ücretsiz ve Yalın Mimari:** Ücretli API, abonelik veya bulut servisi eklenmez. Gereksiz bağımlılıklardan ve aşırı karmaşıklıktan kaçınılır.
3. **Onay Kapıları:**
   - Kullanıcı onayı olmadan `git commit`, `git push`, `git merge` yapılmaz ve yeni GitHub deposu oluşturulmaz.
   - Kurulu olmayan sistem paketi, Python kütüphanesi veya harici araç eklenmeden önce gerekçesi açıklanır ve onay alınır.
   - Bir aşama tamamlandığında kullanıcı onayı alınmadan sonraki aşamaya geçilmez.
4. **Güvenlik ve Gizlilik:**
   - Parolalar, gizli anahtarlar, veritabanı bağlantı bilgileri veya GeoServer kimlik bilgileri asla kaynak koda yazılmaz; `.env` kullanılır ve `.env` Git'e eklenmez.
   - Kullanıcı parolaları güçlü tek yönlü özetle (`scrypt`/`argon2`/`bcrypt` — Werkzeug/Passlib) saklanır.
   - Tüm SQL sorguları parametreli yazılır; kullanıcı girdileri ve dosya yüklemeleri sıkı biçimde doğrulanır (uzantı, MIME/gerçek dosya başlığı, boyut sınırı, rastgele dosya adı, EXIF temizleme).
   - Yönetici uç noktaları rol tabanlı yetkilendirme (RBAC) ile korunur.
5. **Veri Dürüstlüğü:**
   - Doğrulanmamış veriler kesin veri gibi sunulmaz.
   - Test/örnek veriler açıkça `test` / `sentetik` olarak etiketlenir; gerçek öğrenci verisi veya resmî kampüs kaydı gibi gösterilmez.
6. **Sistem ve Kaynak Koruması:**
   - Proje dizini dışındaki dosyalara ve mevcut sistem servislerine zarar verilmez.
   - Gereksiz RAM ve disk tüketiminden kaçınılır (ör. GeoServer bellek sınırı tanımlanır, yüklenen görseller sınırlandırılır).
7. **Temiz Ürün Dokümantasyonu:**
   - Ürün koduna, commit mesajlarına ve akademik dokümanlara gereksiz yapay zekâ aracı adları veya imzaları eklenmez.
8. **Test ve İzlenebilirlik:**
   - Her aşama tanımlı kabul kriterlerine göre test edilir; sonuçlar kaydedilir.
   - Alınan teknik kararlar, yapılan işlemler ve karşılaşılan sorunlar `docs/GELISTIRME_GUNLUGU.md` dosyasına işlenir.
   - İlerleme ve mevcut durum `docs/PROJE_DURUMU.md` dosyasında güncel tutulur.

## 5. Dokümantasyon Haritası

Her yeni oturumda bağlamı hızlıca devralmak için önce şu dosyalar okunmalıdır:

- `docs/PROJE_DURUMU.md` — Güncel aşama, tamamlanan işler, bekleyen onaylar ve riskler
- `docs/PROJE_PLANI.md` — Aşamalar, bağımlılıklar, teslimatlar ve kabul kriterleri
- `docs/GEREKSINIMLER.md` — MVP, isteğe bağlı ve gelecek kapsam ayrımı
- `docs/MIMARI.md` — Sistem bileşenleri, veritabanı, CBS ve güvenlik tasarımı
- `docs/VERI_KAYNAKLARI.md` — Coğrafi veri kaynakları, kalite kontrolü ve lisans bilgileri
- `docs/TEST_PLANI.md` — Test stratejisi, otomatik ve manuel doğrulama kriterleri
- `docs/GELISTIRME_GUNLUGU.md` — Tarihli çalışma kayıtları ve teknik karar günlüğü
