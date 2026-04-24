# -*- coding: utf-8 -*-
# patron.tool.get_stock_levels — Dahili depolardaki anlık stok seviyelerini
# ürün bazında döndürür. Veri modeli: stock.quant (location_id.usage=internal).
# Dönem kavramı yok — anlık snapshot.

from odoo import models, api


class GetStockLevels(models.AbstractModel):
    _name = "patron.tool.get_stock_levels"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Anlık Stok Seviyeleri"

    tool_name = "get_stock_levels"
    tool_description = (
        "Dahili depolardaki anlık stok seviyelerini ürün bazında listeler. "
        "Dönem kavramı yoktur — şu an mevcut stok verilir. "
        "mode='ranking' (varsayılan) ürünleri stok miktarına göre azalan sırada verir; "
        "mode='detail' depo lokasyonu bazında satır satır detay döner. "
        "limit: döndürülecek en fazla satır (1-500). "
        "Türkçe: 'en çok stokta olan', 'stokta kaç tane', 'depoda ne var' → bu tool."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "mode": {
                "type": "string",
                "enum": ["ranking", "detail"],
                "description": "ranking = ürün toplamları azalan; detail = depo+ürün satırları.",
                "default": "ranking",
            },
            "limit": {
                "type": "integer",
                "description": "Maks. satır (1-500).",
                "default": 20,
            },
        },
        "required": [],
    }

    @api.model
    def run(self, mode=None, limit=None):
        op = "ranking" if mode != "detail" else "other"
        row_limit = max(1, min(int(limit or 20), 500))

        intent = {
            "domain": "stock",
            "operation": op,
            "entities": {},
            "limit": row_limit,
        }
        result = self.env["patron.data.service"].fetch(intent)

        return {
            "mode": mode or "ranking",
            "row_count": result.get("row_count", 0),
            "rows": result.get("rows", []),
            "aggregate": result.get("aggregate"),
            "chart_hint": result.get("chart_hint", "bar"),
            "message": result.get("message"),
        }
