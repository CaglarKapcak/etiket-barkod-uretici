import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import pytest
pytest.importorskip("PySide6")
from PySide6.QtWidgets import QFileDialog, QMessageBox
from etiketatolye.arayuz import AnaPencere, uygulama_olustur


@pytest.fixture
def pencere(monkeypatch):
    uyari = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: uyari.append(a[2])); monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    app = uygulama_olustur(); p = AnaPencere(); p.uyari = uyari; p.show()
    yield p
    p.close(); app.processEvents()


def test_onizleme_ve_hata(pencere):
    assert pencere.onizle() is True and pencere.l_onizleme.pixmap() is not None
    pencere.c_tur.setCurrentText("EAN-13"); pencere.e_veri.setText("123")
    assert pencere.onizle() is False and "EAN-13" in pencere.l_hata.text()
    pencere.e_veri.setText("590123412345"); assert pencere.onizle() is True and pencere.l_hata.text() == ""
    pencere.e_baslik.setText("{olmayan}"); assert pencere.onizle() is False and "olmayan" in pencere.l_hata.text()


def test_csv_ve_pdf(pencere, tmp_path, monkeypatch):
    c = tmp_path / "u.csv"; c.write_text("urun;kod\nBilya;BLY-1\nPim;PIM-2\nSomun;SMN-3\n", encoding="utf-8-sig")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(c), "")); pencere.csv_yukle()
    assert pencere.alanlar == ["urun", "kod"] and pencere.tablo.rowCount() == 3
    pencere.e_baslik.setText("{urun}"); assert pencere.onizle()
    pencere.s_kopya.setValue(2); assert len(pencere.kayitlar()) == 6
    y = str(tmp_path / "e.pdf"); monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (y, ""))
    pencere.pdf("A4 üzerinde ızgara"); assert open(y, "rb").read(5) == b"%PDF-"
    p = str(tmp_path / "e.png"); monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (p, "")); pencere.png(); assert os.path.getsize(p) > 1000


def test_hatali_sablonla_pdf_yazilmaz(pencere, tmp_path, monkeypatch):
    pencere.e_baslik.setText("{yok}")
    y = str(tmp_path / "x.pdf"); monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (y, ""))
    pencere.pdf("Etiket başına bir sayfa")
    assert pencere.uyari and not os.path.exists(y)


def test_sablon_gidis_donus(pencere, tmp_path, monkeypatch):
    pencere.s_gen.setValue(80); pencere.c_tur.setCurrentText("QR kod"); pencere.e_veri.setText("https://x.y/{kod}")
    y = str(tmp_path / "s.json"); monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (y, "")); pencere.sablon_kaydet()
    pencere.s_gen.setValue(30); pencere.c_tur.setCurrentText("Code 39")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (y, "")); pencere.sablon_ac()
    assert pencere.s_gen.value() == 80 and pencere.c_tur.currentText() == "QR kod" and pencere.e_veri.text() == "https://x.y/{kod}"


def test_alan_ekle_ve_satir(pencere, monkeypatch):
    from PySide6.QtWidgets import QInputDialog
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("raf", True)); pencere.alan_ekle()
    assert pencere.alanlar == ["ad", "kod", "raf"] and pencere.tablo.columnCount() == 3
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("raf", True)); pencere.alan_ekle()
    assert pencere.uyari                                                         # aynı alan adı reddedilir
