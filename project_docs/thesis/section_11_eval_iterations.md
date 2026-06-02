# §11 — Eval & İteratif İyileştirmeler

## 11.1 Eval Çerçevesi

PATRON! sisteminin tezde rapor edilen kalite ölçümleri 100 soruluk **golden_set.csv** üzerinde alınmıştır
(custom_addons/patron/project_docs/eval/golden_set.csv). Her soruda altın etiketler:

- `expected_intent` — beklenen üst-düzey niyet (ör. `sales_summary`)
- `expected_tool` — beklenen tool adı (ör. `get_sales_summary`)
- `notes` — zaman/varlık ipuçları

Otomatik koşum aracı: `scripts/run_eval.py`. Çıktı JSONL formatındadır; her satır
soru + sistemin döndürdüğü tam zarfı (intent, tool_calls, text, chart, table, latency) içerir.
Otomatik analiz: `scripts/analyze_eval.py` ve `scripts/label_eval.py --auto-tool`.

## 11.2 İlk Ölçüm (Baseline) — Şubat-Mayıs 2026 Tekstil Verisi

İlk eval (textile_run.jsonl) sistemde dört ciddi sorunu açığa çıkardı:

| Metrik | Baseline |
|---|---:|
| Intent algılandı | 44 / 100 |
| Chitchat olarak yanlış sınıflanmış ERP sorusu | 44 / 100 |
| Doğru tool çağrısı | 10 / 100 |
| Yanlış tool çağrısı | 31 / 100 |
| Halüsinasyon sinyali (uydurma rakam/projeksiyon) | 7 / 100 |
| İyi yanıt (>50 char + halü yok) | 70 / 100 |

Saha gözlemleri:

- **"Bu ayki satışlar?"** → tool çağrılmadan "5.2 milyon TL %370 artış, gelecek 3 ay tahmini..." (tamamen uydurma)
- **"En çok satan 5 ürün"** → `chitchat/HIGH` (ERP sorusu olarak tespit edilemedi)
- **"Stoğu en çok olan 10 ürün"** → `chitchat/HIGH`

## 11.3 Kök Neden Analizi

Hipotez doğrulamak için intent servisi izole edilerek doğrudan çağrıldı. Üç bug tespit edildi:

1. **CHITCHAT_KEYWORDS yanlış-pozitifi**: 2-harfli kelimeler (`ok`, `var`, `yok`) substring eşleşmesi
   ile "çok", "stok", "var olan" gibi ERP kelimelerinin içine kayıyordu. `_is_chitchat()` bu
   yüzden ERP sorularını sohbet olarak işaretliyordu.
2. **Türkçe çekim eksikliği**: DOMAIN_KEYWORDS'te `satış/satis` vardı ama `satan/satıyor/sattık`
   yoktu. Aynı şekilde `stok/stoğu/stokta` çekimleri eksikti — Türkçe'nin agglutinatif yapısı
   substring matching'i kırıyor.
3. **Agent halüsinasyonu**: Ham SYSTEM_PROMPT veri sadakati direktifi yumuşaktı; küçük model
   (qwen2.5:7b) tool çağırmadan rakam üretebiliyordu.

## 11.4 İterasyon Adımları

### Aksiyon A — Intent service düzeltmesi
- DOMAIN_KEYWORDS Türkçe çekimlerle genişletildi (sales: satan/satıyor/sattık,
  stock: stoğu/stokta, accounting: ödedi/borcu, mrp: üretildi/üretiyor)
- `_is_chitchat()` kısa kelimeler (≤4 char) için **word-boundary** regex'e geçirildi
- Yeni `export` domain'i (excel/pdf/csv/indir/aktar)

### Aksiyon B — Halüsinasyon kilidi + observability
- SYSTEM_PROMPT'a "MUTLAK YASAKLAR" bloğu (sonra B' iterasyonunda yumuşatıldı)
- Agent path response'una `intent` alanı eklendi (eval/log artık tool zincirini görebiliyor)

### Aksiyon C — Intent → Tool ipucu
- `INTENT_TOOL_HINTS` sözlüğü: 18 (domain, operation) çifti → önerilen tool eşlemesi
- `_build_messages()` system content'ine "ÖNERILEN tool: X" enjekte ediyor

### Aksiyon D — Tool listesini intent'e göre filtrele
- `tool_registry.get_schemas_for_intent(intent)` eklendi
- Agent artık `get_all_schemas()` yerine domain'e ait tool alt-kümesini görüyor
- **Yanlış tool seçimi fiziksel olarak imkansız**

## 11.5 Öncesi/Sonrası Karşılaştırma

