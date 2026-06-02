# -*- coding: utf-8 -*-
"""P4 kanit: echo (bayat tekrar) guard + tool-mazeret guard.

Danisman #715 seq8/10/12: model stok sorusuna compare_periods cevabini 3 kez
AYNEN tekrar etti (tool cagirmadan). _is_stale_echo bunu yakalar.
4. halu kalibi: tool status=error + LLM mazeret -> all-failed dali artik
mazeret cumlesinde de deterministik fallback'e doner.

Bu script iki guard'in saf mantigini gercek verilerle dogrular.
Calistir:  python custom_addons/patron/scripts/proof_echo_excuse_guard.py
"""
import difflib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


# ---- _is_stale_echo mirror ------------------------------------------------
def is_stale_echo(final_text, prior_texts, threshold=0.92, min_len=80):
    ft = " ".join((final_text or "").lower().split())
    if len(ft) < min_len or not prior_texts:
        return False
    for pc in prior_texts:
        pc = " ".join((pc or "").lower().split())
        if len(pc) < min_len:
            continue
        if difflib.SequenceMatcher(None, ft, pc).ratio() >= threshold:
            return True
    return False


_TOOL_EXCUSE_PHRASES = (
    "erisemedim", "erişemedim", "ulasamadim", "ulaşamadım",
    "cagirmak gerek", "çağırmak gerek", "cagirmam gerek", "çağırmam gerek",
    "tool calistir", "tool çalıştır", "veriye ulasamiyorum", "veriye ulaşamıyorum",
)


def is_excuse(content):
    lc = (content or "").lower()
    return any(p in lc for p in _TOOL_EXCUSE_PHRASES)


# ---- Gercek #715 verisi ---------------------------------------------------
SEQ6 = ("Geçen hafta (2026-05-01 ile 2026-05-31) satışları, bir önceki ayın "
        "ilgili haftasına göre %97.83 oranında azalmıştır. Geçen hafta "
        "5.325.748 TL, son hafta ise 1.025.632 TL satılmıştır.")
SEQ8 = ("Geçen hafta (2026-05-01 ile 2026-05-31) satışları, bir önceki ayın "
        "ilgili haftasına (2026-04-24 ile 2026-04-30) göre %97.83 oranında "
        "artmıştır. Geçen hafta 5.325.748 TL, son hafta ise 1.025.632 TL "
        "satılmıştır. Şu anki stok durumunu kontrol ediyorum.")
SEQ10 = SEQ8   # birebir tekrar
SEQ12 = SEQ8   # birebir tekrar
FRESH = ("Mevcut stok durumu: Penye Kumaş 5.355 adet, Dikiş İpliği 7.454 adet, "
         "Polo Düğmesi 151.867 adet. Stok seviyeleri genel olarak yeterli "
         "görünüyor; kritik eşik altında ürün yok.")

echo_cases = [
    # (final_text, prior_texts, beklenen_echo)
    ("seq10 (seq8 birebir tekrar)", SEQ10, [SEQ6, SEQ8], True),
    ("seq12 (seq8 birebir tekrar)", SEQ12, [SEQ6, SEQ8], True),
    ("FRESH stok cevabi (farkli)", FRESH, [SEQ6, SEQ8], False),
    ("kisa selam tekrari", "Merhaba, nasıl yardımcı olabilirim?",
     ["Merhaba, nasıl yardımcı olabilirim?"], False),  # min_len alti
]

excuse_cases = [
    ("get_sales_summary tool'una erisemedim, lutfen tekrar deneyin", True),
    ("Veriye ulaşamıyorum şu an", True),
    ("Bu tool'u çağırmam gerekiyor ama yapamadım", True),
    ("Mayıs ayı cironuz 500.957 TL oldu", False),
    ("Stok seviyeleri yeterli görünüyor", False),
]

fail = 0
print("=== ECHO GUARD ===")
print(f"{'vaka':<34}{'beklenen':<10}{'alinan':<10}{'durum'}")
print("-" * 64)
for label, ft, prior, exp in echo_cases:
    got = is_stale_echo(ft, prior)
    ok = got == exp
    fail += 0 if ok else 1
    print(f"{label:<34}{str(exp):<10}{str(got):<10}{'OK' if ok else 'HATA'}")

print("\n=== TOOL-MAZERET GUARD (4. kalip) ===")
print(f"{'metin (kisalt)':<48}{'beklenen':<10}{'alinan':<10}{'durum'}")
print("-" * 78)
for text, exp in excuse_cases:
    got = is_excuse(text)
    ok = got == exp
    fail += 0 if ok else 1
    short = (text[:45] + "...") if len(text) > 48 else text
    print(f"{short:<48}{str(exp):<10}{str(got):<10}{'OK' if ok else 'HATA'}")

print("\n" + "-" * 78)
total = len(echo_cases) + len(excuse_cases)
print(f"SONUC: {total - fail}/{total} dogru")
sys.exit(1 if fail else 0)
