# -*- coding: utf-8 -*-
# PATRON! - Yönetici Karar Destek Modülü manifest dosyası.
# Odoo 19 Community Edition için salt okunur, Ollama tabanlı Türkçe yönetim sohbet asistanı.
# Sadece "Patron" grubuna açıktır; ERP verisine yazma yapmaz.

{
    "name": "PATRON! - Yönetici Karar Destek",
    "version": "19.0.5.10.0",
    "summary": "Türkçe, salt okunur, Ollama tabanlı yönetim sohbet asistanı",
    "description": """
PATRON! Modülü
==============
Üst düzey yöneticiler için tasarlanmış, tamamen Türkçe çalışan ve
yerel Ollama LLM'i üzerinden soru-cevap üreten karar destek aracıdır.

Özellikler
----------
* WhatsApp benzeri OWL 2 tabanlı sohbet arayüzü
* Satış, satın alma, stok, muhasebe ve üretim verisine salt okunur erişim
* Chart.js ile bar / line / pie grafik üretimi
* Yalnızca "Patron" grubuna açık menü ve servisler
* İnternet bağımsız; tüm analiz localhost:11434 Ollama ile yapılır
    """,
    "author": "PATRON! Geliştirme Ekibi",
    "website": "https://localhost",
    "category": "Productivity/AI",
    "license": "LGPL-3",
    "depends": [
        "base",
        "web",
        "mail",
        "sale_management",
        "purchase",
        "stock",
        "account",
        "mrp",
    ],
    "external_dependencies": {
        "python": ["requests", "sqlparse", "psycopg2"],
    },
    "data": [
        "security/patron_security.xml",
        "security/ir.model.access.csv",
        "data/patron_config_data.xml",
        "data/patron_alert_data.xml",
        "views/patron_query_log_views.xml",
        "views/patron_conversation_views.xml",
        "views/patron_alert_views.xml",
        "views/patron_chat_templates.xml",
        "views/patron_chat_action.xml",
        "views/patron_menu.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "patron/static/lib/chart.min.js",
            "patron/static/src/scss/patron_chat.scss",
            "patron/static/src/js/**/*.js",
            "patron/static/src/xml/**/*.xml",
        ],
    },
    "images": ["static/description/icon.png"],
    "application": True,
    "installable": True,
    "auto_install": False,
}