| Metrik | Baseline | A+B+C | **A+B+C+D** | Δ Toplam |
|---|---:|---:|---:|---:|
| Intent algılandı | 44 | 90 | **95** | **+51** |
| Chitchat yanlış sınıflama | 44 | 19 | **19** | **−25** |
| Doğru tool çağrısı | 10 | 10 | **36** | **+26** (3.6×) |
| Yanlış tool çağrısı | 31 | 38 | **5** | **−26** (6× azalma) |
| Halüsinasyon sinyali | 7 | 4 | **0** | **−7** (sıfırlandı) |
| Boş cevap | 17 | 36 | **5** | **−12** |
| İyi yanıt (>50ch + halu yok) | 70 | 52 | **87** | **+17** |

Aksiyon D'nin etkisi tek başına Aksiyon C'den (system prompt hint) çok daha büyük
oldu. Bu **gözlemlenmiş bir sınır şartıdır**: 7B parametre seviyesindeki modeller,
seçim kümesini daraltan fiziksel kısıtlamalara prompt-tabanlı yönergelerden daha
güvenilir biçimde uymaktadır.

## 11.6 Bağlam Takibi ve Türetilmiş Hesaplama Sorunları

Eval kapsayıcı olsa da iki manuel testte iki ek sorun gözlendi:

### Sorun 1 — Bağlam (context) bozukluğu
Aynı oturumda "hammadde stokları" sorgusu sonrası "nasılsın iyi misin?"
sorusu sorulduğunda agent geçmiş tool çıktısını tekrar üreterek aynı grafiği
geri döndürüyordu. Sebep: `use_agent=true|auto` modlarında **chitchat ön-kontrolü
yapılmıyor**, agent history'deki tool çıktısını aktif konu sanıyor.

**Düzeltme**: `controllers/patron_controller.ask()` her modda chitchat detect ile
başlıyor; chitchat ise fast path'e zorluyor.

### Sorun 2 — Türetilmiş hesap eksikliği
"Elimizdeki hammaddeyle kaç adet Basic T-Shirt üretebiliriz?" sorusu için tool yoktu.
Sistem "Yanıt üretilemedi" döndürüyordu.

**Düzeltme**: `get_production_capacity` tool'u eklendi. BOM bileşenleri için
`min(stock / qty_per_unit)` hesabı yapıyor, dar boğaz bileşeni de raporluyor.

Doğrulama testi:
```
Soru: Elimizdeki hammaddeyle kaç adet basic t-shirt üretebiliriz?
Yanıt: Elimizdeki hammaddeyle en fazla 3,980 adet Basic T-Shirt üretebilirsiniz.
       Dar boğaz bileşen ise Penye Kumaş (Ham Madde)'dur.
```

## 11.7 Tartışma — Mimari Kararlarla Doğrulanan Hipotezler

1. **Küçük yerel model + zengin tool katmanı** çalışan bir mimari, ancak **prompt
   tabanlı tool yönlendirmesi yetersiz**; tool listesini intent'e göre fiziksel
   olarak filtrelemek zorunluluk.
2. **Türkçe NLU'da agglutinatif morfoloji** her ERP soru tipi için en az 4-6 çekim
   varyantı gerektiriyor; basit substring matching yetmiyor.
3. **Halüsinasyon sıfırlanabilir**: doğru tool listesi + tutarlı SYSTEM_PROMPT +
   intent observability kombinasyonu ile 7 → 0 (eval ölçeğinde).
4. **Agent path için chitchat bypass kritik**: history-aware agent, sosyal sorularda
   geçmiş tool çıktısını yeni soruya cevap olarak yorumlama eğiliminde.

## 11.7b Baseline Sonrası İterasyon Yayı (v490 → v560)

Aksiyon A–D ile elde edilen kazanım kalıcı oldu; ancak gerçek diyaloglarda
(`patron.conversation` kayıtları üzerinden) ortaya çıkan iki yeni kusur sınıfı
ardışık sürümlerde kapatıldı. Bu alt-bölüm, tezin "iteratif iyileştirme"
anlatısını baseline'dan teslim sürümüne bağlayan zinciri özetler.

### 11.7b.1 Anti-halüsinasyon guard yayı

