# -*- coding: utf-8 -*-
# patron.tool.get_product_margin — Ürün bazlı kâr marjı (gelir - maliyet).
# sale.order.line üzerinden hesaplar; maliyet product.standard_price alanından.

from odoo import models, api


class GetProductMargin(models.AbstractModel):
    _name = "patron.tool.get_product_margin"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Ürün Kâr Marjı"

    tool_name = "get_product_margin"
    tool_description = (
        "Belirli bir dönemde ürün bazlı kâr marjı (gelir, maliyet, kâr, kâr %) döndürür. "
        "KULLANILACAK SORULAR: 'en kârlı ürünler', 'hangi ürün ne kadar kâr getirdi', "
        "'ürün bazında marj', 'kar marjı sıralaması', 'X ürünün karı', 'kar marjı en yüksek/düşük ürün'. "
        "Maliyet, ürünün standard_price (maliyet) alanından alınır; satış fiyatı sale.order.line'dan. "
        "period: today/week/month/quarter/year. operation: 'ranking' (varsayılan) veya 'detail' (tek ürün)."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "period": {
                "type": "string",
                "enum": ["today", "week", "month", "quarter", "year"],
                "description": "Hazır dönem.",
            },
            "start_date": {"type": "string"},
            "end_date": {"type": "string"},
            "product_name": {
                "type": "string",
                "description": "Tek ürün için marj; verilmezse tüm ürünler sıralanır.",
            },
            "limit": {"type": "integer", "default": 20},
        },
        "required": [],
    }

    @api.model
    def run(self, period=None, start_date=None, end_date=None, product_name=None, limit=None):
        start, end = self._resolve_period(period, start_date, end_date)
        row_limit = max(1, min(int(limit or 20), 200))

        SOL = self.env["sale.order.line"]
        domain = [
            ("order_id.state", "in", ["sale", "done"]),
            ("order_id.date_order", ">=", start),
            ("order_id.date_order", "<=", end + " 23:59:59"),
        ]
        if product_name:
            domain.append(("product_id.name", "ilike", product_name))

        lines = SOL.search(domain)
        agg = {}
        for line in lines:
            pid = line.product_id.id
            if pid not in agg:
                agg[pid] = {
                    "product": line.product_id.display_name,
                    "qty": 0.0,
                    "revenue": 0.0,
                    "cost": 0.0,
                }
            agg[pid]["qty"] += line.product_uom_qty
            agg[pid]["revenue"] += line.price_subtotal
            agg[pid]["cost"] += line.product_uom_qty * (line.product_id.standard_price or 0.0)

        rows = []
        rows_missing_cost = 0
        for v in agg.values():
            # Maliyet verisi yoksa (standard_price=0) margin/margin_pct
            # uydurma değil null döndür — LLM'in "%100 kâr" halüsinasyonunu engeller.
            cost_missing = v["cost"] <= 0 and v["revenue"] > 0
            if cost_missing:
                rows_missing_cost += 1
            margin = (v["revenue"] - v["cost"]) if not cost_missing else None
            margin_pct = (
                round((v["revenue"] - v["cost"]) / v["revenue"] * 100.0, 2)
                if v["revenue"] and not cost_missing
                else None
            )
            rows.append({
                "product": v["product"],
                "qty": round(v["qty"], 2),
                "revenue": round(v["revenue"], 2),
                "cost": round(v["cost"], 2),
                "margin": round(margin, 2) if margin is not None else None,
                "margin_pct": margin_pct,
                "cost_missing": cost_missing,
            })
        rows.sort(key=lambda r: (r["margin"] is None, -(r["margin"] or 0)))
        rows = rows[:row_limit]

        total_rev = sum(r["revenue"] for r in rows)
        # Maliyeti eksik ürünleri toplama dahil etme, yoksa avg %100 patlar.
        rows_with_cost = [r for r in rows if not r["cost_missing"]]
        total_cost = sum(r["cost"] for r in rows_with_cost)
        total_rev_with_cost = sum(r["revenue"] for r in rows_with_cost)
        total_margin = (total_rev_with_cost - total_cost) if rows_with_cost else None
        total_pct = (
            round(total_margin / total_rev_with_cost * 100.0, 2)
            if rows_with_cost and total_rev_with_cost
            else None
        )

        warnings = []
        if rows_missing_cost:
            warnings.append(
                f"{rows_missing_cost} ürünün maliyet (standard_price) verisi yok. "
                f"Bu ürünler için kâr ve kâr marjı hesaplanamadı (null). "
                f"Ürün maliyetlerini girmeden gerçek kâr söylenemez; %100 marj söyleme."
            )

        return {
            "period": {"start": start, "end": end, "label": period or "custom"},
            "row_count": len(rows),
            "rows": rows,
            "aggregate": {
                "total_revenue": round(total_rev, 2),
                "total_cost": round(total_cost, 2),
                "total_margin": round(total_margin, 2) if total_margin is not None else None,
                "avg_margin_pct": total_pct,
                "rows_missing_cost": rows_missing_cost,
            },
            "warnings": warnings,
            "chart_hint": "bar" if len(rows) > 1 else "none",
        }
