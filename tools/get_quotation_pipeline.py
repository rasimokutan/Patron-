# -*- coding: utf-8 -*-
# patron.tool.get_quotation_pipeline — Açık tekliflerin (draft + sent) toplam tutarı,
# adedi ve yaşı; teklif boru hattı durumu.

from datetime import date

from odoo import models, api


class GetQuotationPipeline(models.AbstractModel):
    _name = "patron.tool.get_quotation_pipeline"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Teklif Boru Hattı"

    tool_name = "get_quotation_pipeline"
    tool_description = (
        "Açık tekliflerin (draft, sent durumundaki sale.order) toplam tutarını, adedini ve "
        "yaşını döndürür. KULLANILACAK SORULAR: 'açık teklifler', 'teklif boru hattı', "
        "'gönderilen ama onaylanmayan teklifler', 'quotation pipeline', 'taslak teklifler', "
        "'müşterilere atılan teklifler', 'pending quotations'. "
        "by: 'list' (her teklif ayrı satır) veya 'partner' (müşteri kırılımı)."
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

        SO = self.env["sale.order"]
        quotations = SO.search([("state", "in", ["draft", "sent"])], order="date_order desc")

        today = date.today()

        if mode == "list":
            rows = []
            for q in quotations[:row_limit]:
                qd = q.date_order.date() if q.date_order else None
                age = (today - qd).days if qd else 0
                rows.append({
                    "quotation": q.name,
                    "partner": q.partner_id.display_name or "—",
                    "amount": round(q.amount_total, 2),
                    "state": q.state,
                    "date": str(qd) if qd else "",
                    "age_days": age,
                })
        else:
            agg = {}
            for q in quotations:
                pid = q.partner_id.id or 0
                if pid not in agg:
                    agg[pid] = {"partner": q.partner_id.display_name or "—", "amount": 0.0, "count": 0}
                agg[pid]["amount"] += q.amount_total
                agg[pid]["count"] += 1
            rows = sorted(
                ({"partner": v["partner"],
                  "open_amount": round(v["amount"], 2),
                  "quotation_count": v["count"]}
                 for v in agg.values()),
                key=lambda r: r["open_amount"],
                reverse=True,
            )[:row_limit]

        total_amount = sum(q.amount_total for q in quotations)
        draft_count = sum(1 for q in quotations if q.state == "draft")
        sent_count = sum(1 for q in quotations if q.state == "sent")
        old_count = sum(
            1 for q in quotations
            if q.date_order and (today - q.date_order.date()).days > 30
        )

        return {
            "by": mode,
            "row_count": len(rows),
            "rows": rows,
            "aggregate": {
                "total_amount": round(total_amount, 2),
                "total_count": len(quotations),
                "draft_count": draft_count,
                "sent_count": sent_count,
                "older_than_30d_count": old_count,
            },
            "highlights": {
                "interpretation": (
                    f"{len(quotations)} açık teklif, toplam {round(total_amount, 2):,.0f} TL. "
                    f"{old_count}'i 30 günden eski (takip riski)."
                    if quotations else
                    "Açık teklif yok."
                ),
            },
            "chart_hint": "bar" if mode == "partner" and rows else "none",
        }
