# -*- coding: utf-8 -*-
# patron.intent.service — Türkçe sorudan niyet (intent) ve varlık (entity) çıkarma servisi.
# Önce anahtar kelime tabanlı hızlı sınıflandırma yapılır; belirsiz kalırsa Ollama'dan
# JSON formatında intent çıktısı istenir. Tarih ifadeleri ("geçen ay", "Q1 2026") çözülür.

import json
import logging
import re
from calendar import monthrange
from datetime import date, datetime, timedelta

from odoo import models, api, _
from odoo.exceptions import AccessError

try:
    import requests
except ImportError:
    requests = None

_logger = logging.getLogger(__name__)


class PatronIntentService(models.AbstractModel):
    """
    AbstractModel. Kullanım:
        intent = self.env["patron.intent.service"].detect(question)

    Dönüş yapısı:
        {
            "domain": "sales|purchase|stock|accounting|mrp|mixed|unknown",
            "operation": "trend|ranking|total|comparison|detail|forecast|other",
            "time_range": {"start": "YYYY-MM-DD", "end": "YYYY-MM-DD"} | {},
            "entities": {"partner_id": [...], "product_id": [...]},
            "limit": int,
            "confidence": "high|medium|low",
            "source": "keywords|llm|fallback"
        }
    """

    _name = "patron.intent.service"
    _description = "PATRON! Niyet Tespit Servisi"

    # =========================================================
    # ANAHTAR KELİME SÖZLÜKLERİ
    # =========================================================
    DOMAIN_KEYWORDS = {
        "sales": [
            "satış", "satis", "satışı", "satisi", "satışlar", "satislar",
            "sipariş", "siparis", "siparişi", "siparisi", "siparişler", "siparisler",
            "müşteri", "musteri", "müşteriler", "musteriler", "müşterimiz", "musterimiz",
            "ciro", "ciroyu", "cirom", "ciromuz", "cirosu", "cirolar",
            "gelir", "geliri", "gelirler",
            "satılan", "satilan", "sattığım", "sattigim", "sattığımız", "sattigimiz",
            "sattık", "sattik", "satan", "satıyor", "satiyor", "satıyoruz", "satiyoruz",
            "satılıyor", "satiliyor", "satılır", "satilir",
            "kazand", "kazandık", "kazandik", "kazand", "kazandıran", "kazandiran",
            "alıcı", "alici", "alıcılar", "alicilar", "bayi", "bayiler",
            "alıyor", "aliyor", "alıyorlar", "aliyorlar", "alıyoruz", "aliyoruz",
            "firma", "firması", "firmasi", "firmamız", "firmamiz", "firmalar",
            "popüler", "populer", "popular",
            "performans", "performansı", "performansi",
            "sale", "sales", "order", "orders",
        ],
        "purchase": [
            "satın alma", "satin alma", "satın aldı", "satin aldi", "satın aldık", "satin aldik",
            "alım", "alim", "alımlar", "alimlar", "alındı", "alindi",
            "tedarikçi", "tedarikci", "tedarikçiler", "tedarikciler",
            "tedarik", "tedariği", "tedarigi",
            "purchase", "purchases", "supplier", "suppliers",
        ],
        "stock": [
            "stok", "stoğu", "stogu", "stoğa", "stoga", "stokta", "stoklar", "stoğumuz", "stogumuz",
            "envanter", "envanteri", "envanteriz",
            "depo", "depoda", "deposu", "depolar",
            "miktar", "miktarı", "miktari",
            "ambar", "ambarda", "ambarı", "ambari",
            "kalan", "kalanı", "kalani",
            "mevcut", "mevcudu", "mevcudumuz",
            "eşik", "esik", "kritik",
            "stock", "inventory", "warehouse",
        ],
        "accounting": [
            "fatura", "faturası", "faturasi", "faturalar", "faturaları", "faturalari",
            "tahsilat", "tahsil",
            "ödeme", "odeme", "ödedi", "odedi", "ödedik", "odedik", "ödenen", "odenen",
            "ödenmemiş", "odenmemis", "ödenmedi", "odenmedi",
            "borç", "borc", "borcu", "borcumuz", "borçlu", "borclu",
            "bakiye", "bakiyesi", "bakiyem", "bakiyemiz", "bakiyeler",
            "alacak", "alacağı", "alacagi", "alacaklar", "alacaklarımız", "alacaklarimiz",
            "muhasebe", "mali",
            "kar", "kâr", "kazanç", "kazanc", "zarar",
            "kasa", "kasada", "kasadaki", "kasamız", "kasamiz", "kasamızda", "kasamizda",
            "banka", "bankada", "bankadaki", "kasa bakiyesi", "banka bakiyesi",
            "gelir tablosu", "nakit", "nakit akışı", "nakit akisi",
            "para akışı", "para akisi", "para akış", "para giriş", "para giris",
            "para çıkış", "para cikis", "likidite", "nakit pozisyon", "net nakit",
            # v600: nakit AKIŞ phrasing'leri — bunlar olmadan "gelen-giden para
            # özeti" / "tahsilat ve ödeme" hiçbir ERP kw'üne uymayıp chitchat'e
            # düşüyordu → controller pre-chitchat agent'ı (ve cashflow pin'i)
            # by-pass ediyordu (canlı #09 bulgusu). Agent'a ulaşınca pin yönlendirir.
            "gelen giden", "gelen-giden", "gelen ve giden", "giden gelen",
            "giren cikan", "giren çıkan", "giren ve cikan", "giriş çıkış", "giris cikis",
            "tahsilat", "tahsil", "tahsilatlar",
            "ödenecek", "odenecek", "ödenecekler", "odenecekler",
            "vade", "vadesi", "vadesi geçmiş", "vadesi gecmis", "geciken",
            "gider", "giderler", "giderlerimiz",
            "invoice", "invoices", "payment", "payments",
        ],
        "mrp": [
            "üretim", "uretim", "üretimi", "uretimi", "üretildi", "uretildi",
            "üretilen", "uretilen", "üretiyor", "uretiyor",
            "üretebilir", "uretebilir", "üretebiliriz", "uretebiliriz",
            "üretelim", "uretelim", "üretebilirim", "uretebilirim",
            "kaç tane üret", "kac tane uret", "kaç adet üret", "kac adet uret",
            "kapasite", "kapasitesi", "üretim kapasitesi", "uretim kapasitesi",
            "imalat", "imalatçı", "imalatci",
            "iş emri", "is emri", "üretim emri", "uretim emri",
            "fason", "montaj",
            "bom", "reçete", "recete", "reçetesi", "recetesi",
            "tişört", "tisort", "t-shirt", "tshirt",
            "production", "manufacturing",
        ],
        "export": [
            "excel", "xlsx", "csv", "pdf", "rapor olarak",
            "indir", "indirilebilir", "indirebilir",
            "export", "aktar", "dışa aktar", "disa aktar",
        ],
    }

    # Chitchat — selamlaşma, tanışma, teşekkür, sohbet ve gündelik genel sorular.
    # Hiçbir ERP anahtar kelimesi eşleşmediğinde bu liste kontrol edilir.
    CHITCHAT_KEYWORDS = [
        # Selamlaşma / kapanış
        "merhaba", "selam", "selamun aleykum", "selamlar", "hey", "hi", "hello",
        "gunaydin", "günaydın", "iyi geceler", "iyi aksamlar", "iyi akşamlar",
        "iyi gunler", "iyi günler", "tunaydin", "tünaydın",
        "hoscakal", "hoşçakal", "gorusuruz", "görüşürüz", "gule gule", "güle güle",
        "kendine iyi bak", "bye", "hoşçakalın",
        # Hâl hatır
        "nasilsin", "nasıl", "iyi misin", "naber", "ne haber", "napiyorsun", "napıyorsun",
        "ne yapiyorsun", "ne yapıyorsun", "keyifler", "keyfin", "moralin",
        # Teşekkür / onay
        "tesekkur", "teşekkür", "tesekkurler", "teşekkürler", "sagol", "sağol",
        "sagolasin", "sağolasın", "eyvallah", "sen harikasin", "sen harikasın",
        "super", "süper", "harika", "tamam", "anladim", "anladım", "peki",
        "ok", "okey", "olur", "tabi", "tabii", "elbette",
        # Tanışma / yetenek sorusu
        "sen kimsin", "kimsin", "adin ne", "adın ne", "ismin ne", "ne yapabilirsin",
        "neler yapabilirsin", "nelere bakabilir", "nelere bakabilirsin",
        "nasil calisir", "nasıl çalışır", "ne ise yarar", "ne işe yarar",
        "yardim et", "yardım et", "bana yardim", "bana yardım",
        "yardimci ol", "yardımcı ol", "yardim edebilir", "yardım edebilir",
        # Kullanıcının kendisi hakkında
        "iyiyim", "guzelim", "güzelim", "cok iyi", "çok iyi", "idare eder",
        "fena degil", "fena değil", "kotuyum", "kötüyüm", "yoruldum",
        # Genel konuşma
        "evet", "hayir", "hayır", "yok", "var", "bilmiyorum", "belki",
        "sanirim", "sanırım", "olabilir", "degil", "değil",
        "ne dusunuyorsun", "ne düşünüyorsun", "fikrin ne", "ne dersin",
        "sen ne diyorsun", "katiliyor musun", "katılıyor musun",
        # Şaka / rahat sohbet
        "saka", "şaka", "komik", "gulduk", "güldük", "eglenceli", "eğlenceli",
        # Hava / zaman / gündelik
        "hava nasil", "hava nasıl", "saat kac", "saat kaç", "gun nedir", "gün nedir",
        "bugun nasil", "bugün nasıl",
    ]

    # Referans (önceki mesaja gönderme) ifadeleri
    REFERENCE_KEYWORDS = [
        "bunun", "bunu", "bunlar", "sunu", "şunu", "sundan", "şundan",
        "onun", "onu", "onlar", "aynı", "ayni", "yukarıdaki", "yukaridaki",
        "önceki", "onceki", "o satış", "o siparis", "o sipariş",
        "detayı", "detayi", "kırılımı", "kirilimi", "kalemleri", "icinde", "içinde",
        "ne satmışız", "ne satmis", "hangi ürün", "hangi urun", "hangi ürünler", "hangi urunler",
    ]

    # Follow-up cue ifadeleri (v510 context guard) — önceki tura işaret eden
    # bağlaçlar. "peki" CHITCHAT_KEYWORDS'te de var ama burada bilinçli
    # olarak ÖNCE kontrol edip chitchat short-circuit'ından kurtarıyoruz.
    # Bkz. conv #337 (2026-05-20): "daha fazla detaylı sorgulama yap öyleyse"
    # ve "adet miktarları nedir peki" chitchat'e düşüp tool atamadan generic
    # yanıt verdi; oysa kullanıcı önceki purchase sorgusunun devamını istiyordu.
    FOLLOWUP_CUES = [
        # Bağlaçlar
        "oyleyse", "öyleyse", "peki ya", "peki", "yani", "su halde", "şu halde",
        "o halde", "buna gore", "buna göre", "hadi",
        # Genişletme
        "daha fazla", "biraz daha", "biraz da", "daha detay", "daha detaylı",
        "daha detayli", "devam", "devam et", "devam edelim",
        "ayrica", "ayrıca", "ek olarak", "bir de", "ayrintili", "ayrıntılı",
        # Alternatif / ekleme
        "ya da", "veya", "ya peki", "ya da peki",
    ]

    # Sıralama önemli: spesifik operasyonlar önce, ambiguous olan "total" sonda.
    # "kaçar tane" + "detay" + "hangi ürün" gibi karışık sorularda önce detay/ranking
    # seçilmeli, total son çare.
    OPERATION_KEYWORDS = {
        "detail": [
            "detay", "detaylar", "detayli", "detaylı", "liste", "listele", "listeler",
            "hangi", "göster", "goster", "gosterir", "göster",
            "kalem", "kalemleri", "kalemler",
            "kacar", "kaçar", "her biri", "urun bazinda", "ürün bazında",
            "ne satmis", "ne satmış", "ne aldim", "ne aldım",
        ],
        "ranking": [
            "en çok", "en cok", "en fazla", "en yüksek", "en yuksek", "sırala",
            "sirala", "sıralama", "siralama", "ilk", "top", "en iyi",
            "en kötü", "en kotu", "en düşük", "en dusuk",
        ],
        "trend": [
            "trend", "zaman", "aylık", "aylik", "haftalık", "haftalik", "günlük",
            "gunluk", "yıllık", "yillik", "grafik", "değişim", "degisim",
            "eğilim", "egilim", "gelişim", "gelisim",
        ],
        "comparison": [
            "karşılaştır", "karsilastir", "karşılaştırma", "karsilastirma",
            "farkı", "farki", "kıyasla", "kiyasla", "vs", "karşı", "karsi",
        ],
        "forecast": [
            "tahmin", "öngörü", "ongoru", "gelecek", "önümüzdeki", "onumuzdeki",
            "projeksiyon", "beklenti",
        ],
        "total": [
            "toplam", "toplamı", "toplami", "ne kadar", "ne kadarlık",
            "cirom", "ciromuz", "cirosu",
        ],
    }

    # =========================================================
    # GİRİŞ NOKTASI
    # =========================================================
    @api.model
    def detect(self, question, history=None):
        """
        Soruyu analiz eder ve tam intent dict döndürür.

        history: Aynı oturumdaki önceki turlar listesi (opsiyonel):
            [{"question": "...", "answer": "...", "intent": {...}}, ...]
            Referans ifadeleri ("bunun detayı", "ne satmışız") önceki intent'ten
            tarih aralığı ve varlık miras alır.
        """
        self._ensure_access()

        if not question or not str(question).strip():
            return self._empty_intent(source="fallback")

        q_norm = self._normalize(question)
        history = history or []

        # 0) AD-HOC custom query tespiti — çoklu filtre / türetilmiş hesap pattern'leri
        # Önce burası kontrol edilir; chitchat ve domain detection'dan ÖNCE.
        # Bu sayede "Mart'ta 1000 TL üzeri ödememiş bayiler" gibi sorular query_database'e
        # fiziksel olarak yönlendirilir (küçük model prompt-fallback'ini dinlemiyor).
        if self._is_custom_query(q_norm):
            return {
                "domain": "custom_query",
                "operation": "detail",
                "time_range": self._extract_time_range(q_norm),
                "entities": self._extract_entities(question),
                "limit": self._extract_limit(q_norm),
                "confidence": "high",
                "source": "keywords",
                "has_reference": False,
                "wants_product_breakdown": False,
            }

        # 0.05) FOLLOW-UP GUARD (v510 context guard)
        # Önceki turda substantive (chitchat olmayan) bir intent VAR ve yeni
        # soru bir takip cue'su içeriyorsa (peki/öyleyse/daha fazla/...)
        # YA DA referans kelimesi içeriyorsa, chitchat short-circuit'ından
        # ÖNCE prior intent'i miras al. Aksi halde "adet miktarları peki" gibi
        # cümleler chitchat'e düşüp context kayboluyor (bkz. conv #337, 2026-05-20).
        if history and self._is_followup_question(q_norm, history):
            inherited = self._inherit_from_history(q_norm, question, history)
            if inherited:
                return inherited

        # 0.1) Chitchat erken tespiti — ERP kelimesi yoksa ve sohbet ifadesi varsa
        if self._is_chitchat(q_norm):
            return {
                "domain": "chitchat",
                "operation": "other",
                "time_range": {},
                "entities": {},
                "limit": 50,
                "confidence": "high",
                "source": "keywords",
                "has_reference": False,
            }

        # 1) Anahtar kelime sınıflandırması
        domain, domain_confidence = self._detect_domain(q_norm)
        operation, op_confidence = self._detect_operation(q_norm)

        # 2) Güven düşükse LLM fallback dene
        confidence = self._combine_confidence(domain_confidence, op_confidence)
        source = "keywords"
        if confidence == "low":
            llm_result = self._llm_classify(question, history=history)
            if llm_result:
                domain = llm_result.get("domain") or domain
                operation = llm_result.get("operation") or operation
                confidence = "medium"
                source = "llm"

        # 3) Tarih aralığı
        time_range = self._extract_time_range(q_norm)

        # 4) Varlık çıkarımı (ürün, müşteri)
        entities = self._extract_entities(question)

        # 5) Limit
        limit = self._extract_limit(q_norm)

        # 6) Referans çözümleme — follow-up sorularda önceki intent'ten miras
        has_reference = self._has_reference(q_norm)
        if has_reference and history:
            previous = self._last_substantive_intent(history)
            if previous:
                # Domain boşsa önceki turdan al
                if domain in ("unknown", "mixed"):
                    domain = previous.get("domain") or domain
                # Tarih aralığı belirtilmemişse miras al
                if not time_range:
                    time_range = previous.get("time_range") or {}
                # Varlıkları genişlet
                prev_entities = previous.get("entities") or {}
                for key in ("partner_id", "product_id"):
                    if not entities.get(key) and prev_entities.get(key):
                        entities[key] = prev_entities[key]
                # Limit miras (sadece boşsa)
                if limit == 50 and previous.get("limit"):
                    limit = previous["limit"]

        # 7) Ürün kırılımı niyeti: "ne satmışız", "hangi ürünler", "kaçar tane"
        breakdown_keywords = [
            "ne satmis", "ne satmış", "hangi urun", "hangi ürün",
            "urun olarak", "ürün olarak", "urun bazinda", "ürün bazında",
            "kalem", "kalemleri", "kalemler",
            "kacar tane", "kaçar tane", "kac tane", "kaç tane",
            "kacar adet", "kaçar adet", "kac adet", "kaç adet",
            "hangi ürünlerden", "hangi urunlerden",
            "siparis detay", "sipariş detay", "siparislerin detay", "siparişlerin detay",
        ]
        wants_product_breakdown = any(kw in q_norm for kw in breakdown_keywords)

        # 7.1) OPERATION OVERRIDE — ürün kırılımı istendiğinde ne olursa olsun detail'e geç.
        # Böylece "kaçar tane satılmış" gibi sorularda total akışına düşüp
        # veriyi sadece toplam olarak çekmeyiz; kalem bazlı kırılım zorunlu olur.
        if wants_product_breakdown and operation in ("total", "other"):
            operation = "detail"

        return {
            "domain": domain,
            "operation": operation,
            "time_range": time_range,
            "entities": entities,
            "limit": limit,
            "confidence": confidence,
            "source": source,
            "has_reference": has_reference,
            "wants_product_breakdown": wants_product_breakdown,
        }

    # =========================================================
    # AD-HOC / CUSTOM QUERY TESPİTİ
    # =========================================================
    # Bu pattern'lerden 1+ tetiklenirse soru query_database'e yönlendirilir.
    # Kombinasyonlar (sayısal eşik + tarih, "X ve Y arasında", "ortalama", vs.)
    # standart tool'ların kapsamadığı çoklu-filtre veya türetilmiş hesap işareti.
    CUSTOM_QUERY_PATTERNS = [
        # Sayısal eşikler
        r"\b\d+\s*(?:tl|lira|usd|eur|adet|tane|kg)\s*(?:üzeri|uzeri|üstü|ustu|altı|alti|üzerinde|altında|altinda|fazla|az)\b",
        r"\b(?:üzerinde|uzerinde|altında|altinda|üstü|ustu|altı|alti)\s*(?:olan|sipariş|siparis|fatura|tutar)\b",
        # Karşılaştırma ifadeleri
        r"\b(?:vs|karşı|karsi|karşısında|karsisinda)\b",
        r"\b(?:hem|aynı|ayni)\s+\w+\s+(?:hem|ve|de)\s+\w+",
        # Aggregate ifadeleri
        r"\b(?:ortalama|ortalama gecikme|ortalama tutar|ortalama büyüklük|ortalama buyukluk)\b",
        r"\b(?:başına|basina|kişi başı|kisi basi|adam başı|adam basi)\b",
        # Tarih kombinasyonu (iki ay birden, ay ay vs)
        r"\b(?:şubat|subat|mart|nisan|mayıs|mayis|haziran|temmuz)\s+ve\s+\w+",
        r"\bay\s+ay\b|\bgün\s+gün\b|\bhaftalık\s+olarak\b",
        # En az / en fazla X ile filtre
        r"\b(?:en az|en fazla)\s+\d+\s+(?:farklı|farkli|tane|kez)\b",
        # Negatif filtre
        r"\b(?:hiç|hic)\s+\w+\s*(?:vermemiş|vermemis|almamış|almamis|göndermemiş)",
        # Spesifik müşteri/tedarikçi adı + bakiyesi/ödenmemişi
        r"\b(?:trendyol|hepsiburada|amazon|temu|koç|koc|sabancı|sabanci|bayi|mağaza|magaza)\s+(?:ödenmemiş|odenmemis|bakiyesi|toplam)",
        # Spesifik named entity + finansal/işlem terim — daha geniş kapsam
        # Örn: "Trendyol siparişlerinin toplam tutarı", "Sabancı Tekstil müşterisinin ödenmemiş bakiyesi"
        r"\b(?:trendyol|hepsiburada|amazon|temu|n11|koç|koc|sabancı|sabanci|bjk|fenerbahçe|fenerbahce|migros)\s+\w*\s*(?:siparişler|siparisler|fatura|tutar|bakiye|ödenmemi|odenmemi|müşter|muster|toplam|borc|alacak)",
        # Sayım soruları — "kaç müşteri/tane/adet X"
        # Mevcut sayısal eşik pattern'i sadece "X TL üzeri" yakalıyor; "üzeri sipariş veren KAÇ MÜŞTERİ" sayım ifadesi ayrı pattern.
        r"\bkaç\s+(?:müşteri|musteri|tane|adet|farklı|farkli|tedarikçi|tedarikci|ürün|urun|bayi|şirket|sirket|kişi|kisi)\b",
        # Detay-ranking — "en yüksek N X ... hangi Y / kim / nedir"
        # \d+ sonrası "5'i", "5i", "5 tane" gibi varyasyonlar — \d+\w*[\s'].
        r"\ben\s+(?:yüksek|yuksek|büyük|buyuk|fazla|çok|cok|az)\s+\d+\w*[\s'].{0,80}\b(?:hangi|kim|kimler|nedir|ne kadar|ait|ödedikleri|odedikleri)",
        # Kırılım dimensiyonları — "hangi gün/saat/şehir/kategori/marka/tedarikçi"
        r"\b(?:hangi)\s+(?:gün|gun|günlerde|gunlerde|saat|saatte|şehir|sehir|şehirde|sehirde|il|ilde|kategori|kategoride|marka|markada|tedarikçi|tedarikci|bayide|bayiler|haftada|haftaki)\b",
        # Multi-entity ürün — "X ve Y stoğu/değeri/satışı"
        # "Polo Düğmesi ve Yaka Etiketi stoklarının toplam değeri" tipinde.
        # Trailing \b kaldırıldı çünkü "stoklarinin" gibi ekli formlar word-boundary'yi keser.
        r"\b\w+\s+ve\s+\w+\s+\w*\s*(?:stoğu|stoku|stoklar|değer|deger|tutar|satış|satis|ödenmemi|odenmemi)",
        # Cross-domain — "en çok X-eden ürünün ÜRETİM/MALİYET"
        r"\ben\s+(?:çok|cok|fazla)\s+(?:satan|satilan|satılan)\s+\w+.{0,30}\b(?:üretim|uretim|maliyet|alım|alim|stok)\b",
        # Pivot-like "ay ay / gün gün ... ortalama / değişim / kıyas"
        r"\bay\s+ay\s+.{0,30}(?:ortalama|değiş|degis|kıyas|kiyas|trend)",
    ]

    def _is_custom_query(self, q_norm):
        """Soru ad-hoc / custom query pattern'lerine eşleşiyor mu."""
        import re as _re
        for pat in self.CUSTOM_QUERY_PATTERNS:
            if _re.search(pat, q_norm, _re.IGNORECASE):
                return True
        return False

    # =========================================================
    # CHITCHAT TESPİTİ
    # =========================================================
    def _is_chitchat(self, q_norm):
        """Soruda ERP kelimesi yoksa sohbet kabul edilir (cömert yaklaşım).

        Hiçbir ERP anahtar kelimesi yoksa, kullanıcının sorusu muhtemelen gündelik
        sohbet veya genel bir sorudur; bu durumda chitchat akışı çalıştırılır.
        ERP kelimesi varsa asla chitchat sayılmaz.
        """
        # 1) ERP eşleşmesi varsa — kesinlikle chitchat değil
        for words in self.DOMAIN_KEYWORDS.values():
            for w in words:
                if self._normalize(w) in q_norm:
                    return False

        # 2) Boş ya da anlamsız kısa ifade — chitchat'e sayalım
        if not q_norm or len(q_norm) < 2:
            return True

        # 3) Ek ERP sinyali: ürün/iş ipuçlu kelimeler ("ürün", "fatura", "depo" vb.)
        #    DOMAIN_KEYWORDS dışında kalan ama net ERP bağlamı taşıyan kelimeler.
        erp_signal_words = [
            "urun", "ürün", "ürüne", "urune", "ürünler", "urunler",
            "tutar", "tutari", "tutarı", "toplam", "toplami", "toplamı",
        ]
        for w in erp_signal_words:
            if self._normalize(w) in q_norm:
                return False

        # 4) Chitchat keyword listesinde eşleşme — KISA kelimeler için word-boundary,
        #    uzun kelimeler için substring. Kısa "ok", "var", "yok", "evet" gibi sözler
        #    ERP kelimelerinin (çok, stok, var olan) içine kayar; bunları kelime
        #    sınırı ile eşleştirmemiz şart.
        for w in self.CHITCHAT_KEYWORDS:
            wn = self._normalize(w)
            if not wn:
                continue
            if len(wn) <= 4:
                # Word-boundary tabanlı eşleşme (Türkçe karakterler normalize edildi)
                if re.search(r"\b" + re.escape(wn) + r"\b", q_norm):
                    return True
            else:
                if wn in q_norm:
                    return True

        # 5) Hala karar verilmediyse: rakam + ERP-bağlamı varsa chitchat değil.
        has_numeric_query = bool(re.search(r"\b\d+\b", q_norm))  # herhangi rakam
        has_topic_word = any(
            w in q_norm for w in [
                "ayda", "yilda", "yılda", "gunde", "günde",
                "tedarikci", "tedarikçi", "urun", "ürün", "musteri", "müşteri",
                "fatura", "stok", "depo", "ciro", "tutar",
            ]
        )
        if has_numeric_query and has_topic_word:
            return False

        # 6) Hiçbir ERP sinyali yok → chitchat
        return True

    # =========================================================
    # REFERANS TESPİTİ
    # =========================================================
    def _has_reference(self, q_norm):
        for kw in self.REFERENCE_KEYWORDS:
            if self._normalize(kw) in q_norm:
                return True
        # Çok kısa takip sorusu (3-4 kelime) referans sayılır
        if len(q_norm.split()) <= 4 and len(q_norm) > 3:
            return True
        return False

    def _last_substantive_intent(self, history):
        """Geçmişteki son chitchat olmayan intent'i döndürür."""
        for turn in reversed(history):
            intent = turn.get("intent") or {}
            if intent.get("domain") and intent["domain"] not in ("chitchat", "unknown"):
                return intent
        return None

    # =========================================================
    # FOLLOW-UP TESPİTİ (v510 context guard)
    # =========================================================
    def _is_followup_question(self, q_norm, history):
        """Soru bir önceki tura takip soru mu?

        True olması için:
        - history'de substantive (chitchat olmayan) intent bulunmalı, VE
        - şunlardan en az biri:
          a) Soruda FOLLOWUP_CUES eşleşmesi var (peki, öyleyse, daha fazla...)
          b) Soruda REFERENCE_KEYWORDS eşleşmesi var (bunun, onun, detay...)
          c) Soru kısa (≤4 kelime) ve net ERP domain kelimesi YOK
        """
        if not history or not q_norm:
            return False
        prior = self._last_substantive_intent(history)
        if not prior:
            return False

        # (a) Follow-up cue
        for cue in self.FOLLOWUP_CUES:
            cue_n = self._normalize(cue)
            if not cue_n:
                continue
            if len(cue_n) <= 4:
                if re.search(r"\b" + re.escape(cue_n) + r"\b", q_norm):
                    return True
            elif cue_n in q_norm:
                return True

        # (b) Açık REFERENCE_KEYWORDS match'i — has_reference'taki "kısa cümle
        # otomatik reference" heuristic'ini kullanmıyoruz çünkü "2+2 kaç eder"
        # gibi tamamen alakasız kısa cümleleri yutar.
        for kw in self.REFERENCE_KEYWORDS:
            kw_n = self._normalize(kw)
            if kw_n and kw_n in q_norm:
                return True
        return False

    def _inherit_from_history(self, q_norm, question, history):
        """Önceki turun intent'inden domain+operation miras al;
        tarih/entity/limit yeni sorudan çıkar, yoksa miras."""
        prior = self._last_substantive_intent(history)
        if not prior:
            return None

        # Yeni soruda explicit domain/op tespiti
        new_domain, new_dconf = self._detect_domain(q_norm)
        new_op, _ = self._detect_operation(q_norm)

        # Domain: follow-up modunda PRIOR baskın. Yalnızca yeni soruda
        # high-confidence (≥2 keyword match) bir domain switch sinyali
        # varsa override et. "adet miktarları nedir peki" tek "miktar"
        # match'i medium confidence → stock'a switch ETME, prior=purchase kal.
        prior_domain = prior.get("domain")
        if new_dconf == "high" and new_domain not in ("unknown", "mixed"):
            domain = new_domain
        else:
            domain = prior_domain or new_domain
        # Operation: yeni soruda explicit cue yoksa miras
        operation = new_op if new_op != "other" else (prior.get("operation") or new_op)

        # "daha fazla / biraz daha / detaylı" varsa operation'ı detail'e yükselt
        upgrade_to_detail = any(
            kw in q_norm for kw in (
                "daha fazla", "biraz daha", "detayli", "detaylı", "detay",
                "kirili", "kırılı", "kalem", "ayrintili", "ayrıntılı",
            )
        )
        if upgrade_to_detail and operation in ("total", "other"):
            operation = "detail"

        # Tarih: yeni soruda yoksa miras
        time_range = self._extract_time_range(q_norm) or prior.get("time_range") or {}

        # Entities: yeni soruda boşsa miras
        entities = self._extract_entities(question)
        prev_entities = prior.get("entities") or {}
        for k in ("partner_id", "product_id"):
            if not entities.get(k) and prev_entities.get(k):
                entities[k] = prev_entities[k]

        # Limit
        limit = self._extract_limit(q_norm)
        if limit == 50 and prior.get("limit"):
            limit = prior["limit"]

        # Product breakdown: yeni soruda "adet/miktar/kaçar/kalemleri" geçiyorsa True
        breakdown_signals = (
            "adet", "adetleri", "adetler",
            "miktar", "miktari", "miktarı", "miktarlari", "miktarları",
            "kacar", "kaçar", "kac tane", "kaç tane",
            "kalem", "kalemleri", "kalemler",
            "urun bazinda", "ürün bazında", "hangi urun", "hangi ürün",
            "ne satmis", "ne satmış",
        )
        wants_product_breakdown = (
            any(s in q_norm for s in breakdown_signals)
            or bool(prior.get("wants_product_breakdown"))
        )

        return {
            "domain": domain,
            "operation": operation,
            "time_range": time_range,
            "entities": entities,
            "limit": limit,
            "confidence": "high",
            "source": "history_inherit",
            "has_reference": True,
            "wants_product_breakdown": wants_product_breakdown,
        }

    # =========================================================
    # GÜVENLİK
    # =========================================================
    def _ensure_access(self):
        if not self.env.user.has_group("patron.group_patron_user"):
            raise AccessError(_("Bu servisi kullanma yetkiniz bulunmamaktadır."))

    # =========================================================
    # YARDIMCILAR
    # =========================================================
    def _normalize(self, text):
        """Türkçe karakter normalize + küçük harf + fazladan boşluk temizliği."""
        t = (text or "").lower()
        mapping = str.maketrans({
            "ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u",
            "Ç": "c", "Ğ": "g", "İ": "i", "Ö": "o", "Ş": "s", "Ü": "u",
        })
        t = t.translate(mapping)
        t = re.sub(r"\s+", " ", t).strip()
        return t

    def _empty_intent(self, source="fallback"):
        return {
            "domain": "unknown",
            "operation": "other",
            "time_range": {},
            "entities": {},
            "limit": 50,
            "confidence": "low",
            "source": source,
        }

    def _combine_confidence(self, a, b):
        rank = {"high": 3, "medium": 2, "low": 1}
        score = min(rank.get(a, 1), rank.get(b, 1))
        for k, v in rank.items():
            if v == score:
                return k
        return "low"

    # =========================================================
    # ALAN (DOMAIN) TESPİTİ
    # =========================================================
    def _detect_domain(self, q_norm):
        scores = {}
        for key, words in self.DOMAIN_KEYWORDS.items():
            count = 0
            for w in words:
                w_norm = self._normalize(w)
                if w_norm and w_norm in q_norm:
                    count += 1
            if count:
                scores[key] = count

        if not scores:
            return "unknown", "low"

        # Birden fazla alan aynı skorda ise mixed
        sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        top_key, top_score = sorted_scores[0]

        if len(sorted_scores) > 1 and sorted_scores[1][1] == top_score:
            return "mixed", "medium"

        confidence = "high" if top_score >= 2 else "medium"
        return top_key, confidence

    # =========================================================
    # İŞLEM TESPİTİ
    # =========================================================
    def _detect_operation(self, q_norm):
        for key, words in self.OPERATION_KEYWORDS.items():
            for w in words:
                w_norm = self._normalize(w)
                if w_norm and w_norm in q_norm:
                    return key, "high"
        return "other", "low"

    # =========================================================
    # TARİH ARALIĞI ÇIKARIMI
    # =========================================================
    def _extract_time_range(self, q_norm):
        """Türkçe görece tarih ifadelerini (bugün, dün, geçen ay, 2026) çözer."""
        today = date.today()

        # Bugün
        if "bugun" in q_norm:
            return self._fmt_range(today, today)

        # Dün
        if "dun" in q_norm:
            d = today - timedelta(days=1)
            return self._fmt_range(d, d)

        # Bu hafta
        if "bu hafta" in q_norm:
            start = today - timedelta(days=today.weekday())
            return self._fmt_range(start, today)

        # Geçen hafta
        if "gecen hafta" in q_norm or "onceki hafta" in q_norm:
            this_monday = today - timedelta(days=today.weekday())
            start = this_monday - timedelta(days=7)
            end = this_monday - timedelta(days=1)
            return self._fmt_range(start, end)

        # Bu ay / şu anda / şu anki / güncel / şimdi / hâlihazırda
        # ("şu anda ciromuz" gibi sorularda LLM period=today seçip 0 TL döndürmesini engelle)
        if (
            "bu ay" in q_norm
            or "su anda" in q_norm
            or "su anki" in q_norm
            or "su an itibariyle" in q_norm
            or "guncel" in q_norm
            or "simdiye kadar" in q_norm
            or "halihazirda" in q_norm
            or "ay basindan" in q_norm
        ):
            start = today.replace(day=1)
            return self._fmt_range(start, today)

        # Geçen ay / önceki ay
        if "gecen ay" in q_norm or "onceki ay" in q_norm:
            first_this = today.replace(day=1)
            last_prev = first_this - timedelta(days=1)
            first_prev = last_prev.replace(day=1)
            return self._fmt_range(first_prev, last_prev)

        # Bu yıl
        if "bu yil" in q_norm or "bu sene" in q_norm:
            start = date(today.year, 1, 1)
            return self._fmt_range(start, today)

        # Geçen yıl
        if "gecen yil" in q_norm or "onceki yil" in q_norm or "gecen sene" in q_norm:
            start = date(today.year - 1, 1, 1)
            end = date(today.year - 1, 12, 31)
            return self._fmt_range(start, end)

        # Son N gün/ay
        m = re.search(r"son\s+(\d{1,3})\s+(gun|ay|hafta|yil)", q_norm)
        if m:
            n = int(m.group(1))
            unit = m.group(2)
            if unit == "gun":
                start = today - timedelta(days=n)
            elif unit == "hafta":
                start = today - timedelta(weeks=n)
            elif unit == "ay":
                start = today - timedelta(days=n * 30)
            else:  # yil
                start = today - timedelta(days=n * 365)
            return self._fmt_range(start, today)

        # Çeyrek: Q1 2026 / 2026 Q3
        qm = re.search(r"(q[1-4])\s*(\d{4})|(\d{4})\s*(q[1-4])", q_norm)
        if qm:
            q = (qm.group(1) or qm.group(4)).lower()
            y = int(qm.group(2) or qm.group(3))
            quarter = int(q[1])
            start_month = (quarter - 1) * 3 + 1
            end_month = start_month + 2
            start = date(y, start_month, 1)
            end = date(y, end_month, monthrange(y, end_month)[1])
            return self._fmt_range(start, end)

        # Tek yıl
        ym = re.search(r"\b(20\d{2})\b", q_norm)
        if ym:
            y = int(ym.group(1))
            return self._fmt_range(date(y, 1, 1), date(y, 12, 31))

        # Ay adı (türkçe)
        month_names = {
            "ocak": 1, "subat": 2, "mart": 3, "nisan": 4, "mayis": 5, "haziran": 6,
            "temmuz": 7, "agustos": 8, "eylul": 9, "ekim": 10, "kasim": 11, "aralik": 12,
        }
        for name, num in month_names.items():
            if name in q_norm:
                ym2 = re.search(r"(20\d{2})", q_norm)
                y = int(ym2.group(1)) if ym2 else today.year
                start = date(y, num, 1)
                end = date(y, num, monthrange(y, num)[1])
                return self._fmt_range(start, end)

        return {}

    def _fmt_range(self, start, end):
        return {"start": start.strftime("%Y-%m-%d"), "end": end.strftime("%Y-%m-%d")}

    # =========================================================
    # VARLIK ÇIKARIMI
    # =========================================================
    def _extract_entities(self, question):
        """
        Soru içinde tırnak içinde ya da büyük harfle başlayan kelime dizileri
        müşteri/ürün adı adayı olarak değerlendirilir ve ORM'den ID çözümlenir.
        Hiçbir zaman sudo kullanılmaz; kullanıcının göremediği partner/product dönmez.
        """
        entities = {}
        candidates = self._entity_candidates(question)
        if not candidates:
            return entities

        Partner = self.env["res.partner"]
        Product = self.env["product.product"]

        partner_ids = []
        product_ids = []

        for cand in candidates:
            # Müşteri / tedarikçi eşleşmesi
            try:
                pids = Partner.search(
                    [("name", "ilike", cand)], limit=3
                ).ids
                partner_ids.extend(pids)
            except AccessError:
                pass

            # Ürün eşleşmesi
            try:
                prids = Product.search(
                    [("name", "ilike", cand)], limit=3
                ).ids
                product_ids.extend(prids)
            except AccessError:
                pass

        if partner_ids:
            entities["partner_id"] = list(dict.fromkeys(partner_ids))[:10]
        if product_ids:
            entities["product_id"] = list(dict.fromkeys(product_ids))[:10]

        return entities

    def _entity_candidates(self, question):
        """Tırnak içindeki ifadeler + baş harfi büyük 2-4 kelimelik öbekleri yakalar."""
        cands = []
        # "..." veya '...' içindeki ifadeler
        cands.extend(re.findall(r"[\"']([^\"']{2,60})[\"']", question))
        # Baş harfi büyük kelime öbekleri (en fazla 4 kelime)
        cands.extend(re.findall(r"\b([A-ZÇĞİÖŞÜ][\wÇĞİÖŞÜçğıöşü]+(?:\s+[A-ZÇĞİÖŞÜ][\wÇĞİÖŞÜçğıöşü]+){0,3})\b", question))
        # Kısa ve sık rastlanan baş harf büyük kelimeleri filtrele
        stop = {"Ocak", "Subat", "Şubat", "Mart", "Nisan", "Mayıs", "Mayis",
                "Haziran", "Temmuz", "Agustos", "Ağustos", "Eylul", "Eylül",
                "Ekim", "Kasım", "Kasim", "Aralık", "Aralik", "Q1", "Q2", "Q3", "Q4"}
        return [c.strip() for c in cands if c.strip() and c.strip() not in stop and len(c.strip()) >= 3]

    # =========================================================
    # LİMİT ÇIKARIMI
    # =========================================================
    def _extract_limit(self, q_norm):
        """'en çok 10 müşteri', 'ilk 5 ürün' gibi ifadelerden limit çıkarır."""
        m = re.search(r"\b(?:ilk|en|top)\s+(\d{1,3})\b", q_norm)
        if m:
            return max(1, min(int(m.group(1)), 500))
        return 50

    # =========================================================
    # LLM FALLBACK SINIFLANDIRMA
    # =========================================================
    def _llm_classify(self, question, history=None):
        """Belirsiz kalan soruları Ollama'dan JSON olarak sınıflandırır.

        history opsiyonel: son 2-3 turun kısa özeti prompt'a eklenir; takip
        sorularında ("bunun detayı", "ne satmışız") model doğru alanı seçebilsin.
        """
        if requests is None:
            return None

        ICP = self.env["ir.config_parameter"].sudo()
        url = (ICP.get_param("patron.ollama_url") or "http://localhost:11434").rstrip("/")
        model = ICP.get_param("patron.ollama_model") or "llama3.2:3b"

        system = (
            "Sen bir ERP sorgu sınıflandırıcısısın. Türkçe soruyu analiz edip "
            "domain ve operation alanlarını JSON olarak döndürürsün. Başka hiçbir şey yazma."
        )

        context_block = ""
        if history:
            recent = [h for h in history if (h.get("intent") or {}).get("domain") not in (None, "chitchat", "unknown")]
            recent = recent[-2:]
            if recent:
                lines = []
                for turn in recent:
                    q = (turn.get("question") or "")[:120]
                    intent = turn.get("intent") or {}
                    lines.append(
                        f"- Önceki soru: {q} | domain={intent.get('domain')} | operation={intent.get('operation')}"
                    )
                context_block = "Önceki konuşma bağlamı:\n" + "\n".join(lines) + "\n\n"

        prompt = (
            f"{context_block}"
            f"Soru: {question}\n\n"
            "Sadece şu JSON formatında döndür:\n"
            '{"domain": "sales|purchase|stock|accounting|mrp|unknown", '
            '"operation": "trend|ranking|total|comparison|detail|forecast|other"}'
        )

        try:
            r = requests.post(
                f"{url}/api/generate",
                json={
                    "model": model,
                    "system": system,
                    "prompt": prompt,
                    "format": "json",
                    "stream": False,
                    "options": {"temperature": 0.0},
                },
                timeout=15,
            )
            if r.status_code != 200:
                return None
            raw = (r.json().get("response") or "").strip()
            parsed = json.loads(raw)
            return {
                "domain": parsed.get("domain") or "unknown",
                "operation": parsed.get("operation") or "other",
            }
        except Exception:
            _logger.debug("Intent LLM fallback başarısız oldu", exc_info=True)
            return None
