# §12 Sistem Değerlendirmesi

Bu bölüm PATRON!'un nicel değerlendirmesini sunar. Önce değerlendirme
çerçevesi ve metodolojik kararlar tanımlanır (§12.1); ardından üç temel
metrik ekseni ayrı ayrı raporlanır — **tool seçim doğruluğu** (§12.2),
**halüsinasyon oranı ve ablation** (§12.3), **gecikme ve mod
karşılaştırması** (§12.4) — ve genel yanıt kalitesi özetlenir (§12.5).
Son olarak bu sayıları üreten **iteratif iyileştirme süreci** (§12.6),
otomatik eval'in yakalayamadığı bağlam/türev sorunları (§12.7) ve
uzman stres-testi (§12.8) ele alınır.

> **Ölçüm dürüstlüğü notu:** Aşağıda *ölçülmüş* değerler ile *hedef/
> tasarım* değerleri açıkça ayrılmıştır. Tam 100 soruluk üç-mod ×
> manuel-etiketleme koşumu henüz tamamlanmadığı için bazı eşikler
> hedef olarak verilir; bunlar §14.1.8'de sınırlılık olarak da kayıtlıdır.

---

## 12.1 Eval Çerçevesi ve Metodoloji

### 12.1.1 Altın Küme ve Koşum Araçları
PATRON!'un kalite ölçümleri 100 soruluk **`golden_set.csv`** üzerinde
alınmıştır (`custom_addons/patron/project_docs/eval/`). Her soruda altın
etiketler:

- `expected_intent` — beklenen üst-düzey niyet (ör. `sales_summary`)
- `expected_tool` — beklenen tool adı (ör. `get_sales_summary`)
- `notes` — zaman/varlık ipuçları

Otomatik koşum aracı `scripts/run_eval.py` her soru için sistemin
döndürdüğü tam zarfı (intent, `tool_calls`, text, chart, table, latency)
JSONL olarak kaydeder. Analiz `scripts/analyze_eval.py` ve
`scripts/label_eval.py --auto-tool` ile yapılır. Ad-hoc / text-to-SQL
yetenekleri için ayrı bir **`golden_adhoc.csv`** (25 soru) kullanılır
(§13.8).

### 12.1.2 Metodolojik Bulgu — Oturum İzolasyonu Zorunluluğu
Değerlendirmenin kendisi bir bulgu üretmiştir: `run_eval.py` tüm soruları
**tek bir konuşma** içinde çalıştırdığında, bağlam-farkında (history-aware)
agent önceki soruların tool sonuçlarını mesaj geçmişinden okuyup **yeni
tool çağırmadan** cevap üretebiliyor (`tool_calls=[]`). Bu, naif "tool
seçim doğruluğu" metriğini yapay olarak düşürür. Doğru ölçüm iki kural
gerektirir:

1. **Soru izolasyonu** — her soru için taze `session_token`
   (`run_eval.py --isolated`); literatürdeki "stateless eval" karşılığı.
2. **Cevap-kalitesi metriği** — yalnızca tool seçimi değil, cevabın doğru
   veriyi içerip içermediği (structured field extraction matching).

Bu, konuşma-odaklı bir asistanı klasik tek-turlu QA benchmark'ıyla
ölçmenin teorik sınırına dair somut bir gözlemdir (ayrıntılı koşum
ve kanıt: §13.10.5). Aşağıdaki tool-doğruluk sayıları bu nedenle
**izole** koşumdan raporlanır.

---

## 12.2 Tool Seçim Doğruluğu

Tool seçim doğruluğu, PATRON!'un merkezî mühendislik metriğidir: doğru
soruyu doğru ERP aracına yönlendirme oranı. Baseline ve iteratif
iyileştirme sonrası (Aksiyon A–D, §12.6) golden-set sonuçları:

| Metrik | Baseline | A+B+C+D | Δ |
|---|---:|---:|---:|
| Intent algılandı | 44 / 100 | **95 / 100** | +51 |
| Doğru tool çağrısı | 10 / 100 | **36 / 100** | +26 (3,6×) |
| Yanlış tool çağrısı | 31 / 100 | **5 / 100** | −26 (6× azalma) |
| Chitchat yanlış sınıflama | 44 / 100 | **19 / 100** | −25 |

