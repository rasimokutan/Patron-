# -*- coding: utf-8 -*-
# patron.tool.get_mrp_summary — Belirli dönemde üretim emirleri (mrp.production)
# özetini döndürür. operation='total' ya da 'ranking' read_group, 'detail' search_read.

from odoo import models, api


class GetMrpSummary(models.AbstractModel):
    _name = "patron.tool.get_mrp_summary"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Üretim (MRP) Özeti"

    tool_name = "get_mrp_summary"
    tool_description = (
        "Belirli bir dönem için üretim emirlerinin (mrp.production) özetini döndürür. "
        "period: 'today', 'week', 'month', 'quarter', 'year'. "
        "Türkçe: 'bu ay'/'aylık'→month, 'bu çeyrek'→quarter, 'bu yıl'/'yıllık'→year. "
        "GEÇMİŞ dönem: 'geçen/önceki ay'→prev_month, 'geçen hafta'→prev_week, "
        "'geçen çeyrek'→prev_quarter, 'geçen/önceki yıl'→prev_year, 'dün'→yesterday. "
        "operation: 'total'=ürün bazında toplam üretim miktarı, 'ranking'=en çok üretilen ürünler, "
        "'detail'=emir bazında liste. "
        "'Üretim', 'imalat', 'kaç adet üretildi', 'en çok üretilen ürün' soruları bu tool'a gelir."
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
                "enum": ["total", "ranking", "detail"],
                "description": "Dönüş tipi.",
                "default": "ranking",
            },
            "limit": {"type": "integer", "description": "Maks. satır (1-500).", "default": 20},
        },
        "required": [],
    }

    @api.model
    def run(self, period=None, start_date=None, end_date=None, operation=None, limit=None):
        start, end = self._resolve_period(period, start_date, end_date)
        if operation in ("total", "ranking"):
            op = operation
        elif operation == "detail":
            op = "other"
        else:
            op = "ranking"
        row_limit = max(1, min(int(limit or 20), 500))

        intent = {
            "domain": "mrp",
            "operation": op,
            "time_range": {"start": start, "end": end},
            "entities": {},
            "limit": row_limit,
        }
        result = self.env["patron.data.service"].fetch(intent)

        return {
            "period": {"start": start, "end": end, "label": period or "custom"},
            "operation": operation or "ranking",
            "row_count": result.get("row_count", 0),
            "rows": result.get("rows", []),
            "aggregate": result.get("aggregate"),
            "chart_hint": result.get("chart_hint", "bar"),
            "message": result.get("message"),
        }
