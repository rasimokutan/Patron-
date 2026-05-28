# -*- coding: utf-8 -*-
"""Gercek tool-call dogrulugu analizi.

auto_analyze_eval.py 'tool dogru'yu intent DOMAIN ile olcuyor (cagrilan tool
ile degil). Bu script result.tool_calls[].name'i expected_tool ile dogrudan
karsilastirir — v541 pin fix'lerinin GERCEK etkisini gormek icin.

Kullanim:
    python scripts/analyze_tool_calls.py --in runs/v541_agent_<ts>.jsonl
"""
import argparse
import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", required=True)
    # Sadece bu tool'lara odaklanmak icin opsiyonel filtre
    ap.add_argument("--tools", default=None,
                    help="virgullu expected_tool listesi; sadece bunlari raporla")
    args = ap.parse_args()

    focus = set(args.tools.split(",")) if args.tools else None
    rows = [json.loads(l) for l in Path(args.inp).read_text(encoding="utf-8").splitlines() if l.strip()]

    exact = 0          # cagrilan tool'lardan biri expected ile birebir
    called_other = 0   # tool cagrildi ama expected degil
    no_tool = 0        # hic tool cagrilmadi
    total = 0
    wrong_rows, notool_rows = [], []

    for row in rows:
        expected = (row.get("expected_tool") or "").strip()
        if not expected:
            continue
        if focus and expected not in focus:
            continue
        total += 1
        result = ((row.get("response") or {}).get("body") or {}).get("result") or {}
        names = [(tc.get("name") or "") for tc in (result.get("tool_calls") or [])]
        if expected in names:
            exact += 1
        elif names:
            called_other += 1
            wrong_rows.append((row.get("id"), expected, names, row.get("question")))
        else:
            no_tool += 1
            notool_rows.append((row.get("id"), expected, row.get("question")))

    print(f"=== GERCEK TOOL-CALL DOGRULUGU ({Path(args.inp).name}) ===")
    if focus:
        print(f"Filtre: {sorted(focus)}")
    print(f"Degerlendirilen      : {total}")
    print(f"Birebir dogru tool   : {exact}/{total}")
    print(f"Baska tool cagrildi  : {called_other}/{total}")
    print(f"Hic tool cagrilmadi  : {no_tool}/{total}")

    if wrong_rows:
        print("\n-- Baska tool cagrilan --")
        for _id, exp, names, q in wrong_rows:
            print(f"  [{_id}] exp={exp} got={names} | {q}")
    if notool_rows:
        print("\n-- Hic tool cagrilmayan --")
        for _id, exp, q in notool_rows:
            print(f"  [{_id}] exp={exp} | {q}")


if __name__ == "__main__":
    main()