En büyük tekil kazanç **Aksiyon D** (intent-bazlı tool filtreleme) ile
gelmiştir; bu §12.6.4'te ayrıntılandırılır. Sonraki **deterministik
keyword-pin** katmanı (v541→v560) doğru domain içinde bile yanlış tool
seçimini hedef alır; offline pin regresyon kümesi **29/29 doğru**, canlı
doğrulama **5/5** sonuç verir (§12.6.5).

**Ölçülen sonuç** (v19.0.6.0, 2026-06-08; üç mod × 100 soru, oturum-izole
koşum). `analyze_tool_calls.py`, çağrılan `tool_calls[].name` listesini
doğrudan `expected_tool` ile karşılaştırır (intent-domain ile değil; §12.1
metodoloji). `expected_tool` tanımlı 82 soruda:

| Mod | Birebir doğru tool | Oran |
|---|---:|---:|
| Otomatik | 72 / 82 | **%87,8** |
| Agent | 72 / 82 | **%87,8** |
| Hızlı | — | fast yol `tool_calls` yaymaz (kural-tabanlı hızlı yol, §8) |

10 ıskanın **6'sı** export takip sorusudur ("**Bunu** Excel'e aktar",
"PDF olarak indir") ve oturum-izole koşumda "bunu" sözcüğünün işaret
edeceği önceki sonuç bulunmadığından yapısal olarak yanıtlanamaz — bu bir
**ölçüm artefaktı**dır (§12.1.2), routing kusuru değil. Bu altı vaka
dışlandığında oran **72 / 76 = %94,7**'ye çıkar. Kalan dört ıskanın
ikisi (`get_aged_receivables` ↔ `get_overdue_invoices`; `compare_periods`
↔ `get_sales_summary`) altın etiketten savunulabilir biçimde sapan, içerik
olarak doğru seçimlerdir. Böylece her iki mod da daha önce hedef olarak
konan **≥ %87 eşiğini ölçülerek karşılamaktadır.**

> Naif (izole **olmayan**) bir koşumda aynı metrik 44/82 (%53,7)
> görünmüştür; ancak bu düşüş tümüyle §12.1.2'deki konuşma-belleği
> kontaminasyonundan kaynaklanır — oturum izolasyonu ölçümün ön koşuludur.

---

## 12.3 Halüsinasyon Oranı ve 3-Katman Ablation

ERP bağlamında en kritik hata sayısal halüsinasyondur (§9). İki ayrı
koşum bu metriği raporlar:

| Koşum | Halüsinasyon sinyali | Not |
|---|---|---|
| Baseline (textile_run) | 7 / 100 | tool çağırmadan uydurma rakam/projeksiyon |
| A+B+C+D sonrası | **0 / 100** | doğru tool listesi + tutarlı prompt + observability |
| v540 doğrulama (100 soru) | 29 → **14** (−%52) | guard yayı sonrası; manuel kalan gerçek halü ≈ 5 |

İki sayı kümesi farklı koşum/sürümlere aittir; ortak çıkarım,
halüsinasyonun **tek bir müdahaleyle değil, katmanlı savunmayla**
bastırıldığıdır. Kalan ≈5 gerçek halü, "tool `status=error` + LLM mazeret"
4. kalıbına aittir (§12.6.5, guard yayı).

### 12.3.1 Ablation Tasarımı
§9'da tanımlanan üç bağımsız katmanın (L1 niyet override, L2 şema
doğrulama, L3 sayı post-filter) katkısını ayrıştırmak için ablation
konfigürasyonları tasarlanmıştır. Her katman `patron.config` bayrağıyla
ayrı ayrı kapatılabilir:

| Konfigürasyon | Beklenen etki |
|---|---|
| Tam yığın (L1+L2+L3) | Referans (halü ≈ 0) |
| L3 kapalı | Sayısal halü artışı (post-filter yok) |
| L1 kapalı | Yanlış-domain kaynaklı hatalı cevap artışı |
| L2 kapalı | Bozuk tool çıktısının sızması |

