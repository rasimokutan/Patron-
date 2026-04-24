# -*- coding: utf-8 -*-
# patron.tool.get_invoices_by_partner — Belirli bir cari (müşteri/tedarikçi) için
# onaylanmış faturaları listeler. Partner adı res.partner üzerinden ilike ile çözülür,
# bulunan id(ler) data_service'e intent.entities.partner_id olarak geçilir.

from odoo import models, api


class GetInvoicesByPartner(models.AbstractModel):
    _name = "patron.tool.get_invoices_by_partner"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Cariye Göre Fatura Listesi"

    tool_name = "get_invoices_by_partner"
    tool_description = (
        "Belirli bir carinin (müşteri veya tedarikçi) onaylanmış (posted) faturalarını listeler. "
        "partner_name zorunludur; ad veya ad parçası verilebilir (ilike eşleme). "
        "period isteğe bağlı: verilmezse son 1 yıl taranır. "
        "'X firmasının faturaları', 'Y müşterisine kesilen faturalar', 'Z tedarikçisinden gelen faturalar' → bu tool."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "partner_name": {
                "type": "string",
                "description": "Cari adı veya ad parçası.",
            },
            "period": {
                "type": "string",
                "enum": ["today", "week", "month", "quarter", "year"],
                "description": "Hazır dönem seçimi.",
            },
            "start_date": {"type": "string", "description": "YYYY-MM-DD özel başlangıç."},
            "end_date": {"type": "string", "description": "YYYY-MM-DD özel bitiş."},
            "limit": {"type": "integer", "description": "Maks. satır (1-200).", "default": 50},
        },
        "required": ["partner_name"],
    }

    @api.model
    def run(self, partner_name=None, period=None, start_date=None, end_date=None, limit=None):
        if not partner_name or not partner_name.strip():
            return {
                "partner_filter": None,
                "row_count": 0,
                "rows": [],
                "aggregate": None,
                "chart_hint": "none",
                "message": "partner_name parametresi zorunludur.",
            }

        # Dönem verilmediyse son 1 yılı tara
        start, end = self._resolve_period(period or "year", start_date, end_date)
        row_limit = max(1, min(int(limit or 50), 200))

        Partner = self.env["res.partner"]
        partner_ids = Partner.search(
            [("name", "ilike", partner_name.strip())], limit=20
        ).ids

        if not partner_ids:
            return {
                "partner_filter": partner_name,
                "period": {"start": start, "end": end, "label": period or "year"},
                "row_count": 0,
                "rows": [],
                "aggregate": None,
                "chart_hint": "none",
                "message": f"'{partner_name}' adıyla eşleşen cari bulunamadı.",
            }

        intent = {
            "domain": "accounting",
            "operation": "detail",
            "time_range": {"start": start, "end": end},
            "entities": {"partner_id": partner_ids},
            "limit": row_limit,
        }
        result = self.env["patron.data.service"].fetch(intent)

        return {
            "partner_filter": partner_name,
            "matched_partner_ids": partner_ids,
            "period": {"start": start, "end": end, "label": period or "year"},
            "row_count": result.get("row_count", 0),
            "rows": result.get("rows", []),
            "aggregate": result.get("aggregate"),
            "chart_hint": result.get("chart_hint", "none"),
            "message": result.get("message"),
        }
