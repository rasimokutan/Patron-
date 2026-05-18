# -*- coding: utf-8 -*-
# patron.tool.compare_periods — İki dönemi karşılaştırır (satış/satın alma/ciro).
# data_service'i iki kez çağırıp delta + yüzde hesaplar.

from datetime import date, timedelta

from odoo import models, api


class ComparePeriods(models.AbstractModel):
    _name = "patron.tool.compare_periods"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — İki Dönem Karşılaştırma"

    tool_name = "compare_periods"
    tool_description = (
        "İki dönemi karşılaştırır (toplam satış, satın alma veya ciro): A dönemi vs B dönemi → "
        "delta + yüzde değişim. KULLANILACAK SORULAR: 'bu ay geçen aya göre satışımız', "
        "'2025 vs 2026 ciro', 'Mart Şubat karşılaştırması', 'son çeyrek ile bir önceki çeyrek', "
        "'geçen seneye göre değişim', 'YoY/MoM karşılaştırma'. "
        "domain: 'sales' (satış), 'purchase' (satın alma), 'accounting' (ciro/fatura). "
        "period_a / period_b: 'today'/'week'/'month'/'quarter'/'year' veya 'prev_month'/'prev_quarter'/'prev_year'. "
        "Veya start/end_date_a + start/end_date_b ile özel aralık."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "domain": {
                "type": "string",
                "enum": ["sales", "purchase", "accounting"],
                "default": "sales",
            },
            "period_a": {
                "type": "string",
                "description": "today/week/month/quarter/year/prev_month/prev_quarter/prev_year",
            },
            "period_b": {"type": "string"},
            "start_date_a": {"type": "string"},
            "end_date_a": {"type": "string"},
            "start_date_b": {"type": "string"},
            "end_date_b": {"type": "string"},
        },
        "required": [],
    }

    @api.model
    def run(self, domain=None, period_a=None, period_b=None,
            start_date_a=None, end_date_a=None, start_date_b=None, end_date_b=None):
        dom = domain if domain in ("sales", "purchase", "accounting") else "sales"

        a_start, a_end = self._resolve_period_with_prev(period_a, start_date_a, end_date_a, default="month")
        b_start, b_end = self._resolve_period_with_prev(period_b, start_date_b, end_date_b, default="prev_month")

        a_total = self._fetch_total(dom, a_start, a_end)
        b_total = self._fetch_total(dom, b_start, b_end)

        delta = a_total - b_total
        delta_pct = (delta / b_total * 100.0) if b_total else 0.0

        rows = [
            {"label": f"Dönem A ({a_start} → {a_end})", "value": round(a_total, 2)},
            {"label": f"Dönem B ({b_start} → {b_end})", "value": round(b_total, 2)},
            {"label": "Fark (A - B)", "value": round(delta, 2)},
        ]

        return {
            "domain": dom,
            "period_a": {"start": a_start, "end": a_end, "total": round(a_total, 2)},
            "period_b": {"start": b_start, "end": b_end, "total": round(b_total, 2)},
            "delta": round(delta, 2),
            "delta_pct": round(delta_pct, 2),
            "row_count": len(rows),
            "rows": rows,
            "aggregate": {
                "a_total": round(a_total, 2),
                "b_total": round(b_total, 2),
                "delta": round(delta, 2),
                "delta_pct": round(delta_pct, 2),
            },
            "chart_hint": "bar",
        }

    @api.model
    def _resolve_period_with_prev(self, period, sd, ed, default):
        """period 'prev_*' destekler; aksi halde base_tool._resolve_period kullanır."""
        today = date.today()
        if period == "prev_month":
            first_this = today.replace(day=1)
            last_prev = first_this - timedelta(days=1)
            first_prev = last_prev.replace(day=1)
            return first_prev.isoformat(), last_prev.isoformat()
        if period == "prev_quarter":
            qm = ((today.month - 1) // 3) * 3 + 1
            first_this_q = today.replace(month=qm, day=1)
            last_prev_q = first_this_q - timedelta(days=1)
            qm_prev = ((last_prev_q.month - 1) // 3) * 3 + 1
            first_prev_q = last_prev_q.replace(month=qm_prev, day=1)
            return first_prev_q.isoformat(), last_prev_q.isoformat()
        if period == "prev_year":
            year = today.year - 1
            return date(year, 1, 1).isoformat(), date(year, 12, 31).isoformat()
        # base helper
        return self._resolve_period(period or default, sd, ed)

    @api.model
    def _fetch_total(self, dom, start, end):
        end_dt = end + " 23:59:59"
        if dom == "sales":
            orders = self.env["sale.order"].search([
                ("state", "in", ["sale", "done"]),
                ("date_order", ">=", start),
                ("date_order", "<=", end_dt),
            ])
            return sum(o.amount_total for o in orders)
        if dom == "purchase":
            orders = self.env["purchase.order"].search([
                ("state", "in", ["purchase", "done"]),
                ("date_order", ">=", start),
                ("date_order", "<=", end_dt),
            ])
            return sum(o.amount_total for o in orders)
        # accounting → onaylanmış müşteri faturaları
        moves = self.env["account.move"].search([
            ("move_type", "=", "out_invoice"),
            ("state", "=", "posted"),
            ("invoice_date", ">=", start),
            ("invoice_date", "<=", end),
        ])
        return sum(m.amount_total for m in moves)
