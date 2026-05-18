# -*- coding: utf-8 -*-
# patron.tool.get_inactive_customers — Son N gündür sipariş vermeyen müşteriler (churn riski).

from datetime import date, timedelta

from odoo import models, api


class GetInactiveCustomers(models.AbstractModel):
    _name = "patron.tool.get_inactive_customers"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Pasif Müşteriler"

    tool_name = "get_inactive_customers"
    tool_description = (
        "Son N gündür sipariş vermeyen ama önceden satışı olan müşterileri listeler (churn riski). "
        "KULLANILACAK SORULAR: 'churn riski', 'pasif müşteriler', 'son 90 gündür sipariş vermeyenler', "
        "'kayıp müşteri adayları', 'X gündür gelmeyen müşteriler', 'inactive customers'. "
        "days_inactive: kaç gündür sipariş yok (varsayılan 90). "
        "min_lifetime_revenue: bu eşiğin altındaki müşteriler hariç (varsayılan 0)."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "days_inactive": {"type": "integer", "default": 90},
            "min_lifetime_revenue": {"type": "number", "default": 0.0},
            "limit": {"type": "integer", "default": 50},
        },
        "required": [],
    }

    @api.model
    def run(self, days_inactive=None, min_lifetime_revenue=None, limit=None):
        d = max(1, int(days_inactive or 90))
        min_rev = float(min_lifetime_revenue or 0.0)
        row_limit = max(1, min(int(limit or 50), 500))

        cutoff = (date.today() - timedelta(days=d)).isoformat()

        SO = self.env["sale.order"]
        # Tüm onaylı satışlar
        all_orders = SO.search([("state", "in", ["sale", "done"])])
        agg = {}
        for o in all_orders:
            pid = o.partner_id.id
            if pid not in agg:
                agg[pid] = {
                    "partner": o.partner_id.display_name,
                    "lifetime_revenue": 0.0,
                    "order_count": 0,
                    "last_order_date": None,
                }
            agg[pid]["lifetime_revenue"] += o.amount_total
            agg[pid]["order_count"] += 1
            if o.date_order and (
                agg[pid]["last_order_date"] is None
                or o.date_order > agg[pid]["last_order_date"]
            ):
                agg[pid]["last_order_date"] = o.date_order

        today = date.today()
        rows = []
        for v in agg.values():
            if not v["last_order_date"]:
                continue
            last_d = v["last_order_date"].date() if hasattr(v["last_order_date"], "date") else v["last_order_date"]
            days_since = (today - last_d).days
            if days_since < d:
                continue
            if v["lifetime_revenue"] < min_rev:
                continue
            rows.append({
                "partner": v["partner"],
                "last_order_date": str(last_d),
                "days_since": days_since,
                "lifetime_revenue": round(v["lifetime_revenue"], 2),
                "order_count": v["order_count"],
            })

        rows.sort(key=lambda r: r["lifetime_revenue"], reverse=True)
        rows = rows[:row_limit]

        return {
            "days_inactive_threshold": d,
            "row_count": len(rows),
            "rows": rows,
            "aggregate": {
                "inactive_customer_count": len(rows),
                "lost_lifetime_revenue": round(sum(r["lifetime_revenue"] for r in rows), 2),
            },
            "highlights": {
                "interpretation": (
                    f"{len(rows)} müşteri en az {d} gündür sipariş vermedi; "
                    f"toplam yaşamboyu cirosu {round(sum(r['lifetime_revenue'] for r in rows), 2):,.0f} TL."
                    if rows else
                    f"Son {d} günde tüm aktif müşteriler sipariş vermiş — churn yok."
                ),
            },
            "chart_hint": "bar" if len(rows) > 1 else "none",
        }
