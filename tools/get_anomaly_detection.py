# -*- coding: utf-8 -*-
# patron.tool.get_anomaly_detection — Aylık satışta standart sapma temelli aykırı değer tespiti.

import math
from datetime import date

from odoo import models, api


class GetAnomalyDetection(models.AbstractModel):
    _name = "patron.tool.get_anomaly_detection"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Anomali Tespiti"

    tool_name = "get_anomaly_detection"
    tool_description = (
        "Son N ay satış (veya alım) verisinde ortalama ± k×standart sapma eşiğini aşan "
        "aylık aykırı değerleri tespit eder. KULLANILACAK SORULAR: 'aykırı değer', "
        "'anormal satış', 'beklenmedik düşüş veya artış', 'anomaly detection', "
        "'olağandışı dönem', 'outlier'. "
        "domain: 'sales' (satış, varsayılan) veya 'purchase' (alım). "
        "months: kaç ay geri (varsayılan 12). sigma: eşik standart sapma (varsayılan 2.0)."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "domain": {"type": "string", "enum": ["sales", "purchase"], "default": "sales"},
            "months": {"type": "integer", "default": 12},
            "sigma": {"type": "number", "default": 2.0},
        },
        "required": [],
    }

    @api.model
    def run(self, domain=None, months=None, sigma=None):
        dom = domain if domain in ("sales", "purchase") else "sales"
        n = max(3, min(int(months or 12), 36))
        k = float(sigma or 2.0)

        today = date.today()
        start_year = today.year
        start_month = today.month - n + 1
        while start_month <= 0:
            start_month += 12
            start_year -= 1
        start_str = date(start_year, start_month, 1).isoformat()
        end_str = today.isoformat() + " 23:59:59"

        if dom == "sales":
            Model = self.env["sale.order"]
            states = ["sale", "done"]
        else:
            Model = self.env["purchase.order"]
            states = ["purchase", "done"]

        orders = Model.search([
            ("state", "in", states),
            ("date_order", ">=", start_str),
            ("date_order", "<=", end_str),
        ])

        # Aylık toplam
        monthly = {}
        for o in orders:
            if not o.date_order:
                continue
            key = o.date_order.strftime("%Y-%m")
            monthly[key] = monthly.get(key, 0.0) + o.amount_total

        # Sürekli ay etiketleri
        labels = []
        y, mo = start_year, start_month
        for _ in range(n):
            labels.append(f"{y:04d}-{mo:02d}")
            mo += 1
            if mo > 12:
                mo = 1
                y += 1
        values = [monthly.get(lbl, 0.0) for lbl in labels]

        # Ortalama + standart sapma (sample, n-1)
        nv = len(values)
        mean = sum(values) / nv if nv else 0.0
        if nv > 1:
            var = sum((v - mean) ** 2 for v in values) / (nv - 1)
            std = math.sqrt(var)
        else:
            std = 0.0
        upper = mean + k * std
        lower = max(0.0, mean - k * std)

        rows = []
        anomalies = []
        for lbl, v in zip(labels, values):
            dev = (v - mean) / std if std else 0.0
            is_anom = (v > upper) or (v < lower)
            row = {
                "month": lbl,
                "value": round(v, 2),
                "deviation_sigma": round(dev, 2),
                "is_anomaly": is_anom,
                "type": ("yüksek" if v > upper else "düşük") if is_anom else "normal",
            }
            rows.append(row)
            if is_anom:
                anomalies.append(row)

        return {
            "domain": dom,
            "months": n,
            "sigma_threshold": k,
            "row_count": len(rows),
            "rows": rows,
            "aggregate": {
                "mean": round(mean, 2),
                "std": round(std, 2),
                "upper_bound": round(upper, 2),
                "lower_bound": round(lower, 2),
                "anomaly_count": len(anomalies),
            },
            "highlights": {
                "interpretation": (
                    f"{len(anomalies)} ay aykırı: " + ", ".join(
                        f"{a['month']} ({a['type']})" for a in anomalies
                    ) if anomalies else
                    "Aykırı ay tespit edilmedi; satışlar tutarlı."
                ),
            },
            "chart_hint": "line",
        }
