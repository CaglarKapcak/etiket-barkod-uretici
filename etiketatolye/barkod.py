"""Barkod kodlayıcılar (saf Python): Code 128 (B/C otomatik), EAN-13, Code 39.

Her kodlayıcı '1' = çubuk, '0' = boşluk olan bir modül dizgisi döndürür (sessiz bölge hariç).
"""
import re

# ---------------------------------------------------------------- Code 128
# Çubuk/boşluk genişlikleri (çubukla başlar); 0–102 veri, 103–105 başlangıç A/B/C, 106 bitiş.
_C128 = ("212222 222122 222221 121223 121322 131222 122213 122312 132212 221213 221312 231212 112232 122132 122231 113222 "
         "123122 123221 223211 221132 221231 213212 223112 312131 311222 321122 321221 312212 322112 322211 212123 212321 "
         "232121 111323 131123 131321 112313 132113 132311 211313 231113 231311 112133 112331 132131 113123 113321 133121 "
         "313121 211331 231131 213113 213311 213131 311123 311321 331121 312113 312311 332111 314111 221411 431111 111224 "
         "111422 121124 121421 141122 141221 112214 112412 122114 122411 142112 142211 241211 221114 413111 241112 134111 "
         "111242 121142 121241 114212 124112 124211 411212 421112 421211 212141 214121 412121 111143 111341 131141 114113 "
         "114311 411113 411311 113141 114131 311141 411131 211412 211214 211232 2331112").split()
BASLANGIC_B, BASLANGIC_C, DUR, KOD_C, KOD_B = 104, 105, 106, 99, 100


class BarkodHatasi(ValueError):
    pass


def _modul(deger):
    s, cubuk = "", True
    for g in _C128[deger]:
        s += ("1" if cubuk else "0") * int(g); cubuk = not cubuk
    return s


def code128_kodlari(metin):
    """Metni Code 128 değer dizisine çevirir (başlangıç + veri + sağlama + bitiş).
    Yalnızca rakamlardan oluşan uzun kısımlar C alt kümesiyle (iki hane = bir simge) sıkıştırılır."""
    if not metin:
        raise BarkodHatasi("Barkod verisi boş olamaz.")
    for c in metin:
        if not 32 <= ord(c) <= 126:
            raise BarkodHatasi(f"Code 128 yalnızca ASCII (32–126) karakterleri destekler; '{c}' kullanılamaz.")
    kodlar, i, n = [], 0, len(metin)
    # başlangıç alt kümesi
    bas = re.match(r"\d+", metin)
    c_ile_basla = bool(bas) and (len(bas.group()) >= 4 or (len(bas.group()) == n and n >= 2 and n % 2 == 0))
    altkume = "C" if c_ile_basla else "B"
    kodlar.append(BASLANGIC_C if altkume == "C" else BASLANGIC_B)
    while i < n:
        if altkume == "C":
            if i + 1 < n and metin[i:i + 2].isdigit():
                kodlar.append(int(metin[i:i + 2])); i += 2
            else:
                kodlar.append(KOD_B); altkume = "B"
        else:
            kalan = re.match(r"\d+", metin[i:])
            if kalan and len(kalan.group()) >= 4 and (i + len(kalan.group()) == n or len(kalan.group()) >= 6):
                sayi = len(kalan.group()); tek = sayi % 2
                if tek:                                           # çift olmayan rakam sayısında ilk rakamı B ile yaz
                    kodlar.append(ord(metin[i]) - 32); i += 1
                kodlar.append(KOD_C); altkume = "C"
            else:
                kodlar.append(ord(metin[i]) - 32); i += 1
    toplam = kodlar[0] + sum(k * p for p, k in enumerate(kodlar[1:], start=1))
    kodlar.append(toplam % 103)
    kodlar.append(DUR)
    return kodlar


def saglama_hesapla(kodlar):
    return (kodlar[0] + sum(k * p for p, k in enumerate(kodlar[1:], start=1))) % 103


def code128(metin):
    return "".join(_modul(k) for k in code128_kodlari(metin))


# ------------------------------------------------------------------ EAN-13
_L = ["0001101", "0011001", "0010011", "0111101", "0100011", "0110001", "0101111", "0111011", "0110111", "0001011"]
_G = ["0100111", "0110011", "0011011", "0100001", "0011101", "0111001", "0000101", "0010001", "0001001", "0010111"]
_R = ["1110010", "1100110", "1101100", "1000010", "1011100", "1001110", "1010000", "1000100", "1001000", "1110100"]
_ILK = ["LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG", "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL"]


def ean13_saglama(on_iki):
    if not re.fullmatch(r"\d{12}", on_iki):
        raise BarkodHatasi("EAN-13 için 12 haneli sayı gerekir (sağlama hanesi otomatik eklenir).")
    t = sum(int(c) * (3 if i % 2 else 1) for i, c in enumerate(on_iki))
    return (10 - t % 10) % 10


def ean13_tam(veri):
    """12 haneli veriye sağlama hanesi ekler; 13 haneliyse doğrular."""
    veri = veri.strip()
    if re.fullmatch(r"\d{12}", veri):
        return veri + str(ean13_saglama(veri))
    if re.fullmatch(r"\d{13}", veri):
        if int(veri[12]) != ean13_saglama(veri[:12]):
            raise BarkodHatasi(f"EAN-13 sağlama hanesi hatalı (olması gereken {ean13_saglama(veri[:12])}).")
        return veri
    raise BarkodHatasi("EAN-13 için 12 ya da 13 haneli sayı girin.")


def ean13(veri):
    tam = ean13_tam(veri)
    desen = _ILK[int(tam[0])]
    s = "101"
    for i, c in enumerate(tam[1:7]):
        s += (_L if desen[i] == "L" else _G)[int(c)]
    s += "01010"
    for c in tam[7:]:
        s += _R[int(c)]
    return s + "101"


# ---------------------------------------------------------------- Code 39
_C39 = {"0": "101001101101", "1": "110100101011", "2": "101100101011", "3": "110110010101", "4": "101001101011", "5": "110100110101",
        "6": "101100110101", "7": "101001011011", "8": "110100101101", "9": "101100101101", "A": "110101001011", "B": "101101001011",
        "C": "110110100101", "D": "101011001011", "E": "110101100101", "F": "101101100101", "G": "101010011011", "H": "110101001101",
        "I": "101101001101", "J": "101011001101", "K": "110101010011", "L": "101101010011", "M": "110110101001", "N": "101011010011",
        "O": "110101101001", "P": "101101101001", "Q": "101010110011", "R": "110101011001", "S": "101101011001", "T": "101011011001",
        "U": "110010101011", "V": "100110101011", "W": "110011010101", "X": "100101101011", "Y": "110010110101", "Z": "100110110101",
        "-": "100101011011", ".": "110010101101", " ": "100110101101", "$": "100100100101", "/": "100100101001", "+": "100101001001",
        "%": "101001001001", "*": "100101101101"}


def code39(metin):
    m = metin.upper()
    for c in m:
        if c not in _C39 or c == "*":
            raise BarkodHatasi(f"Code 39'da '{c}' karakteri kullanılamaz (0-9, A-Z, - . boşluk $ / + %).")
    if not m:
        raise BarkodHatasi("Barkod verisi boş olamaz.")
    return "0".join(_C39[c] for c in "*" + m + "*")


TURLER = {"Code 128": code128, "EAN-13": ean13, "Code 39": code39}
