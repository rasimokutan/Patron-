# -*- coding: utf-8 -*-
# patron.tool.get_seasonality_analysis — Aylık satış örüntüsü, yıllar üstü karşılaştırmalı.

from datetime import date

from odoo import models, api


class GetSeasonalityAnalysis(models.AbstractModel):
    _name = "patron.tool.get_seasonality_analysis"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Mevsimsellik Analizi"

    tool_name = "get_seasonality_analysis"
    tool_description = (
        "Son N yılın aylık satış toplamlarını bir tablo halinde verir; her ay için yıllar üstü "
        "karşılaştırma + ortalama. KULLANILACAK SORULAR: 'mevsimsellik analizi', 'aylık örüntü', "
        "'her yıl hangi ayda satış artıyor', 'seasonal pattern', 'hangi aylar düşüyor', "
        "'yıllık trend karşılaştırma', 'YoY aylık karşılaştırma'. "
        "years_back: kaç yıl geri (varsayılan 3, min 2, max 5)."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "years_back": {"type": "integer", "default": 3},
        },
        "required": [],
    }

    @api.model
    def run(self, years_back=None):
        n = max(2, min(int(years_back or 3), 5))
        today = date.today()
        years = list(range(today.year - n + 1, today.year + 1))

        SO = self.env["sale.order"]
        start = date(years[0], 1, 1).isoformat()
        end = today.isoformat() + " 23:59:59"
        orders = SO.search([
            ("state", "in", ["sale", "done"]),
            ("date_order", ">=", start),
            ("date_order", "<=", end),
        ])

        # year, month -> total
        grid = {y: {m: 0.0 for m in range(1, 13)} for y in years}
        for o in orders:
            if not o.date_order:
                continue
            y = o.date_order.year
            m = o.date_order.month
            if y in grid:
                grid[y][m] += o.amount_total

        month_names = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
                       "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]

        rows = []
        for m in range(1, 13):
            row = {"month": month_names[m - 1]}
            values = []
            for y in years:
                v = grid[y][m]
                row[str(y)] = round(v, 2)
                if v > 0 or (y == today.year and m > today.month):
                    pass
                values.append(v)
            avg = sum(values) / len(values) if values else 0.0
            row["avg"] = round(avg, 2)
            rows.append(row)

        # Pik ay tespiti (ortalamaya göre)
        peak = max(rows, key=lambda r: r["avg"])
        trough = min(rows, key=lambda r: r["avg"])

        return {
            "years": years,
            "row_count": 12,
            "rows": rows,
            "aggregate": {
                "peak_month": peak["month"],
                "peak_avg": peak["avg"],
                "trough_month": trough["month"],
                "trough_avg": trough["avg"],
                "seasonality_ratio": round(peak["avg"] / trough["avg"], 2) if trough["avg"] else 0.0,
            },
            "highlights": {
                "interpretation": (
                    f"Pik ay: {peak['month']} ({peak['avg']:,.0f}). "
                    f"Düşük ay: {trough['month']} ({trough['avg']:,.0f}). "
                    f"Pik/dip oranı: {round(peak['avg'] / trough['avg'], 2) if trough['avg'] else 0.0}x."
                ),
            },
            "chart_hint": "line",
        }
