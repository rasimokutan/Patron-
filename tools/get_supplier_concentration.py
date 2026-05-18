# -*- coding: utf-8 -*-
# patron.tool.get_supplier_concentration — Top N tedarikçinin toplam alımdaki payı.

from odoo import models, api


class GetSupplierConcentration(models.AbstractModel):
    _name = "patron.tool.get_supplier_concentration"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Tedarikçi Konsantrasyon Riski"

    tool_name = "get_supplier_concentration"
    tool_description = (
        "Top N tedarikçinin toplam satın alma içindeki payını ve kümülatif yüzdesini hesaplar. "
        "KULLANILACAK SORULAR: 'tedarikçi konsantrasyon riski', 'kaynak yoğunlaşma riski', "
        "'top tedarikçi toplam alımın yüzde kaçı', 'tek kaynak riski', "
        "'tedarikçi bağımlılığı'. period: today/week/month/quarter/year. top_n varsayılan 10."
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

        PO = self.env["purchase.order"]
        orders = PO.search([
            ("state", "in", ["purchase", "done"]),
            ("date_order", ">=", start),
            ("date_order", "<=", end + " 23:59:59"),
        ])
        agg = {}
        grand_total = 0.0
        for o in orders:
            pid = o.partner_id.id
            if pid not in agg:
                agg[pid] = {"supplier": o.partner_id.display_name, "spend": 0.0, "count": 0}
            agg[pid]["spend"] += o.amount_total
            agg[pid]["count"] += 1
            grand_total += o.amount_total

        sorted_suppliers = sorted(agg.values(), key=lambda x: x["spend"], reverse=True)
        top = sorted_suppliers[:n]

        rows = []
        cum = 0.0
        for v in top:
            share = (v["spend"] / grand_total * 100.0) if grand_total else 0.0
            cum += share
            rows.append({
                "supplier": v["supplier"],
                "spend": round(v["spend"], 2),
                "order_count": v["count"],
                "share_pct": round(share, 2),
                "cumulative_pct": round(cum, 2),
            })

        top_total = sum(r["spend"] for r in rows)
        top_share = (top_total / grand_total * 100.0) if grand_total else 0.0

        return {
            "period": {"start": start, "end": end, "label": period or "year"},
            "row_count": len(rows),
            "rows": rows,
            "aggregate": {
                "grand_total": round(grand_total, 2),
                "top_n_total": round(top_total, 2),
                "top_n_share_pct": round(top_share, 2),
                "total_supplier_count": len(sorted_suppliers),
            },
            "highlights": {
                "concentration_risk": "yüksek" if top_share >= 80.0 else "orta" if top_share >= 50.0 else "düşük",
            },
            "chart_hint": "bar",
        }
