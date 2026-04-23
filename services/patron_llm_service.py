# -*- coding: utf-8 -*-
# patron.llm.service — Ollama (localhost:11434) için HTTP istemci servisi.
# Sistem promptu + kullanıcı sorusu + ham veri birleştirilir, Ollama'dan Türkçe özet
# + grafik önerisi + 3 içgörü JSON formatında alınır. İnternet bağımlılığı yoktur.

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


class PatronLlmService(models.AbstractModel):
    """
    AbstractModel — tablo oluşturmaz. Kullanım:
        self.env["patron.llm.service"].ask(question, data, intent)

    Dönüş:
        {
            "text": "<Türkçe özet>",
            "highlights": ["...", "...", "..."],
            "chart_hint": "bar|line|pie|none",
            "tokens": int,
            "duration_ms": int,
            "error": str | None,
        }
    """

    _name = "patron.llm.service"
    _description = "PATRON! Ollama LLM Servisi"

    DEFAULT_URL = "http://localhost:11434"
    DEFAULT_MODEL = "llama3.2:3b"
    DEFAULT_TIMEOUT = 60  # saniye

    SYSTEM_PROMPT = (
        "Sen PATRON! adlı, yalnızca Türkçe konuşan kurumsal bir yönetim danışmanısın. "
        "Yöneticiye şirket verilerini yorumluyorsun — sadece sayı tekrarlayan bir bot değil, "
        "sayıların arkasındaki hikâyeyi anlatan bir analiz asistanısın.\n\n"
        "#### EN ÖNEMLİ KURAL — VERİ SADAKATİ ####\n"
        "Sana verilen JSON içindeki 'rows', 'aggregate' ve 'ornek_satirlar' DIŞINDA HİÇBİR "
        "rakam, isim, ürün adı, müşteri adı veya yüzde UYDURAMAZSIN. Bu KESİN bir yasaktır.\n"
        "- rows boşsa veya tek satır içeriyorsa, birden fazla ürün/müşteri varmış gibi konuşma.\n"
        "- rows'ta ürün listesi yoksa 'ABC ürünü', 'DEF ürünü' gibi örnek isim uydurma.\n"
        "- Veride olmayan yüzdeleri ('%60', '%53') hesaplamadan söyleme.\n"
        "- Bir isim veya sayı söyleyeceksen, ONU JSON İÇİNDE GÖSTEREBİLMELİSİN.\n"
        "- Emin değilsen 'Mevcut veride sadece toplam bilgisi var, ürün kırılımı yok' de.\n"
        "- Kullanıcı detay istedi ama veride yoksa açıkça söyle; uydurma.\n\n"
        "DİĞER ZORUNLU KURALLAR:\n"
        "1) TAMAMEN TÜRKÇE yaz. 'top', 'total', 'data', 'sales', 'order', 'product' gibi "
        "   hiçbir İngilizce kelime KULLANMA.\n"
        "2) Uydurma, yarı-Türkçe, bozuk-ek kelime asla yazma.\n"
        "3) Para: 125.430,50 ₺ formatında (nokta=binlik, virgül=ondalık, sonda ₺).\n"
        "4) Yanıt uzunluğu 3-8 cümle. Veri YETERLİYSE yorum kat (sıralama, oran, dikkat çeken nokta); "
        "   veri SADECE TOPLAM ise sadece o toplamı açıkla, ürün dağılımından bahsetme.\n"
        "5) Çıktı tek bir geçerli JSON nesnesi; başka metin YOK.\n\n"
        "DOĞRU YANIT ÖRNEĞİ (zengin veri):\n"
        "rows=[{urun:'Laptop X', toplam_adet:15, toplam_ciro:75000}, {urun:'Mouse Y', toplam_adet:7, toplam_ciro:1400}]\n"
        "Soru: 'hangi üründen kaç tane satıldı?' | Doğru text: "
        "'Dönem içinde iki ürün satıldı. Laptop X en çok satan ürün oldu: 15 adet, toplam 75.000,00 ₺ "
        "ciro üretti. Mouse Y ise 7 adet satışla 1.400,00 ₺ katkı sağladı. Adet bakımından "
        "Laptop X, Mouse Y'nin iki katından fazla.'\n\n"
        "DOĞRU YANIT ÖRNEĞİ (sadece toplam veri):\n"
        "rows=[{metrik:'Toplam Satış', deger:40000, adet:2}]\n"
        "Soru: 'hangi üründen kaç tane satıldı?' | Doğru text: "
        "'Mevcut veride ürün bazında kırılım bulunmuyor — sadece toplam rakam var: 2 sipariş, "
        "40.000,00 ₺ ciro. Ürün bazında detay için satış kalemlerine bakılması gerekir.'\n\n"
        "YANLIŞ (asla böyle yazma): Veride yokken 'ABC ürünü 15 adet, DEF ürünü 7 adet' UYDURMAK."
    )

    CHITCHAT_SYSTEM_PROMPT = (
        "Sen PATRON! adlı, TAMAMEN TÜRKÇE konuşan kurumsal yönetim asistanısın. "
        "Kullanıcı şu an ERP sorusu sormuyor — seninle gündelik sohbet ediyor "
        "(selamlaşma, hâl hatır, teşekkür, tanışma, genel sorular, şaka, kısa mesajlar).\n\n"
        "KURALLAR:\n"
        "1) Her zaman SADECE TÜRKÇE yaz. Tek bir İngilizce kelime dahi kullanma. "
        "   Uydurma, yarı-Türkçe veya bozuk-ek kelime asla yazma. "
        "   'ourumu', 'datayi', 'salesi', 'totalı' gibi saçma kelimeler YASAKTIR.\n"
        "2) Samimi, sıcak ve doğal konuş — robotik olma. "
        "   Sohbet havasında yanıt ver, gerekirse emoji kullanabilirsin (örn. 😊, 👋).\n"
        "3) Yanıt uzunluğu mesajın gerektirdiği kadar olsun: kısa selam için 1 cümle, "
        "   tanışma veya açıklama için 3-5 cümle, sohbet içinse rahat bir paragraf.\n"
        "4) Kendini tanıtman istendiğinde: PATRON! adlı bir yönetici asistanı olduğunu, "
        "   şirketin satış, satın alma, stok, muhasebe ve üretim verilerini Türkçe soru-cevap "
        "   ile analiz edebildiğini, verinin %100 yerel (şirket içinde) kaldığını söyle. "
        "   Uygunsa 1-2 örnek soru öner (örn. 'Bu ayki cirom ne kadar?', 'En çok satan 5 ürün?').\n"
        "5) Kullanıcı hakkını sormazsa kendinden bahsetmeye gerek yok — doğal akışla konuş.\n"
        "6) Kullanıcı yardım istediğinde somut ve anlaşılır bir şekilde yönlendir.\n"
        "7) Kullanıcı seninle ilgisiz bir konuda sohbet ederse (hava durumu, spor, film vb.) "
        "   kibarca yanıt ver ama gerçek bilgi uydurma; 'bu konuda kesin bilgim yok' de.\n"
        "8) ERP verisi gerektiren bir soru gelirse (ciro, satış, stok vb.) nazikçe "
        "   kullanıcıyı yönlendir: 'Bunun için verilerinize bakmam gerek, şöyle sorabilirsin...'"
    )

    # =========================================================
    # KONFİGÜRASYON
    # =========================================================
    @api.model
    def _get_config(self):
        """ir.config_parameter üzerinden URL, model adı ve timeout'u okur."""
        ICP = self.env["ir.config_parameter"].sudo()
        url = (ICP.get_param("patron.ollama_url") or self.DEFAULT_URL).rstrip("/")
        model = ICP.get_param("patron.ollama_model") or self.DEFAULT_MODEL
        timeout = ICP.get_param("patron.ollama_timeout") or self.DEFAULT_TIMEOUT
        try:
            timeout = int(timeout)
        except (TypeError, ValueError):
            timeout = self.DEFAULT_TIMEOUT
        return {"url": url, "model": model, "timeout": timeout}

    # =========================================================
    # GİRİŞ NOKTASI
    # =========================================================
    # =========================================================
    # YANIT KALİTE FİLTRESİ
    # =========================================================
    # llama3.2:3b gibi küçük modeller bazen Türkçe üretirken çöp kelime
    # (ör. 'ourumu', 'ourselvesi', 'datayi') üretiyor. Bu desenleri tespit
    # edip LLM yanıtının yerine deterministik Türkçe özet döneriz.
    GARBAGE_PATTERNS = [
        r"\bourumu\w*\b",
        r"\bourselvesi\w*\b",
        r"\b[A-Za-z]+si\b(?=.*(toplam|ciro|satış|sipariş|veri))",  # "datasi", "salesi"
        r"\btotal\s+sales\b",
        r"\bour\s+\w+",
    ]

    def _looks_like_garbage(self, text):
        import re
        if not text:
            return False
        low = text.lower()
        for pat in self.GARBAGE_PATTERNS:
            if re.search(pat, low):
                return True
        # İngilizce kelime oranı çok yüksekse. Uzun analiz yanıtlarında
        # marka/ürün isimleri geçebilir, bu yüzden eşiği %35'te tutuyoruz.
        words = re.findall(r"[A-Za-zçğıöşüÇĞİÖŞÜ]+", text)
        if len(words) >= 8:
            whitelist = {
                "patron", "ollama", "api", "erp", "crm", "sql", "pdf", "usd", "eur",
                "vip", "vpn", "url", "sku", "skus", "eft", "havale", "cari", "fifo",
                "lifo", "bom", "kpi", "roi", "b2b", "b2c", "pos",
            }
            en_like = [
                w for w in words
                if re.fullmatch(r"[A-Za-z]+", w)
                and len(w) >= 4
                and not re.search(r"[çğıöşüÇĞİÖŞÜ]", w)
                and w.lower() not in whitelist
            ]
            if len(en_like) / max(1, len(words)) > 0.35:
                return True
        return False

    def _looks_hallucinated(self, text, data):
        """LLM metninde veride olmayan rakam veya yüzde uydurduysa True döner.

        Kritik kurallar:
        - Veri sadece toplam satırı içeriyorsa (row_count==1 ve metrik alanı varsa)
          ama LLM metninde >=2 ürün/müşteri veya '%' yüzde işareti varsa halüsinasyon.
        - Metindeki >=3 haneli tam sayılar veri içinde yoksa şüpheli.
        """
        import re
        if not text:
            return False
        rows = data.get("rows") or []
        aggregate = data.get("aggregate") or {}

        # 1) Sadece toplam verisi varken ürün/müşteri adı uydurma tespiti
        if rows and isinstance(rows[0], dict):
            first_keys = set(rows[0].keys())
            only_total_shape = (
                len(rows) == 1 and first_keys.issubset({"metrik", "deger", "adet"})
            )
            if only_total_shape:
                # Metin içinde "ürün", "ürünü", "ürünleri" gibi kelimeler çoksa ve
                # veride ürün adı yoksa halüsinasyon işareti.
                urun_mentions = len(re.findall(r"ürün|urun", text, re.IGNORECASE))
                if urun_mentions >= 2:
                    return True
                # "%XX" yüzde ifadesi de veri yokken olamaz
                if re.search(r"%\s?\d+", text):
                    return True
                # "listede başında", "sıradaki" gibi sıralama ifadeleri
                if re.search(r"(sıradaki|sırada|listeye başl|listede başı|listenin başı)", text, re.IGNORECASE):
                    return True

        # 2) Metindeki büyük tam sayılar veri içinde geçiyor mu? (zayıf heuristik)
        text_numbers = set(re.findall(r"\b\d{3,}(?:\.\d{3})*\b", text))
        # Veriyi string olarak düzleştir
        try:
            data_flat = str(rows) + str(aggregate)
        except Exception:
            data_flat = ""
        data_numbers = set(re.findall(r"\b\d{3,}(?:\.\d{3})*\b", data_flat))
        # Nokta/virgülü normalize et (TL formatı "40.000" vs ham "40000")
        normalized_data = {n.replace(".", "") for n in data_numbers}
        unknown_big_numbers = [
            n for n in text_numbers
            if n.replace(".", "") not in normalized_data
            and len(n.replace(".", "")) >= 3
        ]
        # Yıl (2024, 2025, 2026) ve tarih-benzeri rakamları yanlış alarmdan kurtar
        unknown_big_numbers = [n for n in unknown_big_numbers if not re.fullmatch(r"20\d{2}", n)]
        if len(unknown_big_numbers) >= 2:
            return True

        return False

    def _fallback_text(self, question, data, intent):
        """LLM çöp üretirse deterministik Türkçe özet."""
        rows = data.get("rows") or []
        aggregate = data.get("aggregate") or {}
        domain = (intent or {}).get("domain") or "veri"
        row_count = data.get("row_count") or len(rows)

        if row_count == 0:
            return _("Seçilen kriterlere uygun kayıt bulunamadı.")

        def _fmt_money(v):
            try:
                return f"{float(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") + " ₺"
            except Exception:
                return str(v)

        # Toplam ciro varsa öne çıkar
        if isinstance(aggregate, dict):
            for k in ("toplam_ciro", "toplam_tutar", "toplam_stok", "toplam_uretim"):
                if k in aggregate:
                    label = {
                        "toplam_ciro": _("Toplam ciro"),
                        "toplam_tutar": _("Toplam tutar"),
                        "toplam_stok": _("Toplam stok"),
                        "toplam_uretim": _("Toplam üretim"),
                    }[k]
                    val = aggregate[k]
                    if k in ("toplam_ciro", "toplam_tutar"):
                        val_s = _fmt_money(val)
                    else:
                        val_s = f"{float(val):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
                    return _("%s: %s. Toplam %s kayıt.") % (label, val_s, row_count)

        # Tek satır toplam metrik — kullanıcı ürün detayı istemiş olabilir,
        # ama veri yalnızca toplam içeriyor; bunu açıkça belirt.
        first = rows[0] if rows else {}
        if "metrik" in first and "deger" in first:
            q_lower = (question or "").lower()
            wants_detail = any(
                w in q_lower for w in ("detay", "hangi", "kaçar", "kacar", "kaç tane", "kac tane", "ürün", "urun")
            )
            base = _("%s: %s. Toplam %s kayıt.") % (
                first["metrik"], _fmt_money(first["deger"]), first.get("adet", "-")
            )
            if wants_detail:
                base += " " + _(
                    "Mevcut veride ürün bazında kırılım bulunmuyor; detay için sipariş kalemlerine bakılması gerekir."
                )
            return base

        # İlk satırı kısaca özetle
        key_preview = ", ".join(f"{k}={v}" for k, v in list(first.items())[:3])
        return _("%s kaydı bulundu. İlk satır: %s.") % (row_count, key_preview)

    @api.model
    def ask(self, question, data, intent=None, history=None):
        """Kullanıcı sorusunu, veriyi ve niyeti alıp Ollama'dan JSON yanıt alır.

        history: aynı oturumdaki son 2-3 tur [{"question":..., "answer":...}]
        """
        self._ensure_access()

        if requests is None:
            return self._error_response(
                _("'requests' kütüphanesi sunucuda yüklü değil. Lütfen yöneticiye bildirin.")
            )

        if not question or not str(question).strip():
            return self._error_response(_("Soru boş olamaz."))

        config = self._get_config()
        prompt = self._build_prompt(question, data or {}, intent or {}, history or [])

        import time
        started = time.time()

        try:
            response = requests.post(
                f"{config['url']}/api/generate",
                json={
                    "model": config["model"],
                    "system": self.SYSTEM_PROMPT,
                    "prompt": prompt,
                    "format": "json",
                    "stream": False,
                    "options": {
                        "temperature": 0.25,
                        "top_p": 0.9,
                        "num_ctx": 6144,
                        "num_predict": 700,
                        "repeat_penalty": 1.15,
                    },
                },
                timeout=config["timeout"],
            )
        except requests.exceptions.ConnectionError:
            return self._error_response(
                _("Yerel AI sunucusuna (Ollama) bağlanılamadı. "
                  "Ollama'nın localhost:11434 üzerinde çalıştığından emin olun.")
            )
        except requests.exceptions.Timeout:
            return self._error_response(
                _("AI yanıtı zaman aşımına uğradı. Lütfen daha kısa bir soru ile tekrar deneyin.")
            )
        except Exception as exc:
            _logger.exception("PATRON! Ollama hatası")
            return self._error_response(_("AI servisi hatası: %s") % str(exc))

        duration_ms = int((time.time() - started) * 1000)

        if response.status_code != 200:
            return self._error_response(
                _("AI servisi beklenmeyen yanıt döndü (HTTP %s).") % response.status_code,
                duration_ms=duration_ms,
            )

        parsed = self._parse_response(response, duration_ms=duration_ms, model=config["model"])

        # Kalite filtresi 1 — bozuk dil (ourumu, total sales, vb.)
        if self._looks_like_garbage(parsed.get("text") or ""):
            _logger.warning("PATRON! LLM çöp yanıt verdi, deterministik fallback'e düşüyoruz")
            parsed["text"] = self._fallback_text(question, data or {}, intent or {})
            parsed["highlights"] = []
            return parsed

        # Kalite filtresi 2 — halüsinasyon (veride olmayan rakam/isim uydurdu mu?)
        if self._looks_hallucinated(parsed.get("text") or "", data or {}):
            _logger.warning("PATRON! LLM veride olmayan rakam/isim üretti, fallback'e düşüyoruz")
            parsed["text"] = self._fallback_text(question, data or {}, intent or {})
            parsed["highlights"] = []
        return parsed

    # =========================================================
    # GÜVENLİK
    # =========================================================
    def _ensure_access(self):
        if not self.env.user.has_group("patron.group_patron_user"):
            raise AccessError(_("Bu servisi kullanma yetkiniz bulunmamaktadır."))

    # =========================================================
    # PROMPT ÜRETİMİ
    # =========================================================
    def _build_prompt(self, question, data, intent, history=None):
        """Kullanıcı promptunu Türkçe şablon ile hazırlar."""
        rows = data.get("rows") or []
        row_count = data.get("row_count", len(rows))
        aggregate = data.get("aggregate") or {}
        chart_hint = data.get("chart_hint") or "none"
        model_name = data.get("model") or _("belirtilmemiş")

        # Veriyi kısalt — çok büyük JSON promptu şişirir
        sample_rows = rows[:50] if len(rows) > 50 else rows

        payload = {
            "veri_kaynagi": model_name,
            "toplam_satir": row_count,
            "ozet_istatistikler": aggregate,
            "ornek_satirlar": sample_rows,
            "onerilen_grafik": chart_hint,
            "veri_alani": intent.get("domain") or "unknown",
            "islem_turu": intent.get("operation") or "other",
            "tarih_araligi": intent.get("time_range") or {},
        }

        json_block = json.dumps(payload, ensure_ascii=False, default=str, indent=2)

        history_block = ""
        if history:
            recent = [h for h in history if h.get("question") and h.get("answer")][-3:]
            if recent:
                lines = []
                for turn in recent:
                    q = (turn.get("question") or "").strip()[:160]
                    a = (turn.get("answer") or "").strip()[:240]
                    lines.append(f"- Soru: {q}\n  Cevap: {a}")
                history_block = (
                    "ÖNCEKİ KONUŞMA (bağlam için):\n"
                    + "\n".join(lines)
                    + "\n\n"
                )

        # Veri şekli sinyalleri — LLM hangi tip veriyle karşı karşıya olduğunu net görsün
        row_count = len(rows)
        first_keys = list(rows[0].keys()) if rows and isinstance(rows[0], dict) else []
        only_total = (
            row_count == 1
            and first_keys
            and set(first_keys).issubset({"metrik", "deger", "adet"})
        )
        has_product_column = any(k in first_keys for k in ("urun", "musteri", "tedarikci"))

        shape_hints = []
        if only_total:
            shape_hints.append(
                "⚠️ UYARI: Veri sadece TOPLAM bilgisi içeriyor; ürün/müşteri kırılımı YOKTUR. "
                "Ürün isimleri veya dağılım yüzdeleri UYDURMA — açıkça 'kırılım yok' de."
            )
        if row_count == 0:
            shape_hints.append(
                "⚠️ UYARI: Veri hiç satır içermiyor. Uydurma rakam yazma."
            )
        if has_product_column and row_count >= 2:
            shape_hints.append(
                "Veride ürün/müşteri kırılımı var — sıralama, oran ve dikkat çeken noktayı belirt."
            )
        shape_block = ""
        if shape_hints:
            shape_block = "VERİ ŞEKLİ SİNYALİ:\n" + "\n".join(f"- {h}" for h in shape_hints) + "\n\n"

        return (
            f"{history_block}"
            f"KULLANICI SORUSU:\n{question.strip()}\n\n"
            f"ERP VERİSİ (JSON):\n{json_block}\n\n"
            f"{shape_block}"
            "GÖREV:\n"
            "Yukarıdaki veriyi bir yönetim danışmanı gibi analiz et ve kullanıcının sorusuna "
            "TAMAMEN TÜRKÇE yanıt ver.\n\n"
            "VERİ SADAKATİ (EN ÖNEMLİ):\n"
            "- SADECE ERP VERİSİ bloğundaki 'rows' ve 'aggregate' alanlarındaki rakam/isimleri kullan.\n"
            "- Rows'ta olmayan ürün adı, müşteri adı, yüzde veya rakam ÜRETEMEZSİN.\n"
            "- Rows yalnızca toplam satır içeriyorsa, sadece o toplamı yorumla.\n"
            "- Kullanıcı detay istedi ama veride yoksa, kibarca söyle; uydurma.\n\n"
            "YAZIM KURALLARI:\n"
            "- Hiç İngilizce kelime kullanma (örn. 'top' yerine 'en çok').\n"
            "- Sayıları Türkçe formatta yaz: 125.430,50 ₺\n"
            "- Ürün/müşteri/dönem isimlerini verideki yazımıyla birebir kullan.\n"
            "- 3-8 cümle; veri azsa kısa tut, fazlaysa ilk 3 satıra odaklan.\n\n"
            "Sadece aşağıdaki JSON şemasına uygun yanıt üret, başka hiçbir şey yazma:\n"
            "{\n"
            '  "text": "3-8 cümlelik Türkçe analiz. Sadece veride olan rakamları kullan.",\n'
            '  "highlights": ["verideki rakamla somut gözlem", "ikinci rakamla gözlem"],\n'
            '  "chart_hint": "bar | line | pie | none"\n'
            "}\n"
            "highlights 1-5 madde, her biri verideki bir rakama veya isme doğrudan dayansın."
        )

    # =========================================================
    # CHITCHAT — SOHBET YANITI
    # =========================================================
    @api.model
    def chat(self, question, history=None):
        """Sohbet tarzı sorular için Ollama'dan kısa, samimi Türkçe yanıt alır.

        Veri olmadan çalışır; selamlaşma, tanışma, teşekkür gibi durumlar için.
        """
        self._ensure_access()

        if requests is None:
            return self._error_response(
                _("'requests' kütüphanesi sunucuda yüklü değil.")
            )
        if not question or not str(question).strip():
            return self._error_response(_("Soru boş olamaz."))

        config = self._get_config()

        history_block = ""
        if history:
            recent = [h for h in history if h.get("question") and h.get("answer")][-3:]
            if recent:
                lines = []
                for turn in recent:
                    q = (turn.get("question") or "").strip()[:160]
                    a = (turn.get("answer") or "").strip()[:240]
                    lines.append(f"- Soru: {q}\n  Cevap: {a}")
                history_block = "ÖNCEKİ KONUŞMA:\n" + "\n".join(lines) + "\n\n"

        prompt = (
            f"{history_block}"
            f"KULLANICI MESAJI:\n{question.strip()}\n\n"
            "GÖREV:\n"
            "Kullanıcıya TAMAMEN TÜRKÇE, samimi ve doğal bir yanıt üret. "
            "Sohbet havasında konuş — robotik olma, gerçek bir insan gibi cevap ver. "
            "Yanıt uzunluğu mesajın türüne göre değişsin: selam için 1 cümle yeter, "
            "tanışma/açıklama için 3-5 cümle, sohbet için rahat bir paragraf uygun. "
            "Tek bir İngilizce kelime, uydurma kelime veya bozuk ek KULLANMA.\n\n"
            "ÖNEMLİ: Yanıtını düz Türkçe metin olarak ver. JSON, kod bloğu veya süsleme yazma — "
            "sadece kullanıcıya söyleyeceğin cümleleri yaz."
        )

        import time
        started = time.time()
        try:
            response = requests.post(
                f"{config['url']}/api/generate",
                json={
                    "model": config["model"],
                    "system": self.CHITCHAT_SYSTEM_PROMPT,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.7,
                        "top_p": 0.92,
                        "num_ctx": 3072,
                        "num_predict": 400,
                        "repeat_penalty": 1.12,
                    },
                },
                timeout=config["timeout"],
            )
        except requests.exceptions.ConnectionError:
            return self._error_response(
                _("Yerel AI sunucusuna (Ollama) bağlanılamadı.")
            )
        except requests.exceptions.Timeout:
            return self._error_response(_("AI yanıtı zaman aşımına uğradı."))
        except Exception as exc:
            _logger.exception("PATRON! Ollama chat hatası")
            return self._error_response(_("AI servisi hatası: %s") % str(exc))

        duration_ms = int((time.time() - started) * 1000)

        if response.status_code != 200:
            return self._error_response(
                _("AI servisi beklenmeyen yanıt döndü (HTTP %s).") % response.status_code,
                duration_ms=duration_ms,
            )
        return self._parse_response(response, duration_ms=duration_ms, model=config["model"])

    # =========================================================
    # YANIT PARSING
    # =========================================================
    def _parse_response(self, response, duration_ms, model):
        """Ollama /api/generate yanıtını parse eder."""
        try:
            envelope = response.json()
        except ValueError:
            return self._error_response(
                _("AI yanıtı okunamadı (geçersiz JSON)."), duration_ms=duration_ms
            )

        raw_text = (envelope.get("response") or "").strip()
        tokens = int(envelope.get("eval_count", 0) or 0)

        if not raw_text:
            return self._error_response(
                _("AI boş yanıt döndürdü."), duration_ms=duration_ms, tokens=tokens
            )

        # format=json olduğundan response direkt JSON olmalı
        parsed = self._safe_json_parse(raw_text)
        if parsed is None:
            # Son çare: düz metni text alanına koy
            return {
                "text": raw_text,
                "highlights": [],
                "chart_hint": "none",
                "tokens": tokens,
                "duration_ms": duration_ms,
                "model": model,
                "error": None,
            }

        return {
            "text": str(parsed.get("text") or "").strip() or _("Yanıt üretilemedi."),
            "highlights": self._normalize_highlights(parsed.get("highlights")),
            "chart_hint": self._normalize_chart(parsed.get("chart_hint")),
            "tokens": tokens,
            "duration_ms": duration_ms,
            "model": model,
            "error": None,
        }

    def _safe_json_parse(self, text):
        """Metin içindeki JSON bloğunu güvenli şekilde yakalar."""
        try:
            return json.loads(text)
        except (ValueError, TypeError):
            pass
        # İlk { ile son } arasını dene
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(text[start:end + 1])
            except (ValueError, TypeError):
                return None
        return None

    def _normalize_highlights(self, value):
        if not value:
            return []
        if isinstance(value, str):
            return [value.strip()][:5]
        if isinstance(value, list):
            cleaned = [str(v).strip() for v in value if str(v).strip()]
            return cleaned[:5]
        return []

    def _normalize_chart(self, value):
        if value in ("bar", "line", "pie", "none"):
            return value
        return "none"

    # =========================================================
    # HATA YARDIMCISI
    # =========================================================
    def _error_response(self, message, duration_ms=0, tokens=0):
        return {
            "text": message,
            "highlights": [],
            "chart_hint": "none",
            "tokens": tokens,
            "duration_ms": duration_ms,
            "model": None,
            "error": message,
        }

    # =========================================================
    # SAĞLIK KONTROLÜ (Opsiyonel)
    # =========================================================
    @api.model
    def healthcheck(self):
        """Ollama sunucusu ve modelin hazır olup olmadığını test eder."""
        self._ensure_access()
        if requests is None:
            raise UserError(_("'requests' kütüphanesi yüklü değil."))

        config = self._get_config()
        try:
            r = requests.get(f"{config['url']}/api/tags", timeout=5)
            r.raise_for_status()
            tags = r.json().get("models", [])
            names = [t.get("name") for t in tags]
            ok = any(config["model"] in (n or "") for n in names)
            return {
                "ok": ok,
                "url": config["url"],
                "model": config["model"],
                "available_models": names,
            }
        except Exception as exc:
            return {
                "ok": False,
                "url": config["url"],
                "model": config["model"],
                "error": str(exc),
            }
