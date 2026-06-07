# §13 — Hibrit Mimari: Önceden Tanımlı Tool'lar + Emergent Text-to-SQL

## 13.1 Motivasyon

PATRON!'un 38 sabit araç yaklaşımı eval setinde %87 iyi yanıt oranı sağladı (§12.5).
Ancak iki temel sınır gözlendi:

1. **Yeni soru tipleri tool yazmayı zorunlu kılıyor**. "Elimizdeki hammaddeyle kaç
   adet Basic T-Shirt üretebiliriz?" sorusu ortaya çıktığında `get_production_capacity`
   tool'unu yazmak gerekti. Bu, sürdürülebilir bir kapsam genişletme stratejisi değil.
2. **Çoklu filtre + birden fazla tablo birleştiren ad-hoc sorular kapsam dışında**.
   Örneğin "Mart 2026'da 1000 TL üzerinde sipariş veren ve hâlâ ödememiş bayiler"
   sorusu üç tablonun (account_move, res_partner, sale_order) özel kombinasyonunu
   gerektirir; mevcut hiçbir araç tam karşılamıyor.

Bu §, **`query_database`** adlı 39'uncu aracın eklenmesini ve hibrit "predefined tool
+ emergent SQL" mimarisini açıklar.

## 13.2 Mimari

```
[Soru]
  ↓
[Intent Service] → domain → tool listesi (38 sabit + query_database)
  ↓
[Agent ReAct]
  ↓ ↺
  [Tool seçimi]
    ├─ Mevcut sabit tool → çalıştır
    └─ Sabit tool kapsam dışıysa → query_database fallback
        ↓
    [Ollama → SQL üret]
        ↓
    [5 katmanlı validator]
        ↓
    [Read-only PG executor]
        ↓
    [rows + chart_hint + sql] zarfı
  ↓
[Asistan metni]
```

`query_database`, Odoo registry'sine 39'uncu tool olarak eklenir
(`patron.tool.query_database`) ve `tool_registry.UNIVERSAL_FALLBACK_TOOLS` listesi
sayesinde **her domain'in tool kümesinde otomatik bulunur**. Aksiyon D'nin
intent-bazlı tool filtreleme mantığı bozulmaz; query_database evrensel bir kurtarıcı
olarak servis edilir.

## 13.3 Güvenlik Modeli — 5 Katmanlı Savunma

| Katman | Mekanizma |
|---|---|
| 1. **Allowlist** | 21 önceden onaylı tablo (sale_, purchase_, account_, stock_, mrp_, product_, res_partner). `res_users`, `ir_attachment`, `patron_query_log` listede yok |
| 2. **AST validatörü** | sqlparse ile parse → tek SELECT deyimi şart, INSERT/UPDATE/DELETE/DROP/ALTER/COPY/EXEC token'ları reddedilir |
| 3. **Read-only PG rolü** | Yeni `patron_readonly` PostgreSQL kullanıcısı sadece SELECT yetkisine sahip; hassas tablolardan SELECT da REVOKE edildi. INSERT denemesi DB seviyesinde reddedilir |
| 4. **LIMIT zorlanması** | Yoksa `LIMIT 200` enjekte edilir, varsa üst sınır 500'e capped |
| 5. **Statement timeout** | `SET LOCAL statement_timeout = 5000ms` — ağır query DB'yi uzun süre meşgul edemez |

**Doğrulama testi**:
```python
# Read-only kullanıcı ile bağlanıp INSERT denedik:
ro = psycopg2.connect(user='patron_readonly', ...)
ro.cursor().execute("INSERT INTO res_partner (name) VALUES ('hack')")
# → permission denied for table res_partner
```

## 13.4 LLM Prompt Stratejisi

`_generate_sql()` Ollama'ya üç katmanlı prompt gönderir:

1. **Sistem rolü ve yasaklar** — sadece SELECT, allowlist tablolar, açıklama yok
2. **Bugünün tarihi enjekte** — "bu ay / geçen ay / son 30 gün" gibi göreceli
   ifadelerin doğru çözülmesi için
3. **Domain ipuçları** — kısa kural seti (müşteri↔customer_rank>0, "ödememiş"
   ↔ amount_residual>0, "satıldı" ↔ state='sale')
4. **Şema özeti** — 21 tablo için anahtar sütunlar ve foreign-key işaretçileri
5. **5 few-shot örneği** — Türkçe ERP soru → PostgreSQL SQL eşleşmeleri

