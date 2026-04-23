# -*- coding: utf-8 -*-
# PATRON! 19.0.1.2.0 migration — llama3.2:3b -> qwen2.5:7b model geçişi.
# Eski kurulumlarda patron.ollama_model zaten kaydedildiği için XML data (noupdate="1")
# yeniden yazmaz; bu script manuel olarak parametreyi güncelleyip timeout'u uzatır.

import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return
    from odoo import api, SUPERUSER_ID
    env = api.Environment(cr, SUPERUSER_ID, {})
    ICP = env["ir.config_parameter"].sudo()

    current_model = (ICP.get_param("patron.ollama_model") or "").strip()
    # Sadece eski default'u ezelim; kullanıcı bilinçli başka bir model seçtiyse dokunma
    if current_model in ("", "llama3.2:3b", "llama3.2", "llama3:3b"):
        ICP.set_param("patron.ollama_model", "qwen2.5:7b")
        _logger.info("PATRON! migration: ollama_model -> qwen2.5:7b")

    current_timeout = (ICP.get_param("patron.ollama_timeout") or "").strip()
    if current_timeout in ("", "60"):
        ICP.set_param("patron.ollama_timeout", "120")
        _logger.info("PATRON! migration: ollama_timeout -> 120")
