# -*- coding: utf-8 -*-
"""P1 kanit: pre-tool fabrication guard once/sonra.

ESKI guard (_content_has_placeholder_numbers) sadece 4+ basamakli sayiyi
yakaliyordu; kose-parantez sablon '[Son degeri girin]' (danisman #716) digit
icermedigi icin SIZIYORDU. YENI guard (_content_looks_fabricated) ikisini de
yakalar. Bu script iki dedektoru ayni girdilerde kiyaslar.

Calistir:  python custom_addons/patron/scripts/proof_fabrication_guard.py
"""
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

_DIGIT_RUN_RE = re.compile(r"\b\d[\d.,]{3,}\b")
_BRACKET_PH_RE = re.compile(r"\[[^\]\n]*[A-Za-zÇĞİÖŞÜçğıöşü][^\]\n]*\]")


def old_detector(content):           # _content_has_placeholder_numbers
    return bool(content and _DIGIT_RUN_RE.search(content))


def new_detector(content):           # _content_looks_fabricated
    return bool(content and (_DIGIT_RUN_RE.search(content)
                             or _BRACKET_PH_RE.search(content)))


# (metin, halu_mu) — danisman stres-testinden alinan gercek + kontrol ornekleri
CASES = [
    # --- Yakalanmasi GEREKEN uydurma (danisman #715/#716) ---
    ("Toplam Nakit Girisi: 750.000 TL, Cikisi: 450.000 TL, Net: 300.000 TL", True),
    ("Para Kasasi: [Son degeri girin] - Aksiyonlar: [Toplam deger]", True),
    ("Mevcut stok durumu: - Toplam Stok: 6.000.000 TL", True),
    ("Mayis ayi icin tam bilanco: - Para Kasasi: [Para kaybi veya harcamalar]", True),
    ("Bu hafta 5.325.748 TL satildi", True),
    # --- YakalanmaMAsi gereken mesru no-tool cevaplar (false-positive kontrolu) ---
    ("Merhaba! Size nasil yardimci olabilirim?", False),
    ("Stogumuz su an yeterli gorunuyor.", False),
    ("Bu soruyu yanitlamak icin biraz daha detay verir misiniz?", False),
    ("3 adet urununuz var", False),      # "3" 4-basamak degil -> tetiklenmez
    ("Kaynak [1] numarali belge", False),  # rakam-sadece bracket -> harf yok, tetiklenmez
]


def main():
    print(f"{'metin (kisalt)':<52}{'beklenen':<10}{'ESKI':<8}{'YENI':<8}{'durum'}")
    print("-" * 90)
    new_fail = 0
    fixed = 0
    for text, expected in CASES:
        o = old_detector(text)
        n = new_detector(text)
        if n != expected:
            new_fail += 1
        if o != expected and n == expected:
            fixed += 1
        short = (text[:49] + "...") if len(text) > 52 else text
        flag = "DUZELDI" if (o != expected and n == expected) else ("OK" if n == expected else "HATA")
        print(f"{short:<52}{str(expected):<10}{str(o):<8}{str(n):<8}{flag}")
    print("-" * 90)
    print(f"YENI dedektor: {len(CASES) - new_fail}/{len(CASES)} dogru; "
          f"eskinin kacirdigi {fixed} vaka duzeldi")
    return 0 if new_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
