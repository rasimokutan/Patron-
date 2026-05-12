# -*- coding: utf-8 -*-
"""
PATRON! toplu değerlendirme scripti.

Kullanım:
    python scripts/run_eval.py \
        --url http://localhost:8069 --db odoo19_v1 \
        --login patron --password patron \
        --golden project_docs/eval/golden_set.csv \
        --out project_docs/eval/runs/run_$(date +%Y%m%d_%H%M).jsonl \
        --mode auto

Çıktı JSONL'de her satır bir soru-cevap kaydıdır.  Sonra elle (veya başka
bir scriptle) tool seçimi / cevap doğruluğu etiketlenir.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
import uuid
from pathlib import Path

import requests


def authenticate(session: requests.Session, url: str, db: str, login: str, password: str) -> dict:
    r = session.post(
        f"{url}/web/session/authenticate",
        json={
            "jsonrpc": "2.0",
            "method": "call",
            "params": {"db": db, "login": login, "password": password},
        },
        timeout=30,
    )
    r.raise_for_status()
    data = r.json()
    if data.get("error") or not data.get("result", {}).get("uid"):
        raise SystemExit(f"Kimlik doğrulama başarısız: {data}")
    return data["result"]


def ask(session: requests.Session, url: str, question: str, mode: str, session_token: str, timeout: int) -> dict:
    use_agent = True if mode == "agent" else "auto" if mode == "auto" else False
    payload = {
        "jsonrpc": "2.0",
        "method": "call",
        "params": {
            "question": question,
            "session_token": session_token,
            "use_agent": use_agent,
        },
    }
    t0 = time.time()
    r = session.post(f"{url}/patron/ask", json=payload, timeout=timeout)
    elapsed_ms = int((time.time() - t0) * 1000)
    try:
        body = r.json()
    except Exception:
        body = {"raw": r.text[:500]}
    return {"http_status": r.status_code, "elapsed_ms": elapsed_ms, "body": body}


def summarize(records: list[dict]) -> dict:
    n = len(records)
    ok = sum(1 for r in records if r.get("response", {}).get("body", {}).get("result", {}).get("ok"))
    errors = n - ok
    times = [r["response"]["elapsed_ms"] for r in records if "response" in r]
    times.sort()
    p50 = times[len(times) // 2] if times else 0
    p95 = times[int(len(times) * 0.95)] if times else 0
    return {
        "total": n,
        "successful_responses": ok,
        "failed_responses": errors,
        "elapsed_p50_ms": p50,
        "elapsed_p95_ms": p95,
        "elapsed_max_ms": max(times) if times else 0,
    }


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://localhost:8069")
    p.add_argument("--db", required=True)
    p.add_argument("--login", required=True)
    p.add_argument("--password", required=True)
    p.add_argument("--golden", required=True, help="golden_set.csv yolu")
    p.add_argument("--out", required=True, help="JSONL çıktı dosyası")
    p.add_argument("--mode", choices=["fast", "auto", "agent"], default="auto")
    p.add_argument("--limit", type=int, default=0, help="0 = tüm sorular")
    p.add_argument("--timeout", type=int, default=120)
    p.add_argument("--sleep", type=float, default=0.0, help="Sorular arası saniye")
    p.add_argument("--isolated", action="store_true",
                   help="Her soru için yeni session_token üret (conversation memory kontaminasyonunu önler)")
    args = p.parse_args()

    golden = Path(args.golden)
    if not golden.is_file():
        print(f"Altın küme bulunamadı: {golden}", file=sys.stderr)
        return 2

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    auth = authenticate(session, args.url, args.db, args.login, args.password)
    print(f"Giriş başarılı: uid={auth['uid']} kullanıcı={auth.get('username')}")

    # Default: tüm sorular tek session_token paylaşır (önceki davranış).
    # --isolated: her soru kendi token'ı; agent conversation memory'sini yeniden kullanamaz.
    shared_token = "eval_" + uuid.uuid4().hex[:12]

    records: list[dict] = []
    with golden.open(encoding="utf-8") as fh:
        reader = list(csv.DictReader(fh))
    if args.limit > 0:
        reader = reader[: args.limit]

    print(f"{len(reader)} soru, mod={args.mode}, çıktı={out_path}")

    with out_path.open("w", encoding="utf-8") as out_fh:
        for i, row in enumerate(reader, 1):
            qid = row.get("id") or str(i)
            question = row.get("question", "").strip()
            if not question:
                continue
            token = ("isol_" + uuid.uuid4().hex[:10]) if args.isolated else shared_token
            try:
                resp = ask(session, args.url, question, args.mode, token, args.timeout)
            except Exception as e:
                resp = {"http_status": -1, "elapsed_ms": 0, "body": {"error": str(e)}}

            rec = {
                "id": qid,
                "question": question,
                "expected_intent": row.get("expected_intent"),
                "expected_tool": row.get("expected_tool"),
                "notes": row.get("notes"),
                "mode": args.mode,
                "response": resp,
            }
            records.append(rec)
            out_fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            out_fh.flush()

            ok_flag = bool(resp.get("body", {}).get("result", {}).get("ok"))
            tag = "OK" if ok_flag else "ERR"
            print(f"[{i:3d}/{len(reader)}] {tag} {resp['elapsed_ms']:5d}ms — {question[:60]}")

            if args.sleep:
                time.sleep(args.sleep)

    summary = summarize(records)
    summary_path = out_path.with_suffix(out_path.suffix + ".summary.json")
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n=== Özet ===")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"Detaylar: {out_path}")
    print(f"Özet:     {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