Bu ablation'ın **tam nicel tablosu** (her katmanın yüzde katkısı) manuel
etiketli koşumla doldurulacaktır; mevcut ölçümler tam yığının halüyü
7→0 ve 29→14 bastırdığını doğrular. **Hedef:** üç katman birlikte ≤ %2
halüsinasyon. Yakalanamayan sınıf — sayı içermeyen kavramsal halüsinasyon
— §14.1.6'da açıkça sınır olarak belirtilir.

---

## 12.4 Gecikme (Latency) ve Mod Karşılaştırması

Gecikme, yerel CPU çıkarımının doğrudan bir fonksiyonudur ve modlara göre
keskin biçimde değişir.

Aşağıdaki değerler v19.0.6.0 (2026-06-08) üç-mod × 100 soru oturum-izole
koşumundan **ölçülmüştür** (`qwen2.5:7b`, CPU çıkarımı):

| Mod | Mekanizma | p50 | p95 | maks |
|---|---|---:|---:|---:|
| **Hızlı** | Kural-tabanlı (anahtar kelime → tool), tek LLM çağrısı | **18,7 sn** | 46,6 sn | 52,1 sn |
| **Otomatik** | chitchat fast'te, ERP sorusu agent'a | **25,7 sn** | 53,5 sn | 83,5 sn |
| **Agent** | Tam ReAct (LLM tool-calling + observation döngüsü) | **24,6 sn** | 60,8 sn | 74,6 sn |

p50/p95 değerleri `qwen2.5:7b` ile CPU üzerinde çıkarımın maliyetini
yansıtır; agent modunda her ReAct turu bir LLM çağrısı içerdiği için
çok-tur sorular en yüksek gecikmeyi (p95 60,8 sn) üretir. v540 iterasyonu
daha önceki bir koşumda P95'i **−%37** iyileştirmiştir (§12.6.5). Hızlı
modun saniye-altı olmaması, kural-tabanlı yolun yine de tek bir LLM
çağrısıyla doğal-dil yanıtı üretmesindendir; gecikme baskınlıkla model
çıkarımıdır, ERP sorgusu değil.

**Altyapı koşulu:** İlk koşumda 33/100 soru, `odoo.conf`'ta
`limit_time_real` ayarının olmaması nedeniyle (varsayılan 120 sn
timeout LLM çağrılarını ortada kesiyordu) başarısız görünmüştü;
`limit_time_real=600` sonrası 100/100 cevap üretildi. Bu, "üretim
seviyesinde güvenli" iddiasının altyapı boyutudur.

**Hedef eşik:** otomatik modda ERP sorusu için P50 ≤ 6 sn — fast yolda
ulaşılabilir; agent yolunda CPU çıkarımı altında gerçekçi değildir ve
bu sınır §14.1.3'te donanım bağlamında belgelenir.

---

## 12.5 Genel Yanıt Kalitesi Özeti

Tekil metriklerin ötesinde, sistemin bütünsel cevap kalitesi:

| Metrik | Baseline | A+B+C+D |
|---|---:|---:|
| İyi yanıt (>50 karakter + halü yok) | 70 / 100 | **87 / 100** |
| Boş cevap | 17 / 100 | **5 / 100** |
| Chitchat doğru yönetim | — | **12 / 12** (selam/teşekkür/fıkra → tool çağırmadan) |
| Cevap üretme (tam eval) | — | **100 / 100** (`limit_time_real` sonrası) |

%87 "iyi yanıt" oranı, küçük yerel bir model (`qwen2.5:7b`) için
**üretilebilir kalite tabanını** temsil eder; frontier model ile daha
yükseğe çıkması beklenir ancak tezin iddiası mutlak doğruluk değil,
**yerel ve salt-okunur kısıt altında kullanılabilir karar-desteği**dir.

---

## 12.6 İteratif İyileştirme Süreci

Yukarıdaki sayılar tek bir koşumdan değil, baseline'dan teslim sürümüne
uzanan bir iterasyon yayından doğmuştur. Bu alt-bölüm o zinciri belgeler.

