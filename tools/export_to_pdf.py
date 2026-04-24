# -*- coding: utf-8 -*-
# patron.tool.export_to_pdf — Başka bir tool'un çıktısını PDF olarak üretir.
# Davranış export_to_excel ile simetriktir; sadece üretici metot farklı.

from odoo import models, api


class ExportToPdf(models.AbstractModel):
    _name = "patron.tool.export_to_pdf"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — PDF Export"

    tool_name = "export_to_pdf"
    tool_description = (
        "Başka bir tool'un çıktısını PDF dosyası olarak üretir ve indirme linki "
        "döndürür. KULLANIM: kullanıcı 'pdf olarak indir', 'raporu pdf yap', "
        "'çıktı al' tarzı istekler geldiğinde bu tool seçilir. source_tool: "
        "hangi tool'un sonucunun export edileceği. source_args: o tool'a "
        "geçilecek argümanlar. title: PDF başlığı (TR)."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "source_tool": {
                "type": "string",
                "description": "Çıktısı PDF'e dökülecek tool'un adı (registry'deki tool_name).",
            },
            "source_args": {
                "type": "object",
                "description": "source_tool'a geçilecek argümanlar. Boş dict olabilir.",
            },
            "title": {
                "type": "string",
                "description": "PDF başlığı (Türkçe).",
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
        filename = self._safe_filename(rpt_title) + ".pdf"

        service = self.env["patron.report.service"]
        pdf_bytes = service.build_pdf(
            title=rpt_title, rows=rows, aggregate=aggregate, meta=meta,
        )
        saved = service.save_attachment(pdf_bytes, filename, "application/pdf")

        return {
            "source_tool": source_tool,
            "title": rpt_title,
            "row_count": len(rows),
            "attachment_id": saved["id"],
            "download_url": saved["url"],
            "filename": saved["filename"],
            "size_bytes": saved["size"],
            "message": "PDF raporu hazır. İndirme linki: %s" % saved["url"],
        }

    @api.model
    def _safe_filename(self, text):
        import re
        tr_map = str.maketrans("çÇğĞıİöÖşŞüÜ", "cCgGiIoOsSuU")
        slug = (text or "rapor").translate(tr_map)
        slug = re.sub(r"[^A-Za-z0-9_-]+", "_", slug).strip("_")
        return slug[:80] or "patron_rapor"
