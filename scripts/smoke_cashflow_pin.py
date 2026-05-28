# -*- coding: utf-8 -*-
"""v541 fix #3 — get_cashflow_summary pin dogrulama smoke testi.

Nakit akisi sorularinin (golden 53-58) get_cashflow_summary'ye gittigini ve
balance/overdue/aged/sales-forecast sorularinin cashflow'a KACMADIGINI
/patron/ask (agent) uzerinden uctan uca dogrular.

Kullanim:
    python scripts/smoke_cashflow_pin.py
"""
import sys
import uuid
import requests

URL = "http://localhost:8069"
DB = "odoo19_v1"
LOGIN = "rasim@tez.com"
PASSWORD = "Rasim190724."
OLLAMA = "http://localhost:11434"

GOLDEN = [
    ("Nakit akisimiz ne durumda?", "get_cashflow_summary"),
    ("Onumuzdeki ay para akisi nasil?", "get_cashflow_summary"),
    ("Tahsilat ve odemelerin ozeti", "get_cashflow_summary"),
    ("Net nakit pozisyonumuz?", "get_cashflow_summary"),
    ("Onumuzdeki 30 gunde ne kadar gelecek?", "get_cashflow_summary"),
    ("Onumuzdeki 60 gunde odenecekler", "get_cashflow_summary"),
]
# cashflow'a gitMEmeli
NEG = [
    "Y firmasina ne kadar borcumuz var?",   # supplier_balance
    "Vadesi gecmis alacaklarimiz",          # overdue
    "X firmasinin bakiyesi nedir?",         # customer_balance
    "Gelecek ay satis tahmini ne olur",     # sales forecast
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
    print("\n=== GOLDEN (get_cashflow_summary'ye gitmeli) ===")
    for q, expected in GOLDEN:
        try:
            names = ask(s, q)
        except Exception as e:
            print(f"  [ERR] {q[:45]:45s} | {e}"); continue
        ok = expected in names
        passed += 1 if ok else 0
        print(f"  [{'PASS' if ok else 'FAIL'}] {q[:42]:42s} | tools={names}")

    print("=== NEG (cashflow'a gitMEmeli) ===")
    for q in NEG:
        try:
            names = ask(s, q)
        except Exception as e:
            print(f"  [ERR] {q[:45]:45s} | {e}"); continue
        ok = "get_cashflow_summary" not in names
        passed += 1 if ok else 0
        print(f"  [{'PASS' if ok else 'FAIL'}] {q[:42]:42s} | tools={names}")

    print(f"\n=== {passed}/{total} GECTI ===")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
