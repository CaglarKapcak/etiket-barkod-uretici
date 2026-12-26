import itertools, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest
from etiketatolye import barkod as B


def test_code128_tablo_yapisal_kurallar():
    """107 desen: 6 öğe (bitişte 7), toplam 11 (bitişte 13) modül, çubuk toplamı çift, boşluk toplamı tek, hepsi farklı."""
    assert len(B._C128) == 107 and len(set(B._C128)) == 107
    for i, d in enumerate(B._C128[:106]):
        w = [int(x) for x in d]
        assert len(w) == 6 and sum(w) == 11 and sum(w[0::2]) % 2 == 0 and sum(w[1::2]) % 2 == 1, i
    assert len(B._C128[106]) == 7 and sum(int(x) for x in B._C128[106]) == 13

def test_code128_saglama_wikipedia_ornegi():
    # Wikipedia: "PJJ123C" (başlangıç A=103): sağlama = 54
    assert B.saglama_hesapla([103, 48, 42, 42, 17, 18, 19, 35]) == 54

def test_code128_yapi():
    k = B.code128_kodlari("Hello")
    assert k[0] == 104 and k[-1] == 106 and k[1:-2] == [ord(c) - 32 for c in "Hello"] and k[-2] == B.saglama_hesapla(k[:-2])
    assert B.code128("Hello").startswith("11010010000") and B.code128("Hello").endswith("1100011101011")   # başlangıç B ve bitiş desenleri
    assert B.code128_kodlari("12345678")[0] == 105                                                    # yalnız rakam → C alt kümesi
    assert B.code128_kodlari("12345678")[1:5] == [12, 34, 56, 78]
    assert len(B.code128("A")) == 3 * 11 + 13                                                   # başlangıç + veri + sağlama + bitiş

def test_code128_bagimsiz_kutuphane_ile_ayni():
    barcode = pytest.importorskip("barcode")
    for v in ["Hello", "12345678", "ABC-123", "PJJ123C", "a1b2c3", "123456789", "AB1234", "0123", "Urun 42 / Raf-7", "x", "00000000000000"]:
        assert B.code128(v) == barcode.Code128(v).build()[0], v

def test_code128_hatalar():
    for kotu in ("", "Çay", "a\tb", "ş"):
        with pytest.raises(B.BarkodHatasi):
            B.code128(kotu)

def test_ean13():
    assert B.ean13_saglama("590123412345") == 7
    assert B.ean13_tam("590123412345") == "5901234123457" and B.ean13_tam("4006381333931") == "4006381333931"
    s = B.ean13("5901234123457")
    assert len(s) == 95 and s.startswith("101") and s.endswith("101") and s[45:50] == "01010"
    with pytest.raises(B.BarkodHatasi):
        B.ean13("4006381333932")                                                    # yanlış sağlama
    for kotu in ("123", "12345678901a", ""):
        with pytest.raises(B.BarkodHatasi):
            B.ean13(kotu)

def test_ean13_bagimsiz_kutuphane_ile_ayni():
    barcode = pytest.importorskip("barcode")
    for v in ["5901234123457", "4006381333931", "9780201379624", "0012345678905"]:
        assert B.ean13(v) == barcode.EAN13(v).build()[0], v

def test_code39():
    s = B.code39("abc-1")
    assert s == B.code39("ABC-1") and s.startswith(B._C39["*"]) and s.endswith(B._C39["*"])
    assert len(s) == 12 * 7 + 6                                                     # 7 simge (başlangıç, 5 veri, bitiş) + 6 boşluk
    for kotu in ("", "a*b", "ç"):
        with pytest.raises(B.BarkodHatasi):
            B.code39(kotu)

def test_code39_bagimsiz_kutuphane_ile_ayni_yapi():
    barcode = pytest.importorskip("barcode")
    def sinif(s):
        r = [len(list(g)) for _, g in itertools.groupby(s)]; m = min(r)
        return "".join("W" if x > m else "n" for x in r)
    for v in ["ABC-123", "HELLO WORLD", "X/+%$.-"]:
        assert sinif(B.code39(v)) == sinif(barcode.Code39(v, add_checksum=False).build()[0])
