# §9 Anti-Halüsinasyon Tasarımı

ERP bağlamında halüsinasyon **kabul edilemez bir hatadır**. "Geçen
ay 50 milyon ₺ sattınız" cevabının uydurma olması, yöneticinin
yanlış karar almasına doğrudan yol açar. Bu bölüm PATRON!'un bu
problemi tek bir mekanizmaya değil, **birbirinden bağımsız üç
katmana** dağıtarak çözme yaklaşımını anlatır.

## 9.1 Yaklaşım: Bağımsız Katmanlar

Tek katmanlı çözümler (örn. yalnızca prompt instruction "halüsinasyon
yapma" ya da yalnızca temperature=0) literatürde **yetersiz** olarak
işaretlenmiştir (§3.6). PATRON! her biri **farklı sınıf hatayı**
yakalayan üç katman önerir:

| Katman | Adı | Yakaladığı Hata Sınıfı | Müdahale Noktası |
|--------|-----|------------------------|------------------|
| **L1** | Niyet Override | LLM yanlış domain seçer | Niyet seçimi (ReAct öncesi) |
| **L2** | Veri Şema Doğrulaması | Tool çıktısı şema dışı | Tool dönüş yorumu |
| **L3** | Sayı Post-Filter | Cevap metni uydurma sayı içerir | Final cevap |

Her katman **bağımsız** çalışır; biri devre dışı bırakılsa bile
diğer ikisi savunmaya devam eder. Bu özellik §12.3'teki ablation
çalışması için temel oluşturur.

## 9.2 L1: Niyet Override

### 9.2.1 Problem
Auto/agent modunda LLM tool seçer. LLM bazen "yanlış domain"
seçer; örnek:
- Soru: "Bu ay en çok satılan 5 ürün?"
- LLM çıkarımı: `domain="cashflow"` (yanlış — satış olmalı)
- Anahtar kelime: "satış", "satılan" → `domain="sales"`

LLM çıkarımı sadece şüpheli değil, **tool çağrısı için yanlış
parametrelere** yol açar. Sonuçta kullanıcı doğru gibi görünen
ama tamamen alakasız bir cevap alır.

### 9.2.2 Mekanizma
```python
def reconcile(llm_intent, kw_intent, question):
    if llm_intent.domain == kw_intent.domain:
        return llm_intent

    # LLM ile keyword anlaşmıyor — keyword'e güven (override)
    kw_score = count_keyword_hits(question, kw_intent.domain)
    if kw_score >= 2:                                      # iki+ anahtar kelime varsa
        _logger.warning("PATRON! L1 override: LLM=%s → KW=%s (skor=%d)",
                        llm_intent.domain, kw_intent.domain, kw_score)
        return Intent(domain=kw_intent.domain,
                      operation=llm_intent.operation,     # operation LLM'den
                      arguments=adjust_args(kw_intent.domain, llm_intent.arguments),
                      source="override")

    # KW de zayıfsa LLM'e güven
    return llm_intent
```

### 9.2.3 Etkisi
- Yakalama oranı: tipik kütüphanede LLM domain doğruluğu %85-90;
  L1 ile %93-95'e çıkması beklenir (§12.3 ablation)
- **Yan etki riski**: keyword "yanlış pozitifi" varsa LLM doğru
  cevabı bozabilir; bu yüzden eşik (`kw_score >= 2`) korunur
- Logging her override durumunu kaydeder → sonradan etiketlemede
  yanlış override örnekleri tespit edilebilir

### 9.2.4 Açma/Kapatma
`patron.config.enable_intent_override = False` ile devre dışı
bırakılır (ablation için).

## 9.3 L2: Veri Şema Doğrulaması

### 9.3.1 Problem
Tool dönüşleri her zaman beklenen şemada olmayabilir:
- Tool kodunda exception → `{"status": "error", ...}` döner; ama
  data tarafı bekleniyorsa LLM bu hatayı görmezden gelip
  "iyi haberler!" diyebilir
- Boş sonuç (`{"rows": []}`) ile dolu sonuç ayrımı LLM tarafında
  zaman zaman karışır
- Beklenmeyen alan eklenmesi (örn. tool güncellemesi sonrası)
  LLM'i yanıltabilir

### 9.3.2 Mekanizma
Tool dönüşleri **§7.2'deki standart sözleşme** dışında bir şekle
geldiğinde reddedilir:

```python
def validate_tool_result(result):
    REQUIRED = {"status", "data", "error", "latency_ms", "tool_name"}
    if not isinstance(result, dict) or not REQUIRED.issubset(result):
        raise ToolShapeError(f"Tool çıktısı şema dışı: {list(result.keys())}")

    if result["status"] not in ("success", "error"):
        raise ToolShapeError(f"Geçersiz status: {result['status']}")

    if result["status"] == "success" and result["data"] is None:
        raise ToolShapeError("Success ama data null")

    return result
```

Doğrulamadan geçemeyen sonuç **LLM'e gönderilmeden** orchestrator
güvenli bir hata mesajına düşer.

### 9.3.3 Etkisi
- Tool kod bozulmasını LLM'e sızdırmaz
- Yeni alan ekleme/değiştirme migration'ı zorlar (sessizce
  geçmez)
