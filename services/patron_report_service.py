# -*- coding: utf-8 -*-
# patron.report.service — Tool çıktılarını XLSX ve PDF olarak üretir.
# Generic girdi sözleşmesi: title, rows (list[dict]), columns (list[str] | None),
# aggregate (dict | None). xlsxwriter + reportlab kullanır; sonuç ir.attachment
# olarak kaydedilir ve indirme URL'i döndürülür.

import base64
import io
import logging
from datetime import datetime

from odoo import api, models

_logger = logging.getLogger(__name__)


class PatronReportService(models.AbstractModel):
    _name = "patron.report.service"
    _description = "PATRON! Rapor Servisi (XLSX + PDF)"

    # -----------------------------------------------------------
    # ORTAK YARDIMCI — rows'tan sütunları çıkar
    # -----------------------------------------------------------
    @api.model
    def _infer_columns(self, rows, columns=None):
        if columns:
            return list(columns)
        if not rows:
            return []
        # Dict anahtarlarını ilk satırın sırasıyla al
        first = rows[0]
        if isinstance(first, dict):
            return list(first.keys())
        return []

    @api.model
    def _format_cell(self, value):
        if value is None:
            return ""
        if isinstance(value, (int, float)):
            return value
        return str(value)

    # -----------------------------------------------------------
    # XLSX
    # -----------------------------------------------------------
    @api.model
    def build_xlsx(self, title, rows, columns=None, aggregate=None, meta=None):
        """Verilen satırlardan XLSX üretir, bytes döndürür."""
        try:
            import xlsxwriter  # noqa: WPS433
        except ImportError as exc:
            raise RuntimeError(
                "xlsxwriter kütüphanesi kurulu değil. `pip install xlsxwriter`"
            ) from exc

        rows = rows or []
        cols = self._infer_columns(rows, columns)

        buf = io.BytesIO()
        workbook = xlsxwriter.Workbook(buf, {"in_memory": True})
        ws = workbook.add_worksheet("Rapor")

        title_fmt = workbook.add_format({"bold": True, "font_size": 14})
        header_fmt = workbook.add_format(
            {"bold": True, "bg_color": "#2d3436", "font_color": "#ffffff", "border": 1}
        )
        cell_fmt = workbook.add_format({"border": 1})
        num_fmt = workbook.add_format({"border": 1, "num_format": "#,##0.00"})
        meta_fmt = workbook.add_format({"italic": True, "font_color": "#636e72"})

        ws.write(0, 0, title or "PATRON! Raporu", title_fmt)
        ws.write(1, 0, f"Üretim: {datetime.now().strftime('%Y-%m-%d %H:%M')}", meta_fmt)
        if meta:
            ws.write(2, 0, str(meta)[:200], meta_fmt)

        start_row = 4
        for ci, col in enumerate(cols):
            ws.write(start_row, ci, str(col), header_fmt)
            ws.set_column(ci, ci, max(12, min(40, len(str(col)) + 8)))

        for ri, row in enumerate(rows, start=start_row + 1):
            for ci, col in enumerate(cols):
                val = row.get(col) if isinstance(row, dict) else None
                if isinstance(val, (int, float)):
                    ws.write_number(ri, ci, val, num_fmt)
                else:
                    ws.write(ri, ci, self._format_cell(val), cell_fmt)

        # Agregat blok (altta)
        if aggregate and isinstance(aggregate, dict):
            agg_row = start_row + len(rows) + 3
            ws.write(agg_row, 0, "Özet", title_fmt)
            for i, (k, v) in enumerate(aggregate.items()):
                ws.write(agg_row + 1 + i, 0, str(k), header_fmt)
                if isinstance(v, (int, float)):
                    ws.write_number(agg_row + 1 + i, 1, v, num_fmt)
                else:
                    ws.write(agg_row + 1 + i, 1, self._format_cell(v), cell_fmt)

        workbook.close()
        buf.seek(0)
        return buf.getvalue()

    # -----------------------------------------------------------
    # PDF
    # -----------------------------------------------------------
    @api.model
    def build_pdf(self, title, rows, columns=None, aggregate=None, meta=None):
        """Verilen satırlardan PDF üretir, bytes döndürür."""
        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import A4, landscape
            from reportlab.lib.styles import getSampleStyleSheet
            from reportlab.lib.units import cm
            from reportlab.platypus import (
                SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
            )
        except ImportError as exc:
            raise RuntimeError(
                "reportlab kütüphanesi kurulu değil. `pip install reportlab`"
            ) from exc

        rows = rows or []
        cols = self._infer_columns(rows, columns)

        buf = io.BytesIO()
        # 5+ sütunda yatay
        page = landscape(A4) if len(cols) > 5 else A4
        doc = SimpleDocTemplate(
            buf, pagesize=page,
            leftMargin=1.2 * cm, rightMargin=1.2 * cm,
            topMargin=1.2 * cm, bottomMargin=1.2 * cm,
            title=title or "PATRON! Raporu",
        )
        styles = getSampleStyleSheet()
        story = []

        story.append(Paragraph(title or "PATRON! Raporu", styles["Title"]))
        story.append(Paragraph(
            f"Üretim: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            styles["Italic"],
        ))
        if meta:
            story.append(Paragraph(str(meta)[:300], styles["Italic"]))
        story.append(Spacer(1, 0.4 * cm))

        if cols and rows:
            table_data = [[str(c) for c in cols]]
            for row in rows:
                if isinstance(row, dict):
                    table_data.append([
                        self._format_pdf_cell(row.get(c)) for c in cols
                    ])
            tbl = Table(table_data, repeatRows=1)
            tbl.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2d3436")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1),
                 [colors.whitesmoke, colors.HexColor("#f1f2f6")]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]))
            story.append(tbl)
        else:
            story.append(Paragraph("Veri bulunamadı.", styles["BodyText"]))

        # Agregat
        if aggregate and isinstance(aggregate, dict):
            story.append(Spacer(1, 0.6 * cm))
            story.append(Paragraph("<b>Özet</b>", styles["Heading3"]))
            agg_rows = [[str(k), self._format_pdf_cell(v)] for k, v in aggregate.items()]
            if agg_rows:
                atbl = Table(agg_rows, colWidths=[6 * cm, 6 * cm])
                atbl.setStyle(TableStyle([
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#dfe6e9")),
                ]))
                story.append(atbl)

        doc.build(story)
        buf.seek(0)
        return buf.getvalue()

    @api.model
    def _format_pdf_cell(self, value):
        if value is None:
            return ""
        if isinstance(value, float):
            try:
                return f"{value:,.2f}".replace(",", " ").replace(".", ",").replace(" ", ".")
            except Exception:
                return str(value)
        if isinstance(value, int):
            try:
                return f"{value:,}".replace(",", ".")
            except Exception:
                return str(value)
        return str(value)

    # -----------------------------------------------------------
    # ATTACHMENT KAYIT
    # -----------------------------------------------------------
    @api.model
    def save_attachment(self, file_bytes, filename, mimetype):
        """ir.attachment olarak kaydeder, {id, url, filename} döndürür."""
        if not file_bytes:
            raise ValueError("Boş dosya içeriği.")
        attachment = self.env["ir.attachment"].create({
            "name": filename,
            "datas": base64.b64encode(file_bytes),
            "mimetype": mimetype,
            "res_model": "patron.conversation",
            "res_id": 0,
        })
        url = f"/web/content/{attachment.id}?download=true"
        return {
            "id": attachment.id,
            "url": url,
            "filename": filename,
            "mimetype": mimetype,
            "size": len(file_bytes),
        }
