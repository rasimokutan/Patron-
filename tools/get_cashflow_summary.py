# -*- coding: utf-8 -*-
# patron.tool.get_cashflow_summary — Dönem için gelen/giden para akışı özeti.
# Kaynak: onaylanmış account.move. out_* = gelen (müşteri fatura/iade),
# in_*  = giden (tedarikçi fatura/iade). Net = gelen - giden.
# data_service _fetch_accounting (operation='trend' veya 'total') çıktısını tool içinde toplar.

from odoo import models, api


class GetCashflowSummary(models.AbstractModel):
    _name = "patron.tool.get_cashflow_summary"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Nakit Akışı Özeti"

    tool_name = "get_cashflow_summary"
    tool_description = (
        "Belirli bir dönem için nakit akışı özeti: gelen para (satış faturaları), "
        "giden para (alış faturaları) ve net akış. "
        "Bu tool ŞU sorular için: 'nakit akışı', 'gelir gider dengesi', "
        "'net kar durumu', 'kasa akışı', 'para giriş çıkış', 'aradaki fark'. "
        "period: 'today', 'week', 'month', 'quarter', 'year'. "
        "'bu ay'/'aylık'→month, 'bu çeyrek'→quarter, 'bu yıl'/'yıllık'→year. "
        "GEÇMİŞ dönem: 'geçen/önceki ay'→prev_month, 'geçen hafta'→prev_week, "
        "'geçen çeyrek'→prev_quarter, 'geçen/önceki yıl'→prev_year, 'dün'→yesterday."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "period": {
                "type": "string",
                "enum": ["today", "yesterday", "week", "prev_week", "month",
                         "prev_month", "quarter", "prev_quarter", "year", "prev_year"],
            },
            "start_date": {"type": "string", "description": "YYYY-MM-DD"},
            "end_date": {"type": "string", "description": "YYYY-MM-DD"},
        },
        "required": [],
    }

    @api.model
    def run(self, period=None, start_date=None, end_date=None):
        start, end = self._resolve_period(period, start_date, end_date)

        intent = {
            "domain": "accounting",
            "operation": "comparison",  # groupby move_type + month
            "time_range": {"start": start, "end": end},
            "entities": {},
            "limit": 500,
        }
        result = self.env["patron.data.service"].fetch(intent)

        rows = result.get("rows") or []
        gelen = 0.0  # out_invoice, out_refund (müşteriden tahsilat beklentisi)
        giden = 0.0  # in_invoice, in_refund (tedarikçiye ödeme)
        for r in rows:
            amt = float(r.get("tutar") or 0.0)
            tip = (r.get("tip") or "").lower()
            if tip.startswith("out_"):
                gelen += amt
            elif tip.startswith("in_"):
                giden += amt

        # Not: amount_total_signed zaten işaretli gelir — in_invoice negatif döner.
        # Görsel sadelik için mutlak değerlerle toplayalım ve net'i ayrıca hesaplayalım.
        gelen_abs = abs(gelen)
        giden_abs = abs(giden)
        net = gelen_abs - giden_abs

        summary_rows = [
            {"kategori": "Gelen (Satış Faturaları)", "tutar": gelen_abs},
            {"kategori": "Giden (Alış Faturaları)", "tutar": giden_abs},
            {"kategori": "Net Akış", "tutar": net},
        ]

        return {
            "period": {"start": start, "end": end, "label": period or "custom"},
            "row_count": len(summary_rows),
            "rows": summary_rows,
            "aggregate": {
                "gelen": gelen_abs,
                "giden": giden_abs,
                "net": net,
                "belge_sayisi": len(rows),
            },
            "chart_hint": "bar",
            "message": (
                f"Dönemde net akış: {net:,.2f} TL "
                f"(gelen {gelen_abs:,.2f} - giden {giden_abs:,.2f})"
            ),
        }
