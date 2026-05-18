# -*- coding: utf-8 -*-
# patron.tool.get_sales_forecast — Son N ay satış verisinden basit lineer projeksiyon.
# Ham veriden lineer regresyon ile gelecek M ayın tahmini hesaplanır.

from datetime import date

from odoo import models, api


class GetSalesForecast(models.AbstractModel):
    _name = "patron.tool.get_sales_forecast"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Satış Tahmini"

    tool_name = "get_sales_forecast"
    tool_description = (
        "Son N ay satış verisinden basit lineer regresyon ile gelecek M ayın satış tahminini "
        "döndürür. KULLANILACAK SORULAR: 'gelecek ay satış tahmini', 'forecast', "
        "'önümüzdeki 3 ay ne kadar satarız', 'satış projeksiyonu', 'satış trendi tahmini'. "
        "months_back: kaç aylık geçmiş kullanılacak (varsayılan 6, min 3, max 24). "
        "forecast_months: kaç ay ileri tahmin (varsayılan 3, min 1, max 12)."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "months_back": {"type": "integer", "default": 6},
            "forecast_months": {"type": "integer", "default": 3},
        },
        "required": [],
    }

    @api.model
    def run(self, months_back=None, forecast_months=None):
        n = max(3, min(int(months_back or 6), 24))
        m = max(1, min(int(forecast_months or 3), 12))

        today = date.today()
        # N ay öncesinin 1'i
        start_year = today.year
        start_month = today.month - n + 1
        while start_month <= 0:
            start_month += 12
            start_year -= 1
        start_str = date(start_year, start_month, 1).isoformat()

        SO = self.env["sale.order"]
        orders = SO.search([
            ("state", "in", ["sale", "done"]),
            ("date_order", ">=", start_str),
            ("date_order", "<=", today.isoformat() + " 23:59:59"),
        ])

        # Aylık toplam
        monthly = {}
        for o in orders:
            key = o.date_order.strftime("%Y-%m") if o.date_order else None
            if key:
                monthly[key] = monthly.get(key, 0.0) + o.amount_total

        # Sürekli ay etiketleri (eksik ayları 0 ile)
        labels = []
        y, mo = start_year, start_month
        for _ in range(n):
            labels.append(f"{y:04d}-{mo:02d}")
            mo += 1
            if mo > 12:
                mo = 1
                y += 1
        actuals = [monthly.get(lbl, 0.0) for lbl in labels]

        # Basit lineer regresyon: y = a*x + b
        xs = list(range(len(actuals)))
        nx = len(xs)
        if nx >= 2:
            mean_x = sum(xs) / nx
            mean_y = sum(actuals) / nx
            num = sum((xs[i] - mean_x) * (actuals[i] - mean_y) for i in range(nx))
            den = sum((xs[i] - mean_x) ** 2 for i in range(nx))
            a = num / den if den else 0.0
            b = mean_y - a * mean_x
        else:
            a, b = 0.0, (actuals[0] if actuals else 0.0)

        rows = []
        for i, lbl in enumerate(labels):
            rows.append({"month": lbl, "value": round(actuals[i], 2), "type": "actual"})

        # Forecast
        fy, fm = y, mo
        for i in range(m):
            fc_lbl = f"{fy:04d}-{fm:02d}"
            x = nx + i
            forecast = max(0.0, a * x + b)
            rows.append({"month": fc_lbl, "value": round(forecast, 2), "type": "forecast"})
            fm += 1
            if fm > 12:
                fm = 1
                fy += 1

        actual_total = sum(actuals)
        forecast_total = sum(r["value"] for r in rows if r["type"] == "forecast")

        return {
            "months_back": n,
            "forecast_months": m,
            "trend_slope": round(a, 2),
            "row_count": len(rows),
            "rows": rows,
            "aggregate": {
                "actual_total": round(actual_total, 2),
                "forecast_total": round(forecast_total, 2),
                "actual_avg_monthly": round(actual_total / nx, 2) if nx else 0.0,
            },
            "chart_hint": "line",
        }
