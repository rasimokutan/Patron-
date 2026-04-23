# -*- coding: utf-8 -*-
# PATRON! 19.0.2.0.0 migration — query.log kayıtlarını conversation + message
# ikilisine dönüştürür. Eski patron.query.log tablosu SİLİNMEZ; audit amaçlı korunur.
# Her session_token başına tek bir patron.conversation oluşturulur; her log kaydı
# iki message üretir (role=user: question, role=assistant: answer_text+chart+highlights).
# Session token boş olan eski kayıtlar için "Eski Sohbet - <kullanıcı>" konuşması açılır.

import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return

    from odoo import api, SUPERUSER_ID
    env = api.Environment(cr, SUPERUSER_ID, {})

    Log = env["patron.query.log"].sudo()
    Conv = env["patron.conversation"].sudo()
    Msg = env["patron.message"].sudo()

    logs = Log.search([], order="create_date asc, id asc")
    if not logs:
        _logger.info("PATRON! migration 2.0.0: dönüştürülecek log bulunamadı")
        return

    _logger.info("PATRON! migration 2.0.0: %s log kaydı işlenecek", len(logs))

    # (user_id, session_token) → conversation id eşlemesi
    conv_cache = {}

    def _get_or_create_conv(log):
        token = (log.session_token or "").strip()
        key = (log.user_id.id, token or "legacy-%s" % log.user_id.id)
        if key in conv_cache:
            return conv_cache[key]

        # Aynı user+token için daha önce migrate edilmiş conversation var mı?
        domain = [("user_id", "=", log.user_id.id)]
        if token:
            domain.append(("session_token", "=", token))
        else:
            # session_token olmayan eski kayıtlar için isim bazlı eşleme
            domain.append(("session_token", "=", False))
            domain.append(("name", "=", "Eski Sohbet"))
        existing = Conv.search(domain, limit=1)
        if existing:
            conv_cache[key] = existing.id
            return existing.id

        vals = {
            "name": "Eski Sohbet" if not token else (log.question or "Eski Sohbet")[:57],
            "user_id": log.user_id.id,
            "company_id": log.user_id.company_id.id or env.company.id,
            "session_token": token or False,
        }
        conv = Conv.create(vals)
        conv_cache[key] = conv.id
        return conv.id

    # Per konuşma sequence sayacı (conversation_id → next_seq)
    seq_cache = {}

    def _next_seq(conv_id):
        if conv_id not in seq_cache:
            # Eğer migration rerun ediliyorsa mevcut en yüksek sequence'i baz al
            last = Msg.search_read(
                [("conversation_id", "=", conv_id)],
                fields=["sequence"], order="sequence desc", limit=1,
            )
            seq_cache[conv_id] = last[0]["sequence"] if last else 0
        seq_cache[conv_id] += 1
        return seq_cache[conv_id]

    converted = 0
    skipped = 0

    for log in logs:
        if not log.user_id:
            skipped += 1
            continue

        conv_id = _get_or_create_conv(log)
        intent_payload = log.intent_payload or {}

        # 1) User mesajı
        user_seq = _next_seq(conv_id)
        Msg.create({
            "conversation_id": conv_id,
            "sequence": user_seq,
            "role": "user",
            "content": log.question or "",
            "status": "success",
        })

        # 2) Assistant mesajı (cevap)
        assistant_vals = {
            "conversation_id": conv_id,
            "sequence": _next_seq(conv_id),
            "role": "assistant",
            "content": log.answer_text or "",
            "chart_data": log.chart_data or False,
            "table_data": log.table_data or False,
            "token_usage": log.tokens_used or 0,
            "latency_ms": log.duration_ms or 0,
            "llm_model": log.llm_model or False,
            "status": log.status or "success",
            "error_message": log.error_message or False,
        }
        # intent_payload varsa kısa süreliğine tool_result'a yerleştir (audit)
        if intent_payload:
            assistant_vals["tool_result"] = {
                "legacy_intent": {
                    "domain": log.intent_domain,
                    "operation": log.intent_operation,
                    "payload": intent_payload,
                    "data_model": log.data_model,
                    "row_count": log.row_count,
                }
            }
        Msg.create(assistant_vals)

        converted += 1

    _logger.info(
        "PATRON! migration 2.0.0: %s log dönüştürüldü, %s atlandı, %s konuşma oluşturuldu",
        converted, skipped, len(conv_cache),
    )
