# §12 — Hibrit Mimari: Önceden Tanımlı Tool'lar + Emergent Text-to-SQL

## 12.1 Motivasyon

PATRON!'un 38 sabit araç yaklaşımı eval setinde %87 iyi yanıt oranı sağladı (§11.5).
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

## 12.2 Mimari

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

## 12.3 Güvenlik Modeli — 5 Katmanlı Savunma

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

## 12.4 LLM Prompt Stratejisi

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

## 12.5 Hata Yönetimi ve Şeffaflık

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

## 12.6 Ölçülen Davranış

Üç ad-hoc test sorusu doğrudan tool dispatch ile çalıştırıldı:

| Soru | Sonuç |
|---|---|
| "Mart 2026'da 1000 TL üzerinde sipariş veren ödememiş bayiler" | Doğru tablolar (account_move + res_partner), ödenmemiş filtresi (`amount_residual > 0`), 2026 tarih aralığı. 0 satır (gerçekçi: o ayda 1000 TL üstü ödenmemiş yok) |
| "Şubat ve Mart Basic T-Shirt adedini ay ay" | LLM `'2026-02-29'` (artık yıl değil) yazdı; PostgreSQL hata döndü; tool hatayı şeffaf rapor etti, uydurma yapmadı |
| "En çok satan 3 ürünün son 60 gündeki ciro değişimi" | Window function (`LAG OVER`) ile başarılı. 3 satır, gerçek değerler: Basic T-Shirt 1.558.386 TL, Polo Yaka 450.588 TL, Oversize 78.000 TL |

## 12.7 Tartışma — Hangi Sorularda Hangi Yaklaşım?

Tezde önerdiğimiz hibrit kararın tabuları:

| Soru tipi | Önerilen yol | Sebep |
|---|---|---|
| Standart KPI ("bu ay satışlar") | Sabit tool (`get_sales_summary`) | Hızlı, deterministik, prompt-tabanlı tool seçimi yetiyor |
| Ad-hoc filtre ("X ay X TL üzeri ödememiş") | `query_database` | Tool yazmadan kapsam genişler |
| Türetilmiş hesap ("kaç X üretebiliriz") | İlk önce sabit tool, yoksa SQL | Hesap mantığı sık tekrar ediliyorsa tool, nadir ise SQL |
| Ham veri export ("Excel'e aktar") | `export_to_excel/pdf` | SQL gerekmez, render iş mantığı |

## 12.8 Ölçüm — Ad-Hoc Eval Seti (golden_adhoc.csv)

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

## 12.9 Sınırlılıklar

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

## 12.9 Tezde Mimari Pozisyon

`query_database` eklenmesiyle PATRON! literatürdeki üç ana yaklaşımın
**bilinçli bir hibridini** sunuyor:

- **Sabit tool / function-calling** (OpenAI Function Calling, Anthropic tools) —
  deterministik, güvenli, kapsam dar
- **Text-to-SQL** (Vanna, sqlcoder, DIN-SQL) — kapsam geniş, güvenlik & kalite zor
- **RAG** (LangChain SQLDatabaseChain) — yarı esnek, canlı veride güncel kalmak zor

PATRON'un katkısı: küçük yerel LLM ortamında **kısıtlı tool listesi + son çare SQL**
yaklaşımının üretim seviyesinde güvenli ve ölçülebilir olduğunu gösterir.
