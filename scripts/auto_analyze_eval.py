"""
Non-interactive eval analizi: label_eval.py'nin auto-detection logic'ini
kullanarak halu ve tool-correctness sayilarini calculate eder.

Kullanim:
    python scripts/auto_analyze_eval.py --in runs/v531_agent_<ts>.jsonl
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

NUM_RE = re.compile(r"\b\d{1,3}(?:[.,]\d{3})*(?:[.,]\d+)?\b|\b\d+(?:[.,]\d+)?\b")


def extract_numbers(text):
    """TR + EN sayi format handling.

    Belirsiz "234,567" iki form da uretilir: 234.567 (US) ve 234567 (TR binlik).
    Boylece magnitude-scaling matcher her iki yorumu da yakalayabilir.
    """
    out = set()
    for m in NUM_RE.findall(text or ""):
        candidates = set()
        # US: virgul binlik, nokta ondalik
        try:
            candidates.add(float(m.replace(",", "")))
        except ValueError:
            pass
        # TR: nokta binlik, virgul ondalik
        try:
            tr = m
            if "," in tr and "." in tr:
                tr = tr.replace(".", "").replace(",", ".")
            elif "," in tr:
                # tek virgul: TR'de hem ondalik (12,5) hem binlik (1,234) olabilir
                # 3+ digit ondalik gorulmez → binlik kabul et
                parts = tr.split(",")
                if len(parts) == 2 and len(parts[1]) == 3:
                    tr = tr.replace(",", "")  # binlik
                else:
                    tr = tr.replace(",", ".")  # ondalik
            candidates.add(float(tr))
        except ValueError:
            pass
        for f in candidates:
            # Cok kucuk intler (1,2,3,4) sira/genel ifade — atla
            if abs(f) < 5 and f == int(f):
                continue
            out.add(f"{f:.2f}")
    return out


def collect_data_numbers(obj):
    out = set()

    def walk(node):
        if isinstance(node, (int, float)) and not isinstance(node, bool):
            if abs(node) >= 5 or node != int(node):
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


def domain_matches_expected(expected_tool, intent):
    if not expected_tool or not intent:
        return None
    domain = (intent.get("domain") or "").lower()
    op = (intent.get("operation") or "").lower()
    expected = (expected_tool or "").lower()
    if domain and domain in expected:
        return True
    if op and op in expected:
        return True
    # Bilinen tool->domain mapping
    tool_domain_map = {
        "sales": "sales", "purchase": "purchase", "stock": "stock",
        "inventory": "stock", "accounting": "accounting",
        "invoice": "accounting", "overdue": "accounting",
        "mrp": "mrp", "production": "mrp",
        "customer": "sales", "supplier": "purchase",
    }
    for kw, dom in tool_domain_map.items():
        if kw in expected and dom == domain:
            return True
    return False


# Fallback template tespiti — bu template'ler kendi sayilarini icerir, halu sayma
FALLBACK_TEMPLATE_MARKERS = (
    "verilerden net bir cevap uretemedim",
    "verilerden net bir cevap üretemedim",
    "lutfen soruyu biraz daha somut sorar misiniz",
    "lütfen soruyu biraz daha somut sorar mısınız",
    "araç çağrısı yapamadım",
    "arac cagrisi yapamadim",
)


def _is_fallback_text(text):
    lc = (text or "").lower()
    return any(m in lc for m in FALLBACK_TEMPLATE_MARKERS)


def _matches_with_scale(text_num_str, data_nums):
    """text_num "5.30" → data_nums icinde "5.30", "5300.00", "5300000.00" var mi?
    Yani modelin yuvarlanmis/milyon-cinsinden yazimi tool data ile eslesir mi?"""
    if text_num_str in data_nums:
        return True
    try:
        tn = float(text_num_str)
    except ValueError:
        return False
    if tn == 0:
        return "0.00" in data_nums
    for ds in data_nums:
        try:
            dn = float(ds)
        except ValueError:
            continue
        if dn == 0:
            continue
        # Yuzde 5 tolerans, magnitude scaling
        for scale in (1, 1_000, 1_000_000, 1_000_000_000):
            target = tn * scale
            if abs(target - dn) / max(abs(dn), 1) < 0.05:
                return True
    return False


def analyze(rows):
    summary = {
        "total": len(rows),
        "http_ok": 0,
        "ok_response": 0,
        "errors": 0,
        "halu_count": 0,
        "halu_examples": [],
        "tool_correct": 0,
        "tool_wrong": 0,
        "tool_unknown": 0,
        "tool_wrong_examples": [],
        "intent_domains": Counter(),
        "expected_vs_got": Counter(),
        "empty_text": 0,
        "elapsed_p50_ms": 0,
        "elapsed_p95_ms": 0,
    }
    elapsed = []
    for row in rows:
        resp = row.get("response") or {}
        body = resp.get("body") or {}
        result = body.get("result") or {}
        text = result.get("text") or ""
        intent = result.get("intent") or {}
        table = result.get("table") or {}
        highlights = result.get("highlights") or []
        elapsed_ms = resp.get("elapsed_ms")
        if elapsed_ms is not None:
            elapsed.append(elapsed_ms)

        if resp.get("http_status") == 200:
            summary["http_ok"] += 1
        if result.get("ok") is not False and result.get("text"):
            summary["ok_response"] += 1
        if body.get("error") or result.get("ok") is False:
            summary["errors"] += 1
        if not text.strip():
            summary["empty_text"] += 1

        # Halu: text'te tool verisinde olmayan sayilar
        # v3: tool_calls + sorgu/intent + soru metni + sik kullanilan limit/N sayilari
        data_nums = (
            collect_data_numbers(table)
            | collect_data_numbers(highlights)
            | collect_data_numbers(result.get("tool_calls") or [])
            | collect_data_numbers(result.get("chart") or {})
            | collect_data_numbers(intent.get("entities") or {})
            | collect_data_numbers(intent.get("time_range") or {})
            | extract_numbers(row.get("question") or "")  # soruda gecen N sayilari
        )
        # Yaygin "ilk 5", "top 10", "son 30 gun" gibi soylem sayilari (sik kullanilanlar)
        data_nums |= {"5.00", "10.00", "20.00", "30.00", "50.00", "100.00", "365.00", "12.00", "7.00", "90.00"}
        text_nums = extract_numbers(text)
        if _is_fallback_text(text):
            # Fallback template kendi sayilarini icerir (5, 30, 50 vb.); halu sayma
            extra = set()
        else:
            extra = {tn for tn in text_nums if not _matches_with_scale(tn, data_nums)}
        if extra:
            summary["halu_count"] += 1
            if len(summary["halu_examples"]) < 10:
                summary["halu_examples"].append({
                    "id": row.get("id"),
                    "question": row.get("question"),
                    "expected_tool": row.get("expected_tool"),
                    "extra_numbers": sorted(extra)[:10],
                    "text_snippet": text[:200],
                })

        # Tool correctness
        match = domain_matches_expected(row.get("expected_tool"), intent)
        if match is True:
            summary["tool_correct"] += 1
        elif match is False:
            summary["tool_wrong"] += 1
            if len(summary["tool_wrong_examples"]) < 10:
                summary["tool_wrong_examples"].append({
                    "id": row.get("id"),
                    "question": row.get("question"),
                    "expected_tool": row.get("expected_tool"),
                    "intent_got": f"{intent.get('domain')}/{intent.get('operation')}",
                    "src": intent.get("source"),
                })
        else:
            summary["tool_unknown"] += 1

        # Distributions
        summary["intent_domains"][intent.get("domain") or "?"] += 1
        summary["expected_vs_got"][
            f"{row.get('expected_tool')} -> {intent.get('domain')}/{intent.get('operation')}"
        ] += 1

    if elapsed:
        elapsed.sort()
        summary["elapsed_p50_ms"] = elapsed[len(elapsed) // 2]
        summary["elapsed_p95_ms"] = elapsed[int(len(elapsed) * 0.95)]
        summary["elapsed_avg_ms"] = int(sum(elapsed) / len(elapsed))

    summary["intent_domains"] = dict(summary["intent_domains"].most_common())
    summary["expected_vs_got"] = dict(summary["expected_vs_got"].most_common(20))
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out", dest="out", default=None)
    args = ap.parse_args()

    p = Path(args.inp)
    rows = []
    with p.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    pass

    summary = analyze(rows)

    out_path = Path(args.out) if args.out else p.with_suffix(".auto_analysis.json")
    out_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )

    print(f"=== EVAL OZET ({p.name}) ===\n")
    print(f"Toplam soru        : {summary['total']}")
    print(f"HTTP 200           : {summary['http_ok']}")
    print(f"OK response (text) : {summary['ok_response']}")
    print(f"Hata               : {summary['errors']}")
    print(f"Bos cevap          : {summary['empty_text']}")
    print(f"P50/P95 latency    : {summary['elapsed_p50_ms']}ms / {summary['elapsed_p95_ms']}ms")
    print(f"Ort. latency       : {summary.get('elapsed_avg_ms', 0)}ms")
    print()
    print(f"Halu (uydurma sayi): {summary['halu_count']} / {summary['total']}")
    print(f"Tool dogru         : {summary['tool_correct']} / {summary['total']}")
    print(f"Tool yanlis        : {summary['tool_wrong']} / {summary['total']}")
    print(f"Tool belirsiz      : {summary['tool_unknown']} / {summary['total']}")
    print()
    print("Intent domain dagilimi:")
    for d, c in summary["intent_domains"].items():
        print(f"  {d:15s} {c:3d}")
    if summary["halu_examples"]:
        print("\nHalu ornekleri (ilk 10):")
        for ex in summary["halu_examples"]:
            print(f"  [{ex['id']}] {ex['question'][:60]}")
            print(f"       uydurma: {ex['extra_numbers'][:5]}")
            print(f"       cevap: {ex['text_snippet'][:120]}")
    if summary["tool_wrong_examples"]:
        print("\nTool yanlis ornekleri (ilk 10):")
        for ex in summary["tool_wrong_examples"]:
            print(f"  [{ex['id']}] expected={ex['expected_tool']} got={ex['intent_got']} (src={ex['src']})")
            print(f"       Q: {ex['question'][:80]}")

    print(f"\nDetay yazildi -> {out_path}")


if __name__ == "__main__":
    main()
