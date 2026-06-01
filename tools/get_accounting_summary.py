# -*- coding: utf-8 -*-
# patron.tool.get_accounting_summary — Belirli dönem için muhasebe hareketleri
# (satış faturası, alış faturası, iade) özetini döndürür. Kayıtlanmış
# (state='posted') faturaları aylık kırılım ya da toplam olarak verir.

from odoo import models, api


class GetAccountingSummary(models.AbstractModel):
    _name = "patron.tool.get_accounting_summary"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Muhasebe (Fatura) Özeti"

    tool_name = "get_accounting_summary"
    tool_description = (
        "Belirli bir dönem için kayıtlanmış (onaylanmış) faturaların özetini döndürür. "
        "Satış faturası, alış faturası ve iadeleri kapsar. "
        "period: 'today', 'week', 'month', 'quarter', 'year'. "
        "Türkçe: 'bu ay'/'aylık'→month, 'bu çeyrek'→quarter, 'bu yıl'/'yıllık'→year. "
        "GEÇMİŞ dönem: 'geçen/önceki ay'→prev_month, 'geçen hafta'→prev_week, "
        "'geçen çeyrek'→prev_quarter, 'geçen/önceki yıl'→prev_year, 'dün'→yesterday. "
        "operation: 'total'=toplam tutar, 'trend'=aylık kırılım, 'comparison'=tip karşılaştırması. "
        "'Ciro', 'fatura', 'satış faturası', 'alacak/borç' konulu sorular bu tool'a gelir."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "period": {
                "type": "string",
                "enum": ["today", "yesterday", "week", "prev_week", "month",
                         "prev_month", "quarter", "prev_quarter", "year", "prev_year"],
                "description": "Hazır dönem seçimi. 'geçen ay' için prev_month kullan.",
            },
            "start_date": {"type": "string", "description": "YYYY-MM-DD özel başlangıç."},
            "end_date": {"type": "string", "description": "YYYY-MM-DD özel bitiş."},
            "operation": {
                "type": "string",
                "enum": ["total", "trend", "comparison"],
                "description": "Dönüş tipi.",
                "default": "total",
            },
            "limit": {"type": "integer", "description": "Maks. satır (1-500).", "default": 50},
        },
        "required": [],
    }

    @api.model
    def run(self, period=None, start_date=None, end_date=None, operation=None, limit=None):
        start, end = self._resolve_period(period, start_date, end_date)
        op = operation if operation in ("total", "trend", "comparison") else "total"
        row_limit = max(1, min(int(limit or 50), 500))

        intent = {
            "domain": "accounting",
            "operation": op,
            "time_range": {"start": start, "end": end},
            "entities": {},
            "limit": row_limit,
        }
        result = self.env["patron.data.service"].fetch(intent)

        return {
            "period": {"start": start, "end": end, "label": period or "custom"},
            "operation": op,
            "row_count": result.get("row_count", 0),
            "rows": result.get("rows", []),
            "aggregate": result.get("aggregate"),
            "chart_hint": result.get("chart_hint", "none"),
            "message": result.get("message"),
        }