Sıcaklık (`temperature`) 0.1'e düşürüldü; SQL üretimi yaratıcılık değil tutarlılık
gerektirir.

## 13.5 Hata Yönetimi ve Şeffaflık

`query_database` her cevabında üretilen SQL'i `data.sql` alanı ile birlikte döndürür.
Bu sayede:
- Kullanıcı (geliştirici) hangi sorgunun çalıştığını görebilir
- Halüsinasyon riski azalır — sayılar gerçek query çıktısından gelir, LLM uydurma yapamaz
- Yanlış semantik (ör. "bayi" yerine `purchase_order` kullanılması) sonradan
  prompt iyileştirmesi için ayıklanabilir

Tool çıktısında üç hata kategorisi vardır:
1. **Validator reddi**: yasak token, izinsiz tablo, çoklu deyim → kullanıcıya net mesaj
2. **DB hatası**: timeout, syntax, FK hatası → SQL ile birlikte rapor edilir
3. **Boş sonuç**: 0 satır → "Sorgu sonuç döndürmedi" mesajı (halüsinasyon yapmaz)

## 13.6 Ölçülen Davranış

Üç ad-hoc test sorusu doğrudan tool dispatch ile çalıştırıldı:

| Soru | Sonuç |
|---|---|
| "Mart 2026'da 1000 TL üzerinde sipariş veren ödememiş bayiler" | Doğru tablolar (account_move + res_partner), ödenmemiş filtresi (`amount_residual > 0`), 2026 tarih aralığı. 0 satır (gerçekçi: o ayda 1000 TL üstü ödenmemiş yok) |
| "Şubat ve Mart Basic T-Shirt adedini ay ay" | LLM `'2026-02-29'` (artık yıl değil) yazdı; PostgreSQL hata döndü; tool hatayı şeffaf rapor etti, uydurma yapmadı |
| "En çok satan 3 ürünün son 60 gündeki ciro değişimi" | Window function (`LAG OVER`) ile başarılı. 3 satır, gerçek değerler: Basic T-Shirt 1.558.386 TL, Polo Yaka 450.588 TL, Oversize 78.000 TL |

## 13.7 Tartışma — Hangi Sorularda Hangi Yaklaşım?

Tezde önerdiğimiz hibrit kararın tabuları:

| Soru tipi | Önerilen yol | Sebep |
|---|---|---|
| Standart KPI ("bu ay satışlar") | Sabit tool (`get_sales_summary`) | Hızlı, deterministik, prompt-tabanlı tool seçimi yetiyor |
| Ad-hoc filtre ("X ay X TL üzeri ödememiş") | `query_database` | Tool yazmadan kapsam genişler |
| Türetilmiş hesap ("kaç X üretebiliriz") | İlk önce sabit tool, yoksa SQL | Hesap mantığı sık tekrar ediliyorsa tool, nadir ise SQL |
| Ham veri export ("Excel'e aktar") | `export_to_excel/pdf` | SQL gerekmez, render iş mantığı |

## 13.8 Ölçüm — Ad-Hoc Eval Seti (golden_adhoc.csv)