| Sürüm | Eklenen savunma | Yakaladığı kalıp |
|---|---|---|
| v490 | `is_certain_erp_question` (keyword + yüksek güven + tool yoksa → fallback); text ↔ tool-data tutarlılık | "kaydedilmedi" tipi uydurma + veri yokken metin üretme |
| v500 | dict-period çökme + tool-mazeret + chitchat yanlış-sınıf düzeltmesi | mode=agent eval'de 17 halü → 0 |
| v530 | `excuse_phrases` ("-mak gerek" varyantları) + önceki tool verisinden fallback özet | "şunu yapmak gerekir" mazeret cümleleri |
| v540 | tüm-tool-başarısız audit + 4+ basamaklı sayı dizisi (placeholder) tespiti | uydurma rakam/ID placeholder'ları |

v540 doğrulama eval'i (100 soru): **0 çalışma hatası, halüsinasyon sinyali
29 → 14 (−%52), P95 −%37**. Manuel incelemede kalan gerçek halü ≈ 5 — hepsi
"tool `status=error` + LLM mazeret" 4. kalıbına ait (gelecek iş olarak işaretlendi).

### 11.7b.2 Deterministik keyword-pin routing (v541 → v560)

Aksiyon D intent-bazlı tool filtreleme sağladı; ancak 7B model **doğru domain
içinde bile yanlış tool**'u seçebiliyordu (ör. "Basic T-Shirt kârımız" →
`get_sales_forecast`). Çözüm, intent katmanının üstüne **deterministik bir
keyword-pin katmanı** eklemek oldu (§8.11):

- **v541** — sıralı keyword-pin + `_AUTHORITATIVE_PINS` enjeksiyonu (intent listeyi
  `query_database`'e indirse bile registry'den dedicated tool şemasını zorla çeker)
  + `forced_tool` direktifi (modele "SADECE bu tool'u çağır") + auto-execute güvenlik
  ağı. 4 tool grubunda: low-stock 8/8, müşteri/tedarikçi bakiye 11/11, cashflow 10/10.
- **v560** — pin motoru `any`-mode + yeni **`all`-mode (AND)** ile gürültüyü ayıkladı;
  `_DIGIT_STRIP_RE` ile araya rakam giren ifadeler ("satan **10** ürünü" → "satan ürünü")
  substring eşleşmesini geri kazandı; 5 yeni otoriter pin (`get_sales_by_product`,
  `get_accounting_summary`, `get_mrp_summary`, `get_production_pipeline` + low-stock/cashflow);
  "kâr" pini daraltıldı (generic SQL'e kaçıp ciro döndürme bug'ı giderildi).

Offline pin regresyon kümesi (`scripts/smoke_pin_v550_offline.py`): **29/29 doğru**;
canlı doğrulama 5/5. Bu, §11.5'teki gözlemi pekiştirir: **küçük modellerde
yönlendirme ne kadar deterministik (fiziksel kısıt) olursa, doğruluk o kadar
güvenilir** — prompt-tabanlı ipuçları tek başına yetersizdir.

### 11.7b.3 Gözlemlenebilirlik (v550 Debug Drawer)

İteratif hata ayıklamayı hızlandırmak için arayüze bir **🐛 Debug çekmecesi**
eklendi: `/patron/trace` endpoint'i, son turun `tool_calls` ve `tool_result`
zincirini yapısal olarak döndürür (`conversation_id`/`session_token` ile son N
tur çözülür). Bu, tezde rapor edilen halü/routing bulgularının çoğunun **canlı
diyalog üzerinden** teşhis edilmesini mümkün kıldı; eval JSONL'lerine ek olarak
oturum-içi kök-neden analizi sağladı.

## 11.7c Danışman Stres-Testi ve Hata Taksonomisi

### 11.7c.1 Yöntem ve Gerekçe

