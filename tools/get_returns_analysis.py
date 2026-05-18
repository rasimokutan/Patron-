# -*- coding: utf-8 -*-
# patron.tool.get_returns_analysis — Müşteri iadeleri (return picking) analizi.
# stock.picking üzerinden, iade tipinde olanlar (origin source -> customer return).

from odoo import models, api


class GetReturnsAnalysis(models.AbstractModel):
    _name = "patron.tool.get_returns_analysis"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — İade Analizi"

    tool_name = "get_returns_analysis"
    tool_description = (
        "Müşteri iadelerini ürün veya müşteri kırılımıyla listeler. "
        "İade adedi ve toplam iade edilen miktar verilir. "
        "KULLANILACAK SORULAR: 'en çok iade alınan ürünler', 'iade analizi', "
        "'hangi müşteri en çok iade ediyor', 'returns', 'iade oranı yüksek ürünler', "
        "'müşteri iadeleri'. period: today/week/month/quarter/year. "
        "by: 'product' (ürün kırılımı, varsayılan) veya 'partner' (müşteri kırılımı)."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "period": {"type": "string", "enum": ["today", "week", "month", "quarter", "year"]},
            "start_date": {"type": "string"},
            "end_date": {"type": "string"},
            "by": {"type": "string", "enum": ["product", "partner"], "default": "product"},
            "limit": {"type": "integer", "default": 20},
        },
        "required": [],
    }

    @api.model
    def run(self, period=None, start_date=None, end_date=None, by=None, limit=None):
        start, end = self._resolve_period(period or "year", start_date, end_date)
        mode = by if by in ("product", "partner") else "product"
        row_limit = max(1, min(int(limit or 20), 200))

        # İade picking'leri: incoming tipi ama destination customer (return delivery)
        # Odoo'da iade için: stock.picking with picking_type_id.code='incoming' AND
        # location_id.usage='customer' (müşteriden gelen iade)
        Picking = self.env["stock.picking"]
        returns = Picking.search([
            ("state", "=", "done"),
            ("location_id.usage", "=", "customer"),
            ("picking_type_id.code", "=", "incoming"),
            ("date_done", ">=", start),
            ("date_done", "<=", end + " 23:59:59"),
        ])

        agg = {}
        total_returns = 0
        total_qty = 0.0

        for r in returns:
            total_returns += 1
            for move in r.move_ids:
                qty = move.product_uom_qty or 0.0
                total_qty += qty
                if mode == "product":
                    key = move.product_id.id
                    label = move.product_id.display_name
                else:
                    key = r.partner_id.id or 0
                    label = r.partner_id.display_name or "—"
                if key not in agg:
                    agg[key] = {"label": label, "qty": 0.0, "count": 0}
                agg[key]["qty"] += qty
                agg[key]["count"] += 1

        rows = sorted(
            ({
                ("product" if mode == "product" else "partner"): v["label"],
                "return_qty": round(v["qty"], 2),
                "return_count": v["count"],
            } for v in agg.values()),
            key=lambda r: r["return_qty"],
            reverse=True,
        )[:row_limit]

        return {
            "period": {"start": start, "end": end, "label": period or "year"},
            "by": mode,
            "row_count": len(rows),
            "rows": rows,
            "aggregate": {
                "total_returns": total_returns,
                "total_qty_returned": round(total_qty, 2),
                "unique_items": len(agg),
            },
            "highlights": {
                "interpretation": (
                    f"{total_returns} iade işlemi, toplam {round(total_qty, 2)} birim iade."
                    if total_returns else
                    "Belirtilen dönemde müşteri iadesi yok."
                ),
            },
            "chart_hint": "bar" if rows else "none",
        }
