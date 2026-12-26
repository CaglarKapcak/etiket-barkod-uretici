import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest
pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication
from etiketatolye import etiket as E

_app = QApplication.instance() or QApplication([])
VERI = {"ad": "Rulman 6205 2RS", "kod": "RLM-6205"}


def siyah_orani(img):
    import numpy as np
    from PySide6.QtGui import QImage
    px = img.convertToFormat(QImage.Format.Format_Grayscale8)
    a = np.frombuffer(bytes(px.constBits()), np.uint8)[: px.bytesPerLine() * px.height()].reshape(px.height(), px.bytesPerLine())[:, : px.width()]
    return float((a < 128).mean())


def test_sablon():
    assert E.sablon_doldur("{ad} / {kod}", VERI) == "Rulman 6205 2RS / RLM-6205"
    with pytest.raises(E.EtiketHatasi, match="yok"):
        E.sablon_doldur("{olmayan}", VERI)

def test_resim_boyutu_ve_icerik():
    a = E.Ayar(60, 40)
    img = E.etiket_resmi(a, VERI)
    assert (img.width(), img.height()) == (709, 472)                       # 300 dpi: 60 mm ≈ 709 px, 40 mm ≈ 472 px
    assert 0.03 < siyah_orani(img) < 0.5

@pytest.mark.parametrize("tur,veri", [("Code 128", "ABC-123"), ("EAN-13", "590123412345"), ("Code 39", "ABC123"), ("QR kod", "https://example.com/u/42"), ("Yok", "")])
def test_her_barkod_turu_ve_yerlesim(tur, veri):
    for yer in E.YERLESIMLER:
        a = E.Ayar(70, 40, "{ad}", "{kod}", tur, veri, yer)
        img = E.etiket_resmi(a, VERI)
        assert not img.isNull()
    bos = E.etiket_resmi(E.Ayar(70, 40, "", "", "Yok", "", kenarlik=False), VERI)
    assert siyah_orani(bos) == 0

def test_barkod_icerigi_gercekten_cizilir():
    """Barkodlu etiket, aynı etiketin barkodsuz halinden belirgin biçimde daha koyu olmalı; QR kare, çubuklar dikey şerit."""
    kb = E.etiket_resmi(E.Ayar(60, 40, "", "", "Code 128", "ABC-123", kenarlik=False, barkod_metni=False), VERI)
    ust, alt = kb.copy(0, 0, kb.width(), kb.height() // 2), kb.copy(0, kb.height() // 2, kb.width(), kb.height() // 2)
    assert siyah_orani(ust) == 0 and siyah_orani(alt) > 0.15                # başlık/alt metin boş: mürekkep yalnız alt yarıdaki barkodda
    qr = E.etiket_resmi(E.Ayar(40, 40, "", "", "QR kod", "merhaba", kenarlik=False), VERI)
    assert 0.05 < siyah_orani(qr) < 0.5                                       # QR modülleri çizilmiş, etiketin tamamı boyanmamış

def test_hatalar():
    with pytest.raises(E.EtiketHatasi):
        E.etiket_resmi(E.Ayar(60, 40, barkod_tur="EAN-13", barkod_veri="123"), VERI)
    with pytest.raises(E.EtiketHatasi):
        E.etiket_resmi(E.Ayar(60, 40, barkod_tur="Code 128", barkod_veri="Çay"), VERI)
    with pytest.raises(E.EtiketHatasi):
        E.dogrula(E.Ayar(2, 40))

def test_pdf_ve_csv(tmp_path):
    a = E.Ayar(60, 30)
    kayit = [{"ad": f"Parça {i}", "kod": f"P-{i:04d}"} for i in range(1, 31)]
    y1 = str(tmp_path / "tek.pdf"); assert E.pdf_yaz(y1, a, kayit) == 30
    y2 = str(tmp_path / "a4.pdf"); sayfa = E.pdf_yaz(y2, a, kayit, "A4 üzerinde ızgara")
    assert sayfa == 2                                                       # 3 sütun × 8 satır = 24/sayfa → 30 etiket = 2 sayfa
    for y in (y1, y2):
        assert open(y, "rb").read(5) == b"%PDF-" and os.path.getsize(y) > 2000
    with pytest.raises(E.EtiketHatasi):
        E.pdf_yaz(y1, a, [])
    with pytest.raises(E.EtiketHatasi, match="sığmıyor"):
        E.pdf_yaz(y2, E.Ayar(250, 100), kayit, "A4 üzerinde ızgara")
    c = tmp_path / "l.csv"; c.write_text("ad;kod\nVida M6;VDA-06\n\nSomun M6;SMN-06\n", encoding="utf-8-sig")
    alanlar, satirlar = E.csv_oku(str(c))
    assert alanlar == ["ad", "kod"] and len(satirlar) == 2 and satirlar[1]["kod"] == "SMN-06"
    (tmp_path / "bos.csv").write_text("")
    with pytest.raises(E.EtiketHatasi):
        E.csv_oku(str(tmp_path / "bos.csv"))
