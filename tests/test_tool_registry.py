# -*- coding: utf-8 -*-
# Tool registry dispatch ve schema çıktısı testleri.

from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "patron")
class TestToolRegistry(TransactionCase):

    def setUp(self):
        super().setUp()
        self.registry_svc = self.env["patron.tool.registry"]

    def test_known_tools_resolve(self):
        """KNOWN_TOOLS sözlüğündeki her model env'de var mı."""
        for tool_name, model_name in self.registry_svc.KNOWN_TOOLS.items():
            self.assertIn(
                model_name, self.env,
                f"Registry'de kayıtlı {tool_name} modeli env'de yok: {model_name}",
            )

    def test_get_all_schemas_shape(self):
        """Her schema Ollama formatında (type=function + function.name/desc/parameters)."""
        schemas = self.registry_svc.get_all_schemas()
        self.assertGreaterEqual(len(schemas), 15, "En az 15 tool bekleniyor")
        for s in schemas:
            self.assertEqual(s["type"], "function")
            fn = s["function"]
            self.assertTrue(fn["name"])
            self.assertTrue(fn["description"])
            self.assertIn("parameters", fn)

    def test_dispatch_unknown_tool(self):
        """Bilinmeyen tool error döndürür, exception fırlatmaz."""
        r = self.registry_svc.dispatch("hayali_tool", {})
        self.assertEqual(r["status"], "error")
        self.assertIn("Bilinmeyen tool", r["error"])

    def test_dispatch_sales_summary_runs(self):
        """get_sales_summary sorunsuz çalışıyor, data sözleşmesi doğru."""
        r = self.registry_svc.dispatch("get_sales_summary", {"period": "month"})
        self.assertEqual(r["status"], "success", r.get("error"))
        data = r["data"]
        self.assertIn("period", data)
        self.assertIn("rows", data)
        self.assertIn("aggregate", data)
        self.assertEqual(data["period"]["label"], "month")
