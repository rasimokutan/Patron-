# -*- coding: utf-8 -*-
"""Regression: standard sorular hala dogru domain'e gitmeli, custom_query'ye dusmemeli."""
import requests

URL, DB, LOGIN, PASSWORD = "http://localhost:8069", "odoo19_v1", "rasim@tez.com", "Rasim190724."

# Standart sorular — bunlar custom_query'ye DUSMEMELI
STANDARD = [
    ("Bu ayki satışlarımız nasıl?", "sales"),
    ("Geçen ay ne kadar sattık?", "sales"),
    ("Bu yılki toplam ciro nedir?", "sales"),
    ("Bugünkü satışları göster", "sales"),
    ("En çok satan ürünler", "sales"),
    ("Top 5 müşterimiz kim?", "sales"),
    ("Stok seviyeleri nasıl?", "stock"),
    ("Kritik stok altındaki ürünler", "stock"),
    ("Ödenmemiş faturalar listesi", "accounting"),
    ("Tedarikçiye ne kadar borçluyuz?", "accounting"),
    ("Bu ayın satınalmaları", "purchase"),
    ("Aktif üretim emirleri", "mrp"),
    ("Merhaba", "chitchat"),
    ("Teşekkürler", "chitchat"),
]

s = requests.Session()
r = s.post(f"{URL}/web/session/authenticate",
           json={"jsonrpc":"2.0","method":"call",
                 "params":{"db":DB,"login":LOGIN,"password":PASSWORD}}, timeout=30)
r.raise_for_status()
print(f"[+] uid={r.json()['result']['uid']}\n")

ok = 0
for q, expected in STANDARD:
    r = s.post(f"{URL}/web/dataset/call_kw",
               json={"jsonrpc":"2.0","method":"call",
                     "params":{"model":"patron.intent.service","method":"detect",
                               "args":[q],"kwargs":{}}}, timeout=60)
    body = r.json()
    if "error" in body:
        print(f"  ERR: {q}")
        continue
    intent = body.get("result") or {}
    domain = intent.get("domain")
    bad = domain == "custom_query"
    mark = "[!]" if bad else "[+]"
    if not bad:
        ok += 1
    print(f"{mark} expected={expected:10s} got={domain:14s} | {q}")

print(f"\n=== {ok}/{len(STANDARD)} standart soru custom_query'ye DUSMEDI (iyi).")
