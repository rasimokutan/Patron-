# -*- coding: utf-8 -*-
# patron.tool.export_to_excel — Başka bir tool'u çalıştırır ve çıktısını XLSX
# dosyasına döker. Kullanıcı "bu raporu excel indir" dediğinde LLM bu tool'u
# source_tool + source_args ile çağırır; dosya ir.attachment'a kaydedilir.

from odoo import models, api


class ExportToExcel(models.AbstractModel):
    _name = "patron.tool.export_to_excel"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Excel Export"

    tool_name = "export_to_excel"
    tool_description = (
        "Başka bir tool'un çıktısını Excel (.xlsx) dosyası olarak üretir ve "
        "indirme linki döndürür. KULLANIM: kullanıcı 'excel indir', 'xlsx olarak "
        "dışa aktar', 'tabloyu kaydet' tarzı istekler geldiğinde bu tool seçilir. "
        "source_tool: hangi tool'un sonucunun export edileceği (örn. "
        "'get_sales_summary', 'get_top_customers'). source_args: o tool'a "
        "geçilecek argümanlar (örn. {\"period\":\"month\",\"operation\":\"ranking\"}). "
        "title: dosya başlığı/adı (TR)."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "source_tool": {
                "type": "string",
                "description": "Çıktısı export edilecek tool'un adı (registry'deki tool_name).",
            },
            "source_args": {
                "type": "object",
                "description": "source_tool'a geçilecek argümanlar. Boş dict de olabilir.",
            },
            "title": {
                "type": "string",
                "description": "Rapor başlığı ve dosya adı tabanı (Türkçe).",
            },
        },
        "required": ["source_tool"],
    }

    @api.model
    def run(self, source_tool=None, source_args=None, title=None):
        if not source_tool:
            return {"error": "source_tool zorunludur."}

        registry = self.env["patron.tool.registry"]
        if source_tool == self.tool_name or source_tool not in registry.KNOWN_TOOLS:
            return {"error": "Geçersiz source_tool: %s" % source_tool}

        result = registry.dispatch(source_tool, source_args or {})
        if result.get("status") != "success":
            return {
                "error": "Kaynak tool hata verdi: %s" % (result.get("error") or "bilinmiyor"),
            }

        data = result.get("data") or {}
        rows = data.get("rows") or []
        aggregate = data.get("aggregate")
        period = data.get("period") or {}
        meta = ""
        if period.get("start") and period.get("end"):
            meta = "Dönem: %s → %s" % (period.get("start"), period.get("end"))

        rpt_title = title or ("PATRON! Raporu — %s" % source_tool)
        filename = self._safe_filename(rpt_title) + ".xlsx"

        service = self.env["patron.report.service"]
        xlsx_bytes = service.build_xlsx(
            title=rpt_title, rows=rows, aggregate=aggregate, meta=meta,
        )
        saved = service.save_attachment(
            xlsx_bytes, filename,
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

        return {
            "source_tool": source_tool,
            "title": rpt_title,
            "row_count": len(rows),
            "attachment_id": saved["id"],
            "download_url": saved["url"],
            "filename": saved["filename"],
            "size_bytes": saved["size"],
            "message": "Excel raporu hazır. İndirme linki: %s" % saved["url"],
        }

    @api.model
    def _safe_filename(self, text):
        import re
        # Türkçe karakterleri basit latinize et
        tr_map = str.maketrans("çÇğĞıİöÖşŞüÜ", "cCgGiIoOsSuU")
        slug = (text or "rapor").translate(tr_map)
        slug = re.sub(r"[^A-Za-z0-9_-]+", "_", slug).strip("_")
        return slug[:80] or "patron_rapor"
