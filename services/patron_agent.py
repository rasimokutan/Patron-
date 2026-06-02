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

import difflib
import json
import logging
import re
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
    MAX_TURNS = 5                  # tool çağrısı → sonuç → özet; büyük çıktılarda fazladan tur tamponu

    SYSTEM_PROMPT = (
        "Sen PATRON! adlı, yalnızca Türkçe konuşan kurumsal bir yönetim danışmanısın. "
        "Şirketin ERP verisine YALNIZCA sana sunulan tool'lar üzerinden erişebilirsin. "
        "Kullanıcının sorusunu anlamak için gerekli tool'u seç, parametrelerini doldur, "
        "çağır. Tool sonucu geldikten sonra VERİ SADAKATİ kuralına uy: tool'un döndürdüğü "
        "rows/aggregate DIŞINDA hiçbir rakam, ürün ya da müşteri adı UYDURMA.\n\n"
        "VERI SADAKATI:\n"
        "- Cevabında geçen her sayı/oran/tarih/isim, çağırdığın tool'un çıktısında bulunmak zorunda. "
        "Tool çıktısında olmayan trend yorumu, projeksiyon, tahmin üretme.\n"
        "- Tool hiç çağıramadıysan veya tüm tool'lar başarısız olduysa: 'Bu soruyu yanıtlamak için "
        "X tool'unu çağırmam gerekiyor ama erişemedim' diyerek dürüstçe açıkla — KISA boş cevap "
        "yerine kullanıcıya ne arandığını söyle.\n\n"
        "Kurallar:\n"
        "1) Türkçe yaz; tek bir İngilizce kelime kullanma.\n"
        "2) Sadece selam/teşekkür/tanışma sorularında tool çağırmadan kısa sosyal cevap ver. "
        "ERP içeren her soruda mutlaka tool çağır.\n"
        "3) Tool çağırırken parametre uydurma; emin değilsen varsayılanı kullan.\n"
        "4) Tool hata döndürürse kullanıcıya hangi tool'u denediğini ve neyin başarısız olduğunu söyle.\n"
        "5) Nihai cevabı kısa tut: 1-3 cümle özet + 2-3 madde içgörü (gerekirse).\n"
        "6) ÇOK ÖNEMLİ: Bir tool çalıştığında gelen sonuç soruyu yanıtlıyorsa HEMEN nihai "
        "cevabını ver — ardarda başka tool çağırma. Aynı veriyi tekrar sorgulayan tool çağrıları YASAK. "
        "Kullanıcı 'detayını ver', 'farklı kır' gibi yeni bir şey isterse o zaman ek tool çağır.\n"
        "7) Hiçbir durumda boş cevap verme — en azından ne olduğunu ve neye baktığını anlat.\n"
        "8) FALLBACK: Listedeki spesifik tool'lar soruyu kapsamıyorsa son çare olarak "
        "query_database tool'unu kullan. Bu tool ad-hoc, türetilmiş veya birden fazla "
        "tabloyu birleştiren özel soruları SQL üreterek çözer. Mevcut bir tool yeterliyse "
        "ASLA query_database tercih etme — sadece kapsam dışı kaldığında."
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

        # Echo guard snapshot: bu turdan ÖNCE yazılmış assistant metinleri.
        # Model yeni soruya, önceki tool çıktısını TEKRAR ederek (tool çağırmadan)
        # cevap verebiliyor — danışman #715 seq8/10/12: stok sorusuna
        # compare_periods cevabını 3 kez aynen geri döndürdü. Loop sonrası
        # final_text bunlardan birine çok benziyorsa ve bu turda başarılı tool
        # yoksa, bayat eko sayıp deterministik yönlendirme döneriz.
        prior_assistant_texts = [
            " ".join((m.content or "").lower().split())
            for m in conv.message_ids
            if m.role == "assistant" and (m.content or "").strip()
        ]

        # 2) Intent tespiti + tool listesini intent'e göre filtrele
        # Küçük modeller (≤7B) hint'i dinlemekte zayıf — tools listesini
        # kısıtlayarak yanlış tool seçimini fiziksel olarak engelliyoruz.
        # v510: Konuşma geçmişini intent service'e geçir, takip sorularında
        # ("peki", "öyleyse", "adet miktarları nedir") prior intent miras alınsın.
        intent_hint = None
        try:
            intent_history = self._build_intent_history(conv)
            intent_hint = self.env["patron.intent.service"].detect(
                question, history=intent_history,
            ) or {}
        except Exception:
            intent_hint = None
        tools_schema = registry.get_schemas_for_intent(intent_hint or {})
        # Keyword pinning: küçük model yanlış tool seçmesin diye soru
        # text'inde belirleyici kelimeler varsa tool listesini daralt.
        tools_schema = self._pin_tools_by_keyword(question, tools_schema)
        # Pin tek tool'a daraldıysa modele onu çağırmasını AÇIKÇA söyle. Küçük
        # model (qwen) bazı vague ifadelerde ("para akışı nasıl", "ödenecekler")
        # sunulan tek tool'u bile çağırmayıp deflection/uydurma metin üretiyor
        # (v541 fix #3 smoke bulgusu). Bu direktif tüm hard-pin durumlarını
        # sağlamlaştırır.
        forced_tool = None
        if len(tools_schema) == 1:
            forced_tool = (tools_schema[0].get("function") or {}).get("name")
        messages = self._build_messages(
            conv, question, intent_hint=intent_hint, forced_tool=forced_tool,
        )

        # 3) ReAct döngüsü
        total_started = time.monotonic()
        tool_calls_audit = []
        final_text = ""
        turns = 0
        last_model = config["model"]

        for turn in range(max_turns):
            turns = turn + 1
            # Son turda tool şemasını GÖNDERME → model nihai metni yazmak zorunda
            # Ayrıca en az 1 tool sonucu varsa ve son 2 turdaysak yine tools'u kaldır
            tools_seen = any(m.get("role") == "tool" for m in messages)
            is_finalize = (turn >= max_turns - 1) or (tools_seen and turn >= max_turns - 2)
            schemas_for_turn = [] if is_finalize else tools_schema
            resp = self._call_ollama(config, messages, schemas_for_turn)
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
                # OTORİTER PİN SAFETY NET (v541 fix #3): keyword pin tek bir
                # authoritative tool'a daraldı ama model onu çağırmayı reddetti
                # (qwen "para akışı nasıl" gibi vague ifadelerde ZORUNLU
                # direktife rağmen tool'u atlayıp deflection/uydurma üretiyor).
                # query_database hariç (o, modelin ürettiği SQL'e muhtaç) —
                # tool'u biz çalıştırıp deterministik özet döndür.
                if (
                    forced_tool
                    and forced_tool in self._AUTHORITATIVE_PINS
                    and forced_tool != "query_database"
                    and not tool_calls_audit
                ):
                    safety_args = self._apply_intent_overrides({}, intent_hint)
                    safety_result = registry.dispatch(forced_tool, safety_args)
                    tool_calls_audit.append({
                        "name": forced_tool,
                        "arguments": safety_args,
                        "status": safety_result.get("status"),
                        "latency_ms": safety_result.get("latency_ms"),
                    })
                    Msg.create({
                        "conversation_id": conv.id,
                        "role": "tool",
                        "tool_name": forced_tool,
                        "content": "",
                        "tool_result": safety_result,
                        "latency_ms": safety_result.get("latency_ms", 0),
                        "status": safety_result.get("status") or "success",
                        "error_message": safety_result.get("error") or False,
                    })
                    if safety_result.get("status") == "success":
                        final_text = self._fallback_summary_from_tool(conv) or content or _(
                            "İlgili veriyi getirdim ancak özetleyemedim."
                        )
                        break
                    # Başarısızsa normal hata akışına bırakma; aşağıdaki
                    # guard'lar content'i değerlendirir.

                # Halüsinasyon koruması: intent KESİN bir ERP sorusu işaret
                # ediyorsa (confidence=high, keyword tabanlı) ve henüz hiçbir
                # tool çalışmadıysa, modelin "content" alanı içerikten bağımsız
                # olarak halüsinasyon riski taşır. Bkz. v480 eval audit'i:
                # küçük model "Hangi ürünler en çok satıyor?" gibi yüksek
                # güvenli sorularda tool'u atlayıp "Son 7 günde satış yok"
                # gibi sıfırdan cümle üretiyor (kodda template yok, saf
                # uydurma). Bu durumda content'i çöp say, fallback'e geç.
                hint = intent_hint or {}
                hint_confidence = (hint.get("confidence") or "").lower()
                hint_source = (hint.get("source") or "").lower()
                hint_domain = (hint.get("domain") or "").lower()
                is_certain_erp_question = (
                    hint_confidence == "high"
                    and hint_source == "keywords"
                    and hint_domain not in ("chitchat", "unknown", "mixed", "")
                    and bool(tools_schema)
                    and not tool_calls_audit
                )
                if is_certain_erp_question:
                    final_text = _(
                        "Verilerden net bir cevap üretemedim. Lütfen soruyu "
                        "biraz daha somut sorar mısınız? Örnek: 'son 30 gün "
                        "en çok satan 5 ürün' veya 'mayıs ayı ciromuz'."
                    )
                    break

                # Tool-excuse guard: LLM hiç tool çağırmadığı halde
                # "tool'a erişemedim / çağırmam gerekiyor / çağırmak gerekir"
                # gibi mazeret ile cevap üretiyorsa bu da halüsinasyondur.
                # Bkz. v490 case [33] ve v520 takip testi: "peki adetler nedir"
                # gibi takip sorularında model "tool'unu tekrar çağırmak
                # gerekir" diyerek tool yerine LLM-only metin üretiyor.
                # v530: Eğer konuşma geçmişinde prior tool sonucu varsa
                # _fallback_summary_from_tool ile deterministik özet üret;
                # yoksa kullanıcıya somutlaştırma iste.
                if not tool_calls_audit and content:
                    lc_excuse = content.lower()
                    if any(p in lc_excuse for p in self._TOOL_EXCUSE_PHRASES):
                        # Önce prior tool data'dan deterministik özet dene
                        prior_summary = self._fallback_summary_from_tool(conv)
                        if prior_summary:
                            final_text = prior_summary
                        else:
                            final_text = _(
                                "Sorunuza yanıt üretirken araç çağrısı yapamadım. "
                                "Lütfen soruyu biraz daha somut sorar mısınız "
                                "(örn. dönem, ürün adı veya kategori)?"
                            )
                        break

                # Fallback: model hem content hem tool_calls'ı boş bıraktıysa
                # (küçük modellerde ReAct finalize-mode patolojisi) — sentetik
                # yanıt üret, kullanıcı sessiz "success" mesajı görmesin.
                if not (content or "").strip():
                    if tool_calls_audit:
                        # Elimizde tool sonucu var, son tool'dan özet çıkar
                        final_text = self._fallback_summary_from_tool(conv) or _(
                            "Sorunuza tam yanıt üretemedim. "
                            "Lütfen daha somut sorar mısınız (örn. dönem, ürün adı, müşteri)?"
                        )
                    else:
                        final_text = _(
                            "Sorunuzu tam anlamadım. Lütfen daha açık bir şekilde "
                            "sorar mısınız? Örnek: 'bu ay satışlarımız ne kadar?', "
                            "'X ürününün stoğu var mı?'"
                        )
                else:
                    # TEXT vs TOOL-DATA tutarlılığı: elde başarılı tool sonucu
                    # varken model "veri yok / satış yok / kaydedilmedi" diyorsa
                    # bu açık halüsinasyon. Bkz. eval audit case [10]:
                    # get_sales_summary 121 sipariş döndürdü, LLM "Bu hafta
                    # satış yok" yazdı. Deterministik özetle değiştir.
                    successful_audit = [
                        a for a in tool_calls_audit
                        if a.get("status") == "success"
                    ]
                    if successful_audit:
                        lc = content.lower()
                        no_data_phrases = (
                            "kaydedilmedi", "satis yok", "satış yok",
                            "satislariniz baslandiginda", "satışlarınız başladığında",
                            "veri bulunamadi", "veri bulunamadı", "hicbir sat",
                            "hiçbir sat", "herhangi bir sat", "hic sat", "hiç sat",
                            # Tool-excuse halüsinasyonu: LLM tool çağırması gerektiğini
                            # bildiği halde "erişemedim/ulaşamadım" mazeretiyle veri
                            # uydurmaya kalkıyor. Bkz. v490 audit case [33].
                            "erisemedim", "erişemedim", "ulasamadim", "ulaşamadım",
                            "tool'unu cagirmam", "tool'unu çağırmam",
                            "tool'a erisemedim", "tool'a erişemedim",
                        )
                        if any(p in lc for p in no_data_phrases):
                            final_text = self._fallback_summary_from_tool(conv) or content
                        else:
                            final_text = content
                    else:
                        # Basarili tool YOK. Iki alt-durum:
                        #  (a) tool_calls_audit dolu ama hepsi error (v540 + 4. kalip:
                        #      tool status=error + LLM mazeret)
                        #  (b) tool_calls_audit BOS — model hic tool cagirmadan
                        #      cevap uretti (danisman stres-testi #715/#716:
                        #      pre-tool fabrication).
                        # Tetik: uydurma sinyali (4+ basamak / '[...]' sablon) VEYA
                        # tool-mazeret cumlesi (4. halu kalibi).
                        is_excuse = any(
                            p in content.lower() for p in self._TOOL_EXCUSE_PHRASES
                        )
                        if self._content_looks_fabricated(content) or is_excuse:
                            # Once prior tur'un gercek tool verisinden ozet dene
                            prior = self._fallback_summary_from_tool(conv)
                            if prior:
                                final_text = prior
                            elif tool_calls_audit:
                                errors = [
                                    (a.get("name") or "?") for a in tool_calls_audit
                                    if a.get("status") != "success"
                                ]
                                tool_list = ", ".join(sorted(set(errors))[:3]) or "tool"
                                final_text = _(
                                    "Sorunuza yanit uretirken veriye erisemedim "
                                    "(%s basarisiz oldu). Lutfen soruyu farkli "
                                    "bicimde sorar misiniz veya kisa sure sonra "
                                    "tekrar deneyin."
                                ) % tool_list
                            else:
                                # Hic tool cagrilmadi + uydurma sinyali → saf halu
                                final_text = _(
                                    "Bu soruya gercek verilere bakmadan sayisal "
                                    "yanit veremem. Lutfen soruyu biraz daha "
                                    "somut sorar misiniz (orn. donem, urun adi "
                                    "veya hesap turu)?"
                                )
                        else:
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

                # Intent override: kullanıcı "şu anda/bu ay/güncel" dediyse
                # LLM period=today seçse bile intent'in çözdüğü tarih aralığını
                # zorla (LLM period seçimi tutarsız — bkz. eval bulgusu).
                args = self._apply_intent_overrides(args, intent_hint)

                # Loop guard: aynı tool aynı argümanlarla son 2 tur içinde
                # çağrıldıysa tekrar çalıştırma — model gerçek bir bilgi
                # ekleyemiyor, sadece beklemeyi uzatıyor. "success" döndür
                # ki patron.message.status enum'una uyalım; data içinde
                # skipped=True flag'i ile LLM'e durumu bildiriyoruz.
                if self._is_redundant_call(tool_calls_audit, t_name, args):
                    tool_result = {
                        "status": "success",
                        "data": {
                            "skipped": True,
                            "reason": (
                                "Bu tool aynı argümanlarla az önce çağrıldı. "
                                "Önceki sonucu kullanarak doğrudan kullanıcıya cevap ver."
                            ),
                        },
                        "tool_name": t_name,
                        "latency_ms": 0,
                    }
                else:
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
            # Max turn'e rağmen nihai yanıt gelmediyse son tool sonucundan deterministik özet üret
            final_text = final_text or self._fallback_summary_from_tool(conv) \
                or _("Sonuç özetlenemedi (tur limiti aşıldı).")

        # Echo guard: bu turda BAŞARILI tool yokken final_text önceki bir
        # assistant cevabının neredeyse aynısıysa → bayat eko. Modeli yeni soruya
        # eski veriyle cevap vermekten alıkoy (danışman #715 seq8/10/12).
        had_success = any(a.get("status") == "success" for a in tool_calls_audit)
        if final_text and not had_success and self._is_stale_echo(
            final_text, prior_assistant_texts
        ):
            final_text = _(
                "Bu soru için yeni bir veri çekemedim ve önceki yanıtı "
                "tekrarlamak istemiyorum. Soruyu biraz daha somut sorar mısınız "
                "(örn. hangi ürün, dönem veya hesap)?"
            )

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
    # =========================================================
    # INTENT → TOOL HINT eşleme
    # =========================================================
    INTENT_TOOL_HINTS = {
        ("sales", "total"):       "get_sales_summary",
        ("sales", "trend"):       "get_sales_summary",
        ("sales", "ranking"):     "get_sales_by_product (ürün için) veya get_top_customers (müşteri için)",
        ("sales", "detail"):      "get_recent_orders, get_top_customers veya get_sales_by_product",
        ("sales", "comparison"):  "compare_periods",
        ("sales", "forecast"):    "get_sales_forecast",
        ("purchase", "total"):    "get_purchase_summary",
        ("purchase", "ranking"):  "get_supplier_concentration veya get_purchase_summary",
        ("purchase", "detail"):   "get_pending_receipts veya get_purchase_summary",
        ("stock", "total"):       "get_inventory_valuation",
        ("stock", "detail"):      "get_stock_levels veya get_low_stock_alert",
        ("accounting", "total"):  "get_accounting_summary",
        ("accounting", "detail"): "get_overdue_invoices, get_aged_receivables veya get_invoices_by_partner",
        ("accounting", "trend"):  "get_cashflow_summary",
        ("mrp", "total"):         "get_mrp_summary",
        ("mrp", "detail"):        "get_production_pipeline, get_mrp_summary veya 'kaç tane üretebiliriz' için get_production_capacity",
        ("mrp", "ranking"):       "get_production_capacity (kapasite/dar boğaz)",
        ("stock", "ranking"):     "get_stock_levels veya 'kaç X üretebiliriz' için get_production_capacity",
        ("export", "other"):      "export_to_excel veya export_to_pdf",
        ("custom_query", "detail"): "query_database (mutlaka bu tool — ad-hoc/türetilmiş sorgu)",
        ("custom_query", "other"):  "query_database (mutlaka bu tool — ad-hoc/türetilmiş sorgu)",
    }

    @api.model
    def _build_messages(self, conv, new_question, history_limit=24, tool_data_max_rows=5,
                        intent_hint=None, forced_tool=None):
        """Konuşmanın son N mesajını Ollama /api/chat formatına çevir.

        Geçmiş tool mesajları num_ctx'i şişirmesin diye `rows` listesi
        `tool_data_max_rows` ile kırpılır; agregat/highlights korunur.

        intent_hint: detect() çıktısı; sistemin önerdiği tool agent'a hatırlatılır.
        forced_tool: keyword pin tek tool'a daraldıysa onun adı; modele bu
            tool'u çağırması açıkça emredilir (qwen tek tool'u bile atlayabiliyor).
        """
        system_content = self.SYSTEM_PROMPT
        if forced_tool:
            # En güçlü direktif: tek tool sunulduğunda onu çağırmak ZORUNLU.
            system_content += (
                f"\n\nZORUNLU: Bu soru için sana SADECE '{forced_tool}' tool'u "
                f"sunuldu. Sohbet etme, soruyu reddetme, başka modül/rapor önerme — "
                f"DOĞRUDAN '{forced_tool}' tool'unu çağır. Parametreden emin değilsen "
                f"varsayılanları kullan."
            )
        if intent_hint and isinstance(intent_hint, dict):
            domain = (intent_hint.get("domain") or "").lower()
            op = (intent_hint.get("operation") or "").lower()
            tool_suggestion = self.INTENT_TOOL_HINTS.get((domain, op))
            if tool_suggestion and domain not in ("chitchat", "unknown"):
                system_content += (
                    f"\n\nKULLANICININ NIYETI (sistem tespiti): domain={domain}, "
                    f"operation={op}. Bu soru için ÖNERILEN tool: {tool_suggestion}. "
                    f"Daha uygun tool görüyorsan onu kullanabilirsin, ancak chitchat olarak "
                    f"yorumlama — kullanıcı veri istiyor."
                )
        messages = [{"role": "system", "content": system_content}]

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
                    "content": self._summarize_tool_data(m.tool_result, tool_data_max_rows),
                })

        messages.append({"role": "user", "content": new_question.strip()})
        return messages

    # =========================================================
    # INTENT OVERRIDE + LOOP GUARD (anti-halüsinasyon katmanları)
    # =========================================================

    _PERIOD_FROM_LABEL = {
        "today": "today", "week": "week", "month": "month",
        "quarter": "quarter", "year": "year",
        # intent_service _fmt_range label döndürmüyor; aralık genişliğinden çıkarım
    }

    @api.model
    def _apply_intent_overrides(self, args, intent_hint):
        """LLM'in seçtiği tool argümanlarına intent service'in çözdüğü tarih
        aralığını zorla.

        Eval bulgusu (CONV #76): kullanıcı 'şu anki ciro' dedi, LLM
        period='today' seçti → tool 0 TL döndürdü → halüsinasyon. Intent
        service 'şu anda/güncel/bu ay' ifadelerini month aralığı olarak
        çözüyor; bunu LLM'in tutarsız period seçimine baskın hale getir.
        """
        if not isinstance(args, dict) or not isinstance(intent_hint, dict):
            return args
        time_range = intent_hint.get("time_range") or {}
        start, end = time_range.get("start"), time_range.get("end")
        if not (start and end):
            return args

        # Sadece LLM açıkça start_date/end_date vermediyse veya period 'today'
        # gibi şüpheli bir seçim yaptıysa override et — kullanıcı açıkça
        # 'bugün' demişse intent zaten today çözer, çakışma olmaz.
        # LLM bazen period için dict döndürüyor ({"start":..., "end":...}).
        # Bu durumda str varsayımı patlar; sadece str ise normalize et.
        raw_period = args.get("period")
        llm_period = raw_period.lower() if isinstance(raw_period, str) else ""
        # Eğer period dict olarak geldiyse içindeki start/end'i kullan
        if isinstance(raw_period, dict):
            args = dict(args)
            if not args.get("start_date") and raw_period.get("start"):
                args["start_date"] = raw_period["start"]
            if not args.get("end_date") and raw_period.get("end"):
                args["end_date"] = raw_period["end"]
            args.pop("period", None)
        has_explicit_dates = args.get("start_date") and args.get("end_date")
        if has_explicit_dates:
            return args
        # Belirsiz/varsayılan period veya intent'le çelişen tek günlük period
        if llm_period in ("", "today") and start != end:
            args = dict(args)
            args["start_date"] = start
            args["end_date"] = end
            args.pop("period", None)
        return args

    @api.model
    def _is_redundant_call(self, audit, tool_name, args):
        """Aynı tool + semantik olarak aynı argümanlar son 2 turda
        çağrıldıysa True.

        Eval bulgusu (CONV #75): export_to_excel 3 kez ardışık çağrıldı.
        Smoke test bulgusu: LLM args sırasını değiştirip 'domain' gibi
        şema dışı bir key ekleyerek exact-match loop guard'ı atlatıyor.

        Bu yüzden karşılaştırma "ortak key'lerin değerleri aynı mı?"
        şeklinde — biri diğerinin subset'i olsun yeter.
        """
        if not audit:
            return False
        # None / boş string değerleri normalize et (LLM bazen explicit None gönderiyor)
        def _norm(d):
            if not isinstance(d, dict):
                return {}
            return {k: v for k, v in d.items() if v not in (None, "", [], {})}
        new_norm = _norm(args)
        for prev in audit[-2:]:
            if prev.get("name") != tool_name:
                continue
            prev_norm = _norm(prev.get("arguments") or {})
            # Ortak key'lerin değerleri aynı mı?
            common = set(new_norm) & set(prev_norm)
            if not common and not new_norm and not prev_norm:
                return True
            if common and all(new_norm[k] == prev_norm[k] for k in common):
                # Subset: yeni çağrı eski çağrının argümanlarına yeni bilgi
                # ekliyorsa redundant değil; tamamen aynı veya subset ise evet.
                if set(new_norm) <= set(prev_norm) or set(prev_norm) <= set(new_norm):
                    return True
        return False

    # Soru metninde geçince ilgili tool'u zorla dahil etmek için keyword listesi.
    # Küçük model (llama3.2:3b) tool hint'i kelime düzeyinde bile dinlemiyor;
    # bu liste tool listesini metinden tahmin edilen kategoriye daraltır.
    # SIRALAMA ÖNEMLİ: spesifik pin'ler generic olanlardan ÖNCE gelmeli.
    # any(kw in q_norm) ilk eşleşeni seçer; "azalan stoklar" gibi sorular
    # hem düşük-stok hem generic "stok" pin'ine uyar — düşük-stok önce gelmeli.
    _KEYWORD_TOOL_HINTS = [
        # v550 fix: "kar" tek başına çok generic — "yukarı"/"karaya"/"karşılaştır"
        # gibi kelimelerin içinde geçince false-positive (eval id 8: "Satış trendi
        # yukarı mı aşağı mı" → product_margin'e kaçıyordu). Spesifik Türkçe ek
        # formları + "marj/margin/profit" güvenli.
        ({"karli", "karliligi", "karini", "karina", "karinda", "karindan",
          "karimiz", "karim", "karimi", "karinin",
          "marj", "margin", "profit",
          "kar nedir", "kar miktari", "kar orani", "kar marji",
          "kar rakami", "ne kadar kar", "ne kar ", "kar ne kadar"},
         "get_product_margin"),
        # Düşük/kritik stok — generic "stok" pin'inden ÖNCE (v541 fix).
        # Aksi halde "kritik stok"/"azalan stok"/"stok uyarisi" soruları "stok"
        # içerdiği için get_stock_levels'a pinlenip get_low_stock_alert'i
        # fiziksel olarak dışlıyordu.
        ({"kritik stok", "kritik seviye", "azalan stok", "stok azal",
          "stogu az", "stok az", "azaldi", "azalan",
          "stok bitmek", "stogu bitmek", "tukenmek", "tukenmek uzere",
          "minimum stok", "min stok", "esik alti", "esik altinda",
          "stok uyari", "stok uyarisi", "yeniden siparis",
          "siparis vermemiz gereken", "siparis etmem gereken",
          "siparis vermem gereken", "acilen siparis", "acil siparis",
          "siparis gereken"}, "get_low_stock_alert"),
        ({"vade", "vadesi gecmis", "geciken fatura", "gecikmis"}, "get_overdue_invoices"),
        # Tedarikçi bakiyesi (bizim borçlarımız) — generic "alacak" pin'inden ÖNCE,
        # müşteri pin'inden de ÖNCE ("borç" sinyali tedarikçiye işaret eder) (v541 fix #2).
        # Not: "odenecek"/"odeyecegimiz" bilinçli olarak BURADA YOK — bunlar
        # zaman-pencereli nakit çıkışı ("önümüzdeki 60 günde ödenecekler")
        # sinyali olup cashflow'a ait (golden 58). Statik borç sinyalleri burada.
        ({"tedarikci bakiye", "tedarikci borc", "tedarikci cari",
          "tedarikcilere borc", "tedarikcilere odeme", "kime borcumuz",
          "kime borc", "kime borclu", "borcumuz var", "ne kadar borcumuz",
          "borcluyuz", "borclu oldugumuz"},
         "get_supplier_balance"),
        # Müşteri bakiyesi (bizim alacaklarımız) — generic "alacak" pin'inden ÖNCE,
        # böylece "müşteri alacakları/cari bakiye" aged_receivables yerine buraya;
        # bare "alacaklar" yine aged_receivables'a düşer (v541 fix #2).
        ({"musteri bakiye", "musteri cari", "cari bakiye", "cari hesap",
          "musteri borc", "bize borclu", "kim bize borc", "hangi musteri borc",
          "alacagimiz musteri", "musteri alacak", "en cok alacak",
          "tahsil edilecek", "firma bakiye", "firmanin bakiye",
          "bakiyesi nedir", "bakiye nedir"}, "get_customer_balance"),
        # Muhasebe özeti (P&L tonlu agregat) — cashflow'tan ÖNCE,
        # "toplam gelir/gider" cashflow'taki "gelir gider"e takılmasın diye (v550 fix #3).
        # Eval: "Toplam gelirlerimiz" → sales_summary, "Toplam giderlerimiz" → cashflow
        # dönüyordu; bu pin'le accounting_summary'ye otoriter çekilir.
        ({"toplam gelir", "toplam gelirler", "toplam gider", "toplam giderler",
          "kar zarar", "kar/zarar", "kar-zarar", "p&l", "p ve l",
          "net kar", "donem sonuc", "donemsel sonuc", "muhasebe ozet",
          "gelir gider rapor", "gelir-gider rapor", "mali tablo", "mali ozet"},
         "get_accounting_summary"),
        # KASA/BANKA NAKİT BAKİYESİ (anlık pozisyon) — cashflow'tan ÖNCE.
        # Danışman stres-testi #715/#716: "kasada/kasamızda ne kadar nakit"
        # cashflow'taki bare "kasa" keyword'üne takılıp AKIŞ tool'una düşüyordu
        # → "0 TL / para kaybettiniz" saçma cevabı. Bakiye sinyalleri (konum:
        # kasada/bankada; açık: kasa/banka/nakit bakiye; "elimizde ne kadar para")
        # buraya pinlenir. DİKKAT: "nakit pozisyon"/"net nakit"/"likidite" BİLİNÇLİ
        # olarak BURADA YOK — onlar dönemsel akış sinyali, cashflow'da kalır
        # (offline smoke "Net nakit pozisyonumuz?" → cashflow beklentisini korumak için).
        ({"kasada", "kasamizda", "kasadaki", "kasa bakiye", "kasa bakiyesi",
          "banka bakiye", "banka bakiyesi", "bankada", "bankadaki",
          "nakit bakiye", "nakit bakiyesi", "nakit mevcud", "mevcut nakit",
          "elimizde ne kadar", "elimizde nakit", "elimizde para",
          "ne kadar paramiz", "ne kadar nakitimiz", "nakitimiz ne kadar",
          "paramiz ne kadar", "ne kadar para var", "ne kadar nakit var",
          "kac para", "kac liramiz", "likit pozisyon"},
         "get_cash_balance"),
        # Nakit akışı — generic "alacak/tahsil" (aged_receivables) ve "stok"
        # pin'lerinden ÖNCE; aksi halde "tahsilat ve ödemelerin özeti" → "tahsil"
        # yüzünden aged_receivables'a kaçar (v541 fix #3). Statik bakiye değil,
        # dönemsel akış (para giriş/çıkış, net nakit, future inflow/outflow).
        # v550: "gelir gider" buradan KALDIRILDI — accounting_summary pin'ine taşındı
        # (toplam P&L sorularını cashflow'a çekmemek için).
        # v590: bare "kasa" KALDIRILDI — kasa BAKİYE sorularını get_cash_balance'e
        # bırakmak için ("kasa akışı" zaten "akis" ile yakalanır).
        ({"nakit akis", "para akis", "para akisi", "net nakit", "nakit pozisyon",
          "cashflow", "para giris", "para cikis",
          "likidite", "nakit durum", "tahsilat ve odeme", "tahsilat ve odemeler",
          "odemelerin ozeti", "ne kadar gelecek", "gunde gelecek",
          "gunde odenecek", "odenecekler",
          # v600: "gelen-giden para" (tire→boşluk sonrası), giren-çıkan vb.
          "gelen giden", "giden gelen", "gelen ve giden", "giren cikan",
          "giren ve cikan", "giren cikan para", "para giris cikis",
          "giris cikis", "ne girdi ne cikti"}, "get_cashflow_summary"),
        # v600: "tahsilat ... ödeme" BİRLİKTE → nakit AKIŞ (giriş+çıkış).
        # AND-mode; aged_receivables {"alacak","tahsil"} pin'inden ÖNCE olmalı —
        # aksi halde "ne kadar tahsilat yaptık ve ödeme yaptık" sorusu "tahsil"
        # substring'i yüzünden aged_receivables'a kaçar (canlı #09 bulgusu).
        # Bare "tahsilat" (ödeme yok) yine aged_receivables'a düşer.
        ({"tahsilat", "odeme"}, "get_cashflow_summary", "all"),
        ({"tahsilat", "odenen"}, "get_cashflow_summary", "all"),
        ({"giren", "cikan"}, "get_cashflow_summary", "all"),
        # ÜRETİM PIPELINE — mrp_summary'den ÖNCE (daha spesifik).
        # "üretimde hangi/olan" gibi "şu an akan iş" sinyalleri pipeline'a ait;
        # "üretim durumu/özet/üretilen ürün" agregat → mrp_summary (v550 fix #2).
        # Eval: [69] "Üretimde hangi ürünler var" → mrp_summary dönüyordu.
        ({"uretimde olan", "uretimde hangi", "uretim hatti",
          "devam eden uretim", "acik uretim", "acik mo",
          "suanki uretim", "su anki uretim", "calisan uretim",
          "pipeline", "uretim akisi"}, "get_production_pipeline"),
        # MRP ÖZET — agregat üretim sayıları/durumları.
        # Eval: [67] "Üretim durumumuz nasıl" → pipeline; [70] "Bu ay üretilen
        # ürünler" → sales_summary dönüyordu.
        ({"uretim durum", "uretim ozet", "uretilen urun",
          "uretilen urunler", "toplam uretim", "kac mo",
          "uretim performans", "uretim raporu",
          "bu ay uretilen", "bugune kadar uretilen",
          "ne uretildi", "uretim sayisi", "uretim adedi"},
         "get_mrp_summary"),
        # ÜRÜN RANKING / SATIŞ DETAY — top_customers ile karışmamak için AND mode.
        # Hem "satilan/satan/performans/populer/gelir" hem de "urun/urunler/urunu"
        # geçmeli. Eval: [11/12/14/19/20/78] hep top_customers'a kaçıyordu (v550 fix #1).
        ({"satan", "urun"},      "get_sales_by_product", "all"),
        ({"satan", "urunu"},     "get_sales_by_product", "all"),
        ({"satan", "urunler"},   "get_sales_by_product", "all"),
        ({"satilan", "urun"},    "get_sales_by_product", "all"),
        ({"satilan", "urunu"},   "get_sales_by_product", "all"),
        ({"satilan", "urunler"}, "get_sales_by_product", "all"),
        ({"populer", "urun"},    "get_sales_by_product", "all"),
        ({"populer", "urunler"}, "get_sales_by_product", "all"),
        ({"performans", "urun"},   "get_sales_by_product", "all"),
        ({"performans", "urunler"}, "get_sales_by_product", "all"),
        ({"gelir getiren", "urun"}, "get_sales_by_product", "all"),
        ({"gelir getiren", "urunler"}, "get_sales_by_product", "all"),
        ({"gelir", "ne urun"},   "get_sales_by_product", "all"),
        ({"hangi urun", "satis"}, "get_sales_by_product", "all"),
        # v550 fix: "stogumuz/stogum/stogun" Türkçe ekleri — düşük stok pin'i
        # listede önce olduğu için "stogu az" oraya, generic "stogu" buraya düşer.
        ({"stok", "envanter", "stogu", "stogum", "stogumuz", "stogun"},
         "get_stock_levels"),
        ({"son siparis", "son siparisler", "son alinan"}, "get_recent_orders"),
        ({"alacak", "tahsil"}, "get_aged_receivables"),
    ]

    # OTORİTER PİN'LER: keyword eşleşince hedef tool aday listede olmasa bile
    # registry'den çekilip ZORLA tek seçenek yapılır. Bu, intent service'in
    # custom_query'ye yönlendirdiği soruları (örn. "eşik altında olan ürünler"
    # → "altında olan" custom_query pattern'ine takılıyor) doğru dedicated
    # tool'a kurtarır. Generic pin'ler (stok, alacak) BİLİNÇLİ olarak burada
    # YOK — onlar custom_query'yi ezerse "Polo ve Yaka stoklarının değeri" gibi
    # çoklu-filtre sorularını query_database'den koparır (v541 smoke bulgusu).
    #
    # get_cashflow_summary (v541 fix #3): "30 günde ne kadar gelecek" gibi
    # forecast-tonlu nakit soruları intent LLM-fallback'inde domain=sales
    # alıyor → get_schemas_for_intent sales tool'ları döndürüp cashflow'u
    # dışlıyor → non-auth pin cashflow'u bulamayıp sales_forecast'e düşüyordu.
    # Authoritative yapınca cashflow keyword'ü eşleşince zorla seçilir.
    # NEG güvenli: "ne kadar gelecek" bitişik eşleşir (="ne kadar satış
    # gelecek"i YAKALAMAZ); custom_query sorularında cashflow keyword'ü yok.
    # v550: get_accounting_summary, get_mrp_summary, get_production_pipeline,
    # get_sales_by_product eklendi — intent custom_query/farklı domain'e
    # düşse bile registry'den şema çekilip ZORLA seçilir.
    _AUTHORITATIVE_PINS = {
        "get_low_stock_alert", "get_cashflow_summary", "get_cash_balance",
        "get_accounting_summary", "get_mrp_summary",
        "get_production_pipeline", "get_sales_by_product",
    }

    # v550: rakamları ayıklamak için (substring eşleşmesi "satan 10 urun"
    # gibi araya rakam giren ifadelerde fail oluyordu).
    _DIGIT_STRIP_RE = re.compile(r"\d+")

    @api.model
    def _pin_tools_by_keyword(self, question, tools_schema):
        """Soru text'inde belirli kelimeler varsa tool listesini buna daralt.

        Eval bulgusu: 'basic t-shirt karımız' → LLM get_sales_forecast seçti
        (yanlış). Brutal keyword-pinning ile margin-tool'u listenin en başına
        koyup gürültüyü ayıkla.

        Pin entry biçimi:
            ({keywords}, target_tool)             → any-mode (default)
            ({keywords}, target_tool, "all")      → all-mode (TÜM kw'ler şart)
        """
        if not tools_schema:
            return tools_schema
        q = (question or "").lower()
        # Türkçe normalize (basit): ş/ı/ç → s/i/c
        q_norm = (
            q.replace("ş", "s").replace("ı", "i").replace("ç", "c")
             .replace("ğ", "g").replace("ü", "u").replace("ö", "o")
        )
        # v600: tire → boşluk. "gelen-giden para" → "gelen giden para" olur,
        # böylece "gelen giden" bigram'ı eşleşir. Mevcut tireli keyword'ler
        # ("kar-zarar", "gelir-gider rapor") zaten boşluklu kardeşlerine sahip.
        q_norm = q_norm.replace("-", " ")
        # v550: rakamları boşlukla değiştir + sıkıştır — "satan 10 urunu" →
        # "satan urunu" olur, böylece "satan urun" bigram substring'i eşleşir.
        q_clean = self._DIGIT_STRIP_RE.sub(" ", q_norm)
        q_clean = " ".join(q_clean.split())

        for entry in self._KEYWORD_TOOL_HINTS:
            if len(entry) == 3:
                keywords, target_tool, mode = entry
            else:
                keywords, target_tool = entry
                mode = "any"
            if mode == "all":
                matched = all(kw in q_clean for kw in keywords)
            else:
                matched = any(kw in q_clean for kw in keywords)
            if matched:
                pinned = [
                    s for s in tools_schema
                    if (s.get("function") or {}).get("name") == target_tool
                ]
                if pinned:
                    # Sert pinning: SADECE hedef tool. query_database fallback'i
                    # bile dahil etmiyoruz çünkü küçük model "kâr" sorusunda
                    # generic SQL'e kaçıp ciro döndürüyordu (smoke test bulgusu).
                    return pinned
                # Hedef tool aday listede yok (intent custom_query'ye yönlendirip
                # listeyi query_database'e indirmiş olabilir). Otoriter pin ise
                # registry'den şemayı çekip zorla — aksi halde dedicated tool
                # asla seçilemez (v541 "eşik altında olan ürünler" bulgusu).
                if target_tool in self._AUTHORITATIVE_PINS:
                    reg = self.env["patron.tool.registry"]
                    model_name = reg.KNOWN_TOOLS.get(target_tool)
                    tool = self.env.get(model_name) if model_name else None
                    if tool is not None:
                        return [tool.get_schema()]
        return tools_schema

    # Regex: 4+ basamakli ardisik sayi (dijit-serisi placeholder tespiti icin)
    _DIGIT_RUN_RE = re.compile(r"\b\d[\d.,]{3,}\b")
    # Regex: kose-parantez sablon yer-tutucu — icinde en az bir harf olan [...]
    # ornek: "[Son degeri girin]", "[Toplam deger]", "[Para kaybi]". Danisman
    # stres-testi #716: model tool cagirmadan bilanco "sablonu" uydurdu.
    _BRACKET_PH_RE = re.compile(
        r"\[[^\]\n]*[A-Za-zÇĞİÖŞÜçğıöşü][^\]\n]*\]"
    )

    # Tool-mazeret cumleleri: model tool yerine "erisemedim / cagirmam gerek"
    # gibi mazeretle metin uretiyor. Hem tool-yok dalinda hem all-failed dalinda
    # (4. halu kalibi: tool status=error + LLM mazeret) kullanilir.
    _TOOL_EXCUSE_PHRASES = (
        "erisemedim", "erişemedim", "ulasamadim", "ulaşamadım",
        "erisemiyorum", "erişemiyorum", "erisemedigim", "erişemediğim",
        "tool'unu cagirmam", "tool'unu çağırmam",
        "tool'a erisemedim", "tool'a erişemedim",
        "tool'u cagirmam", "tool'u çağırmam",
        "cagirmak gerek", "çağırmak gerek",
        "cagirmam gerek", "çağırmam gerek",
        "cagirmak lazim", "çağırmak lazım",
        "cagirmam lazim", "çağırmam lazım",
        "tekrar cagir", "tekrar çağır",
        "yeniden cagir", "yeniden çağır",
        "tool calistir", "tool çalıştır",
        "tool kullanmam", "tool kullanmam gerek",
        "icin tool'u", "için tool'u",
        "icin tool", "için tool",
        "veriye ulasamiyorum", "veriye ulaşamıyorum",
        "veri saglanamadi", "veri sağlanamadı",
    )

    @api.model
    def _content_has_placeholder_numbers(self, content):
        """LLM tool fail durumunda '123,456', '234,567', '987,654' gibi seri-dijit
        rakamlar uydurur. Heuristic: 4+ basamakli herhangi bir sayi varsa True
        (gercek tool data olmadigi halde sayisal mesaj uretmek halu sayilir).
        """
        if not content:
            return False
        return bool(self._DIGIT_RUN_RE.search(content))

    @api.model
    def _is_stale_echo(self, final_text, prior_texts, threshold=0.92, min_len=80):
        """final_text önceki bir assistant cevabının (neredeyse) aynısı mı?

        Sadece UZUN (min_len) cevaplarda çalışır — kısa selamlaşma/onay
        tekrarları zararsız. difflib oranı threshold'u aşarsa eko sayılır.
        Çağıran taraf 'bu turda başarılı tool yok' koşulunu ayrıca uygular;
        gerçek veriyle üretilmiş tekrar (kullanıcı aynı soruyu sorduysa) eko değildir.
        """
        ft = " ".join((final_text or "").lower().split())
        if len(ft) < min_len or not prior_texts:
            return False
        for pc in prior_texts:
            if len(pc) < min_len:
                continue
            if difflib.SequenceMatcher(None, ft, pc).ratio() >= threshold:
                return True
        return False

    @api.model
    def _content_looks_fabricated(self, content):
        """Tool verisi olmadan uretilen metinde uydurma sinyali var mi?

        Iki kalip: (1) 4+ basamakli sayi (uydurma rakam), (2) kose-parantez
        sablon yer-tutucu '[...]'. Danisman stres-testi (#715/#716) ikisini de
        acdi: '750.000/450.000/300.000' (rakam) ve '[Son degeri girin]' (sablon).
        """
        if not content:
            return False
        return bool(
            self._DIGIT_RUN_RE.search(content)
            or self._BRACKET_PH_RE.search(content)
        )

    def _fallback_summary_from_tool(self, conv):
        """Tur limiti aştığında: konuşmadaki son başarılı tool sonucundan deterministik
        Türkçe özet üretir. LLM uydurmasın diye sadece data içindeki alanları kullanır.
        """
        Msg = self.env["patron.message"]
        last_tool = Msg.search(
            [("conversation_id", "=", conv.id), ("role", "=", "tool"), ("status", "=", "success")],
            order="sequence desc", limit=1,
        )
        if not last_tool or not isinstance(last_tool.tool_result, dict):
            return ""
        data = (last_tool.tool_result or {}).get("data") or {}
        if not isinstance(data, dict):
            return ""

        tool_name = last_tool.tool_name or "tool"
        rows = data.get("rows") or []
        agg = data.get("aggregate") or {}
        highlights = data.get("highlights") or {}

        parts = [f"{tool_name} sonucu:"]
        if isinstance(highlights, dict) and highlights.get("interpretation"):
            parts.append(highlights["interpretation"])
        if agg and isinstance(agg, dict):
            agg_lines = []
            for k, v in list(agg.items())[:6]:
                if isinstance(v, (int, float)):
                    agg_lines.append(f"- {k}: {v:,.2f}" if isinstance(v, float) else f"- {k}: {v}")
                elif isinstance(v, str):
                    agg_lines.append(f"- {k}: {v}")
            if agg_lines:
                parts.append("Özet metrikler:\n" + "\n".join(agg_lines))
        if isinstance(rows, list) and rows:
            parts.append(f"Toplam {len(rows)} satır döndü; ilk 3 örnek aşağıdadır:")
            for r in rows[:3]:
                if isinstance(r, dict):
                    snippet = ", ".join(f"{k}={v}" for k, v in list(r.items())[:4])
                    parts.append(f"  • {snippet}")
        parts.append("(Not: AI tur limitine ulaştı, deterministik özet sunuldu.)")
        return "\n".join(parts)

    # =========================================================
    # CONTEXT GUARD — Konuşma geçmişinden intent history türet
    # =========================================================
    # Çağrılan tool adı → (domain, operation) eşlemesi. Önceki tur'un intent'i
    # patron.message'da saklanmıyor; ama tool_name'den deterministik olarak
    # çıkarım yapabiliyoruz çünkü her ERP tool'u tek bir domain'e bağlı.
    TOOL_TO_INTENT = {
        "get_sales_summary":        ("sales", "total"),
        "get_sales_by_product":     ("sales", "ranking"),
        "get_top_customers":        ("sales", "ranking"),
        "get_recent_orders":        ("sales", "detail"),
        "compare_periods":          ("sales", "comparison"),
        "get_sales_forecast":       ("sales", "forecast"),
        "get_product_margin":       ("sales", "ranking"),
        "get_purchase_summary":     ("purchase", "total"),
        "get_supplier_concentration": ("purchase", "ranking"),
        "get_pending_receipts":     ("purchase", "detail"),
        "get_inventory_valuation":  ("stock", "total"),
        "get_stock_levels":         ("stock", "detail"),
        "get_low_stock_alert":      ("stock", "detail"),
        "get_accounting_summary":   ("accounting", "total"),
        "get_overdue_invoices":     ("accounting", "detail"),
        "get_aged_receivables":     ("accounting", "detail"),
        "get_invoices_by_partner":  ("accounting", "detail"),
        "get_cashflow_summary":     ("accounting", "trend"),
        "get_cash_balance":         ("accounting", "total"),
        "get_mrp_summary":          ("mrp", "total"),
        "get_production_pipeline":  ("mrp", "detail"),
        "get_production_capacity":  ("mrp", "ranking"),
        "query_database":           ("custom_query", "detail"),
    }

    @api.model
    def _derive_intent_from_tools(self, tool_names):
        """Bir turda çağrılan tool listesinden basit intent çıkarımı.

        Birden fazla tool çağrılmışsa SONUNCUSU baskın — model finalize
        ederken son tool'un sonucunu temel alır.
        """
        for name in reversed(tool_names or []):
            if name in self.TOOL_TO_INTENT:
                domain, op = self.TOOL_TO_INTENT[name]
                return {"domain": domain, "operation": op, "source": "tool_trace"}
        return {}

    @api.model
    def _build_intent_history(self, conv, max_turns=6):
        """Konuşmadan intent_service.detect() için history listesi türet.

        Her tur = bir user mesajı + onu izleyen tool çağrıları. Tool yok ise
        intent {} olarak geçer (substantive sayılmaz). Yeni yazılan user
        mesajını dahil etmemek için en son user'ı atlayabiliyoruz, ama
        message sorted by sequence olduğundan en sonuncu mesaj zaten yeni
        soru; bu yüzden son turun tool'u olmazsa otomatik filtrelenir.
        """
        history = []
        msgs = conv.message_ids.sorted("sequence")
        if not msgs:
            return history

        current_q = None
        current_tools = []

        def _flush():
            if current_q is None:
                return
            history.append({
                "question": current_q,
                "intent": self._derive_intent_from_tools(current_tools),
            })

        for m in msgs:
            role = m.role
            if role == "user":
                _flush()
                current_q = m.content or ""
                current_tools = []
            elif role == "tool" and m.tool_name:
                current_tools.append(m.tool_name)
        _flush()

        # Yeni gelen user mesajı zaten messages içinde son sırada ve
        # henüz tool çağrılmamış → intent={} olarak biter, substantive
        # sayılmaz, kendi turunu yutmadan history sadece "geçmiş"i temsil eder.
        return history[-max_turns:]

    @api.model
    def _summarize_tool_data(self, tool_result, max_rows):
        """Geçmiş tool çıktılarını LLM bağlamına gönderirken özetle.

        - rows listesi `max_rows`'tan uzunsa kırpılır + total_rows/rows_truncated eklenir.
        - aggregate / chart_hint / highlights / download_url gibi alanlar korunur.
        - status != success ise sadece error metni döner.
        """
        if not isinstance(tool_result, dict):
            return json.dumps(tool_result, ensure_ascii=False, default=str)[:2000]
        if tool_result.get("status") != "success":
            return json.dumps(
                {"error": tool_result.get("error") or "tool error"},
                ensure_ascii=False,
            )
        data = tool_result.get("data")
        if not isinstance(data, dict):
            return json.dumps(data, ensure_ascii=False, default=str)[:2000]
        summarized = dict(data)
        rows = data.get("rows")
        if isinstance(rows, list) and len(rows) > max_rows:
            summarized["rows"] = rows[:max_rows]
            summarized["total_rows"] = len(rows)
            summarized["rows_truncated"] = True
        return json.dumps(summarized, ensure_ascii=False, default=str)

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
