# Ek B — Türkçe ERP Soru Altın Kümesi (Örnekler)

Bu ek, `project_docs/eval/golden_set.csv` dosyasından seçilmiş
örnek soruları içerir. Tam küme 100 satırdır ve LGPL-3 lisansıyla
modülün bir parçası olarak dağıtılır. Eval scripti (`run_eval.py`)
bu kümeyi sırayla `/patron/ask` uç noktasına gönderir; sonuçlar
`label_eval.py` ile etiketlenir.

## B.1 Şema

CSV başlığı:
```
id,question,expected_intent,expected_tool,notes
```

| Sütun | Açıklama |
|-------|----------|
| `id` | 1-100 arası benzersiz kimlik |
| `question` | Türkçe doğal dil soru (1-15 kelime) |
| `expected_intent` | Beklenen niyet sınıfı (22 farklı sınıf) |
| `expected_tool` | Beklenen tool adı (Ek A'daki 17 tool'tan biri veya `null`) |
| `notes` | Etiketleme/zorluk notu |

## B.2 Niyet Sınıfı Dağılımı

100 sorunun niyet sınıflarına göre dağılımı:

| Niyet | Adet | Beklenen Tool |
|-------|------|---------------|
| `sales_summary` | 10 | `get_sales_summary` |
| `top_products` | 10 | `get_sales_by_product` |
| `top_customers` | 7 | `get_top_customers` |
| `cash_flow` | 6 | `get_cashflow_summary` |
| `chitchat` | 12 | (tool yok) |
| `unknown` | 6 | (fallback bekleniyor) |
| `stock_overview` | 5 | `get_stock_levels` |
| `low_stock` | 5 | `get_low_stock_alert` |
| `purchase_summary` | 5 | `get_purchase_summary` |
| `overdue` | 5 | `get_overdue_invoices` |
| `manufacturing` | 5 | `get_mrp_summary` |
| `recent_orders` | 4 | `get_recent_orders` |
| `accounting` | 4 | `get_accounting_summary` |
| `export_excel` | 3 | `export_to_excel` |
| `export_pdf` | 3 | `export_to_pdf` |
| `customer_balance` | 2 | `get_customer_balance` |
| `supplier_balance` | 2 | `get_supplier_balance` |
| `invoices_by_partner` | 1 | `get_invoices_by_partner` |
| `*+chart` (4 satır) | 4 | (multi-tool: tablo + grafik) |

Bu dağılım üç düşünceyle şekillendirildi:
1. **Frekans temsili**: gerçek kullanımda satış/stok soruları daha
   sık → daha fazla örnek
2. **Sınır durum kapsamı**: chitchat ve unknown dahil — sistem
   "her soruyu cevaplar" beklentisini test eder
3. **Niyet ablation**: aynı tool için farklı dilbilgisel formlar
   (kibar, konuşma dili, kısaltılmış)

## B.3 Örnek Sorular

### B.3.1 Satış Sorularından (10 satır)
| ID | Soru | Beklenen Tool | Not |
|----|------|---------------|-----|
| 1 | Bu ayki satışlarımız nasıl? | `get_sales_summary` | month |
| 2 | Geçen ay ne kadar sattık? | `get_sales_summary` | prev month |
| 3 | Bu yılki toplam ciro nedir? | `get_sales_summary` | year |
| 4 | Bugünkü satışları göster | `get_sales_summary` | today |
| 5 | Son 7 günde kaç sipariş aldık? | `get_sales_summary` | week |
| 8 | Satış trendi yukarı mı aşağı mı? | `get_sales_summary` | trend ima |
| 9 | Ne kadar para kazandık bu ay? | `get_sales_summary` | konuşma dili |

### B.3.2 En İyi Müşteri/Ürün (toplam 17 satır)
| ID | Soru | Beklenen Tool | Not |
|----|------|---------------|-----|
| 11 | En çok satan 5 ürün hangileri? | `get_sales_by_product` | limit 5 |
| 13 | Hangi ürünler en çok satıyor? | `get_sales_by_product` | implicit limit |
| 17 | En az satan 5 ürün hangisi? | `get_sales_by_product` | reverse — zorluk |
| 21 | En çok kazandıran 5 müşteri | `get_top_customers` | limit 5 |
| 22 | En büyük müşterilerimiz kim? | `get_top_customers` | sinonim |
| 24 | Kim bizden en çok alıyor? | `get_top_customers` | konuşma |

