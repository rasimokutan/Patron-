# -*- coding: utf-8 -*-
# patron.tool.get_inventory_valuation — Anlık stok değeri (qty × standard_price).
# Toplam, kategori veya lokasyon kırılımıyla.

from odoo import models, api


class GetInventoryValuation(models.AbstractModel):
    _name = "patron.tool.get_inventory_valuation"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Stok Değerleme"

    tool_name = "get_inventory_valuation"
    tool_description = (
        "Anlık toplam stok değerini (miktar × maliyet) döndürür; toplam, kategori veya "
        "lokasyon bazında kırılım yapar. "
        "KULLANILACAK SORULAR: 'stok değerimiz ne kadar', 'envanter değeri', "
        "'depodaki malların tutarı', 'kategoriye göre stok değeri', 'lokasyona göre stok'. "
        "by parametresi: 'total' (varsayılan, tek satır), 'category' (kategori), 'location' (depo)."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "by": {
                "type": "string",
                "enum": ["total", "category", "location"],
                "default": "total",
            },
            "limit": {"type": "integer", "default": 20},
        },
        "required": [],
    }

    @api.model
    def run(self, by=None, limit=None):
        mode = by if by in ("total", "category", "location") else "total"
        row_limit = max(1, min(int(limit or 20), 200))

        Quant = self.env["stock.quant"]
        # Sadece dahili lokasyonlar
        quants = Quant.search([("location_id.usage", "=", "internal")])

        if mode == "total":
            total_value = sum(q.quantity * (q.product_id.standard_price or 0.0) for q in quants)
            total_qty = sum(q.quantity for q in quants)
            return {
                "by": "total",
                "row_count": 1,
                "rows": [{
                    "label": "Toplam",
                    "qty": round(total_qty, 2),
                    "value": round(total_value, 2),
                }],
                "aggregate": {"total_value": round(total_value, 2), "total_qty": round(total_qty, 2)},
                "chart_hint": "none",
            }

        # Gruplama
        agg = {}
        for q in quants:
            if mode == "category":
                key = q.product_id.categ_id.id or 0
                label = q.product_id.categ_id.display_name or "Kategorisiz"
            else:  # location
                key = q.location_id.id
                label = q.location_id.display_name
            value = q.quantity * (q.product_id.standard_price or 0.0)
            if key not in agg:
                agg[key] = {"label": label, "qty": 0.0, "value": 0.0}
            agg[key]["qty"] += q.quantity
            agg[key]["value"] += value

        rows = sorted(
            ({"label": v["label"], "qty": round(v["qty"], 2), "value": round(v["value"], 2)}
             for v in agg.values()),
            key=lambda r: r["value"],
            reverse=True,
        )[:row_limit]

        total_value = sum(r["value"] for r in rows)
        total_qty = sum(r["qty"] for r in rows)

        return {
            "by": mode,
            "row_count": len(rows),
            "rows": rows,
            "aggregate": {"total_value": round(total_value, 2), "total_qty": round(total_qty, 2)},
            "chart_hint": "bar" if len(rows) > 1 else "none",
        }
