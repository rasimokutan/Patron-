# -*- coding: utf-8 -*-
# patron.tool.get_cash_balance — Kasa/banka NAKİT BAKİYESİ (point-in-time).
# DİKKAT: Bu tool BAKİYE sorar ("kasamızda ne kadar nakit var"), nakit AKIŞI
# (get_cashflow_summary) DEĞİL. Danışman stres-testi #715/#716: "kasada nakit"
# yanlışlıkla cashflow'a düşüp "0 TL / para kaybettiniz" gibi saçma cevap veriyordu.
#
# Likit pozisyon tanımı (Odoo 19, mutabakat-bağımsız):
#   bank + cash journal'larına ait KAYITLI (posted) hareketlerde kullanılan
#   likit hesapların (asset_cash + Outstanding Receipts/Payments gibi transit
#   asset_current hesaplar) net bakiyesi.
# Bu tanım hammadde/KDV gibi alakasız asset_current hesapları dışlar; çünkü
# onların hareketleri satış/alış/yevmiye journal'larındadır, banka/kasa değil.

from datetime import date

from odoo import models, api


class GetCashBalance(models.AbstractModel):
    _name = "patron.tool.get_cash_balance"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Kasa/Banka Nakit Bakiyesi"

    tool_name = "get_cash_balance"
    tool_description = (
        "Kasa ve bankadaki MEVCUT nakit BAKİYESİNİ döndürür (anlık likit pozisyon). "
        "Bu tool ŞU sorular için: 'kasamızda/kasada ne kadar nakit/para var', "
        "'kasa bakiyesi', 'banka bakiyesi', 'elimizde ne kadar nakit var', "
        "'nakit mevcudu', 'likit pozisyon', 'ne kadar paramız var'. "
        "ÖNEMLİ: Bu BAKİYE sorusudur; nakit AKIŞI (gelen-giden, dönemsel) için "
        "get_cashflow_summary kullan. Bakiye sorusunda BU tool'u çağır. "
        "as_of: opsiyonel YYYY-MM-DD; o tarih itibarıyla bakiye (varsayılan bugün)."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "as_of": {
                "type": "string",
                "description": "YYYY-MM-DD — bu tarih itibarıyla bakiye. Boşsa bugün.",
            },
        },
        "required": [],
    }

    @api.model
    def run(self, as_of=None):
        as_of = as_of or date.today().isoformat()

        journals = self.env["account.journal"].search(
            [("type", "in", ["bank", "cash"])]
        )
        if not journals:
            return {
                "row_count": 0,
                "rows": [],
                "aggregate": {"net_nakit": 0.0, "hesap_sayisi": 0},
                "chart_hint": "none",
                "message": "Tanımlı banka/kasa hesabı bulunamadı.",
            }

        # Bank/cash journal'larındaki posted likit hareketleri hesap bazında topla.
        groups = self.env["account.move.line"].read_group(
            domain=[
                ("parent_state", "=", "posted"),
                ("date", "<=", as_of),
                ("journal_id", "in", journals.ids),
                ("account_id.account_type", "in", ["asset_cash", "asset_current"]),
            ],
            fields=["balance:sum"],
            groupby=["account_id"],
        )

        rows = []
        net = 0.0
        for g in groups:
            acc = g.get("account_id")
            acc_name = acc[1] if isinstance(acc, (list, tuple)) and len(acc) > 1 else str(acc)
            bakiye = round(float(g.get("balance") or 0.0), 2)
            if not bakiye:
                continue
            rows.append({"hesap": acc_name, "bakiye": bakiye})
            net += bakiye
        net = round(net, 2)
        rows.sort(key=lambda r: r["bakiye"], reverse=True)

        if not rows:
            message = "Kasa/banka hesaplarında kayıtlı bakiye bulunmuyor (0 TL)."
        else:
            message = (
                f"{as_of} itibarıyla net nakit pozisyonunuz {net:,.2f} TL "
                f"({len(rows)} likit hesap)."
            )

        return {
            "as_of": as_of,
            "row_count": len(rows),
            "rows": rows,
            "aggregate": {"net_nakit": net, "hesap_sayisi": len(rows)},
            "chart_hint": "bar" if rows else "none",
            "message": message,
        }
