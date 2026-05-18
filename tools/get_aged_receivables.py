# -*- coding: utf-8 -*-
# patron.tool.get_aged_receivables — Müşteri alacaklarının yaşlandırma analizi.
# Vadesi geçen onaylı out_invoice'ları 0-30 / 31-60 / 61-90 / 90+ kovalarına ayırır.

from datetime import date

from odoo import models, api


class GetAgedReceivables(models.AbstractModel):
    _name = "patron.tool.get_aged_receivables"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Alacak Yaşlandırma"

    tool_name = "get_aged_receivables"
    tool_description = (
        "Müşteri alacaklarını vade geçme süresine göre yaşlandırır: "
        "0-30 gün, 31-60 gün, 61-90 gün, 90+ gün kovalarına ayırır. "
        "KULLANILACAK SORULAR: 'müşteri yaşlandırma raporu', 'alacak yaşlandırma', "
        "'vade geçen alacaklar', 'aged receivables', '30 60 90 günlük borçlar', "
        "'tahsilat riski olan müşteriler'. group_by_partner=true ise her müşteri için tek satır."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "group_by_partner": {
                "type": "boolean",
                "default": False,
                "description": "True: her müşteri için tek satır + bucket dağılımı; False: sadece bucket toplamları.",
            },
            "limit": {"type": "integer", "default": 50},
        },
        "required": [],
    }

    @api.model
    def run(self, group_by_partner=None, limit=None):
        gbp = bool(group_by_partner)
        row_limit = max(1, min(int(limit or 50), 500))

        today = date.today()
        AM = self.env["account.move"]
        moves = AM.search([
            ("move_type", "=", "out_invoice"),
            ("state", "=", "posted"),
            ("payment_state", "in", ["not_paid", "partial"]),
            ("invoice_date_due", "<", today.isoformat()),
        ])

        buckets = ["0-30", "31-60", "61-90", "90+"]
        bucket_totals = {b: {"count": 0, "amount": 0.0} for b in buckets}
        per_partner = {}

        for m in moves:
            if not m.invoice_date_due:
                continue
            days = (today - m.invoice_date_due).days
            if days < 0:
                continue
            if days <= 30:
                b = "0-30"
            elif days <= 60:
                b = "31-60"
            elif days <= 90:
                b = "61-90"
            else:
                b = "90+"
            amt = m.amount_residual or 0.0
            bucket_totals[b]["count"] += 1
            bucket_totals[b]["amount"] += amt
            if gbp:
                pid = m.partner_id.id
                if pid not in per_partner:
                    per_partner[pid] = {
                        "partner": m.partner_id.display_name,
                        "total_overdue": 0.0,
                        **{x: 0.0 for x in buckets},
                    }
                per_partner[pid]["total_overdue"] += amt
                per_partner[pid][b] += amt

        if gbp:
            rows = sorted(
                ({
                    "partner": v["partner"],
                    "total_overdue": round(v["total_overdue"], 2),
                    "0-30": round(v["0-30"], 2),
                    "31-60": round(v["31-60"], 2),
                    "61-90": round(v["61-90"], 2),
                    "90+": round(v["90+"], 2),
                } for v in per_partner.values()),
                key=lambda r: r["total_overdue"],
                reverse=True,
            )[:row_limit]
        else:
            rows = [
                {
                    "bucket": b,
                    "count": bucket_totals[b]["count"],
                    "amount": round(bucket_totals[b]["amount"], 2),
                }
                for b in buckets
            ]

        total_amount = sum(bt["amount"] for bt in bucket_totals.values())
        total_count = sum(bt["count"] for bt in bucket_totals.values())

        return {
            "group_by_partner": gbp,
            "row_count": len(rows),
            "rows": rows,
            "aggregate": {
                "total_overdue_amount": round(total_amount, 2),
                "total_overdue_count": total_count,
                "bucket_breakdown": {
                    b: {"count": bucket_totals[b]["count"],
                        "amount": round(bucket_totals[b]["amount"], 2)}
                    for b in buckets
                },
            },
            "chart_hint": "bar",
        }
