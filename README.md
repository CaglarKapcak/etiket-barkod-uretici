<p align="center"><img src="assets/logo.png" width="120" alt="EtiketAtölye"></p>

# EtiketAtölye — Etiket, Barkod ve QR Üretici

Ürün, raf ve depo etiketlerini tasarlayıp tek tek ya da toplu olarak PNG/PDF üreten masaüstü uygulaması.
Python + PySide6; QR için [segno](https://pypi.org/project/segno/). İnternet ya da API gerektirmez.

![EtiketAtölye](docs/etiketatolye.png)

## Özellikler
- **Barkod türleri:** Code 128 (rakam dizilerinde otomatik C alt kümesi), EAN-13 (sağlama hanesi otomatik / doğrulamalı), Code 39, QR kod
- **Etiket boyutu** mm cinsinden (5–400 mm), iki yerleşim (üstte yazı/altta barkod · solda barkod/QR/sağda yazı), otomatik yazı sığdırma
- **Şablon alanları:** başlık, alt metin ve barkod verisinde `{ad}`, `{kod}` gibi yer tutucular
- **Toplu üretim:** tablodan ya da CSV'den her satır bir etiket; her etiketten N kopya
- **Çıktı:** seçili etiket PNG (300 dpi), PDF'de etiket başına sayfa (etiket boyutunda), PDF'de **A4 ızgara** (sayfaya otomatik sığdırma)
- Şablonu JSON olarak kaydetme/açma
- Hatalı veri (ör. 13 hanede yanlış EAN sağlaması, Türkçe karakterli Code 128) çizilmeden önce anlaşılır uyarıyla reddedilir

## Kurulum
    python -m pip install -r requirements.txt
    python -m etiketatolye

CSV örneği (`;` ya da `,`): ilk satır alan adlarıdır.

    ad;kod
    Rulman 6205 2RS;RLM-6205
    Vida M6x20;VDA-0620

PDF yazdırırken yazıcı ölçeğini **%100 / gerçek boyut** seçin.

## Test
    python -m pip install pytest python-barcode
    python -m pytest tests -q
Barkod kodlayıcıları bağımsız `python-barcode` kütüphanesinin çıktısıyla bit düzeyinde karşılaştırılır
(Code 128 farklı alt küme durumlarıyla, EAN-13; Code 39 dar/geniş yapısıyla). Code 128 tablosu yapısal kurallarla,
sağlama hesabı Wikipedia örneğiyle (PJJ123C → 54) denenir; etiket çizimi, PDF ve CSV akışı test edilir.
