# -*- coding: utf-8 -*-
# Export (XLSX + PDF) tool'larının uçtan uca testi.
# Kaynak tool: get_sales_summary. Üretilen dosya ir.attachment'ta mı, boyut > 0 mı?

from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "patron")
class TestExportTools(TransactionCase):

    def setUp(self):
        super().setUp()
        self.registry_svc = self.env["patron.tool.registry"]
        self.Attachment = self.env["ir.attachment"]

    def _export(self, tool_name, source_tool="get_sales_summary", source_args=None, title=None):
        return self.registry_svc.dispatch(tool_name, {
            "source_tool": source_tool,
            "source_args": source_args or {"period": "month"},
            "title": title or "Test Raporu",
        })

    def test_export_excel_produces_attachment(self):
        r = self._export("export_to_excel")
        self.assertEqual(r["status"], "success", r.get("error"))
        d = r["data"]
        self.assertIn("download_url", d)
        self.assertTrue(d["filename"].endswith(".xlsx"))
        self.assertGreater(d["size_bytes"], 100)

        att = self.Attachment.browse(d["attachment_id"])
        self.assertTrue(att.exists())
        self.assertEqual(
            att.mimetype,
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    def test_export_pdf_produces_attachment(self):
        r = self._export("export_to_pdf")
        self.assertEqual(r["status"], "success", r.get("error"))
        d = r["data"]
        self.assertTrue(d["filename"].endswith(".pdf"))
        self.assertGreater(d["size_bytes"], 100)
        att = self.Attachment.browse(d["attachment_id"])
        self.assertEqual(att.mimetype, "application/pdf")

    def test_export_invalid_source_tool(self):
        r = self._export("export_to_excel", source_tool="yok_boyle_tool")
        # execute wrapper success döndürse de data.error set olmalı
        self.assertEqual(r["status"], "success")
        self.assertIn("error", r["data"])

    def test_export_cannot_target_itself(self):
        r = self._export("export_to_excel", source_tool="export_to_excel")
        self.assertIn("error", r["data"])
