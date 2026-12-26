"""Etiket modeli ve çizimi (QPainter): barkod/QR, metin yerleşimi, PNG ve PDF çıktısı, toplu üretim."""
import csv
import re
from dataclasses import asdict, dataclass, field

import segno
from PySide6.QtCore import QMarginsF, QPointF, QRectF, QSizeF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QImage, QPageLayout, QPageSize, QPainter, QPdfWriter, QPen

from . import barkod

BARKOD_TURLERI = ["Code 128", "EAN-13", "Code 39", "QR kod", "Yok"]
YERLESIMLER = ["Üstte yazı, altta barkod", "Solda barkod/QR, sağda yazı"]
DPI = 300


@dataclass
class Ayar:
    genislik_mm: float = 60.0
    yukseklik_mm: float = 40.0
    baslik: str = "{ad}"
    alt_metin: str = "{kod}"
    barkod_tur: str = "Code 128"
    barkod_veri: str = "{kod}"
    yerlesim: str = YERLESIMLER[0]
    yazi_pt: float = 12.0
    kenarlik: bool = True
    barkod_metni: bool = True


class EtiketHatasi(ValueError):
    pass


def sablon_doldur(sablon: str, veri: dict) -> str:
    """{alan} yer tutucularını değiştirir; veride olmayan alan için EtiketHatasi."""
    def degis(m):
        if m.group(1) not in veri:
            raise EtiketHatasi(f"Veride '{m.group(1)}' alanı yok. Mevcut alanlar: {', '.join(veri) or '—'}")
        return str(veri[m.group(1)])
    return re.sub(r"\{(\w+)\}", degis, sablon)


def mm_px(mm, dpi=DPI):
    return mm / 25.4 * dpi


