# -*- coding: utf-8 -*-
"""v541 fix #2 — customer/supplier balance pin dogrulama smoke testi.

agent.chat -> _pin_tools_by_keyword'in müşteri/tedarikçi bakiye sorularini
dogru dedicated tool'a yonlendirdigini ve custom_query (named-entity)
sorularini query_database'de biraktigini /patron/ask (agent) uzerinden
uctan uca dogrular.

Kullanim:
    python scripts/smoke_balance_pin.py
"""
import sys
import uuid
import requests

URL = "http://localhost:8069"
DB = "odoo19_v1"
LOGIN = "rasim@tez.com"
PASSWORD = "Rasim190724."
OLLAMA = "http://localhost:11434"

BALANCE_TOOLS = {"get_customer_balance", "get_supplier_balance"}

# (soru, beklenen_tool) — beklenen tool tool_calls icinde olmali
GOLDEN = [
    ("X firmasinin bakiyesi nedir?", "get_customer_balance"),
    ("Musteri cari hesap bakiyeleri", "get_customer_balance"),
    ("En cok alacagimiz musteri kim", "get_customer_balance"),
    ("Hangi musteri bize borclu", "get_customer_balance"),
    ("Y firmasina ne kadar borcumuz var?", "get_supplier_balance"),
    ("Tedarikci borclarimiz ne durumda?", "get_supplier_balance"),
    ("Kime ne kadar borcluyuz", "get_supplier_balance"),
]
# Bu sorular HICBIR balance tool'una gitmemeli
NEG = [
    "Sabanci Tekstil musterisinin odenmemis bakiyesi ne kadar",  # custom_query
    "Vadesi gecmis alacaklarimiz",                                # overdue
    "En cok satin alan musteri kim",                              # sales ranking
    "Bu ay tahsilat ne kadar",                                    # accounting genel
]


def warmup():
    for model in ("llama3.2:3b", "qwen2.5:7b"):
        try:
            requests.post(f"{OLLAMA}/api/generate",
                          json={"model": model, "prompt": "merhaba", "stream": False,
                                "options": {"num_predict": 1}}, timeout=120)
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
                                "use_agent": True}}, timeout=300)
    res = (r.json().get("result") or {})
    return [(tc.get("name") or "") for tc in (res.get("tool_calls") or [])]


def main():
    s = requests.Session()
    print(f"[+] uid={authenticate(s)}")
    warmup()

    passed = 0
    total = len(GOLDEN) + len(NEG)
    print("\n=== GOLDEN (beklenen balance tool'una gitmeli) ===")
    for q, expected in GOLDEN:
        try:
            names = ask(s, q)
        except Exception as e:
            print(f"  [ERR] {q[:45]:45s} | {e}"); continue
        ok = expected in names
        passed += 1 if ok else 0
        print(f"  [{'PASS' if ok else 'FAIL'}] {q[:42]:42s} | tools={names}")

    print("=== NEG (hicbir balance tool'una gitMEmeli) ===")
    for q in NEG:
        try:
            names = ask(s, q)
        except Exception as e:
            print(f"  [ERR] {q[:45]:45s} | {e}"); continue
        ok = not (BALANCE_TOOLS & set(names))
        passed += 1 if ok else 0
        print(f"  [{'PASS' if ok else 'FAIL'}] {q[:42]:42s} | tools={names}")

    print(f"\n=== {passed}/{total} GECTI ===")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
