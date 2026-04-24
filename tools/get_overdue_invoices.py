# -*- coding: utf-8 -*-
# patron.tool.get_overdue_invoices — Vadesi geçmiş, ödenmemiş faturaları listeler.
# account.move: state=posted, invoice_date_due < today, payment_state in (not_paid, partial).

from datetime import date

from odoo import models, api


class GetOverdueInvoices(models.AbstractModel):
    _name = "patron.tool.get_overdue_invoices"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Vadesi Geçmiş Faturalar"

    tool_name = "get_overdue_invoices"
    tool_description = (
        "Vadesi geçmiş ve henüz ödenmemiş (veya kısmi ödenmiş) faturaları listeler. "
        "Bu tool ŞU sorular için: 'vadesi geçen faturalar', 'geciken ödemeler', "
        "'tahsil edilemeyen faturalar', 'hangi faturalar gecikti', 'overdue', 'alacak gecikti'. "
        "move_type parametresi: 'out_invoice'=müşteri faturası (biz tahsil edeceğiz), "
        "'in_invoice'=tedarikçi faturası (biz ödeyeceğiz), 'all'=ikisi de."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "move_type": {
                "type": "string",
                "enum": ["out_invoice", "in_invoice", "all"],
                "description": "Hangi tip faturalar.",
                "default": "all",
            },
            "limit": {"type": "integer", "description": "Maks. satır (1-200).", "default": 50},
        },
        "required": [],
    }

    @api.model
    def run(self, move_type=None, limit=None):
        row_limit = max(1, min(int(limit or 50), 200))
        today = date.today().isoformat()

        mt = move_type if move_type in ("out_invoice", "in_invoice") else None
        domain = [
            ("state", "=", "posted"),
            ("invoice_date_due", "<", today),
            ("payment_state", "in", ["not_paid", "partial"]),
        ]
        if mt:
            domain.append(("move_type", "=", mt))
        else:
            domain.append(("move_type", "in", ["out_invoice", "in_invoice"]))

        Move = self.env["account.move"]
        moves = Move.search_read(
            domain=domain,
            fields=[
                "name", "partner_id", "invoice_date", "invoice_date_due",
                "amount_total", "amount_residual", "move_type", "payment_state",
            ],
            limit=row_limit,
            order="invoice_date_due asc",
        )

        today_d = date.today()
        rows = []
        for m in moves:
            due = m.get("invoice_date_due")
            gun = 0
            if due:
                try:
                    due_d = due if isinstance(due, date) else date.fromisoformat(str(due))
                    gun = (today_d - due_d).days
                except Exception:
                    gun = 0
            rows.append({
                "belge_no": m.get("name") or "",
                "cari": m["partner_id"][1] if m.get("partner_id") else "",
                "vade": str(due or ""),
                "gun_gecmis": gun,
                "kalan_tutar": float(m.get("amount_residual") or 0.0),
                "toplam": float(m.get("amount_total") or 0.0),
                "tip": m.get("move_type") or "",
                "odeme_durumu": m.get("payment_state") or "",
            })

        total_due = sum(r["kalan_tutar"] for r in rows)
        return {
            "as_of": today,
            "row_count": len(rows),
            "rows": rows,
            "aggregate": {
                "toplam_kalan": total_due,
                "fatura_sayisi": len(rows),
                "en_gec_gun": max((r["gun_gecmis"] for r in rows), default=0),
            },
            "chart_hint": "bar" if rows else "none",
            "message": (
                f"{len(rows)} fatura gecikmiş, toplam {total_due:,.2f} TL kalan bakiye."
                if rows
                else "Vadesi geçmiş fatura bulunamadı."
            ),
        }