def _barkod_ciz(p: QPainter, kutu: QRectF, tur, veri, metin_goster, font: QFont):
    """Barkodu kutunun içine, ölçeği tam sayı modüle yuvarlayarak çizer. Hata durumunda EtiketHatasi."""
    if tur == "Yok" or not veri:
        return
    p.save()
    p.setPen(Qt.NoPen); p.setBrush(QColor("black"))
    if tur == "QR kod":
        try:
            m = segno.make(veri, error="m", micro=False).matrix
        except Exception as e:
            raise EtiketHatasi(f"QR üretilemedi: {e}")
        n = len(m) + 8                                   # 4 modül sessiz bölge
        kenar = min(kutu.width(), kutu.height()); mod = max(int(kenar // n), 1)
        boyut = n * mod
        x0, y0 = kutu.x() + (kutu.width() - boyut) / 2, kutu.y() + (kutu.height() - boyut) / 2
        for y, satir in enumerate(m):
            for x, v in enumerate(satir):
                if v:
                    p.drawRect(QRectF(x0 + (x + 4) * mod, y0 + (y + 4) * mod, mod, mod))
    else:
        try:
            desen = barkod.TURLER[tur](veri)
        except barkod.BarkodHatasi as e:
            raise EtiketHatasi(str(e))
        sessiz = 10                                      # modül
        toplam = len(desen) + 2 * sessiz
        mod = max(int(kutu.width() // toplam), 1)
        genislik = toplam * mod
        yazi_h = QFontMetricsF(font).height() if metin_goster else 0
        cubuk_h = max(kutu.height() - yazi_h - 2, 4)
        x0 = kutu.x() + (kutu.width() - genislik) / 2 + sessiz * mod
        i = 0
        while i < len(desen):
            if desen[i] == "1":
                j = i
                while j < len(desen) and desen[j] == "1":
                    j += 1
                p.drawRect(QRectF(x0 + i * mod, kutu.y(), (j - i) * mod, cubuk_h)); i = j
            else:
                i += 1
        if metin_goster:
            p.setFont(font); p.setPen(QColor("black"))
            yazi = barkod.ean13_tam(veri) if tur == "EAN-13" else (veri.upper() if tur == "Code 39" else veri)
            p.drawText(QRectF(kutu.x(), kutu.y() + cubuk_h + 2, kutu.width(), yazi_h), Qt.AlignCenter, yazi)
    p.restore()


def _metin_sigdir(p: QPainter, kutu: QRectF, metin, pt, kalin, hiza=Qt.AlignCenter):
    """Metni kutuya sığacak en büyük (≤ pt) yazı boyutuyla, gerekirse satır kaydırarak çizer."""
    if not metin:
        return
    boyut = pt * DPI / 72
    while boyut > 6:
        f = QFont("Segoe UI"); f.setPixelSize(int(boyut)); f.setBold(kalin)
        r = QFontMetricsF(f).boundingRect(kutu, int(Qt.TextWordWrap | hiza), metin)
        if r.height() <= kutu.height() and r.width() <= kutu.width() + 0.5:
            break
        boyut -= 1
    p.save(); p.setFont(f); p.setPen(QColor("black")); p.drawText(kutu, int(Qt.TextWordWrap | hiza), metin); p.restore()


def etiket_ciz(p: QPainter, alan: QRectF, ayar: Ayar, veri: dict):
    """Tek etiketi verilen piksel alanına çizer (alan = etiketin tamamı)."""
    baslik, alt, bv = (sablon_doldur(s, veri) for s in (ayar.baslik, ayar.alt_metin, ayar.barkod_veri))
    if ayar.kenarlik:
        p.save(); p.setPen(QPen(QColor("black"), max(alan.width() / 300, 1))); p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(alan.adjusted(1, 1, -1, -1), 6, 6); p.restore()
    pay = min(alan.width(), alan.height()) * 0.06
    ic = alan.adjusted(pay, pay, -pay, -pay)
    f = QFont("Segoe UI"); f.setPixelSize(int(ayar.yazi_pt * DPI / 72 * 0.7))
    bar_var = ayar.barkod_tur != "Yok" and bool(bv)
    if ayar.yerlesim == YERLESIMLER[0]:
        bh = ic.height() * ((0.62 if ayar.barkod_tur == "QR kod" else 0.5) if bar_var else 0)
        ust = QRectF(ic.x(), ic.y(), ic.width(), ic.height() - bh)
        bas_h = ust.height() * (0.62 if alt else 1.0)
        _metin_sigdir(p, QRectF(ust.x(), ust.y(), ust.width(), bas_h), baslik, ayar.yazi_pt, True)
        if alt:
            _metin_sigdir(p, QRectF(ust.x(), ust.y() + bas_h, ust.width(), ust.height() - bas_h), alt, ayar.yazi_pt * 0.75, False)
        if bar_var:
            _barkod_ciz(p, QRectF(ic.x(), ic.y() + ic.height() - bh, ic.width(), bh), ayar.barkod_tur, bv, ayar.barkod_metni, f)
    else:
        bw = ic.height() if ayar.barkod_tur == "QR kod" else ic.width() * 0.5
        bw = min(bw, ic.width() * 0.5) if bar_var else 0
        if bar_var:
            _barkod_ciz(p, QRectF(ic.x(), ic.y(), bw, ic.height()), ayar.barkod_tur, bv, ayar.barkod_metni, f)
        sag = QRectF(ic.x() + bw + pay, ic.y(), ic.width() - bw - pay, ic.height())
        bas_h = sag.height() * (0.62 if alt else 1.0)
        _metin_sigdir(p, QRectF(sag.x(), sag.y(), sag.width(), bas_h), baslik, ayar.yazi_pt, True, Qt.AlignLeft | Qt.AlignVCenter)
        if alt:
            _metin_sigdir(p, QRectF(sag.x(), sag.y() + bas_h, sag.width(), sag.height() - bas_h), alt, ayar.yazi_pt * 0.75, False, Qt.AlignLeft | Qt.AlignTop)


def etiket_resmi(ayar: Ayar, veri: dict, dpi=DPI) -> QImage:
    g, y = round(mm_px(ayar.genislik_mm, DPI)), round(mm_px(ayar.yukseklik_mm, DPI))
    img = QImage(g, y, QImage.Format_RGB32); img.fill(QColor("white"))
    p = QPainter(img); p.setRenderHint(QPainter.Antialiasing); p.setRenderHint(QPainter.TextAntialiasing)
    try:
        etiket_ciz(p, QRectF(0, 0, g, y), ayar, veri)
    finally:
        p.end()
    img.setDotsPerMeterX(int(dpi / 0.0254)); img.setDotsPerMeterY(int(dpi / 0.0254))
    return img


def dogrula(ayar: Ayar):
    if not (5 <= ayar.genislik_mm <= 400 and 5 <= ayar.yukseklik_mm <= 400):
        raise EtiketHatasi("Etiket boyutu 5–400 mm arasında olmalı.")
    if ayar.yazi_pt <= 0:
        raise EtiketHatasi("Yazı boyutu 0'dan büyük olmalı.")


def pdf_yaz(yol, ayar: Ayar, kayitlar: list, sayfa="Etiket başına bir sayfa", a4_kenar_mm=8.0, bosluk_mm=2.0):
    """Etiketleri PDF'e yazar. sayfa: 'Etiket başına bir sayfa' (sayfa = etiket boyutu) ya da 'A4 üzerinde ızgara'.
    Döndürür: sayfa sayısı."""
    dogrula(ayar)
    if not kayitlar:
        raise EtiketHatasi("Yazdırılacak etiket yok.")
    w = QPdfWriter(yol); w.setResolution(DPI)
    p = None
    try:
        if sayfa.startswith("Etiket"):
            w.setPageSize(QPageSize(QSizeF(ayar.genislik_mm, ayar.yukseklik_mm), QPageSize.Millimeter)); w.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Millimeter)
            p = QPainter(w); p.setRenderHint(QPainter.Antialiasing)
            for i, v in enumerate(kayitlar):
                if i:
                    w.newPage()
                etiket_ciz(p, QRectF(0, 0, mm_px(ayar.genislik_mm), mm_px(ayar.yukseklik_mm)), ayar, v)
            return len(kayitlar)
        w.setPageSize(QPageSize(QPageSize.A4)); w.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Millimeter)
        sutun = int((210 - 2 * a4_kenar_mm + bosluk_mm) // (ayar.genislik_mm + bosluk_mm)); satir = int((297 - 2 * a4_kenar_mm + bosluk_mm) // (ayar.yukseklik_mm + bosluk_mm))
        if sutun < 1 or satir < 1:
            raise EtiketHatasi("Etiket A4 sayfaya sığmıyor.")
        p = QPainter(w); p.setRenderHint(QPainter.Antialiasing)
        for i, v in enumerate(kayitlar):
            k = i % (sutun * satir)
            if i and k == 0:
                w.newPage()
            x, y = a4_kenar_mm + (k % sutun) * (ayar.genislik_mm + bosluk_mm), a4_kenar_mm + (k // sutun) * (ayar.yukseklik_mm + bosluk_mm)
            etiket_ciz(p, QRectF(mm_px(x), mm_px(y), mm_px(ayar.genislik_mm), mm_px(ayar.yukseklik_mm)), ayar, v)
        return (len(kayitlar) + sutun * satir - 1) // (sutun * satir)
    finally:
        if p is not None:
            p.end()


def csv_oku(yol):
    """CSV'yi sözlük listesine çevirir (başlık satırı alan adlarıdır). Boş satırlar atlanır."""
    with open(yol, newline="", encoding="utf-8-sig") as f:
        ornek = f.read(2048); f.seek(0)
        ayirici = ";" if ornek.count(";") >= ornek.count(",") else ","
        r = csv.DictReader(f, delimiter=ayirici)
        alanlar = [a.strip() for a in (r.fieldnames or [])]
        if not alanlar:
            raise EtiketHatasi("CSV'de başlık satırı yok.")
        r.fieldnames = alanlar
        return alanlar, [{k: (v or "").strip() for k, v in satir.items() if k} for satir in r if any((v or "").strip() for v in satir.values())]
