# -*- coding: utf-8 -*-
# patron.tool.get_supplier_balance — Tedarikçi bakiyelerini (borç) listeler.
# res.partner.debit, supplier_rank > 0.

from odoo import models, api


class GetSupplierBalance(models.AbstractModel):
    _name = "patron.tool.get_supplier_balance"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Tedarikçi Bakiyeleri (Borçlar)"

    tool_name = "get_supplier_balance"
    tool_description = (
        "Tedarikçi bakiyelerini (bizim borçlarımız) azalan sırada listeler. "
        "Kaynak: res.partner.debit. "
        "Bu tool ŞU sorular için: 'tedarikçi borçları', 'en çok borçlu olduğumuz tedarikçi', "
        "'kime ne kadar borçluyuz', 'ödenecekler', 'tedarikçi cari hesap bakiyeleri'. "
        "only_positive=True (varsayılan) ise sadece bakiyesi 0'dan büyük olanlar döner."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "limit": {"type": "integer", "description": "Maks. satır (1-200).", "default": 20},
            "only_positive": {
                "type": "boolean",
                "description": "Sadece bakiyesi > 0 olanları döndür.",
                "default": True,
            },
        },
        "required": [],
    }

    @api.model
    def run(self, limit=None, only_positive=None):
        row_limit = max(1, min(int(limit or 20), 200))
        pos = True if only_positive is None else bool(only_positive)

        Partner = self.env["res.partner"]
        domain = [("supplier_rank", ">", 0)]
        partners = Partner.search_read(
            domain=domain,
            fields=["name", "credit", "debit"],
            limit=1000,
        )
        rows = []
        for p in partners:
            bal = float(p.get("debit") or 0.0)
            if pos and bal <= 0:
                continue
            rows.append({
                "tedarikci": p.get("name") or "",
                "borc": bal,
                "alacak": float(p.get("credit") or 0.0),
                "net": bal - float(p.get("credit") or 0.0),
            })
        rows.sort(key=lambda r: r["borc"], reverse=True)
        rows = rows[:row_limit]

        total = sum(r["borc"] for r in rows)
        return {
            "row_count": len(rows),
            "rows": rows,
            "aggregate": {"toplam_borc": total, "tedarikci_sayisi": len(rows)},
            "chart_hint": "bar" if rows else "none",
            "message": (
                f"{len(rows)} tedarikçiye toplam {total:,.2f} TL borç var."
                if rows
                else "Bakiyesi pozitif tedarikçi bulunamadı."
            ),
        }
