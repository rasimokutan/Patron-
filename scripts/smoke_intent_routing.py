# -*- coding: utf-8 -*-
"""patron.intent.service.detect() ile sorulari sinifla.

Onceki eval'de yanlis tool'a giden sorularin yeni pattern'lerle
artik custom_query'ye yonelip yonelmediğini olcer.
"""
import json
import requests

URL = "http://localhost:8069"
DB = "odoo19_v1"
LOGIN = "rasim@tez.com"
PASSWORD = "Rasim190724."

# Onceki eval'de query_database'e gitmesi gerekirken baska tool'a giden 9 soru
PROBLEMATIC = [
    "Trendyol siparişlerinin toplam tutarı 2026 yılında ne kadar?",
    "Sabancı Tekstil müşterisinin ödenmemiş bakiyesi ne kadar",
    "En yüksek 3 müşteri ciroya göre toplam ödedikleri tutar nedir?",
    "Geçen ay 50000 TL üzeri sipariş veren müşteriler kaç tane?",
    "Ödenmemiş faturalardan en yüksek 5'i hangi müşterilere ait?",
    "Polo Düğmesi ve Yaka Etiketi stoklarının toplam değeri",
    "Hangi günlerde en çok sipariş geldi son 30 günde top 5",
    "Ortalama fatura tutarı Şubat-Mayıs arasında nasıl değişti ay ay",
    "En çok satan ürünün toplam üretim miktarı kaç adet",
]


def main():
    s = requests.Session()
    r = s.post(
        f"{URL}/web/session/authenticate",
        json={"jsonrpc": "2.0", "method": "call",
              "params": {"db": DB, "login": LOGIN, "password": PASSWORD}},
        timeout=30,
    )
    r.raise_for_status()
    uid = r.json()["result"]["uid"]
    print(f"[+] uid={uid}\n")

    hits = 0
    for q in PROBLEMATIC:
        r = s.post(
            f"{URL}/web/dataset/call_kw",
            json={
                "jsonrpc": "2.0",
                "method": "call",
                "params": {
                    "model": "patron.intent.service",
                    "method": "detect",
                    "args": [q],
                    "kwargs": {},
                },
            },
            timeout=60,
        )
        body = r.json()
        if "error" in body:
            print(f"  ERR: {body['error']}")
            continue
        intent = body.get("result") or {}
        domain = intent.get("domain")
        op = intent.get("operation")
        mark = "[+]" if domain == "custom_query" else "[-]"
        if domain == "custom_query":
            hits += 1
        print(f"{mark} domain={domain:14s} op={op:10s} | {q[:80]}")

    print(f"\n=== {hits}/{len(PROBLEMATIC)} soru custom_query'ye yonlendirildi.")


if __name__ == "__main__":
    main()
