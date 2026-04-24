# -*- coding: utf-8 -*-
# patron.tool.registry — Tool keşif ve dispatch servisi.
# Kayıtlı tool'lar KNOWN_TOOLS sözlüğünde: tool_name -> odoo model _name eşlemesi.
# LLM'e gönderilecek schema listesini ve tool_name ile çağrıyı buradan yönetiriz.
# Magic yok; yeni tool eklemek için bir model yaz, burayı tek satır güncelle.

import logging

from odoo import models, api

_logger = logging.getLogger(__name__)


class PatronToolRegistry(models.AbstractModel):
    _name = "patron.tool.registry"
    _description = "PATRON! Tool Registry"

    # tool_name -> odoo env model adı
    # Yeni tool eklendikçe BURAYA satır eklenir. Tek kaynak.
    KNOWN_TOOLS = {
        "get_sales_summary": "patron.tool.get_sales_summary",
        "get_top_customers": "patron.tool.get_top_customers",
        "get_purchase_summary": "patron.tool.get_purchase_summary",
        "get_stock_levels": "patron.tool.get_stock_levels",
        "get_accounting_summary": "patron.tool.get_accounting_summary",
        "get_mrp_summary": "patron.tool.get_mrp_summary",
        "get_recent_orders": "patron.tool.get_recent_orders",
        "get_invoices_by_partner": "patron.tool.get_invoices_by_partner",
        "get_sales_by_product": "patron.tool.get_sales_by_product",
        "get_low_stock_alert": "patron.tool.get_low_stock_alert",
        "get_cashflow_summary": "patron.tool.get_cashflow_summary",
        "get_customer_balance": "patron.tool.get_customer_balance",
        "get_supplier_balance": "patron.tool.get_supplier_balance",
        "get_overdue_invoices": "patron.tool.get_overdue_invoices",
        "get_production_pipeline": "patron.tool.get_production_pipeline",
        "export_to_excel": "patron.tool.export_to_excel",
        "export_to_pdf": "patron.tool.export_to_pdf",
    }

    # -----------------------------------------------------------
    # Ollama'ya gönderilecek tüm tool schema listesi
    # -----------------------------------------------------------
    @api.model
    def get_all_schemas(self):
        schemas = []
        for tool_name, model_name in self.KNOWN_TOOLS.items():
            tool = self.env.get(model_name)
            if tool is None:
                _logger.warning("PATRON! registry: '%s' modeli bulunamadı, atlanıyor", model_name)
                continue
            schemas.append(tool.get_schema())
        return schemas

    # -----------------------------------------------------------
    # LLM çağrısı ile gelen (tool_name, arguments) ikilisini çalıştır
    # -----------------------------------------------------------
    @api.model
    def dispatch(self, tool_name, arguments=None):
        """LLM'den gelen tool call'u çalıştırır ve execute() sonucunu geri verir."""
        if tool_name not in self.KNOWN_TOOLS:
            return {
                "status": "error",
                "data": None,
                "error": "Bilinmeyen tool: %s" % tool_name,
                "latency_ms": 0,
                "tool_name": tool_name,
            }
        model_name = self.KNOWN_TOOLS[tool_name]
        tool = self.env.get(model_name)
        if tool is None:
            return {
                "status": "error",
                "data": None,
                "error": "Tool modeli kayıtlı değil: %s" % model_name,
                "latency_ms": 0,
                "tool_name": tool_name,
            }
        return tool.execute(arguments or {})

    # -----------------------------------------------------------
    # Debug / teşhis için kısa özet
    # -----------------------------------------------------------
    @api.model
    def list_tool_names(self):
        return sorted(self.KNOWN_TOOLS.keys())
