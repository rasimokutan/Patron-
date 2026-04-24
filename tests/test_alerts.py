# -*- coding: utf-8 -*-
# patron.alert evaluate_all + event akışı + acknowledge davranış testleri.

from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "patron")
class TestAlerts(TransactionCase):

    def setUp(self):
        super().setUp()
        self.Alert = self.env["patron.alert"]
        self.Event = self.env["patron.alert.event"]

    def test_default_rules_installed(self):
        """patron_alert_data.xml'den 3 varsayılan kural kurulmuş olmalı."""
        names = self.Alert.search([]).mapped("rule_type")
        self.assertIn("stock_low", names)
        self.assertIn("overdue", names)
        self.assertIn("revenue_drop", names)

    def test_cron_is_registered(self):
        cron = self.env.ref("patron.ir_cron_patron_alert", raise_if_not_found=False)
        self.assertTrue(cron, "patron.ir_cron_patron_alert tanımlı değil")
        self.assertEqual(cron.interval_type, "days")

    def test_evaluate_all_returns_int(self):
        """evaluate_all int döner, last_run + last_hit_count güncellenir."""
        hits = self.Alert.evaluate_all()
        self.assertIsInstance(hits, int)
        # Her aktif kural için last_run set edildi mi
        for rule in self.Alert.search([("active", "=", True)]):
            self.assertTrue(rule.last_run, f"{rule.name} last_run boş")

    def test_acknowledge_flow(self):
        """Yeni bir event oluştur → acknowledge=False → True yap."""
        rule = self.Alert.create({
            "name": "Test Alert",
            "rule_type": "stock_low",
            "threshold": 999999.0,  # hiçbir zaman tetiklenmez
        })
        ev = self.Event.create({
            "alert_id": rule.id,
            "summary": "Test summary",
        })
        self.assertFalse(ev.acknowledged)
        ev.acknowledged = True
        self.assertTrue(ev.acknowledged)

    def test_stock_low_rule_with_impossible_threshold(self):
        """Eşik 0 → hit 0 (qty > 0 ve qty < 0 imkansız)."""
        rule = self.Alert.create({
            "name": "Impossible",
            "rule_type": "stock_low",
            "threshold": 0.0,
        })
        hits = rule._evaluate()
        self.assertEqual(hits, [])
