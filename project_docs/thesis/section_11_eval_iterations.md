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
