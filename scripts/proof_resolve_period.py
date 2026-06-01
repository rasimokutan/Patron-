# -*- coding: utf-8 -*-
"""P0 kanit: _resolve_period once/sonra.

base_tool._resolve_period saf bir fonksiyon (yalnizca referans tarihe bagli).
Bu script ESKI ve YENI mantigi yan yana cozer, hocanin test gunune (2026-06-01,
ayin 1'i) ve bir ay-ortasi gune (2026-06-15) sabitleyerek farki gosterir.

Calistir:  python custom_addons/patron/scripts/proof_resolve_period.py
"""
import sys
from datetime import date, timedelta

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


# ---- ESKI mantik (mevcut base_tool.py:99, oldugu gibi kopya) -------------
def resolve_before(today, period=None, start_date=None, end_date=None):
    if period == "today":
        return today.isoformat(), today.isoformat()
    if period == "week":
        monday = today - timedelta(days=today.weekday())
        return monday.isoformat(), today.isoformat()
    if period == "month":
        return today.replace(day=1).isoformat(), today.isoformat()
    if period == "quarter":
        qm = ((today.month - 1) // 3) * 3 + 1
        return today.replace(month=qm, day=1).isoformat(), today.isoformat()
    if period == "year":
        return today.replace(month=1, day=1).isoformat(), today.isoformat()
    if start_date and end_date:
        return start_date, end_date
    return today.replace(day=1).isoformat(), today.isoformat()


# ---- YENI mantik (onerilen fix) -----------------------------------------
def _first_of_month(d):
    return d.replace(day=1)


def resolve_after(today, period=None, start_date=None, end_date=None):
    if period == "today":
        return today.isoformat(), today.isoformat()
    if period == "yesterday":
        y = today - timedelta(days=1)
        return y.isoformat(), y.isoformat()
    if period == "week":
        monday = today - timedelta(days=today.weekday())
        return monday.isoformat(), today.isoformat()
    if period == "prev_week":
        this_monday = today - timedelta(days=today.weekday())
        prev_monday = this_monday - timedelta(days=7)
        prev_sunday = this_monday - timedelta(days=1)
        return prev_monday.isoformat(), prev_sunday.isoformat()
    if period == "month":
        return _first_of_month(today).isoformat(), today.isoformat()
    if period == "prev_month":
        last_prev = _first_of_month(today) - timedelta(days=1)
        return _first_of_month(last_prev).isoformat(), last_prev.isoformat()
    if period == "quarter":
        qm = ((today.month - 1) // 3) * 3 + 1
        return today.replace(month=qm, day=1).isoformat(), today.isoformat()
    if period == "prev_quarter":
        qm = ((today.month - 1) // 3) * 3 + 1
        last_prev_q = today.replace(month=qm, day=1) - timedelta(days=1)
        qm_prev = ((last_prev_q.month - 1) // 3) * 3 + 1
        return last_prev_q.replace(month=qm_prev, day=1).isoformat(), last_prev_q.isoformat()
    if period == "year":
        return today.replace(month=1, day=1).isoformat(), today.isoformat()
    if period == "prev_year":
        y = today.year - 1
        return date(y, 1, 1).isoformat(), date(y, 12, 31).isoformat()
    if start_date and end_date:
        return start_date, end_date
    return _first_of_month(today).isoformat(), today.isoformat()


LABELS = ["today", "yesterday", "week", "prev_week", "month", "prev_month",
          "quarter", "prev_quarter", "year", "prev_year"]


def run_for(ref):
    print(f"\n=== Referans gun: {ref.isoformat()} ({ref.strftime('%A')}) ===")
    print(f"{'period':<14}{'ESKI (before)':<30}{'YENI (after)':<30}{'durum'}")
    print("-" * 88)
    for p in LABELS:
        b = "  ->  ".join(resolve_before(ref, p))
        a = "  ->  ".join(resolve_after(ref, p))
        flag = "OK" if b == a else "DUZELDI"
        print(f"{p:<14}{b:<30}{a:<30}{flag}")


if __name__ == "__main__":
    # Hocanin test gunu (ayin 1'i, Pazartesi) + ay-ortasi kontrol gunu
    run_for(date(2026, 6, 1))
    run_for(date(2026, 6, 15))
