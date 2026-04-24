# -*- coding: utf-8 -*-
# patron.tool.get_recent_orders — Son N onaylı satış siparişini tarih bazında azalan
# sırada döndürür. Dönem isteğe bağlıdır; verilmezse son 1 yıl taranır.

from odoo import models, api


class GetRecentOrders(models.AbstractModel):
    _name = "patron.tool.get_recent_orders"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Son Satış Siparişleri"

    tool_name = "get_recent_orders"
    tool_description = (
        "Son onaylı satış siparişlerini tarihe göre en yeniden eskiye doğru sıralı listeler. "
        "Varsayılan olarak son 1 yılı tarar, limit kadar kayıt döner. "
        "'Son siparişler', 'en yeni siparişler', 'son 10 satış' gibi sorular bu tool'a gelir. "
        "Tek bir müşteri filtresi için partner_name parametresi kullanılabilir."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "limit": {
                "type": "integer",
                "description": "Maks. satır (1-100).",
                "default": 10,
            },
            "partner_name": {
                "type": "string",
                "description": "Belirli bir müşterinin siparişleri için ad veya ad parçası.",
            },
        },
        "required": [],
    }

    @api.model
    def run(self, limit=None, partner_name=None):
        start, end = self._resolve_period("year", None, None)
        row_limit = max(1, min(int(limit or 10), 100))

        entities = {}
        if partner_name:
            Partner = self.env["res.partner"]
            partner_ids = Partner.search(
                [("name", "ilike", partner_name.strip())], limit=20
            ).ids
            if partner_ids:
                entities["partner_id"] = partner_ids

        intent = {
            "domain": "sales",
            "operation": "detail",
            "time_range": {"start": start, "end": end},
            "entities": entities,
            "limit": row_limit,
        }
        result = self.env["patron.data.service"].fetch(intent)

        return {
            "period": {"start": start, "end": end, "label": "last_year"},
            "partner_filter": partner_name or None,
            "row_count": result.get("row_count", 0),
            "rows": result.get("rows", []),
            "aggregate": result.get("aggregate"),
            "chart_hint": result.get("chart_hint", "none"),
            "message": result.get("message"),
        }
