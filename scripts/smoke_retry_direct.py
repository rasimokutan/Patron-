# -*- coding: utf-8 -*-
"""query_database tool'unu dogrudan JSON-RPC ile cagirir.

Amac: SQL Retry Loop deploy edildigini ve attempts alaninin donduğünü
dogrulamak. Hem normal hem zorlanmis sorularla test eder.
"""
from __future__ import annotations

import json
import requests

URL = "http://localhost:8069"
DB = "odoo19_v1"
LOGIN = "rasim@tez.com"
PASSWORD = "Rasim190724."

QUERIES = [
    # JSONB tetikleyici — Q2'nin onceki testte 3 retry'da bile basaramadigi soru
    "Subat 2026'da satilan urunler",
    # JSONB + ILIKE
    "Adi 'Basic' geçen urunlerin satislari",
    # Gecersiz tarih ureten provokasyon — Subat 29
    "29 Subat 2026 itibariyle satilan urunler",
    # Karmasik
    "Stokta hic kalmamis ama son 30 günde satilan urunler",
]


def main():
    s = requests.Session()
    # Login
    r = s.post(
        f"{URL}/web/session/authenticate",
        json={"jsonrpc": "2.0", "method": "call",
              "params": {"db": DB, "login": LOGIN, "password": PASSWORD}},
        timeout=30,
    )
    r.raise_for_status()
    auth = r.json()
    if not auth.get("result", {}).get("uid"):
        raise SystemExit(f"Login fail: {auth}")
    print(f"[+] uid={auth['result']['uid']}")

    for i, q in enumerate(QUERIES, 1):
        print(f"\n[Q{i}] {q}")
        r = s.post(
            f"{URL}/web/dataset/call_kw",
            json={
                "jsonrpc": "2.0",
                "method": "call",
                "params": {
                    "model": "patron.tool.registry",
                    "method": "dispatch",
                    "args": ["query_database", {"question": q, "limit": 50}],
                    "kwargs": {},
                },
            },
            timeout=300,
        )
        body = r.json()
        if "error" in body:
            print(f"    JSON-RPC ERROR: {body['error'].get('data', {}).get('message', body['error'])[:200]}")
            continue
        res = body.get("result") or {}
        status = res.get("status")
        data = res.get("data") or {}
        attempts = data.get("attempts")
        print(f"    status={status} latency={res.get('latency_ms')}ms")
        if attempts is None:
            print("    !! attempts alani YOK")
            print(f"    data keys: {list(data.keys())}")
            print(f"    top keys: {list(res.keys())}")
            print(f"    message: {data.get('message')!r}")
            print(f"    error:   {data.get('error')!r}")
            print(f"    top.error: {res.get('error')!r}")
            continue
        print(f"    [OK] attempts mevcut ({len(attempts)} deneme):")
        for a in attempts:
            ok = "OK" if not a.get("error") else f"FAIL ({(a.get('error') or '')[:100]})"
            sql_pv = (a.get("sql") or "").replace("\n", " ")[:120]
            print(f"      #{a.get('attempt')}: {ok}")
            if sql_pv:
                print(f"         sql={sql_pv}")
        if status == "success":
            print(f"    row_count={data.get('row_count')}")
            sql_final = (data.get('sql') or "").replace("\n", " ")[:150]
            print(f"    final_sql={sql_final}")
        else:
            print(f"    error_msg={data.get('message') or res.get('error')}")


if __name__ == "__main__":
    main()
