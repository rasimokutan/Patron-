# -*- coding: utf-8 -*-
# patron.tool.get_production_pipeline — Üretim emirlerini state bazında sayar/özetler.
# draft, confirmed, progress, to_close, done, cancel.

from odoo import models, api


STATE_LABELS = {
    "draft": "Taslak",
    "confirmed": "Onaylı",
    "progress": "Devam Ediyor",
    "to_close": "Kapatılacak",
    "done": "Tamamlandı",
    "cancel": "İptal",
}


class GetProductionPipeline(models.AbstractModel):
    _name = "patron.tool.get_production_pipeline"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Üretim Akış Durumu"

    tool_name = "get_production_pipeline"
    tool_description = (
        "Üretim emirlerinin (mrp.production) mevcut durum (state) bazında dağılımını "
        "sayı ve miktar toplamıyla birlikte verir. "
        "Bu tool ŞU sorular için: 'üretim akış durumu', 'kaç emir devam ediyor', "
        "'hangi aşamadaki üretimler', 'üretim pipeline', 'açık iş emirleri', "
        "'taslak/onaylı/devam eden üretim sayıları', 'üretim durumu özeti'."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "exclude_done": {
                "type": "boolean",
                "description": "Tamamlanan ve iptal edilenleri hariç tut.",
                "default": True,
            },
        },
        "required": [],
    }

    @api.model
    def run(self, exclude_done=None):
        excl = True if exclude_done is None else bool(exclude_done)

        Production = self.env["mrp.production"]
        domain = []
        if excl:
            domain.append(("state", "not in", ["done", "cancel"]))

        groups = Production.read_group(
            domain=domain,
            fields=["product_qty:sum", "id:count"],
            groupby=["state"],
            lazy=False,
        )
        rows = []
        total_count = 0
        total_qty = 0.0
        for g in groups:
            st = g.get("state") or ""
            cnt = int(g.get("__count", 0) or 0)
            qty = float(g.get("product_qty", 0.0) or 0.0)
            total_count += cnt
            total_qty += qty
            rows.append({
                "durum": STATE_LABELS.get(st, st),
                "state_key": st,
                "emir_sayisi": cnt,
                "toplam_miktar": qty,
            })
        rows.sort(key=lambda r: r["emir_sayisi"], reverse=True)

        return {
            "exclude_done": excl,
            "row_count": len(rows),
            "rows": rows,
            "aggregate": {
                "toplam_emir": total_count,
                "toplam_miktar": total_qty,
            },
            "chart_hint": "pie" if rows else "none",
            "message": (
                f"Toplam {total_count} üretim emri, {total_qty:,.0f} adet "
                f"({'tamamlananlar hariç' if excl else 'tümü'})."
                if rows
                else "Üretim emri bulunamadı."
            ),
        }
