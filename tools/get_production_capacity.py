# -*- coding: utf-8 -*-
# patron.tool.get_production_capacity — Bir mamul için BOM × hammadde stoku
# kullanarak max üretilebilir adedi hesaplar (kapasite/türetilmiş hesap).

from odoo import models, api


class GetProductionCapacity(models.AbstractModel):
    _name = "patron.tool.get_production_capacity"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Üretim Kapasitesi (BOM × Stok)"

    tool_name = "get_production_capacity"
    tool_description = (
        "Bir mamul ürün için elimizdeki hammadde stoklarıyla MAX kaç adet üretilebileceğini "
        "hesaplar. KULLANILACAK SORULAR: 'Elimizdeki hammaddeyle kaç X üretebiliriz', "
        "'Stoktaki malzemeyle kaç tane Y yapabiliriz', 'X için kaç adet üretim kapasitemiz var', "
        "'Hangi hammadde dar boğaz', 'En kısıtlayıcı bileşen hangisi', 'kapasite' kelimesi geçen "
        "her soru. BOM'daki her bileşen için stock/qty_per_unit hesaplar, MIN'ini döndürür "
        "(en kısıtlayıcı bileşen). product_name zorunludur."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "product_name": {
                "type": "string",
                "description": "Mamul ürün adı (ilike). Örn. 'Basic T-Shirt'.",
            },
        },
        "required": ["product_name"],
    }

    @api.model
    def run(self, product_name=None):
        if not product_name or not str(product_name).strip():
            return {
                "rows": [],
                "row_count": 0,
                "message": "Ürün adı belirtilmedi.",
                "chart_hint": "none",
            }

        Bom = self.env["mrp.bom"]
        Product = self.env["product.product"]
        Template = self.env["product.template"]
        Quant = self.env["stock.quant"]

        # 1) Mamulü bul
        product = Product.search(
            [("name", "ilike", product_name), ("active", "=", True)], limit=1,
        )
        product_label = product_name
        bom = Bom
        if product:
            product_label = product.display_name
            bom = Bom.search([
                "|", ("product_id", "=", product.id),
                "&", ("product_id", "=", False),
                     ("product_tmpl_id", "=", product.product_tmpl_id.id),
            ], limit=1)
        if not bom:
            tmpl = Template.search(
                [("name", "ilike", product_name), ("active", "=", True)], limit=1,
            )
            if tmpl:
                product_label = tmpl.display_name
                bom = Bom.search(
                    [("product_tmpl_id", "=", tmpl.id), ("active", "=", True)],
                    limit=1,
                )

        if not bom:
            return {
                "rows": [],
                "row_count": 0,
                "message": f"'{product_label}' için aktif BOM bulunamadı.",
                "chart_hint": "none",
            }

        # 2) BOM bileşenleri için her birinin mevcut stok / birim ihtiyacı oranını hesapla
        bom_qty = bom.product_qty or 1.0
        rows = []
        max_producible = None
        bottleneck = None

        for line in bom.bom_line_ids:
            comp = line.product_id
            qty_per_unit = (line.product_qty or 0.0) / bom_qty if bom_qty else 0.0
            if qty_per_unit <= 0:
                continue
            # Mevcut stok — tüm internal location'larda toplam
            quants = Quant.search([
                ("product_id", "=", comp.id),
                ("location_id.usage", "=", "internal"),
            ])
            on_hand = sum(quants.mapped("quantity"))
            producible = int(on_hand // qty_per_unit) if qty_per_unit > 0 else 0
            rows.append({
                "Bileşen": comp.display_name,
                "Birim İhtiyaç": round(qty_per_unit, 4),
                "Mevcut Stok": round(on_hand, 2),
                "Birim": comp.uom_id.name or "",
                "Üretilebilir": producible,
            })
            if max_producible is None or producible < max_producible:
                max_producible = producible
                bottleneck = comp.display_name

        if max_producible is None:
            return {
                "rows": rows,
                "row_count": len(rows),
                "message": f"'{product_label}' BOM'unda ölçülebilir bileşen bulunamadı.",
                "chart_hint": "none",
            }

        return {
            "rows": rows,
            "row_count": len(rows),
            "aggregate": {
                "max_producible_units": max_producible,
                "bottleneck_component": bottleneck,
                "product": product_label,
            },
            "highlights": [
                f"Mevcut stoklarla en fazla {max_producible} adet {product_label} üretilebilir.",
                f"Dar boğaz bileşen: {bottleneck}",
            ],
            "message": (
                f"{product_label}: max {max_producible} adet üretilebilir "
                f"(kısıtlayan bileşen: {bottleneck})."
            ),
            "chart_hint": "bar",
        }
