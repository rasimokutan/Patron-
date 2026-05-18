# -*- coding: utf-8 -*-
# patron.tool.get_partner_360 — Tek bir cari (müşteri/tedarikçi) için 360° özet:
# satış, satın alma, bakiye, son sipariş, vade aşımı sayısı.

from datetime import date

from odoo import models, api


class GetPartner360(models.AbstractModel):
    _name = "patron.tool.get_partner_360"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Cari 360°"

    tool_name = "get_partner_360"
    tool_description = (
        "Bir müşteri veya tedarikçi için kapsamlı 360° özet: toplam satış, toplam satın alma, "
        "alacak/borç bakiyesi, vade geçmiş fatura sayısı, son sipariş tarihi. "
        "KULLANILACAK SORULAR: 'X firma hakkında özet', 'X müşterimizin durumu', "
        "'ABC şirketi 360', 'ABC ile ilgili her şey', 'X tedarikçi profili'. "
        "partner_name zorunludur (ilike ile aranır)."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "partner_name": {
                "type": "string",
                "description": "Cari adı veya bir parçası. Örn. 'Ankara Bayi'.",
            },
        },
        "required": ["partner_name"],
    }

    @api.model
    def run(self, partner_name=None):
        if not partner_name or not str(partner_name).strip():
            return {
                "rows": [],
                "row_count": 0,
                "message": "Cari adı belirtilmedi.",
                "chart_hint": "none",
            }

        Partner = self.env["res.partner"]
        partner = Partner.search([("name", "ilike", partner_name)], limit=1)
        if not partner:
            return {
                "rows": [],
                "row_count": 0,
                "message": f"'{partner_name}' adlı cari bulunamadı.",
                "chart_hint": "none",
            }

        SO = self.env["sale.order"]
        PO = self.env["purchase.order"]
        AM = self.env["account.move"]
        today = date.today().isoformat()

        # Satış
        sales = SO.search([
            ("partner_id", "=", partner.id),
            ("state", "in", ["sale", "done"]),
        ])
        sales_total = sum(s.amount_total for s in sales)
        last_sale = max((s.date_order for s in sales), default=None)

        # Satın alma
        purchases = PO.search([
            ("partner_id", "=", partner.id),
            ("state", "in", ["purchase", "done"]),
        ])
        purchase_total = sum(p.amount_total for p in purchases)
        last_purchase = max((p.date_order for p in purchases), default=None)

        # Vade geçmiş faturalar
        overdue = AM.search([
            ("partner_id", "=", partner.id),
            ("move_type", "in", ["out_invoice", "in_invoice"]),
            ("state", "=", "posted"),
            ("payment_state", "in", ["not_paid", "partial"]),
            ("invoice_date_due", "<", today),
        ])
        overdue_count = len(overdue)
        overdue_amount = sum(m.amount_residual for m in overdue)

        rows = [
            {"metric": "Toplam Satış", "value": round(sales_total, 2), "count": len(sales)},
            {"metric": "Toplam Satın Alma", "value": round(purchase_total, 2), "count": len(purchases)},
            {"metric": "Müşteri Alacak Bakiye", "value": round(partner.credit or 0.0, 2), "count": ""},
            {"metric": "Tedarikçi Borç Bakiye", "value": round(partner.debit or 0.0, 2), "count": ""},
            {"metric": "Vade Geçmiş Fatura", "value": round(overdue_amount, 2), "count": overdue_count},
        ]

        return {
            "partner": partner.display_name,
            "partner_id": partner.id,
            "info": {
                "email": partner.email or "",
                "phone": partner.phone or "",
                "city": partner.city or "",
                "is_company": partner.is_company,
            },
            "snapshot": {
                "sales_total": round(sales_total, 2),
                "sales_count": len(sales),
                "last_sale_date": str(last_sale) if last_sale else None,
                "purchase_total": round(purchase_total, 2),
                "purchase_count": len(purchases),
                "last_purchase_date": str(last_purchase) if last_purchase else None,
                "credit": round(partner.credit or 0.0, 2),
                "debit": round(partner.debit or 0.0, 2),
                "overdue_count": overdue_count,
                "overdue_amount": round(overdue_amount, 2),
            },
            "row_count": len(rows),
            "rows": rows,
            "chart_hint": "none",
        }
