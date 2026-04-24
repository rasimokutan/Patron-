# -*- coding: utf-8 -*-
# patron.tool.get_top_customers — Belirli dönemde en çok alışveriş yapan
# müşterileri ciro/sipariş sayısına göre sıralayıp döndürür. Alt katmanda
# patron.data.service.fetch çağrısına "sales/ranking" niyetiyle köprü kurar.

from datetime import date, timedelta

from odoo import models, api


class GetTopCustomers(models.AbstractModel):
    _name = "patron.tool.get_top_customers"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — En Çok Satış Yapılan Müşteriler"

    tool_name = "get_top_customers"
    tool_description = (
        "Belirli bir dönemde en çok alışveriş yapan müşterileri listeler. "
        "Sonuç: her müşterinin toplam cirosu ve sipariş sayısı, ciro desc sıralı. "
        "period: 'today', 'week', 'month', 'quarter', 'year' (varsayılan 'month'). "
        "Türkçe eşlemeler: 'bugün'→today, 'bu hafta'→week, 'bu ay'/'aylık'→month, "
        "'bu çeyrek'/'üç aylık'→quarter, 'bu yıl'/'yıllık'→year. "
        "top_n: döndürülecek müşteri sayısı (1-100, varsayılan 5)."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "period": {
                "type": "string",
                "enum": ["today", "week", "month", "quarter", "year"],
                "description": "Hazır dönem seçimi.",
                "default": "month",
            },
            "start_date": {
                "type": "string",
                "description": "YYYY-MM-DD özel başlangıç (period verilmezse).",
            },
            "end_date": {
                "type": "string",
                "description": "YYYY-MM-DD özel bitiş (period verilmezse).",
            },
            "top_n": {
                "type": "integer",
                "description": "Kaç müşteri döndürülsün (1-100).",
                "default": 5,
            },
        },
        "required": [],
    }

    @api.model
    def run(self, period=None, start_date=None, end_date=None, top_n=None):
        start, end = self._resolve_period(period, start_date, end_date)
        limit = max(1, min(int(top_n or 5), 100))

        intent = {
            "domain": "sales",
            "operation": "ranking",
            "time_range": {"start": start, "end": end},
            "entities": {},
            "limit": limit,
        }
        result = self.env["patron.data.service"].fetch(intent)

        return {
            "period": {"start": start, "end": end, "label": period or "custom"},
            "top_n": limit,
            "row_count": result.get("row_count", 0),
            "rows": result.get("rows", []),        # [{musteri, toplam_ciro, siparis_sayisi}]
            "aggregate": result.get("aggregate"),
            "chart_hint": result.get("chart_hint", "bar"),
            "message": result.get("message"),
        }

    @api.model
    def _resolve_period(self, period, start_date, end_date):
        today = date.today()
        if period == "today":
            return today.isoformat(), today.isoformat()
        if period == "week":
            monday = today - timedelta(days=today.weekday())
            return monday.isoformat(), today.isoformat()
        if period == "month":
            return today.replace(day=1).isoformat(), today.isoformat()
        if period == "quarter":
            qm = ((today.month - 1) // 3) * 3 + 1
            return today.replace(month=qm, day=1).isoformat(), today.isoformat()
        if period == "year":
            return today.replace(month=1, day=1).isoformat(), today.isoformat()
        if start_date and end_date:
            return start_date, end_date
        # Varsayılan: bu ay
        return today.replace(day=1).isoformat(), today.isoformat()
