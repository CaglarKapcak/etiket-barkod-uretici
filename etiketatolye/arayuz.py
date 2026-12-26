"""EtiketAtölye arayüzü: tasarım formu, canlı önizleme, veri tablosu, PNG/PDF çıktısı."""
import json
from dataclasses import asdict
from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout,
                               QGroupBox, QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit, QMainWindow, QMessageBox,
                               QPushButton, QScrollArea, QSizePolicy, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from . import __version__, etiket as E

STIL = """
QWidget { font-size: 13px; }
QPushButton { padding: 6px 12px; }
QPushButton#birincil { background: #334155; color: white; border-radius: 4px; }
QPushButton#birincil:hover { background: #475569; }
QHeaderView::section { background: #1e293b; color: white; padding: 5px; border: 0; font-weight: 600; }
QGroupBox { font-weight: 600; margin-top: 10px; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
"""


def uygulama_olustur():
    app = QApplication.instance()
    if app is None:
        app = QApplication([]); app.setStyle("Fusion"); app.setStyleSheet(STIL)
    return app


def spin(v, alt, ust, ond=1, ek=""):
    s = QDoubleSpinBox(); s.setDecimals(ond); s.setRange(alt, ust); s.setValue(v)
    if ek:
        s.setSuffix(ek)
    return s


