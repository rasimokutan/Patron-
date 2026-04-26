# -*- coding: utf-8 -*-
"""
PATRON! eval JSONL etiketleme yardımcısı.

run_eval.py çıktısındaki her satırı sırayla gösterir; kullanıcıdan
4 etiket toplar:
  - tool_correct      (y/n/?)   beklenen tool ile fiili intent uyuşuyor mu
  - hallucination     (y/n/?)   cevapta tool çıktısında olmayan sayı var mı
  - response_quality  (1-5)     genel cevap kalitesi
  - notes             (free)    serbest yorum

Çıktı: <input>.labeled.jsonl  + .labeled.summary.json
Resume desteklenir (zaten etiketli ID'ler atlanır).

Kullanım:
    python scripts/label_eval.py --in project_docs/eval/runs/auto.jsonl
    python scripts/label_eval.py --in ... --auto-tool   # tool eşleşmesini otomatik
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path


# ---------------------------------------------------------------------------
# Yardımcı: cevap metninden sayıları yakala
# ---------------------------------------------------------------------------
NUM_RE = re.compile(r"\b\d{1,3}(?:[.,]\d{3})*(?:[.,]\d+)?\b|\b\d+(?:[.,]\d+)?\b")


def extract_numbers(text: str) -> set[str]:
    """Metindeki sayıları normalize edilmiş string set olarak döndür."""
    out: set[str] = set()
    for m in NUM_RE.findall(text or ""):
        # 40.000,00 → 40000.00 ; 1,234.5 → 1234.5
        cleaned = m.replace(".", "").replace(",", ".") if m.count(",") == 1 and m.rfind(",") > m.rfind(".") else m.replace(",", "")
        try:
            f = float(cleaned)
            out.add(f"{f:.2f}")
        except ValueError:
            pass
    return out


def collect_data_numbers(obj) -> set[str]:
    """Tool çıktısı (table.rows + highlights + chart) içindeki sayıları topla."""
    out: set[str] = set()

    def walk(node):
        if isinstance(node, (int, float)) and not isinstance(node, bool):
            out.add(f"{float(node):.2f}")
        elif isinstance(node, str):
            for n in extract_numbers(node):
                out.add(n)
        elif isinstance(node, dict):
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(obj)
    return out


def detect_tool_mismatch(expected_tool: str, intent: dict) -> str | None:
    """Basit eşleşme: expected_tool adı intent.domain/operation ile uyuşuyor mu?"""
    if not expected_tool or not intent:
        return None
    domain = (intent.get("domain") or "").lower()
    op = (intent.get("operation") or "").lower()
    expected = expected_tool.lower()
    # Heuristik: tool adında domain veya operation geçiyorsa OK
    if domain and domain in expected:
        return None
    if op and op in expected:
        return None
    return f"intent={domain}/{op} vs expected={expected_tool}"


# ---------------------------------------------------------------------------
# Etiketleme
# ---------------------------------------------------------------------------
def load_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def already_labeled_ids(out_path: Path) -> set[str]:
    if not out_path.exists():
        return set()
    ids = set()
    with out_path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                ids.add(str(json.loads(line).get("id")))
            except json.JSONDecodeError:
                continue
    return ids


def prompt(label: str, valid: set[str] | None = None, default: str | None = None) -> str:
    suffix = f" [{default}]" if default else ""
    while True:
        try:
            ans = input(f"  {label}{suffix}: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            sys.exit(130)
        if not ans and default is not None:
            return default
        if valid is None or ans in valid:
            return ans
        print(f"    geçersiz — beklenen: {sorted(valid)}")


def label_one(row: dict, auto_tool: bool) -> dict:
    body = (row.get("response") or {}).get("body") or {}
    result = body.get("result") or {}
    text = result.get("text") or ""
    intent = result.get("intent") or {}
    table = result.get("table") or {}

    expected_tool = row.get("expected_tool") or ""

    # Otomatik analiz
    data_numbers = collect_data_numbers(table) | collect_data_numbers(result.get("highlights"))
    text_numbers = extract_numbers(text)
    extra_in_text = text_numbers - data_numbers
    tool_mismatch = detect_tool_mismatch(expected_tool, intent)

    print("\n" + "=" * 78)
    print(f"[{row.get('id')}] mod={row.get('mode')}  expected={expected_tool}")
    print(f"  Soru   : {row.get('question')}")
    print(f"  Cevap  : {text[:240]}{'...' if len(text) > 240 else ''}")
    print(f"  Intent : domain={intent.get('domain')}  op={intent.get('operation')}  src={intent.get('source')}")
    if extra_in_text:
        print(f"  ⚠ Uydurma sayı adayı: {sorted(extra_in_text)} (tool çıktısında yok)")
    if tool_mismatch:
        print(f"  ⚠ Tool uyumsuz: {tool_mismatch}")

    # Tool etiketi
    if auto_tool and not tool_mismatch:
        tool_correct = "y"
        print("  tool_correct: y (auto)")
    else:
        tool_correct = prompt("tool_correct (y/n/?)", {"y", "n", "?"}, default="y" if not tool_mismatch else "n")

    # Halüsinasyon
    suggested = "y" if extra_in_text else "n"
    hallucination = prompt("hallucination (y/n/?)", {"y", "n", "?"}, default=suggested)

    # Kalite
    quality = prompt("response_quality (1-5)", {"1", "2", "3", "4", "5"}, default="4")

    notes = prompt("notes (boş geçilebilir)", default="")

    return {
        "id": row.get("id"),
        "mode": row.get("mode"),
        "tool_correct": tool_correct,
        "hallucination": hallucination,
        "response_quality": int(quality),
        "notes": notes,
        "auto_extra_numbers": sorted(extra_in_text),
        "auto_tool_mismatch": tool_mismatch,
    }


# ---------------------------------------------------------------------------
# Özet
# ---------------------------------------------------------------------------
def write_summary(labels: list[dict], path: Path) -> None:
    n = len(labels)
    if n == 0:
        path.write_text(json.dumps({"count": 0}, ensure_ascii=False, indent=2), encoding="utf-8")
        return

    tool = Counter(l["tool_correct"] for l in labels)
    hall = Counter(l["hallucination"] for l in labels)
    qualities = [l["response_quality"] for l in labels if isinstance(l["response_quality"], int)]
    avg_q = sum(qualities) / len(qualities) if qualities else 0.0

    summary = {
        "count": n,
        "tool_correct_rate_pct": round(100 * tool.get("y", 0) / n, 1),
        "hallucination_rate_pct": round(100 * hall.get("y", 0) / n, 1),
        "avg_response_quality": round(avg_q, 2),
        "breakdown": {
            "tool": dict(tool),
            "hallucination": dict(hall),
            "quality_histogram": dict(Counter(qualities)),
        },
    }
    path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--in", dest="inp", required=True, help="run_eval.py JSONL çıktısı")
    p.add_argument("--out", dest="out", default=None, help="<in>.labeled.jsonl varsayılan")
    p.add_argument("--auto-tool", action="store_true", help="Tool uyumsuzluk yoksa otomatik 'y' işaretle")
    p.add_argument("--limit", type=int, default=0, help="Bu seansta en fazla N kayıt etiketle")
    args = p.parse_args()

    in_path = Path(args.inp)
    if not in_path.exists():
        print(f"Hata: {in_path} bulunamadı.", file=sys.stderr)
        return 2

    out_path = Path(args.out) if args.out else in_path.with_suffix(in_path.suffix + ".labeled.jsonl")
    summary_path = out_path.with_suffix(out_path.suffix + ".summary.json")

    rows = load_jsonl(in_path)
    done_ids = already_labeled_ids(out_path)
    pending = [r for r in rows if str(r.get("id")) not in done_ids]

    print(f"Toplam: {len(rows)}  |  Etiketli: {len(done_ids)}  |  Kalan: {len(pending)}")
    if not pending:
        print("Hepsi etiketli.")
        # Yine de özeti yenile
        all_labels = []
        with out_path.open(encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    all_labels.append(json.loads(line))
        write_summary(all_labels, summary_path)
        print(f"Özet güncellendi: {summary_path}")
        return 0

    cap = args.limit if args.limit > 0 else len(pending)
    labeled_now = 0
    with out_path.open("a", encoding="utf-8") as f:
        for row in pending[:cap]:
            try:
                label = label_one(row, args.auto_tool)
            except SystemExit:
                raise
            f.write(json.dumps(label, ensure_ascii=False) + "\n")
            f.flush()
            labeled_now += 1

    # Tüm etiketleri okuyup özet üret
    all_labels = []
    with out_path.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                all_labels.append(json.loads(line))
    write_summary(all_labels, summary_path)

    print("\n" + "=" * 78)
    print(f"Bu seansta etiketlenen: {labeled_now}")
    print(f"Toplam etiketli: {len(all_labels)} / {len(rows)}")
    print(f"Çıktı: {out_path}")
    print(f"Özet : {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
