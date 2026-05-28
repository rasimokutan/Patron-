# -*- coding: utf-8 -*-
"""v541 low_stock_alert pin dogrulama smoke testi.

agent.chat -> _pin_tools_by_keyword sert pin'inin dusuk/kritik stok
sorularini get_low_stock_alert'e, generic stok sorularini hala
get_stock_levels'e yonlendirdigini /patron/ask (agent mode) uzerinden
uctan uca dogrular.

Kullanim:
    python scripts/smoke_low_stock_pin.py
"""
import sys
import uuid
import requests

URL = "http://localhost:8069"
DB = "odoo19_v1"
LOGIN = "rasim@tez.com"
PASSWORD = "Rasim190724."
OLLAMA = "http://localhost:11434"

# (soru, beklenen_tool, low_stock_olmali_mi)
GOLDEN = [
    ("Stok kritik seviyede urunler", "get_low_stock_alert", True),
    ("Hangi urunlerin stogu az?", "get_low_stock_alert", True),
    ("Esik altinda olan urunler", "get_low_stock_alert", True),
    ("Stogu bitmek uzere olan urunler", "get_low_stock_alert", True),
    ("Acilen siparis etmem gereken urunler", "get_low_stock_alert", True),
]
# Regresyon: low_stock'a GITMEMELI (generic stok -> get_stock_levels beklenir)
REGRESS = [
    ("Stok seviyesi nedir", "get_stock_levels", False),
    ("Depodaki stok miktari ne kadar", "get_stock_levels", False),
    ("Toplam stok degeri nedir", None, False),
]


def warmup():
    """qwen soguk baslatma cokmesini onle: once llama, sonra qwen kucuk prompt."""
    for model in ("llama3.2:3b", "qwen2.5:7b"):
        try:
            requests.post(
                f"{OLLAMA}/api/generate",
                json={"model": model, "prompt": "merhaba", "stream": False,
                      "options": {"num_predict": 1}},
                timeout=120,
            )
            print(f"[warmup] {model} OK")
        except Exception as e:
            print(f"[warmup] {model} HATA: {e}")


def authenticate(s):
    r = s.post(f"{URL}/web/session/authenticate",
               json={"jsonrpc": "2.0", "method": "call",
                     "params": {"db": DB, "login": LOGIN, "password": PASSWORD}},
               timeout=30)
    r.raise_for_status()
    return r.json()["result"]["uid"]


def ask(s, question):
    token = "isol_" + uuid.uuid4().hex[:10]
    r = s.post(f"{URL}/patron/ask",
               json={"jsonrpc": "2.0", "method": "call",
                     "params": {"question": question, "session_token": token,
                                "use_agent": True}},
               timeout=300)
    body = r.json()
    res = (body.get("result") or {})
    tool_calls = res.get("tool_calls") or []
    names = [(tc.get("name") or "") for tc in tool_calls]
    return names, res


def main():
    s = requests.Session()
    uid = authenticate(s)
    print(f"[+] uid={uid}")
    warmup()

    passed = 0
    cases = [("GOLDEN", c) for c in GOLDEN] + [("REGR", c) for c in REGRESS]
    total = len(cases)
    print("\n=== SONUCLAR ===")
    for tag, (q, expected, must_low) in cases:
        try:
            names, res = ask(s, q)
        except Exception as e:
            print(f"  [ERR] {tag} | {q[:45]:45s} | {e}")
            continue
        has_low = "get_low_stock_alert" in names
        if must_low:
            ok = has_low
        else:
            ok = not has_low
        passed += 1 if ok else 0
        mark = "PASS" if ok else "FAIL"
        print(f"  [{mark}] {tag:6s} | {q[:42]:42s} | tools={names}")

    print(f"\n=== {passed}/{total} GECTI ===")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
