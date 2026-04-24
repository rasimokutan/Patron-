# -*- coding: utf-8 -*-
# patron.tool.get_purchase_summary — Belirli dönem için satın alma özetini
# (toplam tutar, tedarikçi sıralaması veya aylık trend) döndürür.
# patron.data.service._fetch_purchase çağrısına niyet sözlüğüyle köprü kurar.

from odoo import models, api


class GetPurchaseSummary(models.AbstractModel):
    _name = "patron.tool.get_purchase_summary"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Satın Alma Özeti"

    tool_name = "get_purchase_summary"
    tool_description = (
        "Belirli bir dönem için satın alma özetini döndürür (tutar, tedarikçi, trend). "
        "period: 'today'=bugün, 'week'=bu hafta, 'month'=bu ay, 'quarter'=bu çeyrek, 'year'=bu yıl. "
        "Türkçe eşlemeler: 'bugün'→today, 'bu hafta'→week, "
        "'bu ay'/'aylık'→month, 'bu çeyrek'→quarter, 'bu yıl'/'yıllık'→year. "
        "operation: 'total'=toplam tutar, 'ranking'=tedarikçi bazında sıralama, "
        "'trend'=aylık kırılım. start_date/end_date özel aralık için."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "period": {
                "type": "string",
                "enum": ["today", "week", "month", "quarter", "year"],
                "description": "Hazır dönem seçimi.",
            },
            "start_date": {"type": "string", "description": "YYYY-MM-DD özel başlangıç."},
            "end_date": {"type": "string", "description": "YYYY-MM-DD özel bitiş."},
            "operation": {
                "type": "string",
                "enum": ["total", "ranking", "trend"],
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
        op = operation if operation in ("total", "ranking", "trend") else "total"
        row_limit = max(1, min(int(limit or 50), 500))

        intent = {
            "domain": "purchase",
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
