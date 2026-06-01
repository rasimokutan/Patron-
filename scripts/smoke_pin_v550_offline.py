# -*- coding: utf-8 -*-
"""v550 pin'lerinin OFFLINE simulasyonu — Odoo restart etmeden pin engine
mantigini cikartip soru -> tool mapping'ini test eder.

patron_agent.py'den sadece _KEYWORD_TOOL_HINTS ve _AUTHORITATIVE_PINS'i
yansitir; engine'i ayni mantik ile yeniden kurar. Boylece "soru hangi
pin'e duser" sorusu hemen yanitlanir.
"""
import re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# ---- patron_agent.py mirror ------------------------------------------------
_AUTHORITATIVE_PINS = {
    "get_low_stock_alert", "get_cashflow_summary", "get_cash_balance",
    "get_accounting_summary", "get_mrp_summary",
    "get_production_pipeline", "get_sales_by_product",
}
_DIGIT_STRIP_RE = re.compile(r"\d+")

_KEYWORD_TOOL_HINTS = [
    ({"karli", "karliligi", "karini", "karina", "karinda", "karindan",
      "karimiz", "karim", "karimi", "karinin",
      "marj", "margin", "profit",
      "kar nedir", "kar miktari", "kar orani", "kar marji",
      "kar rakami", "ne kadar kar", "ne kar ", "kar ne kadar"},
     "get_product_margin"),
    ({"kritik stok", "kritik seviye", "azalan stok", "stok azal",
      "stogu az", "stok az", "azaldi", "azalan",
      "stok bitmek", "stogu bitmek", "tukenmek", "tukenmek uzere",
      "minimum stok", "min stok", "esik alti", "esik altinda",
      "stok uyari", "stok uyarisi", "yeniden siparis",
      "siparis vermemiz gereken", "siparis etmem gereken",
      "siparis vermem gereken", "acilen siparis", "acil siparis",
      "siparis gereken"}, "get_low_stock_alert"),
    ({"vade", "vadesi gecmis", "geciken fatura", "gecikmis"}, "get_overdue_invoices"),
    ({"tedarikci bakiye", "tedarikci borc", "tedarikci cari",
      "tedarikcilere borc", "tedarikcilere odeme", "kime borcumuz",
      "kime borc", "kime borclu", "borcumuz var", "ne kadar borcumuz",
      "borcluyuz", "borclu oldugumuz"}, "get_supplier_balance"),
    ({"musteri bakiye", "musteri cari", "cari bakiye", "cari hesap",
      "musteri borc", "bize borclu", "kim bize borc", "hangi musteri borc",
      "alacagimiz musteri", "musteri alacak", "en cok alacak",
      "tahsil edilecek", "firma bakiye", "firmanin bakiye",
      "bakiyesi nedir", "bakiye nedir"}, "get_customer_balance"),
    ({"toplam gelir", "toplam gelirler", "toplam gider", "toplam giderler",
      "kar zarar", "kar/zarar", "kar-zarar", "p&l", "p ve l",
      "net kar", "donem sonuc", "donemsel sonuc", "muhasebe ozet",
      "gelir gider rapor", "gelir-gider rapor", "mali tablo", "mali ozet"},
     "get_accounting_summary"),
    # v590: kasa/banka BAKIYE — cashflow'tan ONCE (danisman #715/#716)
    ({"kasada", "kasamizda", "kasadaki", "kasa bakiye", "kasa bakiyesi",
      "banka bakiye", "banka bakiyesi", "bankada", "bankadaki",
      "nakit bakiye", "nakit bakiyesi", "nakit mevcud", "mevcut nakit",
      "elimizde ne kadar", "elimizde nakit", "elimizde para",
      "ne kadar paramiz", "ne kadar nakitimiz", "nakitimiz ne kadar",
      "paramiz ne kadar", "ne kadar para var", "ne kadar nakit var",
      "kac para", "kac liramiz", "likit pozisyon"},
     "get_cash_balance"),
    ({"nakit akis", "para akis", "para akisi", "net nakit", "nakit pozisyon",
      "cashflow", "para giris", "para cikis",
      "likidite", "nakit durum", "tahsilat ve odeme", "tahsilat ve odemeler",
      "odemelerin ozeti", "ne kadar gelecek", "gunde gelecek",
      "gunde odenecek", "odenecekler"}, "get_cashflow_summary"),
    ({"uretimde olan", "uretimde hangi", "uretim hatti",
      "devam eden uretim", "acik uretim", "acik mo",
      "suanki uretim", "su anki uretim", "calisan uretim",
      "pipeline", "uretim akisi"}, "get_production_pipeline"),
    ({"uretim durum", "uretim ozet", "uretilen urun",
      "uretilen urunler", "toplam uretim", "kac mo",
      "uretim performans", "uretim raporu",
      "bu ay uretilen", "bugune kadar uretilen",
      "ne uretildi", "uretim sayisi", "uretim adedi"},
     "get_mrp_summary"),
    ({"satan", "urun"},      "get_sales_by_product", "all"),
    ({"satan", "urunu"},     "get_sales_by_product", "all"),
    ({"satan", "urunler"},   "get_sales_by_product", "all"),
    ({"satilan", "urun"},    "get_sales_by_product", "all"),
    ({"satilan", "urunu"},   "get_sales_by_product", "all"),
    ({"satilan", "urunler"}, "get_sales_by_product", "all"),
    ({"populer", "urun"},    "get_sales_by_product", "all"),
    ({"populer", "urunler"}, "get_sales_by_product", "all"),
    ({"performans", "urun"},   "get_sales_by_product", "all"),
    ({"performans", "urunler"}, "get_sales_by_product", "all"),
    ({"gelir getiren", "urun"}, "get_sales_by_product", "all"),
    ({"gelir getiren", "urunler"}, "get_sales_by_product", "all"),
    ({"gelir", "ne urun"},   "get_sales_by_product", "all"),
    ({"hangi urun", "satis"}, "get_sales_by_product", "all"),
    ({"stok", "envanter", "stogu", "stogum", "stogumuz", "stogun"},
     "get_stock_levels"),
    ({"son siparis", "son siparisler", "son alinan"}, "get_recent_orders"),
    ({"alacak", "tahsil"}, "get_aged_receivables"),
]

