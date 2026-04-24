# -*- coding: utf-8 -*-
# patron.alert — Proaktif uyarı kuralları.
# Kurallar basit eşik-tabanlıdır: stok_alti, vade_gecen, ciro_dususu.
# Cron (patron.alert.cron) günde bir kez `evaluate_all()` çağırır; eşlenen
# kurallar için `patron.alert.event` kayıtları oluşur ve tetik zamanı damgalanır.
# Kullanıcıya bildirim: mail.message (Patron grubu takibinde).

import logging
from datetime import date, timedelta

from odoo import api, fields, models

_logger = logging.getLogger(__name__)

RULE_TYPES = [
    ("stock_low", "Stok Altı (ürün miktarı eşiğin altında)"),
    ("overdue", "Vadesi Geçen Fatura (gün > eşik)"),
    ("revenue_drop", "Ciro Düşüşü (geçen aya göre % düşüş)"),
]


class PatronAlert(models.Model):
    _name = "patron.alert"
    _description = "PATRON! Uyarı Kuralı"
    _order = "active desc, sequence, id"

    name = fields.Char(required=True, help="Kuralın insan tarafından okunabilir adı.")
    rule_type = fields.Selection(RULE_TYPES, required=True, default="stock_low")
    threshold = fields.Float(
        required=True, default=10.0,
        help=(
            "Rule-type'a göre anlamı değişir: "
            "stock_low→minimum adet, overdue→gün, revenue_drop→yüzde (0-100)."
        ),
    )
    active = fields.Boolean(default=True)
    sequence = fields.Integer(default=10)
    last_run = fields.Datetime(help="Son değerlendirme zamanı.")
    last_hit_count = fields.Integer(help="Son değerlendirmede tetiklenen satır sayısı.")
    notes = fields.Text()

    # -----------------------------------------------------------
    # BEHAVIOR
    # -----------------------------------------------------------
    @api.model
    def evaluate_all(self):
        """Tüm aktif kuralları sırayla değerlendirir. Cron bu metodu çağırır."""
        total_events = 0
        for rule in self.search([("active", "=", True)]):
            try:
                hits = rule._evaluate()
            except Exception:
                _logger.exception("PATRON! alert '%s' değerlendirme hatası", rule.name)
                continue
            rule.write({
                "last_run": fields.Datetime.now(),
                "last_hit_count": len(hits),
            })
            for hit in hits:
                self.env["patron.alert.event"].create({
                    "alert_id": rule.id,
                    "summary": hit.get("summary") or "",
                    "payload": str(hit.get("payload") or {}),
                })
                total_events += 1
        _logger.info("PATRON! alert cron: %s yeni uyarı olayı üretildi", total_events)
        return total_events

    def _evaluate(self):
        """Kuralı tipe göre değerlendirir, tetiklenen satırların listesini döndürür.

        Her satır: {"summary": str, "payload": dict}
        """
        self.ensure_one()
        if self.rule_type == "stock_low":
            return self._eval_stock_low()
        if self.rule_type == "overdue":
            return self._eval_overdue()
        if self.rule_type == "revenue_drop":
            return self._eval_revenue_drop()
        return []

    # ---- Stok altı ----
    def _eval_stock_low(self):
        Product = self.env["product.product"]
        products = Product.search([
            ("type", "=", "product"),
            ("qty_available", "<", self.threshold),
            ("qty_available", ">", 0),  # hiç olmayan ürünü uyarı değil
        ], limit=100)
        out = []
        for p in products:
            out.append({
                "summary": "Stok altı: %s (%.1f adet, eşik %s)" % (
                    p.display_name, p.qty_available, self.threshold,
                ),
                "payload": {"product_id": p.id, "qty": p.qty_available},
            })
        return out

    # ---- Vadesi geçen ----
    def _eval_overdue(self):
        cutoff = date.today() - timedelta(days=int(self.threshold))
        Move = self.env["account.move"]
        moves = Move.search([
            ("move_type", "in", ["out_invoice", "in_invoice"]),
            ("state", "=", "posted"),
            ("payment_state", "in", ["not_paid", "partial"]),
            ("invoice_date_due", "<", cutoff.isoformat()),
        ], limit=100)
        out = []
        for m in moves:
            gun = (date.today() - fields.Date.to_date(m.invoice_date_due)).days
            out.append({
                "summary": "Vade aştı: %s — %s gün, kalan %.2f" % (
                    m.name, gun, m.amount_residual,
                ),
                "payload": {
                    "move_id": m.id,
                    "partner_id": m.partner_id.id,
                    "days_overdue": gun,
                    "residual": m.amount_residual,
                },
            })
        return out

    # ---- Ciro düşüşü ----
    def _eval_revenue_drop(self):
        today = date.today()
        this_m_start = today.replace(day=1)
        prev_m_end = this_m_start - timedelta(days=1)
        prev_m_start = prev_m_end.replace(day=1)

        Order = self.env["sale.order"]
        base_domain = [("state", "in", ["sale", "done"])]
        prev = sum(Order.search(base_domain + [
            ("date_order", ">=", prev_m_start.isoformat()),
            ("date_order", "<=", prev_m_end.isoformat()),
        ]).mapped("amount_total"))
        this = sum(Order.search(base_domain + [
            ("date_order", ">=", this_m_start.isoformat()),
            ("date_order", "<=", today.isoformat()),
        ]).mapped("amount_total"))

        if prev <= 0:
            return []
        drop_pct = (prev - this) / prev * 100.0
        if drop_pct >= self.threshold:
            return [{
                "summary": "Ciro düşüşü: geçen ay %.2f → bu ay %.2f (-%%%.1f)" % (
                    prev, this, drop_pct,
                ),
                "payload": {
                    "prev_total": prev, "this_total": this, "drop_pct": drop_pct,
                },
            }]
        return []


class PatronAlertEvent(models.Model):
    _name = "patron.alert.event"
    _description = "PATRON! Uyarı Olayı (tetiklenmiş kural kaydı)"
    _order = "triggered_at desc, id desc"

    alert_id = fields.Many2one("patron.alert", required=True, ondelete="cascade", index=True)
    triggered_at = fields.Datetime(default=fields.Datetime.now, required=True)
    summary = fields.Char(required=True)
    payload = fields.Text(help="Ham tetik verisi (debug).")
    acknowledged = fields.Boolean(default=False)