- L3'ten önce hatayı yakalayarak gereksiz LLM turunu önler

## 9.4 L3: Sayı Post-Filter

### 9.4.1 Problem
ERP cevaplarının kalbi sayılardır. LLM cevap metninde "yaklaşık
200 müşteri" ya da "toplam 1.5 milyon ₺" gibi sayılar üretebilir
— ve bu sayılar tool çıktısında **yoksa**, kullanıcı uydurma
veriyle karar alır. Bu en tehlikeli halüsinasyon türüdür.

### 9.4.2 Mekanizma
```python
def verify(answer_text, tool_data, max_retries=3):
    data_numbers = extract_all_numbers(tool_data)        # set[str]
    text_numbers = extract_all_numbers(answer_text)
    extra = text_numbers - data_numbers

    if not extra:
        return answer_text                                # temiz

    # Uydurma sayı tespit edildi — LLM'e tekrar üret
    for attempt in range(max_retries):
        _logger.warning("L3 uydurma sayı: %s — yeniden üretim %d", extra, attempt + 1)
        new_text = llm_client.chat(messages + [{
            "role": "user",
            "content": f"Cevabında şu sayılar veride yok: {extra}. "
                       f"Sadece veride olan sayıları kullanarak yeniden yaz."
        }]).content
        text_numbers = extract_all_numbers(new_text)
        if not (text_numbers - data_numbers):
            return new_text

    # 3 denemeden sonra hâlâ uydurma → güvenli özet
    return safe_summary(tool_data)
```

### 9.4.3 Sayı Çıkarımı (TR Format)
TR sayı formatı `40.000,00` İngilizce eğitilmiş regex ile yanlış
parse edilebilir. Çözüm:
```python
NUM_RE = re.compile(r"\b\d{1,3}(?:[.,]\d{3})*(?:[.,]\d+)?\b")

def normalize(num_str):
    if num_str.count(",") == 1 and num_str.rfind(",") > num_str.rfind("."):
        # TR format: 40.000,00
        return float(num_str.replace(".", "").replace(",", "."))
    return float(num_str.replace(",", ""))
```

Aynı mantık `scripts/label_eval.py`'de etiketleme yardımcısı için
de kullanılır.

### 9.4.4 Güvenli Özet (Son Çare)
3 denemeden sonra hâlâ uydurma sayı varsa, LLM tarafına güvenmek
yerine **deterministik özet** üretilir:
```python
def safe_summary(tool_data):
    rows = tool_data.get("rows", [])
    if not rows:
        return "Bu sorguya uygun veri bulunamadı."
    return f"{len(rows)} kayıt bulundu. Tablodaki değerlere bakabilirsiniz."
```

UI tarafı tablo + grafik render etmeye devam eder; kullanıcı ham
veriyi görür. Bu degradation **güvenli ama daha az akıcı** bir
cevaptır.

### 9.4.5 Açma/Kapatma
`patron.config.enable_post_filter = False` ile L3 devre dışı
bırakılır (ablation için).

## 9.5 Üç Katmanın Birlikte Etkisi

Her katman farklı senaryoyu yakalar; bir senaryonun savunmasız
geçmesi için **üç katmanın birden başarısız olması** gerekir:

| Senaryo | L1 | L2 | L3 |
|---------|----|----|----|
| LLM yanlış domain | ✅ override | — | — |
| Tool exception → şema bozulması | — | ✅ reject | — |
| LLM uydurma sayı (tool sonucu doğru) | — | — | ✅ filter |
| LLM uydurma sayı (tool de boş) | — | — | ✅ safe summary |
| LLM kavramsal halüsinasyon (sayısız) | ❌ | ❌ | ❌ → §14.1 sınır |