def pin_for(q):
    q = (q or "").lower()
    q_norm = (q.replace("ş","s").replace("ı","i").replace("ç","c")
               .replace("ğ","g").replace("ü","u").replace("ö","o"))
    q_clean = _DIGIT_STRIP_RE.sub(" ", q_norm)
    q_clean = " ".join(q_clean.split())
    for entry in _KEYWORD_TOOL_HINTS:
        if len(entry) == 3:
            kws, tool, mode = entry
        else:
            kws, tool = entry; mode = "any"
        if mode == "all":
            matched = all(kw in q_clean for kw in kws)
        else:
            matched = any(kw in q_clean for kw in kws)
        if matched:
            return tool
    return None

# ---- Eval'den sınanan 100-soru pin hedefleri ------------------------------
CASES = [
    # ÖNCEDEN FAIL OLAN — v550 ile DÜZELMESİ BEKLENEN:
    ("En çok satan 10 ürünü listele",                "get_sales_by_product"),
    ("En çok satan 5 ürünü grafikle göster",         "get_sales_by_product"),
    ("En çok satan 5 ürün hangileri?",               "get_sales_by_product"),
    ("En iyi performans gösteren ürünler",           "get_sales_by_product"),
    ("Bizi en çok ne ürün gelir ettiriyor?",         "get_sales_by_product"),
    ("Toplam gelirlerimiz",                          "get_accounting_summary"),
    ("Toplam giderlerimiz",                          "get_accounting_summary"),
    ("Üretim durumumuz nasıl?",                      "get_mrp_summary"),
    ("Bu ay üretilen ürünler",                       "get_mrp_summary"),
    ("Üretimde hangi ürünler var?",                  "get_production_pipeline"),
    # NEG kontrol — yanlislikla tetiklenmemeli:
    ("En çok kazandıran 5 müşteri",                  None),  # top_customers (pin yok, LLM)
    ("Top 10 müşteriyi göster",                      None),
    ("Sadık müşterilerimiz hangileri?",              None),
    ("Aylık ciroyu söyler misin?",                   None),  # sales_summary
    ("Satış trendi yukarı mı aşağı mı?",             None),
    # ESKİ pin'ler — bozulmamalı:
    ("Stoğu azalan ürünler",                         "get_low_stock_alert"),
    ("Kritik stokta neler var?",                     "get_low_stock_alert"),
    ("X firmasının bakiyesi nedir?",                 "get_customer_balance"),
    ("Y firmasına ne kadar borcumuz var?",           "get_supplier_balance"),
    ("Nakit akışımız ne durumda?",                   "get_cashflow_summary"),
    ("Önümüzdeki ay para akışı nasıl?",              "get_cashflow_summary"),
    ("Net nakit pozisyonumuz?",                      "get_cashflow_summary"),
    ("Tahsilat ve ödemelerin özeti",                 "get_cashflow_summary"),
    ("Önümüzdeki 30 günde ne kadar gelecek?",        "get_cashflow_summary"),
    # v590: KASA BAKİYE (danışman #715/#716) — cashflow'a DEĞİL cash_balance'a:
    ("kasamızda ne kadar nakit var",                 "get_cash_balance"),
    ("kasada nakitimiz ne kadar",                    "get_cash_balance"),
    ("kasadaki nakit miktarını göster",              "get_cash_balance"),
    ("banka bakiyemiz nedir",                        "get_cash_balance"),
    ("elimizde ne kadar para var",                   "get_cash_balance"),
    ("ne kadar paramız var",                         "get_cash_balance"),
    ("Basic T-Shirt karımız ne durumda?",            "get_product_margin"),
    ("Vadesi geçmiş faturalar",                      "get_overdue_invoices"),
    ("Stoğumuz yeterli mi?",                         "get_stock_levels"),
    ("Son siparişler neler?",                        "get_recent_orders"),
    ("Alacaklarımızı göster",                        "get_aged_receivables"),
]

ok = bad = 0
print(f"{'-'*100}")
print(f"{'SORU':<55} {'BEKLENEN':<28} {'ALINAN':<28} STATUS")
print(f"{'-'*100}")
for q, expected in CASES:
    got = pin_for(q)
    status = "OK" if got == expected else "FAIL"
    if status == "OK": ok += 1
    else: bad += 1
    print(f"{q[:54]:<55} {str(expected)[:27]:<28} {str(got)[:27]:<28} {status}")
print(f"{'-'*100}")
print(f"SONUC: {ok}/{ok+bad} dogru")
