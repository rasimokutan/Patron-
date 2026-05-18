# -*- coding: utf-8 -*-
# patron.tool.get_category_breakdown — Ürün kategorisine göre satış kırılımı.

from odoo import models, api


class GetCategoryBreakdown(models.AbstractModel):
    _name = "patron.tool.get_category_breakdown"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Kategori Bazlı Satış"

    tool_name = "get_category_breakdown"
    tool_description = (
        "Belirli bir dönemde satışları ürün kategorisine (product.categ_id) göre kırar. "
        "Kategori başına ciro, adet ve toplam içindeki yüzde payı verir. "
        "KULLANILACAK SORULAR: 'kategoriye göre satış', 'hangi kategori en çok satıyor', "
        "'kategori bazlı kırılım', 'kategori dağılımı', 'category breakdown', "
        "'ürün grubu bazında ciro'. period: today/week/month/quarter/year (varsayılan year)."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "period": {"type": "string", "enum": ["today", "week", "month", "quarter", "year"]},
            "start_date": {"type": "string"},
            "end_date": {"type": "string"},
            "limit": {"type": "integer", "default": 20},
        },
        "required": [],
    }

    @api.model
    def run(self, period=None, start_date=None, end_date=None, limit=None):
        start, end = self._resolve_period(period or "year", start_date, end_date)
        row_limit = max(1, min(int(limit or 20), 200))

        SOL = self.env["sale.order.line"]
        lines = SOL.search([
            ("order_id.state", "in", ["sale", "done"]),
            ("order_id.date_order", ">=", start),
            ("order_id.date_order", "<=", end + " 23:59:59"),
        ])

        agg = {}
        grand_total = 0.0
        for l in lines:
            cat = l.product_id.categ_id
            key = cat.id if cat else 0
            if key not in agg:
                agg[key] = {
                    "category": cat.display_name if cat else "Kategorisiz",
                    "revenue": 0.0,
                    "qty": 0.0,
                }
            agg[key]["revenue"] += l.price_subtotal
            agg[key]["qty"] += l.product_uom_qty
            grand_total += l.price_subtotal

        rows = []
        for v in sorted(agg.values(), key=lambda x: x["revenue"], reverse=True)[:row_limit]:
            share = (v["revenue"] / grand_total * 100.0) if grand_total else 0.0
            rows.append({
                "category": v["category"],
                "revenue": round(v["revenue"], 2),
                "qty": round(v["qty"], 2),
                "share_pct": round(share, 2),
            })

        top_cat = rows[0] if rows else None

        return {
            "period": {"start": start, "end": end, "label": period or "year"},
            "row_count": len(rows),
            "rows": rows,
            "aggregate": {
                "grand_total": round(grand_total, 2),
                "category_count": len(agg),
            },
            "highlights": {
                "top_category": top_cat["category"] if top_cat else None,
                "top_share_pct": top_cat["share_pct"] if top_cat else 0.0,
                "interpretation": (
                    f"En büyük kategori: {top_cat['category']} (%{top_cat['share_pct']})."
                    if top_cat else "Bu dönemde satış kaydı yok."
                ),
            },
            "chart_hint": "pie" if 1 < len(rows) <= 8 else "bar" if rows else "none",
        }
