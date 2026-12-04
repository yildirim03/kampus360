# Kampüs360

**Web CBS Tabanlı Kampüs Sorun Bildirim ve Mekânsal Karar Destek Sistemi**

Kampüs360, üniversite kampüslerindeki fiziksel ve altyapısal sorunların (bozuk kaldırım, aydınlatma arızası, internet erişim problemi, erişilebilirlik engeli vb.) harita tabanlı olarak bildirilmesini, takip edilmesini ve mekânsal analizlerle bakım-onarım önceliklendirmesine destek sağlanmasını amaçlayan açık kaynaklı bir Web CBS uygulamasıdır.

> **Akademik Bilgilendirme:** Bu proje, Sakarya Üniversitesi Bilgisayar Mühendisliği Bölümü Coğrafi Bilgi Sistemleri dersi final projesi kapsamında geliştirilmektedir. Pilot çalışma bölgesi **Sakarya Üniversitesi Esentepe Kampüsü**dür. Üniversitenin resmî bir sistemiyle entegrasyon yapılmadığı sürece resmî kurumsal hizmet niteliği taşımaz.

---

## Temel Hedefler

- **Öğrenci / Kampüs Kullanıcısı Tarafı:**
  - İnteraktif kampüs haritası üzerinden konum seçerek fotoğraf, kategori ve açıklama ile sorun bildirimi oluşturma
  - Mevcut bildirimleri harita ve liste üzerinde görüntüleme, destekleme ve çözüm durumunu takip etme
- **Yönetici / Karar Destek Tarafı:**
  - Bildirimleri kategori, durum, bina ve tarih ölçütlerine göre filtreleme ve durum güncelleme
  - Kategori ve bina bazında istatistikler, sorun yoğunluk haritası (ısı haritası) ve bakım önceliği göstergeleriyle mekânsal karar desteği alma
  - Benzer ve mekânsal olarak yakın bildirimleri otomatik tespit etme
- **CBS ve Mekânsal Analiz Tarafı:**
  - OpenStreetMap tabanlı kampüs sınırı, bina ve yol verilerinin QGIS ve GDAL/OGR ile doğrulanması ve PostGIS'e aktarılması
  - PostGIS mekânsal sorguları (tampon bölge, mesafe analizi, mekânsal kesişim, en yakın bina ilişkilendirme, yakın bildirim kümeleme) ve SQL `VIEW` yapıları
  - GeoServer üzerinden WMS/WFS servisleri, CQL filtreleme ve OpenLayers katman yönetimi
- **Yaygınlaştırılabilirlik:**
  - Veri modeli ve yapılandırma, ileride farklı üniversite kampüslerine uyarlanabilecek çoklu kampüs (`campus_id`) yapısıyla tasarlanmaktadır. İlk sürüm yalnızca SAÜ Esentepe Kampüsü verilerini içerir.

---

## Teknoloji Yığını

| Katman | Teknoloji |
| :--- | :--- |
| Ön Yüz (Web CBS) | HTML5, CSS3, JavaScript (ES6+), OpenLayers |
| Arka Yüz (REST API) | Python, Flask |
| Konumsal Veritabanı | PostgreSQL 16 + PostGIS 3.4 |
| Harita Sunucusu | GeoServer 2.28 (WMS, WFS, CQL, SLD) |
| Coğrafi Veri Hazırlama | QGIS 3.44, GDAL/OGR 3.8 |
| Coğrafi Veri Kaynağı | OpenStreetMap (ODbL) |
| Fotoğraf Depolama | Yerel dosya sistemi |
| Test ve DevOps | `pytest`, Git, GitHub Actions, yerel kurulum/başlatma betikleri |

---

## Proje Dokümantasyonu

Projenin tüm planlama, mimari, veri, test ve ilerleme belgeleri `docs/` klasöründe tutulmaktadır:

