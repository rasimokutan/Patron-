# -*- coding: utf-8 -*-
# patron.tool.get_sales_by_product — Ürün bazında satış kırılımı (adet + ciro).
# data_service _fetch_sales_line_breakdown yolunu tetikler (wants_product_breakdown=True).

from odoo import models, api


class GetSalesByProduct(models.AbstractModel):
    _name = "patron.tool.get_sales_by_product"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Ürün Bazında Satış Kırılımı"

    tool_name = "get_sales_by_product"
    tool_description = (
        "Belirli bir dönemdeki satışları ÜRÜN bazında kırar: her ürün için toplam adet, "
        "toplam ciro ve kalem sayısı. "
        "Bu tool ŞU sorular için kullanılır: 'hangi ürünlerden kaçar tane satıldı', "
        "'en çok satan ürünler', 'ürün bazında satış adeti', 'hangi ürün kaç TL getirdi'. "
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
            "limit": {"type": "integer", "description": "Maks. ürün (1-200).", "default": 20},
        },
        "required": [],
    }

    @api.model
    def run(self, period=None, start_date=None, end_date=None, limit=None):
        start, end = self._resolve_period(period, start_date, end_date)
        row_limit = max(1, min(int(limit or 20), 200))

        intent = {
            "domain": "sales",
            "operation": "detail",
            "time_range": {"start": start, "end": end},
            "entities": {},
            "limit": row_limit,
            "wants_product_breakdown": True,
        }
        result = self.env["patron.data.service"].fetch(intent)

        return {
            "period": {"start": start, "end": end, "label": period or "custom"},
            "row_count": result.get("row_count", 0),
            "rows": result.get("rows", []),
            "aggregate": result.get("aggregate"),
            "chart_hint": result.get("chart_hint", "bar"),
            "message": result.get("message"),
        }
