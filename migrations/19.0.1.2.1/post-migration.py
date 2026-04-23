# -*- coding: utf-8 -*-
# PATRON! 19.0.1.2.1 migration — llama3.2:3b -> qwen2.5:7b model geçişi ve timeout artışı.
# 19.0.1.2.0 migration'ı bir önceki -u'da atlandığı için yeniden denenir.

import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return
    from odoo import api, SUPERUSER_ID
    env = api.Environment(cr, SUPERUSER_ID, {})
    ICP = env["ir.config_parameter"].sudo()

    current_model = (ICP.get_param("patron.ollama_model") or "").strip()
    if current_model in ("", "llama3.2:3b", "llama3.2", "llama3:3b"):
        ICP.set_param("patron.ollama_model", "qwen2.5:7b")
        _logger.info("PATRON! migration 1.2.1: ollama_model -> qwen2.5:7b")

    current_timeout = (ICP.get_param("patron.ollama_timeout") or "").strip()
    if current_timeout in ("", "60"):
        ICP.set_param("patron.ollama_timeout", "120")
        _logger.info("PATRON! migration 1.2.1: ollama_timeout -> 120")