- [Proje Planı](docs/PROJE_PLANI.md) — Aşamalar, bağımlılıklar ve kabul kriterleri
- [Gereksinimler](docs/GEREKSINIMLER.md) — MVP, isteğe bağlı ve gelecek sürüm kapsamı
- [Sistem Mimarisi](docs/MIMARI.md) — Bileşen diyagramı, veritabanı, CBS ve güvenlik tasarımı
- [UI/UX Tasarım Şartnamesi](docs/UI_UX_TASARIM.md) — Kurumsal mavi tasarım sistemi, bilgi mimarisi ve ekran kuralları
- [REST API Dokümantasyonu](docs/API_DOKUMANTASYONU.md) — Kimlik doğrulama, sorun bildirimi, yönetici karar destek ve GeoServer proxy uç noktaları
- [Mekânsal Analiz ve QGIS Rehberi](docs/MEKANSAL_ANALIZ_VE_QGIS_REHBERI.md) — PostGIS analizleri, öncelik modeli ve QGIS canlı sunum adımları
- [Veri Kaynakları](docs/VERI_KAYNAKLARI.md) — Coğrafi veri kaynakları, kalite kontrol ve doğrulama durumu
- [Test Planı](docs/TEST_PLANI.md) — Birim, entegrasyon, CBS ve kullanıcı kabul test stratejisi
- [Geliştirme Günlüğü](docs/GELISTIRME_GUNLUGU.md) — Oturum bazlı çalışma kayıtları ve teknik kararlar
- [Proje Durumu](docs/PROJE_DURUMU.md) — Güncel aşama, tamamlanan adımlar ve açık riskler

---

## Mevcut Durum

Projenin **Aşama 1–5** (dokümantasyon, PostgreSQL/PostGIS şeması, SAÜ Esentepe coğrafi verileri ve QGIS projesi, PostGIS mekânsal analizler + GeoServer WMS/WFS/CQL servisleri, Flask REST API + kimlik doğrulama + güvenli fotoğraf yönetimi + salt okunur GeoServer proxy), **Aşama 6.1** (kurumsal mavi tasarım sistemi, yerel OpenLayers/Inter/Lucide varlıkları, 9 sayfa iskeleti ve Flask RBAC sayfa sunumu), **Aşama 6.2** (kayıt, giriş, CSRF korumalı çıkış, oturum sürekliliği ve rol bazlı navigasyon), **Aşama 6.3 (6.3.1–6.3.3)** (canlı OpenLayers kampüs haritası, GeoServer WMS/WFS katman yönetimi, ana sayfa gerçek kampüs önizlemesi, harita üzerinde konum seçimi ve mekânsal doğrulamalı sorun bildirme, kalıcı harita işaretçileri, canlı filtreli bildirim listesi, detay çekmecesi, destekleme ve `Bildirimlerim` ekranı), **R-10 dengeli harita sembolojisi revizyonu**, **Aşama 6.4** (Yönetici Genel Bakış, Bildirim Yönetimi, çoklu filtreleme ve durum güncelleme, sentetik veri kapsam anahtarı, R-09 `total_count` sayfalaması ve `issues_public.sld` durum renk uyumu) ve **Aşama 6.5 (6.5.1–6.5.3)** (R-08 sentetik veri tutarlılığı çözümü ve `005` PostGIS migration + parametrik analiz fonksiyonları, 6 analiz aileli İnteraktif Mekânsal Analiz Merkezi, etkileşimli 5–300 m metrik tampon analizi, `issue_buffers_30m.sld` yumuşak mavi palet uyumu, 4 bileşenli açıklanabilir Bakım Öncelikleri ve Karar Destek Sistemi, `/yonetim` ilk 5 öncelikli talep bölümü ve `/yonetim/analiz?analysis=priority&issue_id=...` harita odaklama entegrasyonu) bölümleri tamamlanıp onaylanmıştır. Sonraki adım Aşama 6.6 (Responsive, Erişilebilirlik, Hata Durumları ve Son Entegrasyon Kontrolleri) olup güncel ilerleme ve açık takip maddeleri için [Proje Durumu](docs/PROJE_DURUMU.md) belgesine bakınız.

---

## Lisans ve Veri Atıfı

- Harita altlık ve vektör verileri temin edildiğinde OpenStreetMap katkıcılarına (`© OpenStreetMap contributors`, ODbL) uygun biçimde atıf yapılacaktır.