### 12.6.1 Baseline Gözlemleri
İlk eval (textile_run.jsonl) dört saha gözlemiyle sorunu somutlaştırdı:

- **"Bu ayki satışlar?"** → tool çağrılmadan "5.2 milyon TL %370 artış,
  gelecek 3 ay tahmini..." (tamamen uydurma)
- **"En çok satan 5 ürün"** → `chitchat/HIGH` (ERP sorusu tespit edilemedi)
- **"Stoğu en çok olan 10 ürün"** → `chitchat/HIGH`

### 12.6.2 Kök Neden Analizi
Intent servisi izole çağrılarak üç bug doğrulandı:

1. **CHITCHAT_KEYWORDS yanlış-pozitifi**: 2-harfli kelimeler (`ok`, `var`,
   `yok`) substring eşleşmesiyle "çok", "stok", "var olan" gibi ERP
   kelimelerinin içine kayıyordu.
2. **Türkçe çekim eksikliği**: `satış/satis` vardı ama
   `satan/satıyor/sattık` yoktu; `stok/stoğu/stokta` çekimleri eksikti —
   agglutinatif yapı substring matching'i kırıyor.
3. **Agent halüsinasyonu**: yumuşak veri-sadakati direktifi; küçük model
   tool çağırmadan rakam üretebiliyordu.

### 12.6.3 İterasyon Adımları (Aksiyon A–D)

- **Aksiyon A — Intent servisi**: DOMAIN_KEYWORDS Türkçe çekimlerle
  genişletildi; `_is_chitchat()` kısa kelimeler için word-boundary
  regex'e geçirildi; yeni `export` domain'i.
- **Aksiyon B — Halüsinasyon kilidi + observability**: SYSTEM_PROMPT'a
  yasaklar bloğu (sonra yumuşatıldı); agent response'una `intent` alanı.
- **Aksiyon C — Intent→Tool ipucu**: `INTENT_TOOL_HINTS` (18 çift) system
  prompt'a "ÖNERİLEN tool" enjekte eder.
- **Aksiyon D — Tool listesi filtreleme**: `get_schemas_for_intent(intent)`
  ile agent yalnızca domain'e ait tool alt-kümesini görür — **yanlış tool
  seçimi fiziksel olarak imkânsız**.

Aksiyon D'nin etkisi Aksiyon C'den (prompt hint) çok daha büyük oldu. Bu
**gözlemlenmiş bir sınır şartıdır**: 7B sınıfı modeller, seçim kümesini
daraltan fiziksel kısıtlamalara prompt-tabanlı yönergelerden daha
güvenilir uyar (§12.2 sayıları bunu doğrular).

### 12.6.4 Anti-halüsinasyon Guard Yayı (v490 → v540)

| Sürüm | Eklenen savunma | Yakaladığı kalıp |
|---|---|---|
| v490 | `is_certain_erp_question`; text ↔ tool-data tutarlılık | "kaydedilmedi" uydurması + veri yokken metin |
| v500 | dict-period çökme + tool-mazeret + chitchat yanlış-sınıf | mode=agent eval'de 17 halü → 0 |
| v530 | `excuse_phrases` + önceki tool verisinden fallback özet | "şunu yapmak gerekir" mazeret cümleleri |
| v540 | tüm-tool-başarısız audit + 4+ basamaklı placeholder tespiti | uydurma rakam/ID placeholder'ları |

v540 doğrulama eval'i: 0 çalışma hatası, halüsinasyon 29→14 (−%52),
P95 −%37.

### 12.6.5 Deterministik Keyword-Pin Routing (v541 → v600)
Aksiyon D intent-bazlı filtreleme sağladı; ancak 7B model **doğru domain
içinde bile yanlış tool**'u seçebiliyordu (ör. "Basic T-Shirt kârımız" →
`get_sales_forecast`). Çözüm, intent katmanının üstüne **deterministik
keyword-pin** katmanı eklemek oldu (§8.11):

- **v541** — sıralı keyword-pin + `_AUTHORITATIVE_PINS` enjeksiyonu +
  `forced_tool` direktifi + auto-execute güvenlik ağı. low-stock 8/8,
  müşteri/tedarikçi bakiye 11/11, cashflow 10/10.
