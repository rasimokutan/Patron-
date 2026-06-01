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
        "Satın alma siparişlerini (purchase.order) dönemlik özetler. "
        "KULLANILACAK SORULAR — bu kalıplarda BU TOOL seçilir: "
        "'alım yaptığımız tedarikçiler', 'satın alma toplamı', 'bu ay ne kadar alım yaptık', "
        "'en çok alım yaptığımız tedarikçi', 'tedarikçilere yapılan ödeme', "
        "'malzeme/hammadde alımı', 'alım siparişleri', 'yılın en çok alım yapılan firmaları'. "
        "DİKKAT: 'tedarikçiye ödeme' veya 'alım' geçen her soru BU TOOL'a gelir; "
        "accounting_summary DEĞİL. accounting_summary sadece 'fatura' veya 'ciro' "
        "sorularında devreye girer. "
        "period: 'today'=bugün, 'week'=bu hafta, 'month'=bu ay, 'quarter'=bu çeyrek, 'year'=bu yıl. "
        "'bu ay'/'aylık'→month, 'bu çeyrek'→quarter, 'bu yıl'/'yıllık'→year. "
        "GEÇMİŞ dönem: 'geçen/önceki ay'→prev_month, 'geçen hafta'→prev_week, "
        "'geçen çeyrek'→prev_quarter, 'geçen/önceki yıl'→prev_year, 'dün'→yesterday. "
        "operation: 'total'=toplam tutar, 'ranking'=tedarikçi bazında sıralama, "
        "'trend'=aylık kırılım. Varsayılan operation='ranking'."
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
        op = operation if operation in ("total", "ranking", "trend") else "ranking"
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
