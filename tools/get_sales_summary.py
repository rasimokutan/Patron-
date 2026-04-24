# -*- coding: utf-8 -*-
# patron.tool.get_sales_summary — Belirli bir dönem için satış özetini döndürür.
# Altta mevcut patron.data.service._fetch_sales çağrısına köprü kurar; niyet
# sözlüğünü JSON Schema parametrelerinden inşa eder. LLM'in uydurma yapmaması
# için rows/aggregate net alan adlarıyla döner.

from datetime import date, timedelta

from odoo import models, api


class GetSalesSummary(models.AbstractModel):
    _name = "patron.tool.get_sales_summary"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Satış Özeti"

    tool_name = "get_sales_summary"
    tool_description = (
        "Belirli bir dönem için satış özetini döndürür (ciro, sipariş sayısı, trend). "
        "period parametresiyle hazır zaman aralığı seç: "
        "'today'=bugün, 'week'=bu hafta, 'month'=bu ay, 'quarter'=bu çeyrek, 'year'=bu yıl. "
        "Türkçe eşlemeler: 'bugün'→today, 'bu hafta'→week, "
        "'bu ay'/'aylık'/'bu ayın'→month, 'bu çeyrek'/'üç aylık'→quarter, "
        "'bu yıl'/'yıllık'/'bu senenin'→year. "
        "Özel tarih aralığı istenirse start_date ve end_date (YYYY-MM-DD) kullan. "
        "operation: 'total'=tek satır toplam ciro, 'trend'=aylık kırılım, "
        "'ranking'=müşteri bazında sıralama."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "period": {
                "type": "string",
                "enum": ["today", "week", "month", "quarter", "year"],
                "description": "Hazır dönem seçimi. Belirtilirse start_date/end_date yok sayılır.",
            },
            "start_date": {
                "type": "string",
                "description": "YYYY-MM-DD formatında başlangıç tarihi (period verilmezse).",
            },
            "end_date": {
                "type": "string",
                "description": "YYYY-MM-DD formatında bitiş tarihi (period verilmezse).",
            },
            "operation": {
                "type": "string",
                "enum": ["total", "trend", "ranking"],
                "description": "Dönüş tipi: toplam, aylık trend ya da müşteri sıralaması.",
                "default": "total",
            },
            "limit": {
                "type": "integer",
                "description": "Döndürülecek maksimum satır (1-500).",
                "default": 50,
            },
        },
        "required": [],
    }

    # =========================================================
    # RUN
    # =========================================================
    @api.model
    def run(self, period=None, start_date=None, end_date=None, operation=None, limit=None):
        start, end = self._resolve_period(period, start_date, end_date)
        op = operation if operation in ("total", "trend", "ranking") else "total"
        row_limit = max(1, min(int(limit or 50), 500))

        intent = {
            "domain": "sales",
            "operation": op,
            "time_range": {"start": start, "end": end},
            "entities": {},
            "limit": row_limit,
        }

        service = self.env["patron.data.service"]
        result = service.fetch(intent)

        # LLM için yalın, güvenilir alan adlarıyla özet inşa et
        return {
            "period": {"start": start, "end": end, "label": period or "custom"},
            "operation": op,
            "row_count": result.get("row_count", 0),
            "rows": result.get("rows", []),
            "aggregate": result.get("aggregate"),
            "chart_hint": result.get("chart_hint", "none"),
            "message": result.get("message"),
        }

    # =========================================================
    # YARDIMCI — period → (start, end)
    # =========================================================
    @api.model
    def _resolve_period(self, period, start_date, end_date):
        today = date.today()
        if period == "today":
            return today.isoformat(), today.isoformat()
        if period == "week":
            monday = today - timedelta(days=today.weekday())
            return monday.isoformat(), today.isoformat()
        if period == "month":
            first = today.replace(day=1)
            return first.isoformat(), today.isoformat()
        if period == "quarter":
            q_start_month = ((today.month - 1) // 3) * 3 + 1
            first = today.replace(month=q_start_month, day=1)
            return first.isoformat(), today.isoformat()
        if period == "year":
            first = today.replace(month=1, day=1)
            return first.isoformat(), today.isoformat()

        # Özel aralık — eksikse bu ayın 1'i ile bugün
        if start_date and end_date:
            return start_date, end_date
        first = today.replace(day=1)
        return first.isoformat(), today.isoformat()
