# -*- coding: utf-8 -*-
# patron.tool.get_purchase_lead_time — Tedarikçi ortalama teslimat süresi.
# purchase.order ve ilgili stock.picking arasından date_done - date_order farkı.

from odoo import models, api


class GetPurchaseLeadTime(models.AbstractModel):
    _name = "patron.tool.get_purchase_lead_time"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Tedarikçi Teslimat Süresi"

    tool_name = "get_purchase_lead_time"
    tool_description = (
        "Tedarikçilerin ortalama teslimat süresini (sipariş → teslim alındı, gün cinsinden) "
        "döndürür. Sıralama hızlıdan yavaşa veya ters. "
        "KULLANILACAK SORULAR: 'hangi tedarikçi en hızlı teslim ediyor', "
        "'tedarikçi teslim süresi', 'lead time', 'X tedarikçi ortalama kaç günde getiriyor', "
        "'en yavaş tedarikçiler'. min_orders: en az kaç PO olan tedarikçi sayılsın (varsayılan 2)."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "min_orders": {"type": "integer", "default": 2},
            "limit": {"type": "integer", "default": 20},
            "order": {"type": "string", "enum": ["fastest", "slowest"], "default": "fastest"},
        },
        "required": [],
    }

    @api.model
    def run(self, min_orders=None, limit=None, order=None):
        min_n = max(1, int(min_orders or 2))
        row_limit = max(1, min(int(limit or 20), 200))
        ord_dir = order if order in ("fastest", "slowest") else "fastest"

        PO = self.env["purchase.order"]
        Picking = self.env["stock.picking"]

        # Tamamlanmış POs
        pos = PO.search([("state", "in", ["purchase", "done"])])
        # Her PO için ilk done picking'i bul (incoming)
        agg = {}
        for po in pos:
            if not po.date_order:
                continue
            pickings = Picking.search([
                ("origin", "=", po.name),
                ("state", "=", "done"),
                ("picking_type_id.code", "=", "incoming"),
            ], order="date_done asc", limit=1)
            if not pickings or not pickings.date_done:
                continue
            delta_days = (pickings.date_done - po.date_order).days
            if delta_days < 0:
                continue
            pid = po.partner_id.id
            if pid not in agg:
                agg[pid] = {"supplier": po.partner_id.display_name, "total_days": 0, "count": 0}
            agg[pid]["total_days"] += delta_days
            agg[pid]["count"] += 1

        rows = []
        for v in agg.values():
            if v["count"] < min_n:
                continue
            avg = v["total_days"] / v["count"]
            rows.append({
                "supplier": v["supplier"],
                "avg_lead_days": round(avg, 1),
                "order_count": v["count"],
            })

        rows.sort(key=lambda r: r["avg_lead_days"], reverse=(ord_dir == "slowest"))
        rows = rows[:row_limit]

        avg_all = sum(r["avg_lead_days"] for r in rows) / len(rows) if rows else 0.0

        return {
            "order": ord_dir,
            "min_orders": min_n,
            "row_count": len(rows),
            "rows": rows,
            "aggregate": {
                "supplier_count": len(rows),
                "avg_lead_days_overall": round(avg_all, 1),
            },
            "chart_hint": "bar" if rows else "none",
            "message": "Yeterli veri yok." if not rows else None,
        }