- **v560** — pin motoru `all`-mode (AND) + `_DIGIT_STRIP_RE` (araya rakam
  giren ifadeler); 5 yeni otoriter pin; "kâr" pini daraltıldı.
- **v600** — nakit-akışı routing iki katmanda düzeltildi (intent domain +
  agent pin); pin 21/21, intent 9/9, canlı doğru tool.

Offline pin regresyon kümesi 29/29; canlı doğrulama 5/5. **Küçük modellerde
yönlendirme ne kadar deterministik (fiziksel kısıt) olursa doğruluk o kadar
güvenilir** — prompt-tabanlı ipuçları tek başına yetersizdir.

### 12.6.6 Gözlemlenebilirlik (v550 Debug Drawer)
Arayüze bir **🐛 Debug çekmecesi** eklendi: `/patron/trace` endpoint'i son
turun `tool_calls` ve `tool_result` zincirini yapısal döndürür. Bu, rapor
edilen halü/routing bulgularının çoğunun **canlı diyalog üzerinden** teşhis
edilmesini sağladı; eval JSONL'lerine ek olarak oturum-içi kök-neden
analizi sundu.

---

## 12.7 Bağlam Takibi ve Türetilmiş Hesaplama

Otomatik eval kapsayıcı olsa da iki manuel test ek sorun gösterdi.

### 12.7.1 Bağlam Bozukluğu
Aynı oturumda "hammadde stokları" sorgusu sonrası "nasılsın iyi misin?"
sorulduğunda agent geçmiş tool çıktısını tekrar üreterek aynı grafiği
döndürüyordu (chitchat ön-kontrolü agent modunda atlanıyordu).
**Düzeltme**: controller her modda chitchat detect ile başlar; chitchat
ise fast path'e zorlar.

### 12.7.2 Türetilmiş Hesap Eksikliği
"Elimizdeki hammaddeyle kaç adet Basic T-Shirt üretebiliriz?" için tool
yoktu. **Düzeltme**: `get_production_capacity` — BoM bileşenleri için
`min(stock / qty_per_unit)` hesabı, dar boğaz bileşeni de raporlanır.

```
Soru: Elimizdeki hammaddeyle kaç adet basic t-shirt üretebiliriz?
Yanıt: En fazla 3.980 adet Basic T-Shirt üretebilirsiniz.
       Dar boğaz bileşen: Penye Kumaş (Ham Madde).
```

---

## 12.8 Danışman Stres-Testi ve Çok-Turlu Hata Taksonomisi

