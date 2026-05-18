# -*- coding: utf-8 -*-
# patron.tool.get_dpo — Days Payable Outstanding (ortalama ödeme günü).
# DPO = (açık borç / toplam kredili alım) × dönem günü

from datetime import date

from odoo import models, api


class GetDPO(models.AbstractModel):
    _name = "patron.tool.get_dpo"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — DPO (Ödeme Süresi)"

    tool_name = "get_dpo"
    tool_description = (
        "Days Payable Outstanding (DPO) — tedarikçi borçlarımızın ortalama ödeme süresini gün cinsinden hesaplar. "
        "Formül: (açık borç / kredili alım) × dönem günü. KULLANILACAK SORULAR: "
        "'DPO', 'ödeme süresi', 'kaç günde tedarikçilere ödeme yapıyoruz', "
        "'borç vade ortalaması', 'tedarikçi ödeme periyodu'. period varsayılan year."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "period": {"type": "string", "enum": ["today", "week", "month", "quarter", "year"]},
            "start_date": {"type": "string"},
            "end_date": {"type": "string"},
        },
        "required": [],
    }

    @api.model
    def run(self, period=None, start_date=None, end_date=None):
        start, end = self._resolve_period(period or "year", start_date, end_date)

        AM = self.env["account.move"]
        # Dönem içi onaylı tedarikçi faturaları
        purchases = AM.search([
            ("move_type", "=", "in_invoice"),
            ("state", "=", "posted"),
            ("invoice_date", ">=", start),
            ("invoice_date", "<=", end),
        ])
        total_purchases = sum(m.amount_total for m in purchases)

        # Mevcut açık borç (henüz ödenmemiş)
        open_ap = AM.search([
            ("move_type", "=", "in_invoice"),
            ("state", "=", "posted"),
            ("payment_state", "in", ["not_paid", "partial"]),
        ])
        ap_amount = sum(m.amount_residual for m in open_ap)

        sd = date.fromisoformat(start)
        ed = date.fromisoformat(end)
        period_days = max(1, (ed - sd).days + 1)

        dpo = (ap_amount / total_purchases * period_days) if total_purchases else 0.0

        rows = [
            {"metric": "Dönem Toplam Alım", "value": round(total_purchases, 2)},
            {"metric": "Açık Borç (Şu An)", "value": round(ap_amount, 2)},
            {"metric": "Dönem Gün Sayısı", "value": period_days},
            {"metric": "DPO (Ortalama Ödeme Günü)", "value": round(dpo, 1)},
        ]

        return {
            "period": {"start": start, "end": end, "label": period or "year", "days": period_days},
            "row_count": len(rows),
            "rows": rows,
            "aggregate": {
                "total_purchases": round(total_purchases, 2),
                "open_ap": round(ap_amount, 2),
                "dpo_days": round(dpo, 1),
            },
            "highlights": {
                "open_invoice_count": len(open_ap),
                "interpretation": (
                    "Yüksek DPO = tedarikçi finansmanı (iyi) ama ilişki riski"
                    if dpo > 60 else
                    "Sağlıklı ödeme döngüsü"
                    if dpo > 15 else
                    "Hızlı ödüyoruz — peşin avantajı veya iskonto pazarlığı yapılabilir"
                ),
            },
            "chart_hint": "none",
        }
