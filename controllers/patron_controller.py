# -*- coding: utf-8 -*-
# patron_controller.py — PATRON! sohbet arayüzü için JSON-RPC uç noktaları.
# OWL komponenti /patron/ask ile soru yollar, sistem niyet → veri → LLM zincirini koşturur
# ve yanıtı patron.query.log'a kaydeder. Tüm uç noktalar Patron grubu kontrolü içerir.

import hashlib
import json
import logging
import time
import uuid

from odoo import http, _
from odoo.http import request
from odoo.exceptions import AccessError

_logger = logging.getLogger(__name__)


class PatronController(http.Controller):

    # =========================================================
    # YARDIMCI: GÜVENLİK
    # =========================================================
    def _require_patron(self):
        """İstek yapan kullanıcının Patron grubunda olduğunu doğrular."""
        user = request.env.user
        if not user or user._is_public():
            raise AccessError(_("Bu işlem için giriş yapmanız gerekiyor."))
        if not user.has_group("patron.group_patron_user"):
            raise AccessError(_("PATRON! modülüne erişim yetkiniz bulunmamaktadır."))

    def _ok(self, payload):
        """Başarılı yanıtı standart zarfla döndürür."""
        payload = payload or {}
        payload["ok"] = True
        return payload

    def _err(self, message, code="error"):
        """Hata yanıtını standart zarfla döndürür (Türkçe mesaj)."""
        return {
            "ok": False,
            "error": message,
            "code": code,
        }

    def _hash_question(self, text):
        return hashlib.sha256((text or "").strip().lower().encode("utf-8")).hexdigest()

    def _recent_history(self, session_token, limit=6, conversation_id=None):
        """Aynı oturumun son N turunu kronolojik sıra ile döndürür.

        v19.0.5.2.0 unified: önce patron.conversation/message'a bakar (agent
        ve fast path artık her ikisi de buraya yazıyor). Conv yoksa eski
        patron.query.log fallback (geriye dönük uyum için).
        Format: [{"question", "answer", "intent": {...}}]
        """
        env = request.env
        # 1) Önce patron.conversation/message dene
        conv = None
        try:
            if conversation_id:
                cand = env["patron.conversation"].browse(int(conversation_id))
                if cand.exists() and cand.user_id.id == env.user.id:
                    conv = cand
            if conv is None and session_token:
                conv = env["patron.conversation"].search(
                    [
                        ("user_id", "=", env.user.id),
                        ("session_token", "=", session_token),
                    ],
                    limit=1,
                ) or None
        except Exception:
            conv = None

        if conv is not None and conv.message_ids:
            history = []
            msgs = conv.message_ids.sorted("sequence")
            current_q = None
            current_tools = []
            current_answer = ""

            def _flush(out):
                if current_q is None:
                    return
                # Tool listesinden intent çıkar (agent helper)
                try:
                    derived = env["patron.agent"]._derive_intent_from_tools(current_tools)
                except Exception:
                    derived = {}
                out.append({
                    "question": current_q,
                    "answer": current_answer,
                    "intent": derived or {
                        "domain": "unknown",
                        "operation": "other",
                        "time_range": {},
                        "entities": {},
                        "limit": 50,
                    },
                })

            for m in msgs:
                if m.role == "user":
                    _flush(history)
                    current_q = m.content or ""
                    current_tools = []
                    current_answer = ""
                elif m.role == "assistant":
                    if (m.content or "").strip():
                        current_answer = m.content
                elif m.role == "tool" and m.tool_name:
                    current_tools.append(m.tool_name)
            _flush(history)

            # Son turdaki yeni soru (henüz cevap yok) zaten en sonda; intent={} ile filtrelenir
            # ama answer="" ile dahil olabilir. limit ile kırp.
            return history[-limit:]

        # 2) Fallback: eski query_log
        if not session_token:
            return []
        Log = env["patron.query.log"]
        records = Log.search(
            [
                ("user_id", "=", env.user.id),
                ("session_token", "=", session_token),
                ("status", "in", ("success", "partial")),
            ],
            order="create_date desc, id desc",
            limit=limit,
        )
        history = []
        for r in records:
            history.append({
                "question": r.question or "",
                "answer": r.answer_text or "",
                "intent": {
                    "domain": r.intent_domain or "unknown",
                    "operation": r.intent_operation or "other",
                    "time_range": (r.intent_payload or {}).get("time_range") or {},
                    "entities": (r.intent_payload or {}).get("entities") or {},
                    "limit": (r.intent_payload or {}).get("limit") or 50,
                },
            })
        history.reverse()
        return history

    # =========================================================
    # MIRROR WRITES: fast path → patron.conversation/message
    # =========================================================
    # Agent path patron.conversation+message yazıyor, fast path patron.query.log.
    # Bu ikilik history kaynağı tutarsızlığına neden oluyordu (bkz.
    # feedback_patron_history_sources). v19.0.5.2.0 ile fast path de aynı
    # patron.conversation/message altyapısına EK olarak yazıyor:
    #   - query_log korunuyor (audit log, hiçbir kaybı yok)
    #   - patron.message tek okuma kaynağı haline geliyor
    def _get_or_create_conv(self, session_token, conversation_id=None):
        """Aktif konuşmayı bul ya da oluştur. Hata fırlatmaz, None döner."""
        env = request.env
        Conv = env["patron.conversation"]
        try:
            if conversation_id:
                cand = Conv.browse(int(conversation_id))
                if cand.exists() and cand.user_id.id == env.user.id:
                    return cand
            if session_token:
                existing = Conv.search(
                    [
                        ("user_id", "=", env.user.id),
                        ("session_token", "=", session_token),
                    ],
                    limit=1,
                )
                if existing:
                    return existing
                return Conv.create({
                    "session_token": session_token,
                })
        except Exception:
            _logger.exception("PATRON! mirror conv get/create hatası")
        return None

    def _mirror_to_conversation(self, session_token, conversation_id, question,
                                answer_text, intent=None, chart=None,
                                table=None, highlights=None, status="success",
                                llm_model=None, tokens=0, latency_ms=0):
        """Fast path turunu patron.message'a yansıtır.

        Bir tur = user mesajı + assistant mesajı (tool yok).
        Asla istisna fırlatmaz; mirror başarısız olsa bile sohbeti bozmamak için
        sessizce loglar.
        """
        try:
            conv = self._get_or_create_conv(session_token, conversation_id)
            if conv is None:
                return None
            Msg = request.env["patron.message"]
            Msg.create([
                {
                    "conversation_id": conv.id,
                    "role": "user",
                    "content": question or "",
                },
                {
                    "conversation_id": conv.id,
                    "role": "assistant",
                    "content": answer_text or "",
                    "chart_data": chart or False,
                    "table_data": table or False,
                    "highlights": highlights or False,
                    "status": status,
                    "llm_model": llm_model or False,
                    "token_usage": int(tokens or 0),
                    "latency_ms": int(latency_ms or 0),
                },
            ])
            return conv.id
        except Exception:
            _logger.exception("PATRON! mirror_to_conversation hatası (sessiz)")
            return None

    # =========================================================
    # /patron/ask  — Ana sohbet uç noktası
    # =========================================================
    @http.route(
        "/patron/ask",
        type="json",
        auth="user",
        methods=["POST"],
        csrf=False,
    )
    def ask(self, question=None, session_token=None, use_agent=False, conversation_id=None, **kwargs):
        """Kullanıcı sorusunu alır, niyet → veri → LLM zincirini koşturur, yanıt üretir.

        use_agent modları:
          - True: Her soru patron.agent (ReAct tool-calling) üzerinden yanıtlanır.
          - False (varsayılan): Eski fast path (keyword intent + data_service + llm_service).
          - "auto": Hybrid. Ön intent'e bakılır; chitchat fast path'te kalır (hızlı sohbet),
            diğer her şey agent'a yönlendirilir (daha hassas tool-calling).
        """
        try:
            self._require_patron()
        except AccessError as ae:
            return self._err(str(ae), code="forbidden")

        if not question or not str(question).strip():
            return self._err(_("Soru boş olamaz."), code="empty_question")

        question = str(question).strip()
        if len(question) > 2000:
            return self._err(_("Soru çok uzun (en fazla 2000 karakter)."), code="too_long")

        session_token = (session_token or str(uuid.uuid4()))[:64]
        started = time.time()

        # ---- ÖNCE chitchat tespiti — agent ve auto modda da fast path'e zorla ----
        # Aksi halde agent geçmiş tool çıktılarını gerekmediği halde tekrar çağırıyor
        # ve "nasılsın" gibi sosyal sorulara önceki grafiği geri döndürüyor.
        # v510 fix: agent path patron.query.log'a yazmıyor → _recent_history
        # ardışık agent turlarında boş geliyor → "öyleyse/peki" gibi takip
        # soruları yine chitchat'e düşüyordu. patron.conversation üzerinden
        # session_token (UI conversation_id göndermiyor) ile aktif conv'u
        # bulup agent.history builder'ını kullanıyoruz.
        pre_chitchat = False
        if use_agent in (True, "true", "1", "auto", "hybrid"):
            try:
                conv_pre = None
                if conversation_id:
                    try:
                        cand = request.env["patron.conversation"].browse(
                            int(conversation_id)
                        )
                        if cand.exists():
                            conv_pre = cand
                    except Exception:
                        conv_pre = None
                if conv_pre is None and session_token:
                    conv_pre = request.env["patron.conversation"].search(
                        [
                            ("user_id", "=", request.env.user.id),
                            ("session_token", "=", session_token),
                        ],
                        limit=1,
                    ) or None
                if conv_pre is not None:
                    history_h = request.env["patron.agent"]._build_intent_history(
                        conv_pre
                    )
                else:
                    history_h = self._recent_history(session_token, limit=6)
                pre_intent = request.env["patron.intent.service"].detect(
                    question, history=history_h
                )
                pre_domain = (pre_intent.get("domain") or "").lower()
                pre_chitchat = (pre_domain == "chitchat")
            except Exception:
                pre_chitchat = False

        # ---- AGENT PATH (chitchat değilse) ----
        if (use_agent is True or use_agent == "true" or use_agent == "1") and not pre_chitchat:
            return self._ask_via_agent(question, session_token, conversation_id, started)

        # ---- HYBRID: chitchat hariç her şey agent'a ----
        if (use_agent == "auto" or use_agent == "hybrid") and not pre_chitchat:
            return self._ask_via_agent(question, session_token, conversation_id, started)
        # chitchat → aşağıdaki fast path'e düşer

        env = request.env
        intent_service = env["patron.intent.service"]
        data_service = env["patron.data.service"]
        llm_service = env["patron.llm.service"]
        Log = env["patron.query.log"]

        log_vals = {
            "user_id": env.user.id,
            "session_token": session_token,
            "question": question,
            "question_hash": self._hash_question(question),
            "status": "success",
        }

        # 0) KONUŞMA GEÇMİŞİ (son 6 tur) — intent ve LLM'e bağlam sağlar
        # v19.0.5.2.0: unified — conversation_id varsa onu, yoksa session_token'ı kullan
        history = self._recent_history(session_token, limit=6, conversation_id=conversation_id)

        # 1) NİYET TESPİTİ
        try:
            intent = intent_service.detect(question, history=history)
        except AccessError as ae:
            return self._err(str(ae), code="forbidden")
        except Exception as exc:
            _logger.exception("PATRON! intent hatası")
            log_vals.update({
                "status": "error",
                "error_message": _("Niyet tespiti hatası: %s") % str(exc),
                "duration_ms": int((time.time() - started) * 1000),
            })
            try:
                Log.create(log_vals)
            except Exception:
                pass
            return self._err(_("Sorunuzu anlayamadım. Lütfen farklı bir şekilde sorun."))

        # v19.0.6.1.0: intent_domain/operation Selection alanları sabit kümedir;
        # sınıflandırıcı bazen pipe-joined ("sales|purchase|stock") ya da küme-dışı
        # ("custom_query", "forecast", "production") değer döndürüyor → query.log
        # yazımında "Wrong value for ... intent_domain" ValueError'ı (fast yolda 4
        # soru çöküyordu). Ham `intent` dict'i routing için DEĞİŞTİRMEDEN, yalnızca
        # log'a yazılacak değeri geçerli seçeneğe indirgiyoruz.
        _raw_dom = (intent.get("domain") or "").strip().lower()
        if not _raw_dom:
            _dom = "unknown"
        elif "|" in _raw_dom or "," in _raw_dom:
            _dom = "mixed"
        elif _raw_dom == "production":
            _dom = "mrp"
        elif _raw_dom in ("sales", "purchase", "stock", "accounting",
                          "mrp", "mixed", "chitchat", "unknown"):
            _dom = _raw_dom
        else:
            _dom = "unknown"
        _raw_op = (intent.get("operation") or "").strip().lower()
        _raw_op = _raw_op.split("|")[0].split(",")[0].strip()
        _op = _raw_op if _raw_op in ("trend", "ranking", "total", "comparison",
                                     "detail", "forecast", "other") else "other"
        log_vals["intent_domain"] = _dom
        log_vals["intent_operation"] = _op
        log_vals["intent_payload"] = intent

        # 1.5) CHITCHAT veya BELİRSİZ — ERP verisi çekmeden doğrudan sohbet yanıtı üret.
        # Domain "unknown" gelmesi, kullanıcının ERP ile ilgisiz bir şey sorduğunu
        # (veya belirsiz bir mesaj yazdığını) gösterir; bu durumda bot gibi değil
        # sohbet eder gibi cevap vermek kullanıcı deneyimi için şarttır.
        if intent.get("domain") in ("chitchat", "unknown"):
            try:
                chat = llm_service.chat(question, history=history)
            except AccessError as ae:
                return self._err(str(ae), code="forbidden")
            except Exception as exc:
                _logger.exception("PATRON! chitchat LLM hatası")
                log_vals.update({
                    "status": "error",
                    "error_message": _("Sohbet hatası: %s") % str(exc),
                    "duration_ms": int((time.time() - started) * 1000),
                })
                try:
                    Log.create(log_vals)
                except Exception:
                    pass
                return self._err(_("Yanıt üretilemedi."))

            log_vals.update({
                "llm_model": chat.get("model"),
                "answer_text": chat.get("text") or "",
                "tokens_used": int(chat.get("tokens") or 0),
                "duration_ms": int((time.time() - started) * 1000),
                "status": "error" if chat.get("error") else "success",
                "error_message": chat.get("error") or False,
                "row_count": 0,
            })
            log_id = Log.create(log_vals).id
            mirrored_conv_id = self._mirror_to_conversation(
                session_token, conversation_id,
                question, chat.get("text") or "",
                intent=intent,
                highlights=chat.get("highlights"),
                status=log_vals["status"],
                llm_model=chat.get("model"),
                tokens=log_vals["tokens_used"],
                latency_ms=log_vals["duration_ms"],
            )
            return self._ok({
                "log_id": log_id,
                "session_token": session_token,
                "conversation_id": mirrored_conv_id,
                "text": chat.get("text") or "",
                "highlights": chat.get("highlights") or [],
                "chart": None,
                "table": {"columns": [], "rows": []},
                "intent": intent,
                "duration_ms": log_vals["duration_ms"],
                "tokens": log_vals["tokens_used"],
            })

        # 2) VERİ ERİŞİMİ
        try:
            data = data_service.fetch(intent)
        except AccessError as ae:
            return self._err(str(ae), code="forbidden")
        except Exception as exc:
            _logger.exception("PATRON! veri erişim hatası")
            log_vals.update({
                "status": "error",
                "error_message": _("Veri erişim hatası: %s") % str(exc),
                "duration_ms": int((time.time() - started) * 1000),
            })
            try:
                Log.create(log_vals)
            except Exception:
                pass
            return self._err(_("Veriye erişilirken bir sorun oluştu."))

        log_vals["data_model"] = data.get("model") or ""
        log_vals["data_domain"] = json.dumps(data.get("domain") or [], default=str, ensure_ascii=False)
        log_vals["row_count"] = int(data.get("row_count") or 0)
        log_vals["raw_data"] = {
            "rows": (data.get("rows") or [])[:100],
            "aggregate": data.get("aggregate"),
            "chart_hint": data.get("chart_hint"),
        }

        # Veri hiç yoksa LLM çağırmadan dön
        if not data.get("rows"):
            answer_text = data.get("message") or _("Bu sorguya uygun kayıt bulunamadı.")
            log_vals.update({
                "status": "partial",
                "answer_text": answer_text,
                "duration_ms": int((time.time() - started) * 1000),
            })
            log_id = Log.create(log_vals).id
            mirrored_conv_id = self._mirror_to_conversation(
                session_token, conversation_id,
                question, answer_text,
                intent=intent,
                status="partial",
                latency_ms=log_vals["duration_ms"],
            )
            return self._ok({
                "log_id": log_id,
                "session_token": session_token,
                "conversation_id": mirrored_conv_id,
                "text": answer_text,
                "highlights": [],
                "chart": None,
                "table": [],
                "intent": intent,
                "duration_ms": log_vals["duration_ms"],
            })

        # 3) LLM YANITI
        try:
            llm = llm_service.ask(question, data, intent, history=history)
        except AccessError as ae:
            return self._err(str(ae), code="forbidden")
        except Exception as exc:
            _logger.exception("PATRON! LLM hatası")
            log_vals.update({
                "status": "error",
                "error_message": _("LLM hatası: %s") % str(exc),
                "duration_ms": int((time.time() - started) * 1000),
            })
            try:
                Log.create(log_vals)
            except Exception:
                pass
            return self._err(_("AI yanıtı üretilemedi. Lütfen tekrar deneyin."))

        # 4) Grafik ve tablo üretimi
        chart_hint = llm.get("chart_hint") or data.get("chart_hint") or "none"
        chart = self._build_chart(data, chart_hint)
        table = self._build_table(data)

        log_vals.update({
            "llm_model": llm.get("model"),
            "answer_text": llm.get("text") or "",
            "chart_data": chart,
            "table_data": table,
            "tokens_used": int(llm.get("tokens") or 0),
            "duration_ms": int((time.time() - started) * 1000),
            "status": "error" if llm.get("error") else "success",
            "error_message": llm.get("error") or False,
        })
        log_id = Log.create(log_vals).id
        mirrored_conv_id = self._mirror_to_conversation(
            session_token, conversation_id,
            question, llm.get("text") or "",
            intent=intent,
            chart=chart,
            table=table,
            highlights=llm.get("highlights"),
            status=log_vals["status"],
            llm_model=llm.get("model"),
            tokens=log_vals["tokens_used"],
            latency_ms=log_vals["duration_ms"],
        )

        return self._ok({
            "log_id": log_id,
            "session_token": session_token,
            "conversation_id": mirrored_conv_id,
            "text": llm.get("text") or "",
            "highlights": llm.get("highlights") or [],
            "chart": chart,
            "table": table,
            "intent": intent,
            "duration_ms": log_vals["duration_ms"],
            "tokens": log_vals["tokens_used"],
        })

    # =========================================================
    # /patron/history — Önceki konuşma kayıtları
    # =========================================================
    @http.route(
        "/patron/history",
        type="json",
        auth="user",
        methods=["POST"],
        csrf=False,
    )
    def history(self, session_token=None, conversation_id=None, limit=50, **kwargs):
        """Kullanıcının sohbet geçmişini veya belirli bir oturumun mesajlarını döndürür.

        v19.0.5.2.0 unified: önce patron.conversation/message'a bakar (hem agent
        hem fast path artık buraya yazıyor → tek doğru kaynak). Conv bulunamazsa
        eski patron.query.log fallback.
        """
        try:
            self._require_patron()
        except AccessError as ae:
            return self._err(str(ae), code="forbidden")

        try:
            limit = max(1, min(int(limit or 50), 200))
        except (TypeError, ValueError):
            limit = 50

        env = request.env

        # 1) patron.conversation/message yolu
        conv = None
        try:
            if conversation_id:
                cand = env["patron.conversation"].browse(int(conversation_id))
                if cand.exists() and cand.user_id.id == env.user.id:
                    conv = cand
            if conv is None and session_token:
                conv = env["patron.conversation"].search(
                    [
                        ("user_id", "=", env.user.id),
                        ("session_token", "=", session_token),
                    ],
                    limit=1,
                ) or None
        except Exception:
            conv = None

        if conv is not None and conv.message_ids:
            msgs = conv.message_ids.sorted("sequence")[:limit]
            messages = []
            # user + sonraki assistant mesajlarını turlar halinde birleştir
            current = None
            for m in msgs:
                if m.role == "user":
                    if current:
                        messages.append(current)
                    current = {
                        "id": m.id,
                        "session_token": conv.session_token or "",
                        "conversation_id": conv.id,
                        "question": m.content or "",
                        "answer": "",
                        "chart": None,
                        "table": [],
                        "intent_domain": None,
                        "intent_operation": None,
                        "status": "success",
                        "created_at": m.create_date.isoformat() if m.create_date else None,
                    }
                elif m.role == "assistant" and current is not None:
                    if (m.content or "").strip():
                        current["answer"] = m.content
                    if m.chart_data:
                        current["chart"] = m.chart_data
                    if m.table_data:
                        current["table"] = m.table_data
                    if m.status:
                        current["status"] = m.status
                # tool/system mesajları UI history'de gösterilmez
            if current:
                messages.append(current)
            return self._ok({"messages": messages, "count": len(messages)})

        # 2) Fallback: eski query_log
        Log = env["patron.query.log"]
        domain = [("user_id", "=", env.user.id)]
        if session_token:
            domain.append(("session_token", "=", session_token))

        records = Log.search(domain, order="create_date asc, id asc", limit=limit)

        messages = []
        for r in records:
            messages.append({
                "id": r.id,
                "session_token": r.session_token or "",
                "question": r.question or "",
                "answer": r.answer_text or "",
                "chart": r.chart_data or None,
                "table": r.table_data or [],
                "intent_domain": r.intent_domain,
                "intent_operation": r.intent_operation,
                "status": r.status,
                "created_at": r.create_date.isoformat() if r.create_date else None,
            })

        return self._ok({"messages": messages, "count": len(messages)})

    # =========================================================
    # /patron/sessions — Kullanıcının sohbet oturumları listesi
    # =========================================================
    @http.route(
        "/patron/sessions",
        type="json",
        auth="user",
        methods=["POST"],
        csrf=False,
    )
    def sessions(self, limit=20, **kwargs):
        """Son N farklı sohbet oturumunu özet satır halinde döndürür."""
        try:
            self._require_patron()
        except AccessError as ae:
            return self._err(str(ae), code="forbidden")

        try:
            limit = max(1, min(int(limit or 20), 100))
        except (TypeError, ValueError):
            limit = 20

        Log = request.env["patron.query.log"]
        records = Log.search(
            [("user_id", "=", request.env.user.id), ("session_token", "!=", False)],
            order="create_date desc",
            limit=500,
        )

        seen = {}
        for r in records:
            if r.session_token in seen:
                continue
            seen[r.session_token] = {
                "session_token": r.session_token,
                "first_question": (r.question or "")[:80],
                "last_at": r.create_date.isoformat() if r.create_date else None,
            }
            if len(seen) >= limit:
                break

        return self._ok({"sessions": list(seen.values())})

    # =========================================================
    # /patron/healthcheck — Ollama bağlantı testi
    # =========================================================
    @http.route(
        "/patron/healthcheck",
        type="json",
        auth="user",
        methods=["POST"],
        csrf=False,
    )
    def healthcheck(self, **kwargs):
        """Ollama sunucusunun ve seçili modelin hazır olup olmadığını test eder."""
        try:
            self._require_patron()
        except AccessError as ae:
            return self._err(str(ae), code="forbidden")

        try:
            result = request.env["patron.llm.service"].healthcheck()
            return self._ok(result)
        except Exception as exc:
            _logger.exception("PATRON! healthcheck hatası")
            return self._err(_("Sağlık kontrolü başarısız: %s") % str(exc))

    # =========================================================
    # /patron/alerts — Son tetiklenen uyarı olayları (banner için)
    # =========================================================
    @http.route(
        "/patron/alerts",
        type="json",
        auth="user",
        methods=["POST"],
        csrf=False,
    )
    def alerts(self, only_unacknowledged=True, limit=20, **kwargs):
        """Patron grubu için son uyarı olaylarını döner."""
        try:
            self._require_patron()
        except AccessError as ae:
            return self._err(str(ae), code="forbidden")

        Event = request.env["patron.alert.event"]
        domain = []
        if only_unacknowledged:
            domain.append(("acknowledged", "=", False))
        try:
            events = Event.search(domain, order="triggered_at desc, id desc",
                                  limit=max(1, min(int(limit or 20), 100)))
        except Exception as exc:
            _logger.exception("PATRON! alerts hatası")
            return self._err(_("Uyarılar alınamadı: %s") % str(exc))

        items = [{
            "id": e.id,
            "alert_id": e.alert_id.id,
            "alert_name": e.alert_id.name,
            "rule_type": e.alert_id.rule_type,
            "triggered_at": e.triggered_at and e.triggered_at.isoformat() or None,
            "summary": e.summary,
            "acknowledged": e.acknowledged,
        } for e in events]

        return self._ok({"count": len(items), "items": items})

    @http.route(
        "/patron/alerts/acknowledge",
        type="json",
        auth="user",
        methods=["POST"],
        csrf=False,
    )
    def alerts_acknowledge(self, event_ids=None, **kwargs):
        """Verilen olay ID'lerini 'onaylandı' işaretler."""
        try:
            self._require_patron()
        except AccessError as ae:
            return self._err(str(ae), code="forbidden")

        ids = []
        for v in (event_ids or []):
            try:
                ids.append(int(v))
            except (TypeError, ValueError):
                continue
        if not ids:
            return self._ok({"updated": 0})

        Event = request.env["patron.alert.event"]
        events = Event.browse(ids).exists()
        events.write({"acknowledged": True})
        return self._ok({"updated": len(events)})

    # =========================================================
    # TRACE — debug paneli için yapılandırılmış konuşma kaydı
    # =========================================================
    @http.route(
        "/patron/trace",
        type="json",
        auth="user",
        methods=["POST"],
        csrf=False,
    )
    def trace(self, conversation_id=None, session_token=None, limit=30, **kwargs):
        """Bir konuşmanın son N mesajını yapısal döndürür (UI debug paneli için).

        Her mesaj: sequence, role, content, tool_name, tool_calls, tool_result.
        Frontend bu veriyi "doğru tool seçildi mi / ne çağrıldı / ne döndü / nasıl
        yorumlandı" sorularını okumak için kullanır.
        """
        try:
            self._require_patron()
        except AccessError as ae:
            return self._err(str(ae), code="forbidden")

        env = request.env
        conv = None
        try:
            if conversation_id:
                cand = env["patron.conversation"].browse(int(conversation_id))
                if cand.exists() and cand.user_id.id == env.user.id:
                    conv = cand
            if not conv and session_token:
                conv = env["patron.conversation"].search([
                    ("user_id", "=", env.user.id),
                    ("session_token", "=", session_token),
                ], order="id desc", limit=1)
        except Exception as exc:
            _logger.exception("PATRON! trace lookup hatası")
            return self._err(_("Trace okunamadı: %s") % str(exc))

        if not conv:
            return self._ok({"conversation_id": None, "messages": [], "count": 0})

        try:
            lim = max(1, min(int(limit or 30), 100))
        except (TypeError, ValueError):
            lim = 30

        msgs = conv.message_ids.sorted("sequence")
        if len(msgs) > lim:
            msgs = msgs[-lim:]

        out = []
        for m in msgs:
            tool_result = m.tool_result or None
            # tool_result büyük olabilir — kısalt
            tr_summary = None
            if isinstance(tool_result, dict):
                tr_summary = {
                    "ok": tool_result.get("ok"),
                    "status": tool_result.get("status"),
                    "error": tool_result.get("error"),
                }
                data = tool_result.get("data")
                if isinstance(data, list):
                    tr_summary["data_rows"] = len(data)
                    tr_summary["data_preview"] = data[:5]
                elif isinstance(data, dict):
                    tr_summary["data_keys"] = list(data.keys())[:20]
                    tr_summary["data_preview"] = {
                        k: data[k] for k in list(data.keys())[:8]
                    }
                elif data is not None:
                    tr_summary["data_preview"] = data
            out.append({
                "id": m.id,
                "sequence": m.sequence,
                "role": m.role,
                "content": (m.content or "")[:4000],
                "tool_name": m.tool_name or None,
                "tool_calls": m.tool_calls or None,
                "tool_result_full": tool_result,
                "tool_result_summary": tr_summary,
                "create_date": m.create_date and m.create_date.isoformat() or None,
            })

        return self._ok({
            "conversation_id": conv.id,
            "session_token": conv.session_token,
            "title": conv.name or "",
            "count": len(out),
            "messages": out,
        })

    # =========================================================
    # AGENT PATH — patron.agent (ReAct tool-calling) adaptörü
    # =========================================================
    def _ask_via_agent(self, question, session_token, conversation_id, started):
        """patron.agent.chat() çağırır, cevabı frontend zarfına uyarlar.

        Agent konuşma+mesaj kaydını kendi yapar (patron.conversation + patron.message).
        Burada chart/table için son tool_result'ı yakalar, eski envelope'a çevirir.
        """
        env = request.env
        Msg = env["patron.message"]

        # Observability: agent çağrısından önce intent'i tespit et ve response'a ekle.
        # Böylece eval/log sistemleri agent path'te de hangi domain/operation
        # algılandığını görebilir.
        pre_intent_payload = {}
        try:
            history_for_intent = self._recent_history(session_token, limit=6)
            pre_intent_payload = env["patron.intent.service"].detect(
                question, history=history_for_intent
            ) or {}
        except Exception:
            pre_intent_payload = {}

        # Aynı session_token için varsa konuşmayı tekrar kullan
        if not conversation_id and session_token:
            conv = env["patron.conversation"].search(
                [("user_id", "=", env.user.id), ("session_token", "=", session_token)],
                limit=1,
            )
            if conv:
                conversation_id = conv.id
            else:
                # Yeni konuşma: agent create ederken session_token'ı bağla
                new_conv = env["patron.conversation"].create({
                    "name": question[:57],
                    "user_id": env.user.id,
                    "session_token": session_token,
                })
                conversation_id = new_conv.id

        try:
            result = env["patron.agent"].chat(
                question,
                conversation_id=conversation_id,
            )
        except AccessError as ae:
            return self._err(str(ae), code="forbidden")
        except Exception as exc:
            _logger.exception("PATRON! agent hatası")
            return self._err(_("Agent hatası: %s") % str(exc))

        if result.get("status") != "success":
            return self._err(result.get("error") or _("Agent yanıtı üretilemedi."))

        # Son başarılı tool mesajından rows/chart_hint + export download çek
        chart = None
        table = {"columns": [], "rows": []}
        download = None
        conv_id = result.get("conversation_id")
        if conv_id:
            last_tool_msg = Msg.search(
                [("conversation_id", "=", conv_id), ("role", "=", "tool"),
                 ("status", "=", "success")],
                order="sequence desc", limit=1,
            )
            if last_tool_msg:
                tool_data = (last_tool_msg.tool_result or {}).get("data") or {}
                # data_service ile uyumlu mini shim: rows+chart_hint var
                shim = {
                    "rows": tool_data.get("rows") or [],
                    "chart_hint": tool_data.get("chart_hint") or "none",
                }
                chart = self._build_chart(shim, shim["chart_hint"])
                table = self._build_table(shim)
                # Export tool çağrılmışsa indirme bilgisini bağla
                if tool_data.get("download_url") and tool_data.get("filename"):
                    download = {
                        "url": tool_data["download_url"],
                        "filename": tool_data["filename"],
                        "size_bytes": tool_data.get("size_bytes"),
                        "source_tool": tool_data.get("source_tool"),
                    }

        return self._ok({
            "session_token": session_token,
            "conversation_id": conv_id,
            "text": result.get("text") or "",
            "chart": chart,
            "table": table,
            "download": download,
            "tool_calls": result.get("tool_calls") or [],
            "turns": result.get("turns"),
            "model": result.get("model"),
            "duration_ms": result.get("total_latency_ms") or int((time.time() - started) * 1000),
            "via": "agent",
            "intent": pre_intent_payload,
        })

    # =========================================================
    # GRAFİK / TABLO OLUŞTURUCULARI (sunucu tarafı normalize)
    # =========================================================
    def _build_chart(self, data, chart_hint):
        """data.rows + chart_hint → Chart.js formatında payload."""
        rows = data.get("rows") or []
        if not rows or chart_hint == "none":
            return None

        # İlk satırın anahtarlarına bakarak label/value alanlarını tahmin et
        first = rows[0]
        if not isinstance(first, dict):
            return None

        keys = list(first.keys())
        # Label adayı: string tipli ilk alan
        # Value adayı: sayısal ilk alan
        label_key = None
        value_key = None
        for k in keys:
            v = first[k]
            if label_key is None and isinstance(v, str):
                label_key = k
            elif value_key is None and isinstance(v, (int, float)):
                value_key = k
            if label_key and value_key:
                break

        if not label_key or not value_key:
            return None

        labels = [str(r.get(label_key, "")) for r in rows]
        values = [float(r.get(value_key, 0) or 0) for r in rows]

        return {
            "type": chart_hint,
            "labels": labels,
            "datasets": [
                {
                    "label": value_key.replace("_", " ").title(),
                    "data": values,
                }
            ],
            "options": {
                "responsive": True,
                "maintainAspectRatio": False,
                "plugins": {
                    "legend": {"position": "bottom"},
                    "title": {"display": False},
                },
            },
        }

    def _build_table(self, data):
        """data.rows → frontend için hazır tablo yapısı."""
        rows = data.get("rows") or []
        if not rows:
            return {"columns": [], "rows": []}

        first = rows[0] if isinstance(rows[0], dict) else {}
        columns = [
            {"key": k, "label": k.replace("_", " ").title()}
            for k in first.keys()
        ]
        return {
            "columns": columns,
            "rows": rows[:100],
        }