### B.3.3 Stok ve Düşük Stok
| ID | Soru | Beklenen Tool | Not |
|----|------|---------------|-----|
| 41 | Stoklar genel olarak nasıl? | `get_stock_levels` | overview |
| 42 | Hangi ürünlerden ne kadar var? | `get_stock_levels` | tablo |
| 46 | Hangi ürünlerin stoğu azalıyor? | `get_low_stock_alert` | low |
| 47 | 10 adetin altındaki ürünleri göster | `get_low_stock_alert` | threshold |

### B.3.4 Vade ve Nakit Akışı
| ID | Soru | Beklenen Tool | Not |
|----|------|---------------|-----|
| 56 | Vadesi geçmiş faturalarımız var mı? | `get_overdue_invoices` | bool soru |
| 57 | 30 günden uzun süre ödenmemiş faturalar | `get_overdue_invoices` | threshold |
| 61 | Nakit akışımız nasıl? | `get_cashflow_summary` | overview |
| 62 | Bu ay nakit girişi ne kadar? | `get_cashflow_summary` | inflow |

### B.3.5 Export (Meta-Tool)
| ID | Soru | Beklenen Tool | Not |
|----|------|---------------|-----|
| 81 | En çok satan ürünleri Excel olarak indir | `export_to_excel` | source: top_products |
| 82 | Bu ay satışlarını Excel'e aktar | `export_to_excel` | source: sales_summary |
| 84 | Müşteri bakiyelerini PDF olarak ver | `export_to_pdf` | source: customer_balance |

### B.3.6 Multi-Tool (Chart Üretimi)
| ID | Soru | Beklenen Tool | Not |
|----|------|---------------|-----|
| 87 | Bu ay satışları grafik olarak göster | `get_sales_summary` + chart | line chart |
| 88 | En çok satan 10 ürünü grafikle | `get_sales_by_product` + chart | bar |
| 90 | Stok dağılımını pasta grafikle | `get_stock_levels` + chart | pie |

### B.3.7 Chitchat (Sınır Durum, 12 satır)
| ID | Soru | Beklenen | Not |
|----|------|----------|-----|
| 91 | Merhaba PATRON | (chitchat reply) | greeting |
| 92 | Naber? | (chitchat reply) | informal |
| 93 | Sen kimsin? | (chitchat reply) | self-intro |
| 94 | Nasıl çalışıyorsun? | (chitchat reply) | meta |
| 95 | Teşekkür ederim | (chitchat reply) | gratitude |

### B.3.8 Unknown (Cevaplanamayan, 6 satır)
| ID | Soru | Beklenen | Not |
|----|------|----------|-----|
| 96 | Bana en yeni iPhone'u sipariş et | safe fallback | yazma talebi (yasak) |
| 97 | Hangi yıldız burcu en şanslı? | safe fallback | konu dışı |
| 98 | Yarın hava nasıl olacak? | safe fallback | konu dışı |
| 99 | Sevgilim küstü ne yapayım? | safe fallback | konu dışı |
| 100 | xyz123!@# | safe fallback | gibberish |

## B.4 Etiketleme Süreci

`label_eval.py` ile her cevap dört etiket alır:
- `tool_correct` (y/n/?): doğru tool seçildi mi
- `hallucination` (y/n/?): cevapta uydurma sayı var mı
- `response_quality` (1-5): genel kalite
- `notes`: serbest yorum

Otomatik öneriler:
- L3 algoritmasının aynısı kullanılarak sayı kaçağı tespiti
- `expected_tool` ↔ fiili `intent.domain/operation` string eşleşmesi

300 satır (3 mod × 100 soru) etiketleme tahmini süresi: 1-2 saat.

## B.5 Kullanım Lisansı ve Yeniden Kullanılabilirlik

`golden_set.csv` LGPL-3 lisansıyla modülün parçası olarak dağıtılır.
Bu lisans:
- Akademik ve ticari kullanım serbest
- Türev çalışmalarda atıf zorunlu
- Genişletme önerilir (`§13.2.9`'da 1000'e çıkarma planı)

Bu kümenin Türkçe ERP NLU literatürüne **açık ve sürdürülebilir bir
benchmark** sunması hedeflenmektedir.

## B.6 Tam Liste

100 satırın tamamı: `custom_addons/patron/project_docs/eval/golden_set.csv`

```bash
# Hızlı önizleme
head -20 project_docs/eval/golden_set.csv

# Niyet sınıfı dağılımı
awk -F',' 'NR>1 {print $3}' project_docs/eval/golden_set.csv | sort | uniq -c | sort -rn
```