### 12.8.1 Yöntem ve Gerekçe
Golden-set eval'i (§12.2–12.5) tek-turlu ve önceden etiketlidir; gerçek
kullanım ise çok-turlu, bağlam taşıyan diyaloglardır. Bu boşluğu kapatmak
için tez danışmanı sistemi serbest biçimde **canlı** test etmiş; iki
çok-turlu oturum (her biri 14 tur, `patron.conversation` #715 ve #716)
otomatik eval'in yakalayamadığı hataları açığa çıkarmıştır. Bu, **uzman
nitel değerlendirmesinin** otomatik nicel değerlendirmeyi tamamlayıcı
rolünün somut örneğidir.

### 12.8.2 Dört Hata Sınıfı (kanıt → kök neden → düzeltme)

| # | Hata sınıfı | Gözlem (kanıt) | Kök neden | Düzeltme |
|---|---|---|---|---|
| P0 | **Tarih/dönem çözücü** | "geçen ayın bilançosu" → bugünü (−4.593 TL) döndürdü; "geçen hafta vs önceki ay" → %963 saçma delta | `_resolve_period` `prev_*` etiketlerini tanımıyor, sessizce "bu ay"a düşüyor | prev_week/month/quarter/year + yesterday + uyarı log (v5.7.0) |
| P1 | **Tool-öncesi uydurma** | "kasada nakit" → tool çalışmadan "750.000/450.000/300.000"; "mayıs bilançosu" → "[Son değeri girin]" şablonu | placeholder guard yalnızca 4+ basamağı yakalıyor, `[...]` şablonu kaçırıyor | `_content_looks_fabricated` (rakam + `[...]`), 3-yollu fallback (v5.8.0) |
| P2 | **Anlamsal eşleşme** | "kasamızda ne kadar nakit var" (BAKİYE) → nakit AKIŞI tool'una düşüp "0 TL" dedi | cashflow pin'indeki bare "kasa" keyword'ü bakiye sorularını yutuyor | yeni `get_cash_balance` tool'u + pin ayrımı (v5.9.0) |
| P3 | **Eko + tool-mazeret** | stok sorusuna compare_periods cevabı 3 kez aynen tekrar; "verilerinizi paylaşır mısınız" mazereti | yeni soru tool çağırmadan önceki cevabı tekrar ediyor; mazeret all-failed dalında yakalanmıyor | `_is_stale_echo` (difflib) + `_TOOL_EXCUSE_PHRASES` (v5.10.0) |

Her düzeltme, Odoo'ya bağımlı olmayan **saf-fonksiyon önce/sonra kanıt
scriptleri** ile doğrulanmıştır (`scripts/proof_resolve_period.py`,
`proof_fabrication_guard.py`, `proof_echo_excuse_guard.py`,
`smoke_pin_v550_offline.py`). Örneğin düzeltilmiş `prev_month` artık 121
satış faturası (+5,33M TL) içeren gerçek Mayıs penceresine çözer; eski
hata tek faturaya (−4.593 TL) indirgiyordu.

### 12.8.3 Tartışma
Bu oturum üç metodolojik dersi pekiştirir:

1. **Çok-turlu bağlam ayrı bir hata yüzeyidir.** P3 (eko) ve P2 (anlamsal
   karışıklık) tek-turlu golden-set'te hiç görünmez.
2. **Türev/zaman semantiği kırılgandır.** P0 küçük modelin değil,
   *deterministik altyapının* (dönem çözücü) kusuruydu; sayısal eval bunu
   maskelemişti çünkü golden-set "geçen ay" tipi tamamlanmış-dönem
   sorularını az içeriyordu.
3. **Savunma katmanları kalıba özeldir.** Her yeni halü kalıbı ayrı bir
   tespit kuralı gerektirdi; tek genel filtre yetmiyor (§9 ile tutarlı).

Uzman stres-testi bu nedenle yalnızca bir hata-bulma aracı değil, sistemin
**olgunluk eğrisini** gösteren bir değerlendirme aşaması olarak tez
katkıları arasında raporlanır (§15).

---

## 12.9 Değerlendirmenin Sınırlılıkları

- **Tam üç-mod koşumu eksik**: bazı eşikler (§12.2 fast/agent tool
  doğruluğu, §12.3 ablation yüzdeleri) hedef olarak verilmiştir; tam
  manuel etiketli koşum gelecek iştir (§14.1.8).
- **Stabilite**: HTTP hatası (Odoo worker) eval sırasında sporadik
  gözlendi; çok-process production konfigürasyonu ile çözülmeli.
- **Dil**: golden set Türkçe'dir; çok-dilli senaryolar test edilmedi.
- **Donanım**: gecikme CPU çıkarımına bağlıdır; GPU ile p50/p95 belirgin
  düşer (§14.1.3).

---

## 12.10 Tekrar Üretilebilirlik

```bash
# İzole eval koşumu (tool doğruluğu için zorunlu — §12.1.2)
venv/Scripts/python.exe -u custom_addons/patron/scripts/run_eval.py \
  --url http://localhost:8069 --db odoo19_v1 \
  --login rasim@tez.com --password <gizli> \
  --golden custom_addons/patron/project_docs/eval/golden_set.csv \
  --out custom_addons/patron/project_docs/eval/runs/textile_after_d.jsonl \
  --mode auto --isolated --sleep 1

# Otomatik analiz + tool çağrısı analizi
venv/Scripts/python.exe -u scripts/analyze_eval.py <run_path.jsonl>
venv/Scripts/python.exe -u scripts/analyze_tool_calls.py <run_path.jsonl>
```
