# -*- coding: utf-8 -*-
# patron.tool.get_growth_analysis — Period-over-period büyüme: hangi ürün/müşteri en hızlı büyüyor.

from datetime import date, timedelta

from odoo import models, api


class GetGrowthAnalysis(models.AbstractModel):
    _name = "patron.tool.get_growth_analysis"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Büyüme Analizi"

    tool_name = "get_growth_analysis"
    tool_description = (
        "Mevcut dönem ile bir önceki eşit uzunluktaki dönemi karşılaştırarak hangi ürün veya "
        "müşterinin en hızlı büyüdüğünü (veya küçüldüğünü) sıralar. "
        "KULLANILACAK SORULAR: 'en hızlı büyüyen ürünler', 'hangi müşterimiz büyüyor', "
        "'period-over-period büyüme', 'growth analysis', 'satışı düşen ürünler', "
        "'en hızlı küçülen müşteriler'. by: 'product' (varsayılan) veya 'customer'. "
        "period: month/quarter/year (önceki dönemle karşılaştırılır). "
        "direction: 'top_growth' (en çok büyüyen, varsayılan) veya 'top_decline' (en çok düşen)."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "by": {"type": "string", "enum": ["product", "customer"], "default": "product"},
            "period": {"type": "string", "enum": ["month", "quarter", "year"], "default": "month"},
            "direction": {"type": "string", "enum": ["top_growth", "top_decline"], "default": "top_growth"},
            "limit": {"type": "integer", "default": 10},
            "min_revenue": {
                "type": "number",
                "default": 0.0,
                "description": "Bu eşiğin altındaki ürün/müşteri filtrelenir (gürültü engelleme).",
            },
        },
        "required": [],
    }

    @api.model
    def run(self, by=None, period=None, direction=None, limit=None, min_revenue=None):
        mode = by if by in ("product", "customer") else "product"
        per = period if period in ("month", "quarter", "year") else "month"
        dirn = direction if direction in ("top_growth", "top_decline") else "top_growth"
        row_limit = max(1, min(int(limit or 10), 100))
        min_rev = float(min_revenue or 0.0)

        a_start, a_end = self._resolve_period(per)
        b_start, b_end = self._previous_period(per)

        a_agg = self._fetch_grouped(a_start, a_end, mode)
        b_agg = self._fetch_grouped(b_start, b_end, mode)

        keys = set(a_agg) | set(b_agg)
        rows = []
        for k in keys:
            cur = a_agg.get(k, {"label": k, "revenue": 0.0})
            prev = b_agg.get(k, {"label": k, "revenue": 0.0})
            label = cur.get("label") or prev.get("label") or str(k)
            cur_rev = cur["revenue"]
            prev_rev = prev["revenue"]
            if max(cur_rev, prev_rev) < min_rev:
                continue
            delta = cur_rev - prev_rev
            if prev_rev > 0:
                growth_pct = (delta / prev_rev) * 100.0
            else:
                growth_pct = float("inf") if cur_rev > 0 else 0.0
            rows.append({
                ("product" if mode == "product" else "customer"): label,
                "current": round(cur_rev, 2),
                "previous": round(prev_rev, 2),
                "delta": round(delta, 2),
                "growth_pct": (
                    "yeni" if growth_pct == float("inf")
                    else round(growth_pct, 2)
                ),
            })

        # Sıralama
        def _sort_key(r):
            v = r["growth_pct"]
            if v == "yeni":
                return float("inf")
            return v

        rows.sort(key=_sort_key, reverse=(dirn == "top_growth"))
        rows = rows[:row_limit]

        return {
            "by": mode,
            "period": per,
            "direction": dirn,
            "current_range": {"start": a_start, "end": a_end},
            "previous_range": {"start": b_start, "end": b_end},
            "row_count": len(rows),
            "rows": rows,
            "chart_hint": "bar" if rows else "none",
        }

    @api.model
    def _previous_period(self, per):
        today = date.today()
        if per == "month":
            first_this = today.replace(day=1)
            last_prev = first_this - timedelta(days=1)
            first_prev = last_prev.replace(day=1)
            return first_prev.isoformat(), last_prev.isoformat()
        if per == "quarter":
            qm = ((today.month - 1) // 3) * 3 + 1
            first_this = today.replace(month=qm, day=1)
            last_prev = first_this - timedelta(days=1)
            qm_prev = ((last_prev.month - 1) // 3) * 3 + 1
            first_prev = last_prev.replace(month=qm_prev, day=1)
            return first_prev.isoformat(), last_prev.isoformat()
        # year
        prev_year = today.year - 1
        return date(prev_year, 1, 1).isoformat(), date(prev_year, 12, 31).isoformat()

    @api.model
    def _fetch_grouped(self, start, end, mode):
        SO = self.env["sale.order"]
        if mode == "customer":
            orders = SO.search([
                ("state", "in", ["sale", "done"]),
                ("date_order", ">=", start),
                ("date_order", "<=", end + " 23:59:59"),
            ])
            agg = {}
            for o in orders:
                pid = o.partner_id.id
                if pid not in agg:
                    agg[pid] = {"label": o.partner_id.display_name, "revenue": 0.0}
                agg[pid]["revenue"] += o.amount_total
            return agg
        # product
        SOL = self.env["sale.order.line"]
        lines = SOL.search([
            ("order_id.state", "in", ["sale", "done"]),
            ("order_id.date_order", ">=", start),
            ("order_id.date_order", "<=", end + " 23:59:59"),
        ])
        agg = {}
        for l in lines:
            pid = l.product_id.id
            if pid not in agg:
                agg[pid] = {"label": l.product_id.display_name, "revenue": 0.0}
            agg[pid]["revenue"] += l.price_subtotal
        return agg
