# -*- coding: utf-8 -*-
# patron.tool.get_inventory_turnover — Stok devir hızı (COGS / ortalama envanter).

from datetime import date

from odoo import models, api


class GetInventoryTurnover(models.AbstractModel):
    _name = "patron.tool.get_inventory_turnover"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Stok Devir Hızı"

    tool_name = "get_inventory_turnover"
    tool_description = (
        "Stok devir hızını (Inventory Turnover) ve gün cinsinden envanter günlerini hesaplar. "
        "Formül: COGS / ortalama envanter değeri. KULLANILACAK SORULAR: "
        "'stok devir hızı', 'envanter dönüş oranı', 'kaç günde stok dönüyor', "
        "'inventory turnover', 'days inventory'. period varsayılan year."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "period": {"type": "string", "enum": ["today", "week", "month", "quarter", "year"]},
            "start_date": {"type": "string"},
            "end_date": {"type": "string"},
        },
        "required": [],
    }

    @api.model
    def run(self, period=None, start_date=None, end_date=None):
        start, end = self._resolve_period(period or "year", start_date, end_date)

        # COGS — onaylı satış kalemlerinin maliyeti
        SOL = self.env["sale.order.line"]
        lines = SOL.search([
            ("order_id.state", "in", ["sale", "done"]),
            ("order_id.date_order", ">=", start),
            ("order_id.date_order", "<=", end + " 23:59:59"),
        ])
        cogs = sum(l.product_uom_qty * (l.product_id.standard_price or 0.0) for l in lines)

        # Mevcut stok değeri (basitleştirilmiş ortalama envanter)
        Quant = self.env["stock.quant"]
        quants = Quant.search([("location_id.usage", "=", "internal")])
        inventory_value = sum(q.quantity * (q.product_id.standard_price or 0.0) for q in quants)

        turnover = (cogs / inventory_value) if inventory_value else 0.0
        # Dönem gün sayısı
        sd = date.fromisoformat(start)
        ed = date.fromisoformat(end)
        period_days = max(1, (ed - sd).days + 1)
        # 365'e ölçekle (yıllık eşdeğer)
        annualized_turnover = turnover * (365.0 / period_days)
        days_inventory = (365.0 / annualized_turnover) if annualized_turnover else 0.0

        rows = [
            {"metric": "COGS (dönem)", "value": round(cogs, 2)},
            {"metric": "Mevcut Envanter Değeri", "value": round(inventory_value, 2)},
            {"metric": "Devir Hızı (dönem)", "value": round(turnover, 2)},
            {"metric": "Yıllık Devir Hızı (eşdeğer)", "value": round(annualized_turnover, 2)},
            {"metric": "Stok Günü (Days Inventory)", "value": round(days_inventory, 1)},
        ]

        risk = "düşük" if annualized_turnover >= 6 else "orta" if annualized_turnover >= 3 else "yüksek"

        return {
            "period": {"start": start, "end": end, "label": period or "year", "days": period_days},
            "row_count": len(rows),
            "rows": rows,
            "aggregate": {
                "cogs": round(cogs, 2),
                "inventory_value": round(inventory_value, 2),
                "turnover_period": round(turnover, 2),
                "turnover_annualized": round(annualized_turnover, 2),
                "days_inventory": round(days_inventory, 1),
            },
            "highlights": {
                "slow_movement_risk": risk,
                "interpretation": (
                    "Düşük devir = yavaş dönen stok = bağlı sermaye"
                    if annualized_turnover < 3 else
                    "Sağlıklı devir hızı"
                    if annualized_turnover < 12 else
                    "Hızlı devir = düşük stok riski (tedarik kesintisinde sorun olabilir)"
                ),
            },
            "chart_hint": "none",
        }