Sayısal golden-set eval'i (§11.2–11.5) intent ve tool-seçim doğruluğunu ölçmekte
güçlüdür; ancak her sorusu **tek-turlu** ve önceden etiketlidir. Sistemin
gerçek kullanımı ise **çok-turlu**, üst üste binen, bağlam taşıyan diyaloglardan
oluşur. Bu boşluğu kapatmak için tez danışmanı, sistemi serbest biçimde
**canlı olarak** test etmiş; iki çok-turlu oturum (her biri 14 soru-cevap turu,
`patron.conversation` #715 ve #716) üzerinden otomatik eval'in yakalayamadığı
bir dizi hata açığa çıkmıştır. Bu, **uzman nitel değerlendirmesinin** otomatik
nicel değerlendirmeyi tamamlayıcı rolünün somut bir örneğidir: çok-turlu bağlam
hataları yalnızca açık-uçlu, ardışık etkileşimde ortaya çıkar.

### 11.7c.2 Dört Hata Sınıfı (kanıt → kök neden → düzeltme)

| # | Hata sınıfı | Gözlem (kanıt) | Kök neden | Düzeltme (sürüm) |
|---|---|---|---|---|
| P0 | **Tarih/dönem çözücü** | "geçen ayın bilançosu" → bugünü (tek gün, −4.593 TL) döndürdü; "geçen hafta vs önceki ay" → %963 saçma delta | `_resolve_period` `prev_*` etiketlerini tanımıyor, sessizce "bu ay"a düşüyor | prev_week/month/quarter/year + yesterday + uyarı log (v19.0.5.7.0) |
| P1 | **Tool-öncesi uydurma** | "kasada nakit" → tool çalışmadan "750.000/450.000/300.000"; "mayıs bilançosu" → "[Son değeri girin]" şablonu | placeholder guard yalnızca 4+ basamağı yakalıyor, `[...]` şablonu kaçırıyor | `_content_looks_fabricated` (rakam + `[...]`), 3-yollu fallback (v19.0.5.8.0) |
| P2 | **Anlamsal eşleşme** | "kasamızda ne kadar nakit var" (BAKİYE) → nakit AKIŞI tool'una düşüp "0 TL" dedi | cashflow pin'indeki bare "kasa" keyword'ü bakiye sorularını yutuyor | yeni `get_cash_balance` tool'u + pin ayrımı (v19.0.5.9.0) |
| P3 | **Eko + tool-mazeret** | stok sorusuna compare_periods cevabı 3 kez aynen tekrar; "verilerinizi paylaşır mısınız" mazereti | yeni soru tool çağırmadan önceki cevabı tekrar ediyor; mazeret all-failed dalında yakalanmıyor | `_is_stale_echo` (difflib) + `_TOOL_EXCUSE_PHRASES` (v19.0.5.10.0) |

Her düzeltme, Odoo'ya bağımlı olmayan **saf-fonksiyon önce/sonra kanıt scriptleri**
ile doğrulanmıştır (`scripts/proof_resolve_period.py`, `proof_fabrication_guard.py`,
`proof_echo_excuse_guard.py`, `smoke_pin_v550_offline.py`). Örneğin düzeltilmiş
`prev_month` "geçen ay"ı artık 121 satış faturası (+5,33M TL) içeren gerçek
Mayıs penceresine çözer; eski hata tek faturaya (−4.593 TL) indirgiyordu.

### 11.7c.3 Tartışma

Bu oturum üç metodolojik dersi pekiştirir:

1. **Çok-turlu bağlam, ayrı bir hata yüzeyidir.** P3 (eko) ve P2 (anlamsal
   karışıklık) tek-turlu golden-set'te hiç görünmez; yalnızca ardışık,
   bağlam-taşıyan diyalogda doğar.
2. **Türev/zaman semantiği kırılgandır.** P0, küçük modelin değil; *deterministik
   altyapının* (dönem çözücü) bir kusuruydu — sayısal eval bunu maskelemişti
   çünkü golden-set "geçen ay" gibi tamamlanmış-dönem sorularını az içeriyordu.
3. **Savunma katmanları kalıba özeldir.** Her yeni halü kalıbı (placeholder
   rakam → `[...]` şablon → tool-mazeret) ayrı bir tespit kuralı gerektirdi;
   tek bir genel filtre yetmiyor (§9 ile tutarlı).

Uzman stres-testi, bu nedenle yalnızca bir hata-bulma aracı değil, sistemin
**olgunluk eğrisini** gösteren bir değerlendirme aşaması olarak tez katkıları
arasında raporlanır (§14).

## 11.8 Sınırlılıklar

- HTTP hatası (Odoo crash) eval sırasında 3-5 soruda sporadik gözlendi. Production
  worker konfigürasyonu (multi-process) ile çözülmeli.
- 100 soruluk golden set Türkçe'de, ancak çok dilli senaryolar henüz test edilmedi.
- Türetilmiş hesap için hâlâ tool-bazlı yaklaşım var; "ad-hoc emergent" sorular için
  text-to-SQL fallback değerlendiriliyor (gelecek iş).

## 11.9 Kullanılan Komutlar (Tekrar Üretilebilirlik)

```bash
# Eval çalıştır
venv/Scripts/python.exe -u custom_addons/patron/scripts/run_eval.py \
  --url http://localhost:8069 --db odoo19_v1 \
  --login rasim@tez.com --password Rasim190724. \
  --golden custom_addons/patron/project_docs/eval/golden_set.csv \
  --out custom_addons/patron/project_docs/eval/runs/textile_after_d.jsonl \
  --mode auto --sleep 1

# Otomatik analiz
venv/Scripts/python.exe -u scripts/analyze_eval.py <run_path.jsonl>
```
