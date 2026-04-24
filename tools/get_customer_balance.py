# -*- coding: utf-8 -*-
# patron.tool.get_customer_balance — Müşterilerin bakiyelerini (alacak) listeler.
# res.partner.credit alanından, customer_rank > 0 olan cariler.

from odoo import models, api


class GetCustomerBalance(models.AbstractModel):
    _name = "patron.tool.get_customer_balance"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Müşteri Bakiyeleri (Alacaklar)"

    tool_name = "get_customer_balance"
    tool_description = (
        "Müşteri bakiyelerini (bizim alacaklarımız) azalan sırada listeler. "
        "Kaynak: res.partner.credit. "
        "Bu tool ŞU sorular için: 'müşteri alacakları', 'en çok alacağımız müşteri', "
        "'hangi müşteri borçlu', 'tahsil edilecekler', 'müşteri cari hesap bakiyeleri'. "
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
        domain = [("customer_rank", ">", 0)]
        partners = Partner.search_read(
            domain=domain,
            fields=["name", "credit", "debit"],
            limit=1000,
        )
        rows = []
        for p in partners:
            bal = float(p.get("credit") or 0.0)
            if pos and bal <= 0:
                continue
            rows.append({
                "musteri": p.get("name") or "",
                "alacak": bal,
                "borc": float(p.get("debit") or 0.0),
                "net": bal - float(p.get("debit") or 0.0),
            })
        rows.sort(key=lambda r: r["alacak"], reverse=True)
        rows = rows[:row_limit]

        total = sum(r["alacak"] for r in rows)
        return {
            "row_count": len(rows),
            "rows": rows,
            "aggregate": {"toplam_alacak": total, "musteri_sayisi": len(rows)},
            "chart_hint": "bar" if rows else "none",
            "message": (
                f"{len(rows)} müşteriden toplam {total:,.2f} TL alacak var."
                if rows
                else "Bakiyesi pozitif müşteri bulunamadı."
            ),
        }