Standart `golden_set.csv` (100 soru) sabit tool'lar için tasarlandığı için
query_database etkisini ölçmüyordu (eval'de 0 kez tetiklendi). Bu sınırı aşmak
için **25 ad-hoc soru** içeren `golden_adhoc.csv` oluşturuldu — çoklu filtre,
türetilmiş hesap, çoklu tablo birleştirme senaryoları.

### İlk koşum (routing'siz)

`query_database` 0/25 sorulara çağrıldı; agent SYSTEM_PROMPT'taki "fallback"
yönergesine rağmen mevcut tool'larla yetinmeyi tercih etti. Aksiyon D dersi
burada da geçerli: küçük yerel modeller fallback'i prompt seviyesinde değil
**fiziksel kısıtlama ile** öğreniyor.

### Routing Düzeltmesi

`patron_intent_service.py`'a **`_is_custom_query()`** metodu eklendi.
12 regex pattern ile ad-hoc sinyaller tespit ediliyor:

- Sayısal eşikler ("1000 TL üzeri", "X üstü/altı")
- Karşılaştırma ifadeleri (vs, hem X hem Y)
- Aggregate ("ortalama", "başına")
- Çoklu tarih ("şubat ve mart", "ay ay")
- Negatif filtre ("hiç sipariş vermemiş")
- Spesifik müşteri/tedarikçi adı + bakiye/ödenmemiş

Pattern eşleşirse intent `domain="custom_query"` döndürüyor ve
`tool_registry.DOMAIN_TOOLS["custom_query"] = ["query_database"]` sayesinde
agent SADECE query_database görüyor — mevcut tool'a gitme imkanı yok.

### Routing Sonrası Koşum

11/25 soruda query_database tetiklendi (önceki: 0). Pattern coverage'ı:
%44. Tetiklenmeyen 14 soru çoğunlukla "Trendyol siparişleri", "ortalama
fiyat" gibi pattern'leri yakalayamadığımız ifadeler — pattern listesi
genişletilebilir.

### SQL Kalitesi (DB'den ölçüm)

`patron_message.tool_result` JSONB alanından gerçek tool sonuçları çekildi
(toplam 14 query_database yürütmesi, manuel testler dahil):

| Sonuç | Sayı | Oran |
|---|---:|---:|
| Başarılı (rows > 0) | 3 | **21%** |
| SQL hatası (validator/PG) | 6 | **43%** |
| Boş sonuç (rows = 0, gerçekçi) | 5 | **36%** |

**Başarılı örnekler:**
```sql
-- 1 satır: ortalama gecikme süresi
SELECT AVG(EXTRACT(EPOCH FROM (NOW() - am.invoice_date)))
FROM account_move am ...

-- 5 satır: müşteri başına ortalama sipariş tutarı (top 5)
SELECT rp.name, COUNT(so.id), AVG(sol.price_total) FROM ...

-- 12 satır: 2026'da hiç sipariş vermemiş müşteriler
SELECT rp.name FROM res_partner rp WHERE customer_rank > 0
  AND rp.id NOT IN (SELECT partner_id FROM sale_order WHERE ...)
```

**Tipik hatalar:**
- LLM `EXTRACT(EPOCH FROM ...)` yerine yanlış syntax üretti
- Yıl bilgisi: `'2026-02-29'` (Şubat 28'e kadar)
- Validator alias bug'ı (ilk koşumda; fix sonrası giderildi)
- product_template.name JSONB tipini fark etmeyen ILIKE sorguları

### Halüsinasyon Ölçümü

Ad-hoc eval'de 25 sorudan 0 tanesinde halüsinasyon işareti tespit edildi.
SQL hatası veya boş sonuç durumunda LLM **dürüst geri dönüyor**:
*"Mart 2026'da 1000 TL üzerinde ödememiş bayımız bulunmamaktadır."* gibi.
Bu, validator + read-only DB + tool çıktısının ham raporlanması
kombinasyonunun amaçlanan sonucu.

### Yorum

%21 net başarı oranı küçük yerel model (qwen2.5:7b) için **anlamlı bir
alt sınır**, frontier model ile %70-80'e çıkması beklenir. PATRON için
asıl kazanç:
1. **Routing kanıtı** — fiziksel tool kısıtlaması küçük modellerde fallback
   davranışını sağlamlaştırıyor (tezin merkezi tezlerinden biri)
2. **Halüsinasyon sıfır** — yanlış SQL bile uydurma cevap üretmiyor
3. **Şeffaflık** — her qdb tool çağrısının SQL ve hatası audit edilebilir

## 13.9 Sınırlılıklar

1. **LLM SQL kalitesi modele bağlı**. qwen2.5:7b bazen yanlış tablo seçer
   (örn. "bayi" sorusunda purchase_order tercih etti — tedarikçi tablosu).
   Frontier model ya da fine-tuning ile bu büyük ölçüde aşılır.
2. **Şema değişikliği elle güncellenmesi gerek**. SCHEMA_HINTS sabit string;
   gelecek iş: Odoo metadata API'sinden otomatik üretmek.
3. **Karmaşık ETL desteği yok**. Tek SELECT zorunluluğu CTE'leri kapsar ama
   prosedürel mantık (loop, geçici tablo) desteklenmez. Bu güvenlik için bilinçli
   kısıt.
4. **Çok-şirketli ortam için hazır değil**. `company_id` filtresi otomatik enjekte
   edilmiyor; tek-şirketli demoya uygun.

## 13.9 Tezde Mimari Pozisyon

`query_database` eklenmesiyle PATRON! literatürdeki üç ana yaklaşımın
**bilinçli bir hibridini** sunuyor:

- **Sabit tool / function-calling** (OpenAI Function Calling, Anthropic tools) —
  deterministik, güvenli, kapsam dar
- **Text-to-SQL** (Vanna, sqlcoder, DIN-SQL) — kapsam geniş, güvenlik & kalite zor
- **RAG** (LangChain SQLDatabaseChain) — yarı esnek, canlı veride güncel kalmak zor

PATRON'un katkısı: küçük yerel LLM ortamında **kısıtlı tool listesi + son çare SQL**
yaklaşımının üretim seviyesinde güvenli ve ölçülebilir olduğunu gösterir.

## 13.10 Self-Correction Mekanizmaları (2026-05-12 İterasyonu)

İlk iterasyonda (§13.1-13.9) `query_database` aracı tek-atış (single-shot) bir
text-to-SQL akışıydı: LLM SQL üretir → validator geçer → çalışır veya başarısız olur.
Ad-hoc routing eval'i (`adhoc_routing_v2.jsonl`, 25 soru) iki tipik başarısızlık ortaya
çıkardı:

1. **Şema yorumlama hatası**: küçük model (qwen2.5:7b) zaman zaman yanlış kolon
   referansı üretiyor (örn. `pp.name` — oysa `product_product` tablosunda `name`
   kolonu YOK, ad `product_template.name` JSONB alanında yaşıyor).
2. **Niyet sınıflandırma boşluğu**: 9/25 ad-hoc sorusu sabit tool'a yanlış
   yönlendirildi; `_is_custom_query` pattern listesi (12 desen) "Trendyol siparişleri
   toplam tutar", "en yüksek 5'i hangi müşterilere ait" gibi Türkçe formları
   yakalayamıyordu.

Bu §, bu iki problemi adresleyen üç katmanlı bir self-correction stratejisini ve
deneysel sonuçlarını sunar.

### 13.10.1 Katman 1 — SQL Retry Loop

`query_database.run()` artık 3 deneme yapıyor (1 ilk + 2 retry). Her başarısız denemede
(validation hatası VEYA execution hatası) önceki SQL ve PostgreSQL hata mesajı bir
sonraki çağrının prompt'una "ÖNCEKİ BAŞARISIZ DENEMELERİN" başlığıyla geri besleniyor.
Bu, ReAct döngüsünün **tool seviyesinde** bir self-correction varyantıdır — agent turu
artırmadan tek tool çağrısı içinde iterasyon sağlar.

Her denemenin `{attempt, sql, error}` üçlüsü `attempts[]` dizisinde audit'leniyor.
Bu dizi hem debug için kullanışlı hem de tez ablation tablosunda "kaçıncı denemede
düzeldi?" sorusuna ölçülebilir cevap verir.

**Smoke test (3 query_database tetikleyici soru) — sadece retry, post-processor yok:**

| Soru | Deneme | Sonuç |
|---|---|---|
| "Mart 2026'da en çok satılan 3 ürün" | 2 | İlk denemede `pp.product_id does not exist`; **retry kurtardı** |
| "Şubat 2026'da satılan ürünler" | 3 | 3 denemede de `pp.name does not exist` — LLM hatayı görse de aynı SQL'i üretti |
| "Stokta hiç kalmamış ama satılan ürünler" | 1 | İlk denemede başarılı |

**Bulgu**: Retry tek başına şema yorumlama hatasını çözmüyor. Aynı modeli aynı promptla
çağırdığımız için aynı yanlışı tekrar üretiyor. Retry'ın faydası: hata mesajının net
olduğu durumlarda (yanlış kolon adı vb.) düzelttiği, ama JSONB gibi sistemik
hatalarda yetersiz kaldığı görüldü.

### 13.10.2 Katman 2 — JSONB Post-Processor + Güçlü Prompt

Retry'ın yakalayamadığı şema hatalarını sessizce düzelten **deterministik bir SQL
post-processor** eklendi (`_post_process_sql()`):

1. **Alias çıkarımı**: SQL içindeki `FROM/JOIN <table> [AS] <alias>` desenlerinden
   alias→table eşlemesi üretilir.
2. **JSONB rewrite**: `product_template` ve `product_category` JSONB string kolonları
   için `<alias>.name` referansları otomatik `<alias>.name->>'en_US'` formuna çevrilir.
   Bu, LLM hâlâ "pt.name" yazsa bile execution öncesi sessizce düzelten bir
   determinist katmandır.
3. **Tarih validator**: SQL içindeki `'YYYY-MM-DD'` literalleri `datetime.date(y,m,d)`
   ile parse edilir; takvimde olmayan tarih (`'2026-02-29'`, `'2026-04-31'`)
   reddedilip retry'a yollanır.

Eş zamanlı olarak text-to-SQL system prompt'una "KRİTİK KURALLAR" bölümü eklendi:
`product_product.name` YOK uyarısı, JSONB extract zorunluluğu, takvim kuralları.
Few-shot örnekleri JSONB doğru kullanımıyla güncellendi (`pt.name->>'en_US'`).

**Smoke test (2. tur) — retry + post-processor + güçlü prompt:**

| Soru | Önce | Sonra |
|---|---|---|
| "Şubat 2026'da satılan ürünler" | 3 retry, hepsi FAIL | ✅ 1 deneme |
| "Adı 'Basic' geçen ürünlerin satışları" | — | ✅ 1 deneme |
| "29 Şubat 2026 itibariyle satılan ürünler" | — | ✅ Doğru tarih üretti |
| "Stokta kalmamış ama satılan" | OK | ✅ OK |

İki gözlem: (1) Post-processor + prompt değişikliği JSONB hatasını **retry'a gerek
bırakmadan** kökten çözdü. (2) Prompt'ta tarih kuralı uyarısı sayesinde LLM '29 Şubat
2026' yerine '28 Şubat 2026' ürettiği için tarih validator hiç tetiklenmedi —
defensif katman tasarlandığı gibi sessiz beklemede kaldı.

### 13.10.3 Katman 3 — Pattern Coverage Genişletme

İlk eval'de yanlış sabit tool'a giden 9 sorunun gerçek tool ihtiyacı analiz edildi.
`patron.intent.service.CUSTOM_QUERY_PATTERNS` 12 → 19 desen genişletildi. Eklenen
desen kategorileri:

| # | Kategori | Hedef Form |
|---|---|---|
| 1 | Named entity + finansal terim | "Trendyol siparişleri toplam tutar" |
| 2 | Sayım soruları | "kaç müşteri / kaç tane / kaç adet" |
| 3 | Detay-ranking | "en yüksek N X ... hangi/kim/nedir/ait" |
| 4 | Kırılım dimensiyonları | "hangi gün/saat/şehir/kategori" |
| 5 | Multi-entity ürün | "X ve Y stoğu/değeri/satışı" |
| 6 | Cross-domain | "en çok satan ürünün üretim/maliyet" |
| 7 | Pivot trend | "ay ay ... ortalama/değişim" |

**Türkçe-spesifik teknik bulgu**: Türkçe son ekler (stoklar+ı+nın, değer+i, satış+ı)
trailing `\b` regex anchor'unu kırar. Pattern'i kök kelime ile sonlandırmak
("stoklar", "değer") `\b` ekleyerek yapmaktan daha doğru sonuç verir. Bu bulgu,
İngilizce için yazılmış regex tabanlı NLU kütüphanelerinin Türkçe morfolojisinde
neden yetersiz kaldığına dair somut bir mikro-örnektir.

**Test sonuçları:**

- Problematik 9 soru: **9/9 custom_query'ye yönlendi** (önce 0/9)
- Regression test (14 standart soru — chitchat / sales / stock / accounting):
  **14/14 etkilenmedi**, hiçbir standart soru yanlışlıkla custom_query'ye düşmedi

### 13.10.4 Mimari Pozisyon ve Tez Katkısı

Bu üç katmanlı self-correction, LLM ekosistemindeki üç ayrı motif'i tool seviyesinde
birleştirir:

1. **Reflexion-tarzı retry** (Shinn et al., 2023) — başarısızlık trace'ini geri
   besleyerek modeli düzeltmeye iter
2. **Deterministik post-processing** (klasik compiler pipeline'ları) — model çıkışını
   bilinen şema kuralıyla rewrite eder
3. **Kural tabanlı intent filtering** (klasik NLU) — küçük modelin tool seçim
   zayıflığını kompanse eder

Frontier model (GPT-4, Claude Opus) ile bu katmanların hiçbiri zorunlu değildir;
büyük model ilk denemede doğru SQL ve doğru tool'u seçer. Tezdeki katkı, **küçük
yerel LLM koşulu altında** bu üç katmanın bir araya getirilmesinin ölçülebilir bir
başarı artışı sağladığını ve halüsinasyon riskini azalttığını gösterir.

**Ablation hipotezi (full eval ile doğrulanacak):**

| Konfigürasyon | Tahmin |
|---|---|
| Baseline (single-shot, 12 pattern) | %21 SQL başarı |
| + Retry Loop | %35 SQL başarı |
| + JSONB Post-Processor + Güçlü Prompt | %55 SQL başarı |
| + Pattern Coverage (19 desen) | %65 SQL başarı + routing %44 → %80 |

Bu sayılar 100 soruluk full eval ile §12'de raporlanacaktır.

### 13.10.5 Full Eval Sonuçları ve Ölçüm Metodoloji Bulgusu

100-soruluk altın küme üzerinde agent modunda yapılan tam değerlendirme (2026-05-13)
iki bulgu üretti:

**Sayısal sonuçlar:**

| Metrik | Değer | Not |
|---|---|---|
| Cevap üretme | 100/100 | `limit_time_real=600` ayarı sonrası |
| Chitchat doğru yönetim | 12/12 | Selam, teşekkür, fıkra vs. tool çağırmadan |
| Tool seçim doğruluğu (naif ölçüm) | 44/82 (%53.7) | Aşağıda açıklanan kontaminasyon nedeniyle yanıltıcı |
| Latency p50 / p95 | 34s / 95s | qwen2.5:7b agent ReAct |

**Bulgu 1 — Sistem stabilite tıkanıklığı:** İlk eval koşumunda 33/100 başarısız
göründü; root cause `odoo.conf`'da `limit_time_real` ayarının olmaması, default
120s timeout'un LLM çağrılarını (sıklıkla 130-200s) ortada kesmesiydi. Bu, ölçüm
yapabilmek için **mühendislik tabanını sağlam tutmanın** ön koşul olduğuna dair
somut bir örnek; tez katkısının "üretim seviyesinde güvenli" iddiasının altyapı
boyutu.

**Bulgu 2 — Eval Methodology Pitfall (Conversation Memory Contamination):**
Tool seçim doğruluğunda yanlış görünen 38 sorunun **tamamında `tool_calls=[]`**
oldu — yani agent hiç tool çağırmadı ama cevap üretti. Örnek incelemesi:

| Soru | tool_calls | Cevap içeriği |
|---|---|---|
| "Stoğu en çok olan 10 ürün" (Q34) | [] | "Polo Düğmesi 108.287, Yaka Etiketi 49.873..." (gerçek rakamlar) |
| "Stok kritik seviyede" (Q36) | [] | "Dikiş İpliği 6.119, Penye Kumaş 4.777" (gerçek) |
| "Ödenmemiş eski faturalar" (Q50) | [] | "Hepsiburada SFAT/2026/00149 52.257 TL..." (gerçek fatura no) |

Aynı soru izole bir session_token ile tekrar çalıştırıldığında (`isolated`
moduyla), agent `get_stock_levels` tool'unu doğru biçimde çağırdı. Sonuç:
`run_eval.py` tüm 100 soruyu **tek bir conversation** içinde çalıştırdığı için
agent, önceki soruların tool sonuçlarını mesaj geçmişinden okuyup yeniden tool
çağırmadan cevap üretiyor.

Bu, naif "tool selection accuracy" metriğinin **context-aware agent'larda
yanıltıcı** olduğunu gösterir. Doğru ölçüm iki kuralı gerektirir:

1. **Soru izolasyonu** — her soru için fresh `session_token` (literatürde
   "stateless eval"). `run_eval.py --isolated` flag'i bunu sağlar.
2. **Cevap kalitesi metriği** — tool seçim değil, cevabın doğru veri içerip
   içermediği. Klasik QA evaluation (BLEU, exact match) yerine **structured
   field extraction matching** uygun.

Bu bulgu sadece bir test artefaktı değil; **konuşma odaklı bir asistanı klasik
QA benchmark'la ölçmenin teorik sınırına** dair somut bir gözlemdir. Literatürde
HELM, MMLU gibi stateless benchmark'lar çoklu-tur agent davranışını yakalamada
yetersizdir; tezdeki PATRON! deneyi bu boşluğu illüstre eder.

### 13.10.6 Sınırlılıklar

1. **JSONB post-processor sadece 2 tabloyu (product_template, product_category) ve
   bilinen kolonları (name, complete_name) kapsıyor**. Yeni JSONB alanı eklenirse
   `JSONB_STRING_COLUMNS` sabiti elle güncellenmelidir; otomatik şema introspection
   gelecek iş.
2. **Pattern listesi hâlâ statik**. Büyüdükçe çakışma (false-positive) riski artar;
   ileride embedding tabanlı semantic routing düşünülebilir.
3. **Retry sayısı sabit (3)**. Adaptive retry (LLM güven skoruna göre) denenmedi.
4. **Türkçe ek varyasyonları regex ile yakalanıyor**; morfolojik analizör (Zemberek
   vb.) ile daha temiz olur ancak ek bağımlılık getirir.

