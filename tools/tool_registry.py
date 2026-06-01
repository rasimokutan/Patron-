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
        "get_cash_balance": "patron.tool.get_cash_balance",
        "get_customer_balance": "patron.tool.get_customer_balance",
        "get_supplier_balance": "patron.tool.get_supplier_balance",
        "get_overdue_invoices": "patron.tool.get_overdue_invoices",
        "get_production_pipeline": "patron.tool.get_production_pipeline",
        "get_bom": "patron.tool.get_bom",
        "get_production_capacity": "patron.tool.get_production_capacity",
        "query_database": "patron.tool.query_database",
        "get_product_margin": "patron.tool.get_product_margin",
        "get_inventory_valuation": "patron.tool.get_inventory_valuation",
        "get_partner_360": "patron.tool.get_partner_360",
        "compare_periods": "patron.tool.compare_periods",
        "get_sales_forecast": "patron.tool.get_sales_forecast",
        "get_purchase_lead_time": "patron.tool.get_purchase_lead_time",
        "get_aged_receivables": "patron.tool.get_aged_receivables",
        "get_revenue_concentration": "patron.tool.get_revenue_concentration",
        "get_supplier_concentration": "patron.tool.get_supplier_concentration",
        "get_inventory_turnover": "patron.tool.get_inventory_turnover",
        "get_dso": "patron.tool.get_dso",
        "get_dpo": "patron.tool.get_dpo",
        "get_inactive_customers": "patron.tool.get_inactive_customers",
        "get_pending_deliveries": "patron.tool.get_pending_deliveries",
        "get_pending_receipts": "patron.tool.get_pending_receipts",
        "get_returns_analysis": "patron.tool.get_returns_analysis",
        "get_quotation_pipeline": "patron.tool.get_quotation_pipeline",
        "get_seasonality_analysis": "patron.tool.get_seasonality_analysis",
        "get_anomaly_detection": "patron.tool.get_anomaly_detection",
        "get_growth_analysis": "patron.tool.get_growth_analysis",
        "get_category_breakdown": "patron.tool.get_category_breakdown",
        "export_to_excel": "patron.tool.export_to_excel",
        "export_to_pdf": "patron.tool.export_to_pdf",
    }

    # Tüm domain'lerde fallback olarak sunulan tool'lar.
    # query_database ad-hoc/türetilmiş soruları yakalamak için her listede yer alır.
    UNIVERSAL_FALLBACK_TOOLS = ["query_database"]

    # Domain -> bu domain'de geçerli tool isimleri
    # Cross-cutting tool'lar (compare_periods, get_partner_360) birden fazla domain'de.
    DOMAIN_TOOLS = {
        "sales": [
            "get_sales_summary", "get_sales_by_product", "get_top_customers",
            "get_recent_orders", "get_sales_forecast", "get_revenue_concentration",
            "get_seasonality_analysis", "get_quotation_pipeline",
            "get_pending_deliveries", "get_returns_analysis", "get_growth_analysis",
            "get_category_breakdown", "get_inactive_customers", "get_partner_360",
            "get_customer_balance", "get_product_margin", "compare_periods",
            "get_anomaly_detection",
        ],
        "purchase": [
            "get_purchase_summary", "get_supplier_balance",
            "get_supplier_concentration", "get_purchase_lead_time",
            "get_pending_receipts", "get_partner_360", "get_dpo", "compare_periods",
        ],
        "stock": [
            "get_stock_levels", "get_low_stock_alert", "get_inventory_valuation",
            "get_inventory_turnover", "get_bom", "get_anomaly_detection",
            "get_pending_deliveries", "get_pending_receipts",
            "get_production_capacity",
        ],
        "accounting": [
            "get_accounting_summary", "get_overdue_invoices",
            "get_invoices_by_partner", "get_aged_receivables",
            "get_cashflow_summary", "get_cash_balance",
            "get_customer_balance", "get_supplier_balance",
            "get_dso", "get_dpo", "compare_periods",
        ],
        "mrp": [
            "get_mrp_summary", "get_production_pipeline", "get_bom",
            "get_production_capacity",
        ],
        "stock_capacity": [
            "get_production_capacity", "get_stock_levels", "get_bom",
        ],
        "export": [
            "export_to_excel", "export_to_pdf",
        ],
        # Ad-hoc / türetilmiş sorular için sadece query_database
        # (intent service _is_custom_query pattern'leri ile yönlendirir)
        "custom_query": [
            "query_database",
        ],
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
    # Intent'e göre filtrelenmiş tool şemaları
    # -----------------------------------------------------------
    @api.model
    def get_schemas_for_intent(self, intent):
        """Intent.domain'e göre o alana ait tool'ları döndür.

        Bilinmeyen / mixed / chitchat domain'lerde tüm tool listesi döner
        (regresyon riski olmasın). Export domain'i dışında compare_periods
        ve get_partner_360 cross-cutting tool olarak birden fazla listede yer alır.
        """
        if not intent or not isinstance(intent, dict):
            return self.get_all_schemas()
        domain = (intent.get("domain") or "").lower()
        allowed = self.DOMAIN_TOOLS.get(domain)
        if not allowed:
            return self.get_all_schemas()
        # Her domain'e universal fallback tool'larını ekle (ad-hoc sorular için)
        full_list = list(allowed) + [
            t for t in self.UNIVERSAL_FALLBACK_TOOLS if t not in allowed
        ]
        schemas = []
        for tool_name in full_list:
            model_name = self.KNOWN_TOOLS.get(tool_name)
            if not model_name:
                continue
            tool = self.env.get(model_name)
            if tool is None:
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
