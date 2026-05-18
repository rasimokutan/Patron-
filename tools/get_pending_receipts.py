# -*- coding: utf-8 -*-
# patron.tool.get_pending_receipts — Sipariş edilmiş ama henüz gelmemiş satın almalar.

from datetime import date

from odoo import models, api


class GetPendingReceipts(models.AbstractModel):
    _name = "patron.tool.get_pending_receipts"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Bekleyen Alımlar"

    tool_name = "get_pending_receipts"
    tool_description = (
        "Onaylı satın alma siparişlerinden henüz teslim alınmamış (bekleyen) tedarikçi sevkiyatlarını listeler. "
        "KULLANILACAK SORULAR: 'bekleyen alımlar', 'gelmemiş siparişler', 'teslim alınmayan PO', "
        "'tedarikçiden bekleyen mallar', 'açık alım siparişleri', 'pending receipts', 'incoming shipments'. "
        "by parametresi: 'list' (her picking ayrı satır) veya 'supplier' (tedarikçi kırılımı)."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "by": {"type": "string", "enum": ["list", "supplier"], "default": "list"},
            "limit": {"type": "integer", "default": 50},
        },
        "required": [],
    }

    @api.model
    def run(self, by=None, limit=None):
        mode = by if by in ("list", "supplier") else "list"
        row_limit = max(1, min(int(limit or 50), 500))

        Picking = self.env["stock.picking"]
        pickings = Picking.search([
            ("picking_type_id.code", "=", "incoming"),
            ("state", "in", ["confirmed", "waiting", "assigned"]),
        ], order="scheduled_date asc")

        today = date.today()

        if mode == "list":
            rows = []
            for p in pickings[:row_limit]:
                sched = p.scheduled_date.date() if p.scheduled_date else None
                age = (today - p.create_date.date()).days if p.create_date else 0
                overdue = (today - sched).days if sched and sched < today else 0
                rows.append({
                    "picking": p.name,
                    "supplier": p.partner_id.display_name or "—",
                    "scheduled_date": str(sched) if sched else "",
                    "state": p.state,
                    "age_days": age,
                    "overdue_days": overdue,
                    "origin": p.origin or "",
                })
        else:
            agg = {}
            for p in pickings:
                pid = p.partner_id.id or 0
                if pid not in agg:
                    agg[pid] = {"supplier": p.partner_id.display_name or "—", "count": 0, "overdue_count": 0}
                agg[pid]["count"] += 1
                sched = p.scheduled_date.date() if p.scheduled_date else None
                if sched and sched < today:
                    agg[pid]["overdue_count"] += 1
            rows = sorted(
                ({"supplier": v["supplier"], "pending_count": v["count"], "overdue_count": v["overdue_count"]}
                 for v in agg.values()),
                key=lambda r: r["pending_count"],
                reverse=True,
            )[:row_limit]

        total_pending = len(pickings)
        overdue_total = sum(
            1 for p in pickings if p.scheduled_date and p.scheduled_date.date() < today
        )

        return {
            "by": mode,
            "row_count": len(rows),
            "rows": rows,
            "aggregate": {
                "total_pending": total_pending,
                "total_overdue": overdue_total,
            },
            "highlights": {
                "interpretation": (
                    f"{total_pending} bekleyen alım, {overdue_total}'i planlanan tarihi geçmiş."
                    if total_pending else
                    "Bekleyen alım yok."
                ),
            },
            "chart_hint": "bar" if mode == "supplier" and rows else "none",
        }
