# -*- coding: utf-8 -*-
# patron.tool.get_dso — Days Sales Outstanding (ortalama tahsilat günü).
# DSO = (açık alacak / toplam kredili satış) × dönem günü

from datetime import date

from odoo import models, api


class GetDSO(models.AbstractModel):
    _name = "patron.tool.get_dso"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — DSO (Tahsilat Süresi)"

    tool_name = "get_dso"
    tool_description = (
        "Days Sales Outstanding (DSO) — alacaklarımızın ortalama tahsilat süresini gün cinsinden hesaplar. "
        "Formül: (açık alacak / kredili satış) × dönem günü. KULLANILACAK SORULAR: "
        "'DSO', 'tahsilat süresi', 'kaç günde para tahsil ediliyor', "
        "'alacak vade ortalaması', 'müşteri ödeme süresi'. period varsayılan year."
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
        # Dönem içi onaylı müşteri faturaları
        sales = AM.search([
            ("move_type", "=", "out_invoice"),
            ("state", "=", "posted"),
            ("invoice_date", ">=", start),
            ("invoice_date", "<=", end),
        ])
        total_sales = sum(m.amount_total for m in sales)

        # Mevcut açık alacak (henüz ödenmemiş)
        open_ar = AM.search([
            ("move_type", "=", "out_invoice"),
            ("state", "=", "posted"),
            ("payment_state", "in", ["not_paid", "partial"]),
        ])
        ar_amount = sum(m.amount_residual for m in open_ar)

        sd = date.fromisoformat(start)
        ed = date.fromisoformat(end)
        period_days = max(1, (ed - sd).days + 1)

        dso = (ar_amount / total_sales * period_days) if total_sales else 0.0

        rows = [
            {"metric": "Dönem Toplam Satış", "value": round(total_sales, 2)},
            {"metric": "Açık Alacak (Şu An)", "value": round(ar_amount, 2)},
            {"metric": "Dönem Gün Sayısı", "value": period_days},
            {"metric": "DSO (Ortalama Tahsilat Günü)", "value": round(dso, 1)},
        ]

        rating = "iyi" if dso <= 30 else "orta" if dso <= 60 else "yüksek"

        return {
            "period": {"start": start, "end": end, "label": period or "year", "days": period_days},
            "row_count": len(rows),
            "rows": rows,
            "aggregate": {
                "total_sales": round(total_sales, 2),
                "open_ar": round(ar_amount, 2),
                "dso_days": round(dso, 1),
            },
            "highlights": {
                "dso_rating": rating,
                "open_invoice_count": len(open_ar),
                "interpretation": (
                    "30 günden kısa: hızlı tahsilat" if dso <= 30 else
                    "30-60 gün: ortalama" if dso <= 60 else
                    "60+ gün: tahsilat sürecinde gecikme; nakit akışı riski"
                ),
            },
            "chart_hint": "none",
        }