Son satır kritik: **kavramsal halüsinasyon** (sayı içermeyen yanlış
ifadeler — "Acme Corp en büyük müşterimizdir" gibi) PATRON!'un
mevcut savunma kümesi tarafından yakalanmaz. Bu sınır §14.1.6'da
belirtilmiştir.

## 9.6 Ablation Çalışması Tasarımı

§12.3'te raporlanacak ablation:

| Konfigürasyon | Yöntem | Hedef Değer |
|---------------|--------|-------------|
| Hepsi açık (varsayılan) | Tüm L1+L2+L3 | Halüsinasyon ≤ %2 |
| L1 kapalı | `enable_intent_override=False` | Halüsinasyon artar (~%4) |
| L3 kapalı | `enable_post_filter=False` | Halüsinasyon en çok artar (~%8) |
| L1+L3 kapalı | İkisi de kapalı | Halüsinasyon en yüksek (~%10+) |

L2 her zaman açık (kapatmak tool kodu güvenliğini bozar; akademik
ablasyon için anlamlı değil).

Eval scripti her konfigürasyonu ayrı koşturur; sonuçlar `evaluation.md`
§12.3 tablosuna yazılır.

## 9.7 Halüsinasyon Etiketleme Yöntemi

Halüsinasyon oranı raporlanırken etiketleme nasıl yapılır?
`scripts/label_eval.py` her cevap için **otomatik öneri** üretir
(L3'ün kullandığı aynı sayı çıkarım algoritması) ve insan etiketçi
onaylar/reddeder. Bu yarı-otomatik yöntem:
- Tam manuel etiketlemeden hızlıdır (~3x)
- Tam otomatikten güvenilirdir (insan onay)
- Cevap-tool çıktısı çiftleri JSONL'de saklı, sonradan tekrar
  etiketlenebilir (audit)

100 soruluk altın küme × 3 mod = 300 satır etiketleme; tahmini
süre: 1-2 saat (yarı-otomatik).

## 9.8 Karşılaştırılabilir Yaklaşımlar

| Yaklaşım | PATRON! Karşılığı | Fark |
|----------|-------------------|------|
| Temperature=0 | Var (LLM client) | Tek başına yetersiz; tamamlayıcı |
| RAG retrieval-grounded | Var (tool sonuçları context) | Sayısal verifikasyon ek katman |
| SelfCheckGPT (Manakul 2023) | L3'ün ön akrabası | Çoklu örneklem yerine deterministik kaynak karşılaştırma |
| Constrained decoding | Yok | Türkçe formatlanmış cevap için kısıtlayıcı |
| Self-consistency (Wang 2022) | Yok | Maliyet artışı kabul edilemez |

## 9.9 Bilinen Sınırlar

- **Kavramsal halüsinasyon**: sayı içermeyen yanlış ifadeler L3 ile
  yakalanmaz. Çözüm önerisi: ek bir "iddia → kaynak doğrulama"
  katmanı (§14.2.3'teki RAG ile birleşik).
- **Argüman halüsinasyonu**: LLM tool çağrı argümanlarında uydurma
  ürün/müşteri adı kullanırsa tool boş döner; kullanıcı "veri yok"
  cevabı alır (yanlış değil ama eksik). §14.1.6 ek "argüman
  doğrulayıcı" mikro-tur önerir.
- **Çapraz dil halüsinasyon**: LLM nadiren İngilizce kelimeler
  karıştırabilir; mevcut katmanlar dil tutarlılığını kontrol etmez.

## 9.10 Bölüm Çıkışı

3-katman savunma PATRON!'un **akademik anlamda en özgün
katkılarından biridir** (§15.3). Yenilik tek bir katmanda değil,
katmanların **bağımsızlığında** ve **farklı sınıf hata**
yakalamalarındadır:

- L1: niyet sapması (orchestrator katmanı)
- L2: yapısal kirlilik (tool sözleşme)
- L3: sayısal uydurma (post-filter)

Bu üçü birlikte, ERP gibi sayısal hassasiyetin kritik olduğu
bağlamda halüsinasyon oranını ölçülebilir bir eşiğin altında
tutmayı mümkün kılar.

Sonraki bölüm bu mimarinin **uygulama detaylarına** iner: Odoo
19 modülü olarak nasıl paketlendi, OWL 2 ile nasıl bağlandı,
Ollama ile nasıl haberleşiyor.
