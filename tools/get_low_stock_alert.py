# -*- coding: utf-8 -*-
# patron.tool.get_low_stock_alert — Eşik altında kalan stokları listeler.
# Önce tüm ürün stoklarını ranking modunda çeker, sonra tool içinde threshold filtreler.
# Eşik varsayılanı 50; LLM tarafından değiştirilebilir.

from odoo import models, api


class GetLowStockAlert(models.AbstractModel):
    _name = "patron.tool.get_low_stock_alert"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Düşük Stok Uyarısı"

    tool_name = "get_low_stock_alert"
    tool_description = (
        "Mevcut stok miktarı belirlenen eşiğin ALTINDA olan ürünleri listeler. "
        "Bu tool ŞU sorular için kullanılır: 'hangi ürünlerde stok azaldı', "
        "'kritik seviyedeki stoklar', 'stoğu bitmek üzere olanlar', 'tükenmek üzere', "
        "'minimum stok altı', 'sipariş vermemiz gereken ürünler'. "
        "ÖNEMLİ: Kullanıcı bir sayı belirttiyse (ör. '500 altındakileri', '100 adetten az') "
        "bu sayıyı threshold parametresine EKSİKSİZ olarak gir; varsayılana güvenme."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "threshold": {
                "type": "number",
                "description": "Uyarı eşiği — bu miktarın altındaki stoklar listelenir.",
                "default": 50,
            },
            "limit": {
                "type": "integer",
                "description": "Maks. satır (1-200).",
                "default": 50,
            },
        },
        "required": [],
    }

    @api.model
    def run(self, threshold=None, limit=None):
        try:
            th = float(threshold) if threshold is not None else 50.0
        except (TypeError, ValueError):
            th = 50.0
        row_limit = max(1, min(int(limit or 50), 200))

        # Tüm ürün stoklarını ranking (azalan) olarak büyük bir limit ile çek.
        intent = {
            "domain": "stock",
            "operation": "ranking",
            "entities": {},
            "limit": 500,
        }
        result = self.env["patron.data.service"].fetch(intent)

        # Eşik altı filtrele (miktar > 0 garanti; data_service quantity>0 uyguluyor)
        low_rows = [
            r for r in (result.get("rows") or [])
            if float(r.get("stok_miktari") or 0.0) < th
        ][:row_limit]

        return {
            "threshold": th,
            "row_count": len(low_rows),
            "rows": low_rows,
            "aggregate": {
                "esik_alti_urun_sayisi": len(low_rows),
                "esik": th,
            },
            "chart_hint": "bar" if low_rows else "none",
            "message": (
                f"{len(low_rows)} ürün {th:g} adet eşiğinin altında."
                if low_rows
                else f"{th:g} eşiğinin altında stok yok."
            ),
        }
