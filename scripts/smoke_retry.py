# -*- coding: utf-8 -*-
"""SQL Retry Loop hızlı duman testi.

5 query_database tetikleyici soru çağırır; her cevabın tool_calls içinde
attempts dizisini inceler. attempts uzunluğu > 1 olan kayıtlar retry'ın
gerçekten devreye girdiğini gösterir.
"""
from __future__ import annotations

import json
import sys
import time
import uuid

import requests

URL = "http://localhost:8069"
DB = "odoo19_v1"
LOGIN = "rasim@tez.com"
PASSWORD = "Rasim190724."

# Bilinçli olarak query_database fallback'ine düşmesi muhtemel sorular.
# Bunlar standart tool kapsamı dışında kalan, türetilmiş ad-hoc sorular.
QUESTIONS = [
    "Mart 2026'da 5000 TL üzeri sipariş veren ama bu ay hiç sipariş vermeyen müşteriler kimler?",
    "Hangi ürün kategorisinde stok devir hızı en düşük?",
    "Son 60 günde ortalama tahsilat süresi en uzun olan 5 müşterimiz hangileri?",
    "Şubat 2026 ile Nisan 2026 ciroları arasındaki büyüme yüzdesini ürün bazında ver",
    "Hem satış hem satın alma yaptığımız ortaklar var mı, listele",
]


def authenticate(session, url, db, login, password):
    r = session.post(
        f"{url}/web/session/authenticate",
        json={"jsonrpc": "2.0", "method": "call",
              "params": {"db": db, "login": login, "password": password}},
        timeout=30,
    )
    r.raise_for_status()
    data = r.json()
    if data.get("error") or not data.get("result", {}).get("uid"):
        raise SystemExit(f"Login basarisiz: {data}")
    return data["result"]


def ask(session, url, question, token, timeout=180):
    payload = {
        "jsonrpc": "2.0",
        "method": "call",
        "params": {"question": question, "session_token": token, "use_agent": True},
    }
    t0 = time.time()
    r = session.post(f"{url}/patron/ask", json=payload, timeout=timeout)
    elapsed = int((time.time() - t0) * 1000)
    try:
        body = r.json()
    except Exception:
        body = {"raw": r.text[:300]}
    return elapsed, body


def extract_attempts(body):
    """Cevap zarfindan query_database tool_call'unun attempts dizisini cikar."""
    result = (body or {}).get("result") or {}
    tool_calls = result.get("tool_calls") or []
    for tc in tool_calls:
        if tc.get("name") == "query_database":
            res = tc.get("result") or {}
            data = res.get("data") if isinstance(res, dict) else None
            if isinstance(data, dict) and "attempts" in data:
                return data["attempts"], res.get("status"), data.get("sql"), data.get("row_count")
    return None, None, None, None


def main():
    sess = requests.Session()
    print(f"[*] {URL} {DB} {LOGIN}")
    info = authenticate(sess, URL, DB, LOGIN, PASSWORD)
    print(f"[+] Login OK uid={info['uid']}")

    token = uuid.uuid4().hex
    total_retries = 0
    total_success = 0
    used_qdb = 0

    for i, q in enumerate(QUESTIONS, 1):
        print(f"\n[Q{i}] {q}")
        elapsed, body = ask(sess, URL, q, token)
        attempts, status, sql, rows = extract_attempts(body)
        result_top = (body or {}).get("result") or {}
        ok = bool(result_top.get("ok"))
        print(f"    HTTP elapsed={elapsed}ms ok={ok}")
        if attempts is None:
            print("    query_database kullanilmadi (baska tool secildi).")
            continue
        used_qdb += 1
        print(f"    query_database status={status} row_count={rows}")
        print(f"    attempts={len(attempts)}")
        for a in attempts:
            err = a.get("error")
            tag = "OK" if not err else f"FAIL: {err[:80]}"
            sql_short = (a.get("sql") or "").replace("\n", " ")[:90]
            print(f"      #{a['attempt']} {tag}")
            if sql_short:
                print(f"         sql: {sql_short}")
        if status == "success":
            total_success += 1
        if len(attempts) > 1:
            total_retries += 1

    print("\n" + "=" * 60)
    print(f"Toplam soru:               {len(QUESTIONS)}")
    print(f"query_database kullanildi: {used_qdb}")
    print(f"query_database basarili:   {total_success}")
    print(f"Retry tetiklenen:          {total_retries}")
    print("=" * 60)


if __name__ == "__main__":
    main()