class AnaPencere(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"EtiketAtölye — Etiket, Barkod ve QR Üretici  v{__version__}"); self.resize(1350, 800)
        self.alanlar = ["ad", "kod"]
        self._kur()
        self.satir_ekle({"ad": "Rulman 6205 2RS", "kod": "RLM-6205"}); self.satir_ekle({"ad": "Vida M6x20", "kod": "VDA-0620"}); self.satir_ekle({"ad": "Conta Ø30", "kod": "CNT-0030"})
        self.tablo.selectRow(0); self.onizle()

    # ------------------------------------------------------------- arayüz
    def _kur(self):
        self.s_gen, self.s_yuk = spin(60, 5, 400, 1, " mm"), spin(40, 5, 400, 1, " mm")
        self.e_baslik, self.e_alt, self.e_veri = QLineEdit("{ad}"), QLineEdit("{kod}"), QLineEdit("{kod}")
        self.c_tur = QComboBox(); self.c_tur.addItems(E.BARKOD_TURLERI)
        self.c_yer = QComboBox(); self.c_yer.addItems(E.YERLESIMLER)
        self.s_pt = spin(12, 4, 72, 1, " pt")
        self.k_kenar, self.k_metin = QCheckBox("Kenarlık çiz"), QCheckBox("Barkod altında veriyi yaz"); self.k_kenar.setChecked(True); self.k_metin.setChecked(True)
        for w in (self.e_baslik, self.e_alt, self.e_veri):
            w.textChanged.connect(self.onizle)
        for w in (self.s_gen, self.s_yuk, self.s_pt):
            w.valueChanged.connect(self.onizle)
        for w in (self.c_tur, self.c_yer):
            w.currentIndexChanged.connect(self.onizle)
        for w in (self.k_kenar, self.k_metin):
            w.toggled.connect(self.onizle)
        form = QFormLayout()
        form.addRow("Genişlik:", self.s_gen); form.addRow("Yükseklik:", self.s_yuk); form.addRow("Başlık:", self.e_baslik); form.addRow("Alt metin:", self.e_alt)
        form.addRow("Barkod türü:", self.c_tur); form.addRow("Barkod verisi:", self.e_veri); form.addRow("Yerleşim:", self.c_yer); form.addRow("Yazı boyutu:", self.s_pt)
        form.addRow(self.k_kenar); form.addRow(self.k_metin)
        self.l_ipucu = QLabel("Alan adlarını süslü parantezle yazın: {ad}, {kod}. Veri tablosundaki her satır bir etiket olur.")
        self.l_ipucu.setWordWrap(True); self.l_ipucu.setStyleSheet("color:#64748b")
        b_sab_k, b_sab_a = QPushButton("Şablonu kaydet…"), QPushButton("Şablon aç…"); b_sab_k.clicked.connect(self.sablon_kaydet); b_sab_a.clicked.connect(self.sablon_ac)
        sol = QGroupBox("Etiket tasarımı"); sl = QVBoxLayout(sol); sl.addLayout(form); sl.addWidget(self.l_ipucu)
        h = QHBoxLayout(); h.addWidget(b_sab_k); h.addWidget(b_sab_a); sl.addLayout(h); sl.addStretch(); sol.setFixedWidth(380)

        self.l_onizleme = QLabel(); self.l_onizleme.setAlignment(Qt.AlignCenter); self.l_onizleme.setMinimumSize(420, 300)
        self.l_onizleme.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)      # resim boyutu pencereyi/etiketi büyütmesin (yeniden boyutlandırma döngüsü olmasın)
        self.l_onizleme.setStyleSheet("background:#e2e8f0; border-radius:6px")
        self.l_hata = QLabel(""); self.l_hata.setStyleSheet("color:#b3261e; font-weight:600"); self.l_hata.setWordWrap(True)
        orta = QWidget(); ol = QVBoxLayout(orta); ol.addWidget(self.l_onizleme, 1); ol.addWidget(self.l_hata)

        self.tablo = QTableWidget(0, len(self.alanlar)); self.tablo.setHorizontalHeaderLabels(self.alanlar)
        self.tablo.setSelectionBehavior(QAbstractItemView.SelectRows); self.tablo.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tablo.itemChanged.connect(self.onizle); self.tablo.itemSelectionChanged.connect(self.onizle)
        b_ekle, b_sil = QPushButton("Satır ekle"), QPushButton("Satırı sil"); b_ekle.clicked.connect(lambda: self.satir_ekle()); b_sil.clicked.connect(self.satir_sil)
        b_alan = QPushButton("Alan (sütun) ekle…"); b_alan.clicked.connect(self.alan_ekle)
        b_csv = QPushButton("CSV yükle…"); b_csv.clicked.connect(self.csv_yukle)
        self.s_kopya = spin(1, 1, 1000, 0)
        h2 = QHBoxLayout()
        for w in (b_ekle, b_sil, b_alan, b_csv, QLabel("Her etiketten:"), self.s_kopya):
            h2.addWidget(w)
        h2.addStretch()
        b_png = QPushButton("Seçili etiketi PNG kaydet…"); b_png.clicked.connect(self.png)
        b_pdf1 = QPushButton("PDF: etiket başına sayfa…"); b_pdf1.clicked.connect(lambda: self.pdf("Etiket başına bir sayfa"))
        b_pdf2 = QPushButton("PDF: A4 ızgara…"); b_pdf2.setObjectName("birincil"); b_pdf2.clicked.connect(lambda: self.pdf("A4 üzerinde ızgara"))
        h3 = QHBoxLayout()
        for w in (b_png, b_pdf1, b_pdf2):
            h3.addWidget(w)
        h3.addStretch()
        sag = QGroupBox("Etiket verisi"); sg = QVBoxLayout(sag); sg.addLayout(h2); sg.addWidget(self.tablo, 1); sg.addLayout(h3)

        bol = QSplitter(Qt.Horizontal); bol.addWidget(orta); bol.addWidget(sag); bol.setSizes([650, 520])
        merkez = QWidget(); ml = QHBoxLayout(merkez); ml.addWidget(sol); ml.addWidget(bol, 1); self.setCentralWidget(merkez)
        m = self.menuBar().addMenu("&Dosya"); a = QAction("Çıkış", self); a.triggered.connect(self.close); m.addAction(a)

    # --------------------------------------------------------------- ayar/veri
    def ayar(self):
        return E.Ayar(self.s_gen.value(), self.s_yuk.value(), self.e_baslik.text(), self.e_alt.text(), self.c_tur.currentText(), self.e_veri.text(),
                      self.c_yer.currentText(), self.s_pt.value(), self.k_kenar.isChecked(), self.k_metin.isChecked())

    def ayari_yukle(self, a: E.Ayar):
        for w, v in ((self.s_gen, a.genislik_mm), (self.s_yuk, a.yukseklik_mm), (self.s_pt, a.yazi_pt)):
            w.setValue(v)
        for w, v in ((self.e_baslik, a.baslik), (self.e_alt, a.alt_metin), (self.e_veri, a.barkod_veri)):
            w.setText(v)
        self.c_tur.setCurrentText(a.barkod_tur); self.c_yer.setCurrentText(a.yerlesim); self.k_kenar.setChecked(a.kenarlik); self.k_metin.setChecked(a.barkod_metni)

    def kayitlar(self):
        out = []
        for r in range(self.tablo.rowCount()):
            v = {self.alanlar[c]: (self.tablo.item(r, c).text() if self.tablo.item(r, c) else "") for c in range(len(self.alanlar))}
            if any(x.strip() for x in v.values()):
                out += [v] * int(self.s_kopya.value())
        return out

    def satir_ekle(self, veri=None):
        self.tablo.blockSignals(True)
        r = self.tablo.rowCount(); self.tablo.insertRow(r)
        for c, a in enumerate(self.alanlar):
            self.tablo.setItem(r, c, QTableWidgetItem((veri or {}).get(a, "")))
        self.tablo.blockSignals(False); self.onizle()

    def satir_sil(self):
        r = self.tablo.currentRow()
        if r >= 0:
            self.tablo.removeRow(r); self.onizle()

    def alan_ekle(self):
        ad, ok = QInputDialog.getText(self, "Alan ekle", "Alan adı (harf, rakam, alt çizgi):")
        ad = ad.strip()
        if ok and ad:
            if not ad.replace("_", "").isalnum() or ad in self.alanlar:
                return QMessageBox.warning(self, "Uyarı", "Alan adı geçersiz ya da zaten var.")
            self.alanlar.append(ad); self.tablo.insertColumn(self.tablo.columnCount()); self.tablo.setHorizontalHeaderLabels(self.alanlar)

    def veri_ata(self, alanlar, satirlar):
        self.tablo.blockSignals(True)
        self.alanlar = list(alanlar); self.tablo.setRowCount(0); self.tablo.setColumnCount(len(alanlar)); self.tablo.setHorizontalHeaderLabels(self.alanlar)
        self.tablo.blockSignals(False)
        for s in satirlar:
            self.satir_ekle(s)
        if satirlar:
            self.tablo.selectRow(0)

    def csv_yukle(self):
        y, _ = QFileDialog.getOpenFileName(self, "CSV aç", "", "CSV (*.csv)")
        if not y:
            return
        try:
            alanlar, satirlar = E.csv_oku(y)
        except (E.EtiketHatasi, OSError) as e:
            return QMessageBox.warning(self, "Uyarı", str(e))
        self.veri_ata(alanlar, satirlar)
        self.statusBar().showMessage(f"{len(satirlar)} satır yüklendi. Şablonda {{{alanlar[0]}}} gibi alan adlarını kullanın.", 8000)

    # ---------------------------------------------------------------- önizleme
    def onizle(self, *_):
        kayit = self.kayitlar_tek()
        try:
            E.dogrula(self.ayar()); img = E.etiket_resmi(self.ayar(), kayit)
        except E.EtiketHatasi as e:
            self.l_hata.setText(str(e)); return False
        self.l_hata.setText("")
        pm = QPixmap.fromImage(img)
        self.l_onizleme.setPixmap(pm.scaled(self.l_onizleme.width() - 20, self.l_onizleme.height() - 20, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        return True

    def kayitlar_tek(self):
        r = self.tablo.currentRow() if self.tablo.currentRow() >= 0 else 0
        if r >= self.tablo.rowCount():
            return {a: "" for a in self.alanlar}
        return {self.alanlar[c]: (self.tablo.item(r, c).text() if self.tablo.item(r, c) else "") for c in range(len(self.alanlar))}

    def resizeEvent(self, e):
        super().resizeEvent(e); self.onizle()

    # ---------------------------------------------------------------- çıktılar
    def png(self):
        try:
            img = E.etiket_resmi(self.ayar(), self.kayitlar_tek())
        except E.EtiketHatasi as e:
            return QMessageBox.warning(self, "Uyarı", str(e))
        y, _ = QFileDialog.getSaveFileName(self, "PNG kaydet", f"etiket_{datetime.now():%Y%m%d_%H%M%S}.png", "PNG (*.png)")
        if y:
            img.save(y)

    def pdf(self, sayfa):
        k = self.kayitlar()
        try:
            E.dogrula(self.ayar())
            for v in k[:1]:
                E.etiket_resmi(self.ayar(), v)                       # hataları (alan adı, barkod verisi) yazmadan önce yakala
        except E.EtiketHatasi as e:
            return QMessageBox.warning(self, "Uyarı", str(e))
        y, _ = QFileDialog.getSaveFileName(self, "PDF kaydet", f"etiketler_{datetime.now():%Y%m%d_%H%M%S}.pdf", "PDF (*.pdf)")
        if not y:
            return
        try:
            n = E.pdf_yaz(y, self.ayar(), k, sayfa)
        except (E.EtiketHatasi, OSError) as e:
            return QMessageBox.warning(self, "Uyarı", str(e))
        QMessageBox.information(self, "Tamam", f"{len(k)} etiket, {n} sayfa PDF olarak kaydedildi:\n{y}\n\nYazdırırken ölçeği %100 seçin.")

    def sablon_kaydet(self):
        y, _ = QFileDialog.getSaveFileName(self, "Şablon kaydet", "sablon.json", "Şablon (*.json)")
        if y:
            with open(y, "w", encoding="utf-8") as f:
                json.dump(asdict(self.ayar()), f, ensure_ascii=False, indent=2)

    def sablon_ac(self):
        y, _ = QFileDialog.getOpenFileName(self, "Şablon aç", "", "Şablon (*.json)")
        if y:
            try:
                with open(y, encoding="utf-8") as f:
                    self.ayari_yukle(E.Ayar(**json.load(f)))
            except (OSError, ValueError, TypeError) as e:
                QMessageBox.warning(self, "Uyarı", f"Şablon okunamadı: {e}")
