# §8 ReAct Döngüsü ve Hibrit Orchestrator

PATRON!'un karar mekanizması "tek bir tasarımı her şeye uygula"
yaklaşımını reddeder. Soru türüne göre üç farklı çalışma modu
arasında geçiş yapan **hibrit orchestrator** kullanır. Bu bölüm
o üç modu, geçiş kararını ve içlerinde çalışan ReAct döngüsünü
detaylandırır.

## 8.1 Neden Hibrit?

Tek-tasarımlı LLM asistanlarının iki uçtaki tipik sorunu:

| Yaklaşım | Avantaj | Dezavantaj |
|----------|---------|-----------|
| Salt anahtar kelime | Hız (deterministik), maliyet (LLM'siz) | Esnek değil; "geçen ay X ürünü kim aldı" gibi birleşik soru çözülmez |
| Salt LLM tool-calling | Esnek, doğal dil geniş kapsam | Yavaş (her soru için ≥1 LLM turu), halüsinasyon riski, bazen yanlış tool |

PATRON! bu uçların arasında **dinamik geçiş** yapar:
- Basit/sık soruyu hızlı yoldan
- Karmaşık/yeni soruyu LLM'e
- Karar başlangıçta tek bir hızlı sınıflandırıcıyla

## 8.2 Üç Mod

### 8.2.1 Fast Mod
- **Yaklaşım**: anahtar kelime → niyet → tool dispatch (LLM tool-call yok)
- **Cevap kompozisyonu**: tool sonucu + kısa LLM özeti
- **Hedef gecikme**: P95 < 800 ms (hedef metrik; gerçek donanımda
  CPU LLM komposizyonu nedeniyle daha yüksek olabilir, §14.1.3)
- **Ne zaman uygun**: net intent ifade eden sorular ("bu ay satış",
  "düşük stok ürünler")
- **Risk**: niyet sınıflandırıcı yanılırsa fallback chitchat

### 8.2.2 Auto Mod (varsayılan)
- **Yaklaşım**: hızlı sınıflandırıcı → chitchat ise LLM serbest cevap,
  ERP sorusu ise ReAct döngüsüne geç
- **Hedef gecikme**: P95 chitchat < 1.5 sn, ERP < 6 sn (donanım hedef)
- **Ne zaman uygun**: günlük kullanım — ne kullanıcı moda karar versin
- **Risk**: sınıflandırıcı borderline soruda yanlış yön çizebilir

### 8.2.3 Agent Mod
- **Yaklaşım**: her soru ReAct döngüsüne girer; LLM tool seçer
- **Hedef gecikme**: ortalama 3-8 sn (en az bir LLM turu + tool süresi)
- **Ne zaman uygun**: araştırma/karmaşık soru/serbest keşif
- **Risk**: en yavaş, en pahalı; ama en esnek

### 8.2.4 Mod Seçimi
`patron.config.default_mode` varsayılan moddur. Kullanıcı UI'dan
da seçebilir (chat üst bara mod toggle). Geliştirici test ederken
modu URL parametresi/header ile zorlayabilir.

## 8.3 Orchestrator Algoritması (Pseudocode)

```python
def handle(question, mode=None, conversation=None):
    mode = mode or config.default_mode

    if mode == "fast":
        return fast_path(question)

    if mode == "agent":
        return agent_path(question, conversation)

    # auto mod (varsayılan)
    intent = quick_classifier.classify(question)
    if intent == "chitchat":
        return llm_simple_reply(question)             # tool yok, kısa LLM
    return agent_path(question, conversation)          # ERP → tam ReAct
```

### 8.3.1 `fast_path`
```python
def fast_path(question):
    intent = intent_classifier.classify(question)
    if intent.tool is None:                           # tanınmayan
        return safe_fallback(question)                # "soruyu anlamadım, örnek sor"

    result = tool_registry.dispatch(intent.tool, intent.arguments)
    if result["status"] != "success":
        return safe_error_reply(result["error"])

    text = llm_compose_summary(question, result["data"])  # kısa cevap üretimi
    text = post_filter.verify(text, result["data"])       # L3 sayı kontrolü
    return build_response(text, result["data"])
```

Fast yolda LLM yine **bir kez** çağrılır — sadece *cevap kompozisyonu*
için, niyet için değil. Bu kararın alternatifi "şablon-bazlı cevap"
olabilirdi, ama o zaman doğal dil akıcılığı kaybolur.

### 8.3.2 `agent_path` (ReAct)
```python
def agent_path(question, conversation, max_turns=4):
    messages = build_messages(conversation, question)   # system + history + user
    tools = tool_registry.get_all_schemas()             # 17 tool

    for turn in range(max_turns):
        response = llm_client.chat(messages, tools=tools)
        if not response.tool_calls:
            text = response.content
            text = post_filter.verify(text, last_tool_data)  # L3
            return build_response(text)

        for call in response.tool_calls:
            result = tool_registry.dispatch(call.name, call.arguments)
            messages.append({"role": "tool", "content": json.dumps(result)})

    return safe_fallback("LLM döngüsü bitmedi")
```

ReAct döngüsünün her turu:
1. **Düşünce + eylem** üretimi (LLM)
2. **Eylem sonucunu** mesaj geçmişine ekle
3. LLM artık tool çağırmıyorsa bitir

`max_turns=4` koruması: LLM sonsuz tool zincirine girmez.

## 8.4 Hızlı Sınıflandırıcı (Auto Modun Kalbi)

Auto mod'un işleyişi tek bir karara dayanır: **bu bir chitchat mı,
yoksa ERP sorusu mu?** Bu karar yanlışsa kullanıcı ya gereksiz LLM
turu görür ya da ERP cevabı yerine "Merhaba!" alır.

### 8.4.1 Yaklaşım
- Anahtar kelime listesi (TR): `["satış", "stok", "fatura", "müşteri", ...]`
- Sayı veya tarih ifadesi varsa → büyük olasılıkla ERP
- Soru cümlesi yoksa ("merhaba", "naber", "selam") → chitchat
- Eşik altında → güvenli tarafta ERP'ye düş (yanlış chitchat,
  yanlış ERP'den daha az zararlı)

### 8.4.2 Doğruluk
100 soruluk altın küme üzerinde sınıflandırıcı doğruluğu
≥ %92 hedeflenir (§12.2). Yanılma çoğunlukla kısa metin
("müşteri") tek başına geldiğinde olur — niyet belirsiz, ERP'ye
düşmek savunulur.

## 8.5 Niyet Override (L1 Anti-Halüsinasyon)

Auto/agent modunda LLM niyeti ile anahtar kelime niyeti çakışırsa:
- LLM diyor "domain=cashflow"
- Anahtar kelime diyor "domain=sales" (4 anahtar kelime "satış")

L1 katmanı **anahtar kelime çoğunluğu** lehine override yapar. Bu
LLM'in nadir ama maliyetli "yanlış domain seçimi" hatasını yakalar.
Detay §9.2.

## 8.6 Mesaj Geçmişi Yönetimi

ReAct döngüsünde LLM'e gönderilen mesaj listesi sırayla:
1. **system**: TR sistem prompt (config'ten)
2. **history**: önceki konuşmanın son N mesajı
3. **user**: yeni soru
4. **assistant + tool**: ReAct turlarında biriken çağrı + sonuç

### 8.6.1 Boyut Sınırı
- N varsayılan 10 mesaj (yapılandırılabilir)
- Tool sonuçları truncate edilebilir (büyük tablolar için ilk 50 satır)
- Sistem prompt + history token bütçesi LLM context limit'ten az tutulur

### 8.6.2 Bilinen Sınır
Uzun konuşmada token bütçesi aşılabilir; rolling summary §14.2.4
gelecek çalışma.

## 8.7 LLM Çağrısı Detayı

`llm_client.chat()` Ollama HTTP API'sini sarmalar:

```python
def chat(messages, tools=None, temperature=0.0, num_ctx=4096):
    payload = {
        "model": config.ollama_model,                # qwen2.5:7b
        "messages": messages,
        "options": {"temperature": temperature, "num_ctx": num_ctx},
    }
    if tools:
        payload["tools"] = tools                     # function-calling formatı
    response = requests.post(config.ollama_url + "/api/chat",
                             json=payload, timeout=60)
    response.raise_for_status()
    return parse_ollama_response(response.json())
```

Tasarım kararları:
- `temperature=0.0` (deterministik, halüsinasyonu azaltır)
- `num_ctx=4096` Ollama varsayılanı yerine açık tutar
- `timeout=60` saniye (CPU üzerinde 7B model için makul)
- `tools=None` ise function-calling devre dışı (chitchat mod)

## 8.8 Performans ve Ablation Notları

### 8.8.1 Mod Karşılaştırması (hedef metrikler, §12.4)

| Mod | P50 | P95 | LLM tur sayısı |
|-----|-----|-----|----------------|
| Fast | hedef ≤ 500 ms (gerçek: donanım bağlı, ~3-5 sn) | ≤ 800 ms (gerçek: 5-8 sn) | 1 (kompozisyon) |
| Auto (chitchat) | ≤ 1.0 sn | ≤ 1.5 sn | 1 |
| Auto (ERP) | ≤ 4.0 sn | ≤ 6.0 sn | 2 (ReAct + final) |
| Agent | ≤ 5.0 sn | ≤ 8.0 sn | 2-3 (ReAct ortalama) |

Donanım profili (CPU 8 GB RAM) üzerinde fast P95 hedefi gerçekçi
olmayabilir; tezde §14.1.3 bu sınırlamayı açıkça belgeleyip donanım
profilinin etkisini tartışır.

### 8.8.2 Ablation Önerisi
Üç katmanın bireysel etkisi için:
- L1 kapalı + auto mod → tool seçim doğruluğunda düşüş ölçülür
- LLM-only (fast bypass) → gecikme artışı
- max_turns=1 → karmaşık sorularda eksik cevap

Bu deneyler `patron.config` toggle'ları ile yapılır; eval scripti
modları ayrı ayrı koşturur (`run_eval.py --mode {fast|auto|agent}`).

## 8.9 Hata Durumları ve Geri Düşme (Fallback)

| Hata | Tetikleyici | Davranış |
|------|------------|---------|
| Ollama down | HTTP timeout/connection refused | Sağlık banner'ı, kullanıcıya "tekrar dene" butonu |
| Tool error | ORM Access/Value error | "Bu sorguyu cevaplayamıyorum: <neden>" |
| LLM tool seçimi yanlış | Bilinmeyen tool name | Kayıt + "anlayamadım, başka türlü sorabilir misiniz?" |
| Max turns aşıldı | LLM sonsuz tool zincir | Güvenli özet + uyarı log |
| Post-filter başarısız | L3 retry × 3 | "Bu cevabı doğrulayamadım" + ham veri tablosu |

Hiçbir hata UI'yi çökertmez; her durumda kullanıcı "ne oldu" hakkında
bir mesaj alır.

## 8.9b Deterministik Keyword-Pin Katmanı (Routing Sertleştirme)

Intent-bazlı tool filtreleme (§12.6.3 Aksiyon D) yanlış tool seçimini büyük
ölçüde önlese de, 7B model **doğru domain içinde** bile zaman zaman yanlış
tool'a kayabiliyordu. Bunun üzerine, ReAct turundan **önce** çalışan
deterministik bir pin katmanı eklendi: `PatronAgent._pin_tools_by_keyword`.

Çalışma mantığı:

1. **Normalizasyon** — soru küçük harfe çevrilir, Türkçe diakritikler sadeleştirilir
   (`ş→s, ı→i, ç→c, ğ→g, ü→u, ö→o`).
2. **Digit-strip** — `_DIGIT_STRIP_RE` ile rakamlar boşlukla değiştirilip sıkıştırılır:
   "satan **10** ürünü" → "satan ürünü". Böylece araya sayı giren ifadelerde bigram
   substring eşleşmesi geri kazanılır (v560 bulgusu).
3. **Pin eşleşmesi** — `_KEYWORD_TOOL_HINTS` kayıtları iki modda değerlendirilir:
   - `any`-mode (varsayılan): keyword'lerden biri geçerse eşleşir.
   - `all`-mode (AND): TÜM keyword'ler geçmek zorunda — gürültülü kısa kelimelerin
     yanlış-pozitifini engeller.
4. **Sert pin** — eşleşirse tool listesi **yalnızca** hedef tool'a daraltılır;
   `query_database` fallback'i bile dışarıda bırakılır (küçük model "kâr" sorusunda
   generic SQL'e kaçıp ciro döndürüyordu).
5. **Otoriter enjeksiyon** — hedef tool `_AUTHORITATIVE_PINS` kümesindeyse ve intent
   listeyi `query_database`'e indirmişse, şema doğrudan registry'den çekilip zorlanır.
   Aksi halde dedicated tool fiziksel olarak hiç seçilemezdi (v541 bulgusu).

Eşleşen tek tool, `forced_tool` olarak ReAct turuna geçirilir; system content'ine
"ZORUNLU: SADECE '<tool>' tool'unu çağır" direktifi enjekte edilir ve bir
auto-execute güvenlik ağı modelin yine de boş tur dönmesine karşı tool'u koşturur.

Bu katman §12.6.3'teki gözlemin operasyonel karşılığıdır: **seçim kümesini fiziksel
olarak kısıtlamak, prompt-tabanlı yönlendirmeden daha güvenilirdir.** Offline
regresyon (`scripts/smoke_pin_v550_offline.py`) 29/29, canlı doğrulama 5/5.

## 8.9c Gözlemlenebilirlik — Debug Drawer ve /patron/trace

Geliştirme ve tez hata-ayıklama döngüsünü hızlandırmak için arayüze sağdan açılan
bir **Debug çekmecesi** (🐛) eklendi. Bağlı endpoint `/patron/trace`,
`conversation_id` veya `session_token` ile son N turu çözer ve her tur için
`tool_calls` (model hangi tool'u hangi argümanlarla çağırdı) + `tool_result`
(tool ne döndürdü) zincirini yapısal JSON olarak döndürür. Bu, intent →
pin → tool → veri → metin hattındaki kopmaları canlı diyalog üzerinden teşhis
etmeyi sağlar; eval JSONL'lerine ek bir gözlemlenebilirlik katmanıdır.

## 8.10 Bölüm Çıkışı

Hibrit orchestrator PATRON!'un **performans-esneklik dengesini**
kuran bileşendir:
- Fast mod sık ve net sorular için ucuz
- Auto mod günlük kullanım için en iyi denge
- Agent mod karmaşık ve nadir senaryolar için tam yetki

Üç modun birlikte var olması, "tek tasarım her duruma uymaz"
prensibinin somut karşılığıdır. Sonraki bölüm bu orchestrator'ın
ürettiği cevabın doğruluğunu güvence altına alan **3-katmanlı
anti-halüsinasyon savunmasını** anlatır.
