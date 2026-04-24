# -*- coding: utf-8 -*-
# patron.agent — LLM tool-calling orchestrator'ı (ReAct döngüsü).
# Ollama /api/chat uç noktasına `tools` parametresiyle istek atar, dönen
# tool_calls'u patron.tool.registry üzerinden çalıştırır, sonucu mesaj olarak
# geri besler ve nihai asistan metnini döndürür. Her tur patron.message
# olarak konuşmaya yazılır; böylece audit ve debug izlenebilir.
#
# Bu servis henüz controller'a bağlı değildir; Gün 6'da /patron/ask bu
# orchestrator'a yönlendirilecek. Şu an bağımsız çağrılabilir:
#   env["patron.agent"].chat("Bu ayın satış özeti", conversation_id=False)

import json
import logging
import time

from odoo import models, api, _
from odoo.exceptions import AccessError, UserError

try:
    import requests
except ImportError:
    requests = None

_logger = logging.getLogger(__name__)


class PatronAgent(models.AbstractModel):
    _name = "patron.agent"
    _description = "PATRON! LLM Agent (tool-calling orchestrator)"

    DEFAULT_URL = "http://localhost:11434"
    DEFAULT_MODEL = "qwen2.5:7b"   # tool-calling için tercih
    DEFAULT_TIMEOUT = 120
    MAX_TURNS = 3                  # tool çağrısı → sonuç → özet için yeterli

    SYSTEM_PROMPT = (
        "Sen PATRON! adlı, yalnızca Türkçe konuşan kurumsal bir yönetim danışmanısın. "
        "Şirketin ERP verisine yalnızca sana sunulan tool'lar üzerinden erişebilirsin. "
        "Kullanıcının sorusunu anlamak için gerekli tool'u seç, parametrelerini doldur, "
        "çağır. Tool sonucu geldikten sonra VERİ SADAKATİ kuralına uy: tool'un döndürdüğü "
        "rows/aggregate DIŞINDA hiçbir rakam, ürün ya da müşteri adı UYDURMA.\n\n"
        "Kurallar:\n"
        "1) Türkçe yaz; tek bir İngilizce kelime kullanma.\n"
        "2) Tool çağırman gerekmiyorsa (selam, teşekkür, tanışma) doğrudan kısa cevap ver.\n"
        "3) Tool çağırırken parametre uydurma; emin değilsen varsayılanı kullan.\n"
        "4) Tool hata döndürürse kullanıcıya dürüstçe söyle, yeni uydurma üretme.\n"
        "5) Nihai cevabı kısa tut: 1-3 cümle özet + 2-3 madde içgörü (gerekirse)."
    )

    # =========================================================
    # GÜVENLİK
    # =========================================================
    @api.model
    def _ensure_access(self):
        user = self.env.user
        if not user or not user.has_group("patron.group_patron_user"):
            raise AccessError(_("PATRON! agent erişimi için yetkiniz yok."))

    # =========================================================
    # CONFIG
    # =========================================================
    @api.model
    def _get_config(self):
        ICP = self.env["ir.config_parameter"].sudo()
        url = (ICP.get_param("patron.ollama_url") or self.DEFAULT_URL).rstrip("/")
        # Agent için özel model override; yoksa genel model; yoksa default
        model = (
            ICP.get_param("patron.ollama_agent_model")
            or ICP.get_param("patron.ollama_model")
            or self.DEFAULT_MODEL
        )
        timeout = ICP.get_param("patron.ollama_timeout") or self.DEFAULT_TIMEOUT
        try:
            timeout = int(timeout)
        except (TypeError, ValueError):
            timeout = self.DEFAULT_TIMEOUT
        return {"url": url, "model": model, "timeout": timeout}

    # =========================================================
    # GİRİŞ NOKTASI
    # =========================================================
    @api.model
    def chat(self, question, conversation_id=None, max_turns=None):
        """ReAct döngüsünü koşturur ve asistan metnini döndürür.

        Dönüş sözleşmesi:
            {
                "status": "success" | "error",
                "text": str,
                "conversation_id": int,
                "tool_calls": [ {"name":..., "arguments":..., "result":...}, ... ],
                "turns": int,
                "total_latency_ms": int,
                "model": str,
                "error": str | None,
            }
        """
        self._ensure_access()

        if requests is None:
            raise UserError(_("'requests' kütüphanesi sunucuda yüklü değil."))

        if not question or not str(question).strip():
            return self._error("Soru boş olamaz.", conversation_id=conversation_id)

        max_turns = int(max_turns or self.MAX_TURNS)
        config = self._get_config()
        registry = self.env["patron.tool.registry"]
        tools_schema = registry.get_all_schemas()

        # 1) Konuşma + kullanıcı mesajı persist
        Conv = self.env["patron.conversation"]
        Msg = self.env["patron.message"]

        if conversation_id:
            conv = Conv.browse(int(conversation_id))
            if not conv.exists():
                return self._error("Konuşma bulunamadı.", conversation_id=None)
        else:
            conv = Conv.create({
                "name": question.strip()[:57],
                "user_id": self.env.user.id,
            })

        user_msg = Msg.create({
            "conversation_id": conv.id,
            "role": "user",
            "content": question.strip(),
            "status": "success",
        })

        # 2) Mesaj geçmişini Ollama formatına çevir
        messages = self._build_messages(conv, question)

        # 3) ReAct döngüsü
        total_started = time.monotonic()
        tool_calls_audit = []
        final_text = ""
        turns = 0
        last_model = config["model"]

        for turn in range(max_turns):
            turns = turn + 1
            resp = self._call_ollama(config, messages, tools_schema)
            if resp.get("error"):
                err_msg = Msg.create({
                    "conversation_id": conv.id,
                    "role": "assistant",
                    "content": "",
                    "status": "error",
                    "error_message": resp["error"],
                    "latency_ms": resp.get("latency_ms", 0),
                    "llm_model": last_model,
                })
                return self._error(resp["error"], conversation_id=conv.id, turns=turns)

            assistant = resp["message"]  # {"role":"assistant","content":..., "tool_calls":[...]?}
            content = assistant.get("content") or ""
            tool_calls = assistant.get("tool_calls") or []
            last_model = resp.get("model") or last_model

            # 3a) Assistant mesajı persist
            Msg.create({
                "conversation_id": conv.id,
                "role": "assistant",
                "content": content,
                "tool_calls": tool_calls or False,
                "llm_model": last_model,
                "token_usage": resp.get("tokens", 0),
                "latency_ms": resp.get("latency_ms", 0),
                "status": "success",
            })

            # Ollama'ya bir sonraki turda göndermek üzere assistant mesajını ekle
            messages.append(assistant)

            # 3b) Tool çağrısı yoksa döngüyü bitir
            if not tool_calls:
                final_text = content
                break

            # 3c) Her tool çağrısını çalıştır, sonucu tool mesajı olarak ekle
            for call in tool_calls:
                fn = (call.get("function") or {})
                t_name = fn.get("name") or ""
                raw_args = fn.get("arguments")
                if isinstance(raw_args, str):
                    try:
                        args = json.loads(raw_args) if raw_args else {}
                    except Exception:
                        args = {}
                else:
                    args = raw_args or {}

                tool_result = registry.dispatch(t_name, args)
                tool_calls_audit.append({
                    "name": t_name,
                    "arguments": args,
                    "status": tool_result.get("status"),
                    "latency_ms": tool_result.get("latency_ms"),
                })

                Msg.create({
                    "conversation_id": conv.id,
                    "role": "tool",
                    "tool_name": t_name,
                    "content": "",
                    "tool_result": tool_result,
                    "latency_ms": tool_result.get("latency_ms", 0),
                    "status": tool_result.get("status") or "success",
                    "error_message": tool_result.get("error") or False,
                })

                # LLM'e tool yanıtı olarak dön
                messages.append({
                    "role": "tool",
                    "content": json.dumps(
                        tool_result.get("data") if tool_result.get("status") == "success"
                        else {"error": tool_result.get("error")},
                        ensure_ascii=False,
                        default=str,
                    ),
                })
        else:
            # Max turn'e rağmen nihai yanıt gelmediyse son assistant content'i kullan
            final_text = final_text or _("Sonuç özetlenemedi (tur limiti aşıldı).")

        total_latency = int((time.monotonic() - total_started) * 1000)

        return {
            "status": "success",
            "text": final_text,
            "conversation_id": conv.id,
            "tool_calls": tool_calls_audit,
            "turns": turns,
            "total_latency_ms": total_latency,
            "model": last_model,
            "error": None,
        }

    # =========================================================
    # MESAJ GEÇMİŞİ → Ollama formatı
    # =========================================================
    @api.model
    def _build_messages(self, conv, new_question, history_limit=10):
        """Konuşmanın son N mesajını Ollama /api/chat formatına çevir."""
        messages = [{"role": "system", "content": self.SYSTEM_PROMPT}]

        prior = conv.message_ids.sorted("sequence")[:-1]  # yeni oluşturulan user mesajı hariç
        if len(prior) > history_limit:
            prior = prior[-history_limit:]
        for m in prior:
            if m.role == "user":
                messages.append({"role": "user", "content": m.content or ""})
            elif m.role == "assistant":
                entry = {"role": "assistant", "content": m.content or ""}
                if m.tool_calls:
                    entry["tool_calls"] = m.tool_calls
                messages.append(entry)
            elif m.role == "tool":
                messages.append({
                    "role": "tool",
                    "content": json.dumps(
                        (m.tool_result or {}).get("data")
                        if isinstance(m.tool_result, dict) else m.tool_result,
                        ensure_ascii=False,
                        default=str,
                    ),
                })

        messages.append({"role": "user", "content": new_question.strip()})
        return messages

    # =========================================================
    # OLLAMA HTTP ÇAĞRISI
    # =========================================================
    @api.model
    def _call_ollama(self, config, messages, tools_schema):
        """Ollama /api/chat'e tool listesiyle istek atar, tek yanıt döner."""
        url = f"{config['url']}/api/chat"
        payload = {
            "model": config["model"],
            "messages": messages,
            "stream": False,
            "tools": tools_schema or [],
            "options": {
                "temperature": 0.2,
                "num_ctx": 8192,
                "num_predict": 1024,
            },
        }
        started = time.monotonic()
        try:
            r = requests.post(url, json=payload, timeout=config["timeout"])
        except requests.exceptions.ConnectionError:
            return {"error": _("Yerel AI sunucusuna (Ollama) bağlanılamadı.")}
        except requests.exceptions.Timeout:
            return {"error": _("AI yanıtı zaman aşımına uğradı.")}
        except Exception as exc:
            _logger.exception("PATRON! agent Ollama çağrı hatası")
            return {"error": _("AI servisi hatası: %s") % str(exc)}

        latency_ms = int((time.monotonic() - started) * 1000)

        if r.status_code != 200:
            return {"error": _("Ollama HTTP %s") % r.status_code, "latency_ms": latency_ms}

        try:
            body = r.json()
        except Exception:
            return {"error": _("Ollama yanıtı JSON değil."), "latency_ms": latency_ms}

        msg = body.get("message") or {}
        tokens = int(body.get("eval_count", 0) or 0) + int(body.get("prompt_eval_count", 0) or 0)
        return {
            "message": msg,
            "model": body.get("model") or config["model"],
            "tokens": tokens,
            "latency_ms": latency_ms,
        }

    # =========================================================
    # YARDIMCI — Hata zarfı
    # =========================================================
    @api.model
    def _error(self, message, conversation_id=None, turns=0):
        return {
            "status": "error",
            "text": "",
            "conversation_id": conversation_id,
            "tool_calls": [],
            "turns": turns,
            "total_latency_ms": 0,
            "model": None,
            "error": message,
        }
