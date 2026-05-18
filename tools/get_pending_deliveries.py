# -*- coding: utf-8 -*-
# patron.tool.get_pending_deliveries — Onaylı ama henüz tamamlanmamış müşteri sevkiyatları.

from datetime import date

from odoo import models, api


class GetPendingDeliveries(models.AbstractModel):
    _name = "patron.tool.get_pending_deliveries"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Bekleyen Sevkiyatlar"

    tool_name = "get_pending_deliveries"
    tool_description = (
        "Onaylı satış siparişlerinden henüz tamamlanmamış (bekleyen) müşteri sevkiyatlarını listeler. "
        "Stok hareketi açık olan teslimatları ve müşteri kırılımını verir. "
        "KULLANILACAK SORULAR: 'bekleyen sevkiyatlar', 'kargolanmamış siparişler', "
        "'teslim edilmemiş siparişler', 'açık irsaliyeler', 'müşteri sevk bekleyen', "
        "'delivery backlog', 'pending shipments'. "
        "by parametresi: 'list' (her bir picking ayrı satır) veya 'partner' (müşteri kırılımı)."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "by": {"type": "string", "enum": ["list", "partner"], "default": "list"},
            "limit": {"type": "integer", "default": 50},
        },
        "required": [],
    }

    @api.model
    def run(self, by=None, limit=None):
        mode = by if by in ("list", "partner") else "list"
        row_limit = max(1, min(int(limit or 50), 500))

        Picking = self.env["stock.picking"]
        pickings = Picking.search([
            ("picking_type_id.code", "=", "outgoing"),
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
                    "partner": p.partner_id.display_name or "—",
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
                    agg[pid] = {"partner": p.partner_id.display_name or "—", "count": 0, "overdue_count": 0}
                agg[pid]["count"] += 1
                sched = p.scheduled_date.date() if p.scheduled_date else None
                if sched and sched < today:
                    agg[pid]["overdue_count"] += 1
            rows = sorted(
                ({"partner": v["partner"], "pending_count": v["count"], "overdue_count": v["overdue_count"]}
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
                    f"{total_pending} bekleyen sevkiyat, {overdue_total}'i planlanan tarihi geçmiş."
                    if total_pending else
                    "Bekleyen sevkiyat yok — tüm siparişler tamamlanmış."
                ),
            },
            "chart_hint": "bar" if mode == "partner" and rows else "none",
        }
