# -*- coding: utf-8 -*-
# patron.tool.get_revenue_concentration — Top N müşterinin toplam ciroda payı (Pareto).

from odoo import models, api


class GetRevenueConcentration(models.AbstractModel):
    _name = "patron.tool.get_revenue_concentration"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Müşteri Konsantrasyon Riski"

    tool_name = "get_revenue_concentration"
    tool_description = (
        "Top N müşterinin toplam ciro içindeki payını ve kümülatif yüzdesini hesaplar (Pareto). "
        "KULLANILACAK SORULAR: 'müşteri konsantrasyon riski', 'ciro kaç müşteriye bağlı', "
        "'top 5 müşteri toplam cirodan ne kadarını oluşturuyor', '80/20 analizi', "
        "'müşteri yoğunlaşma'. period: today/week/month/quarter/year. top_n: kaç müşteri (varsayılan 10)."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "period": {"type": "string", "enum": ["today", "week", "month", "quarter", "year"]},
            "start_date": {"type": "string"},
            "end_date": {"type": "string"},
            "top_n": {"type": "integer", "default": 10},
        },
        "required": [],
    }

    @api.model
    def run(self, period=None, start_date=None, end_date=None, top_n=None):
        start, end = self._resolve_period(period or "year", start_date, end_date)
        n = max(1, min(int(top_n or 10), 100))

        SO = self.env["sale.order"]
        orders = SO.search([
            ("state", "in", ["sale", "done"]),
            ("date_order", ">=", start),
            ("date_order", "<=", end + " 23:59:59"),
        ])
        agg = {}
        grand_total = 0.0
        for o in orders:
            pid = o.partner_id.id
            if pid not in agg:
                agg[pid] = {"partner": o.partner_id.display_name, "revenue": 0.0, "count": 0}
            agg[pid]["revenue"] += o.amount_total
            agg[pid]["count"] += 1
            grand_total += o.amount_total

        sorted_partners = sorted(agg.values(), key=lambda x: x["revenue"], reverse=True)
        top = sorted_partners[:n]

        rows = []
        cum = 0.0
        for v in top:
            share = (v["revenue"] / grand_total * 100.0) if grand_total else 0.0
            cum += share
            rows.append({
                "partner": v["partner"],
                "revenue": round(v["revenue"], 2),
                "order_count": v["count"],
                "share_pct": round(share, 2),
                "cumulative_pct": round(cum, 2),
            })

        top_total = sum(r["revenue"] for r in rows)
        top_share = (top_total / grand_total * 100.0) if grand_total else 0.0
        partner_count = len(sorted_partners)

        return {
            "period": {"start": start, "end": end, "label": period or "year"},
            "row_count": len(rows),
            "rows": rows,
            "aggregate": {
                "grand_total": round(grand_total, 2),
                "top_n_total": round(top_total, 2),
                "top_n_share_pct": round(top_share, 2),
                "total_partner_count": partner_count,
            },
            "highlights": {
                "concentration_risk": "yüksek" if top_share >= 80.0 else "orta" if top_share >= 50.0 else "düşük",
            },
            "chart_hint": "bar",
        }
