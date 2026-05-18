# -*- coding: utf-8 -*-
# patron.tool.get_bom — Bir mamul ürünün üretim reçetesini (mrp.bom) döndürür.
# Salt okunur: mrp.bom + mrp.bom.line üzerinde search_read.

from odoo import models, api


class GetBom(models.AbstractModel):
    _name = "patron.tool.get_bom"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Üretim Reçetesi (BOM)"

    tool_name = "get_bom"
    tool_description = (
        "Bir mamul ürünün üretim reçetesini (Bill of Materials, BOM) döndürür. "
        "KULLANILACAK SORULAR — bu kalıplarda BU TOOL seçilir: "
        "'X ürünün reçetesi nedir', 'X için hangi hammaddeler gerekiyor', "
        "'X üretmek için ne kadar malzeme lazım', 'X reçetesini göster', "
        "'BOM göster', 'üretim formülü', 'kompozisyonu nedir'. "
        "DİKKAT: 'üretim emri' / 'üretim pipeline' soruları get_production_pipeline'a gider; "
        "bu tool sadece RECETE/BOM bileşenleri içindir. "
        "qty parametresi istenen üretim miktarıdır; bileşen miktarları bununla çarpılır "
        "(varsayılan 1). product_name zorunludur."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "product_name": {
                "type": "string",
                "description": "Mamul ürün adı veya bir parçası (ilike). Örn. 'Basic T-Shirt'.",
            },
            "qty": {
                "type": "number",
                "description": "İstenen üretim miktarı (varsayılan 1).",
                "default": 1.0,
            },
        },
        "required": ["product_name"],
    }

    @api.model
    def run(self, product_name=None, qty=None):
        if not product_name or not str(product_name).strip():
            return {
                "rows": [],
                "row_count": 0,
                "message": "Ürün adı belirtilmedi.",
                "chart_hint": "none",
            }

        try:
            qty_factor = float(qty) if qty is not None else 1.0
        except (TypeError, ValueError):
            qty_factor = 1.0
        if qty_factor <= 0:
            qty_factor = 1.0

        Bom = self.env["mrp.bom"]
        Product = self.env["product.product"]
        Template = self.env["product.template"]

        # 1) Önce product.product üzerinde ara, sonra template fallback
        product = Product.search(
            [("name", "ilike", product_name)], limit=1,
        )
        bom = Bom
        product_label = product.display_name if product else product_name

        if product:
            bom = Bom.search(
                ["|", ("product_id", "=", product.id),
                 "&", ("product_id", "=", False),
                      ("product_tmpl_id", "=", product.product_tmpl_id.id)],
                limit=1,
            )

        if not bom:
            tmpl = Template.search([("name", "ilike", product_name)], limit=1)
            if tmpl:
                product_label = tmpl.display_name
                bom = Bom.search([("product_tmpl_id", "=", tmpl.id)], limit=1)

        if not bom:
            return {
                "product": product_label,
                "rows": [],
                "row_count": 0,
                "message": "Bu ürün için tanımlı bir üretim reçetesi bulunamadı.",
                "chart_hint": "none",
            }

        # 2) BOM satırlarını oku
        rows = []
        for line in bom.bom_line_ids:
            qty_per_unit = line.product_qty / (bom.product_qty or 1.0)
            rows.append({
                "component": line.product_id.display_name,
                "qty_per_unit": round(qty_per_unit, 4),
                "qty_total": round(qty_per_unit * qty_factor, 4),
                "uom": line.product_uom_id.name or "",
            })

        bom_type_label = dict(bom._fields["type"].selection).get(bom.type, bom.type or "normal")

        return {
            "product": product_label,
            "bom_qty": bom.product_qty,
            "bom_uom": bom.product_uom_id.name or "",
            "bom_type": bom_type_label,
            "requested_qty": qty_factor,
            "row_count": len(rows),
            "rows": rows,
            "highlights": {
                "component_count": len(rows),
                "bom_code": bom.code or "",
            },
            "chart_hint": "none",
            "message": (
                "Birden fazla reçete tanımlı, ilk eşleşen kullanıldı."
                if self.env["mrp.bom"].search_count(
                    [("product_tmpl_id", "=", bom.product_tmpl_id.id)]
                ) > 1
                else None
            ),
        }
