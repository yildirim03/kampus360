# Kampüs360 — Yerel Üçüncü Taraf Ön Yüz Varlıkları ve Lisans Kaydı

Bu dizindeki tüm ön yüz varlıkları harici CDN bağımlılığı olmadan yerel Flask statik sunumu (`/assets/...`) ile dağıtılmak üzere resmî açık kaynak sürümlerinden edinilmiştir.

| Bileşen | Sürüm | Lisans | Resmî Kaynak | Yerel Dosyalar | Lisans Metni |
| :--- | :---: | :--- | :--- | :--- | :--- |
| **OpenLayers** | `v10.11.0` | BSD-2-Clause | `https://github.com/openlayers/openlayers/releases/tag/v10.11.0` | `vendor/ol/ol.js`, `vendor/ol/ol.css` | [OPENLAYERS-BSD-2-CLAUSE.md](licenses/OPENLAYERS-BSD-2-CLAUSE.md) |
| **Inter Font** | `v4.1` | SIL Open Font License 1.1 | `https://github.com/rsms/inter/releases/tag/v4.1` | `vendor/fonts/InterVariable.woff2` | [INTER-OFL-1.1.txt](licenses/INTER-OFL-1.1.txt) |
| **Lucide Icons** | `1.87.0` | ISC License | `https://github.com/lucide-icons/lucide/releases/tag/1.87.0` | `../icons/sprite.svg` (38 seçili ikon) | [LUCIDE-ISC-LICENSE.txt](licenses/LUCIDE-ISC-LICENSE.txt) |

## SHA-256 Doğrulama Özetleri

- `frontend/assets/vendor/ol/ol.js`: `a4e607e98b56846d543e2131161720845c7a80170d5f00aa2bc8b6c4e0f9194a`
- `frontend/assets/vendor/ol/ol.css`: `abc8afd72cc10bd29cc143f443bae4a6804bd3cb3fb262e6b6a6bc6c924ea34f`
- `frontend/assets/vendor/fonts/InterVariable.woff2`: `693b77d4f32ee9b8bfc995589b5fad5e99adf2832738661f5402f9978429a8e3`
- `frontend/assets/icons/sprite.svg`: `3b5f5d7e1ec0001284a80333ed726168d65482d2dd5c3e5fa42e0fe0e8dd7352`

## Harita Altlığı Atfı

- Çevrimiçi harita altlığı olarak OpenStreetMap karo servisi kullanıldığında `© OpenStreetMap contributors` (ODbL 1.0) atfı harita üzerinde görünür tutulur; internet kesintisinde yerel GeoServer kampüs katmanları çalışmaya devam eder.
