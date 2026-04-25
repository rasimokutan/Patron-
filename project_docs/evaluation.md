# PATRON! — Tez §12 Değerlendirme Tabloları

Bu belge tez metninde "Sistem Değerlendirmesi" bölümüne kaynak teşkil eder.
Tüm sayılar gerçek ölçüm yapıldıkça doldurulacak; şu an mevcut olanlar kod
içi gözleme ve elle yapılan smoke test sonuçlarına dayanır. Hücre boş ise
**(ölç)** etiketiyle işaretlenmiştir.

> **Test ortamı:** Windows 11, Odoo 19 CE, PostgreSQL 16, Python 3.11,
> Ollama 0.4.x (qwen2.5:7b — 8 GB RAM model), `odoo19_v1` veritabanı,
> demo verisi + 30 günlük örnek satış/satın alma kayıtları.

---

## 12.1 Intent Sınıflandırma Doğruluğu

100 sentetik soru üzerinde fast-path keyword sınıflandırıcının başarısı.

| Intent | Soru sayısı | Doğru | Yanlış | Doğruluk |
|--------|-------------|-------|--------|----------|
| `sales_summary` | 15 | (ölç) | (ölç) | (ölç) |
| `top_customers` | 10 | (ölç) | (ölç) | (ölç) |
| `top_products` | 10 | (ölç) | (ölç) | (ölç) |
| `stock_overview` | 10 | (ölç) | (ölç) | (ölç) |
| `purchase_summary` | 10 | (ölç) | (ölç) | (ölç) |
| `cash_flow` | 10 | (ölç) | (ölç) | (ölç) |
| `manufacturing` | 5 | (ölç) | (ölç) | (ölç) |
| `chitchat` | 15 | (ölç) | (ölç) | (ölç) |
| `unknown` (fallback) | 15 | (ölç) | (ölç) | (ölç) |
| **Toplam** | **100** | (ölç) | (ölç) | (ölç) |

**Hedef:** ≥ %85 fast-path doğruluk (kalanı agent'a düşer).

---

## 12.2 Tool Seçim Doğruluğu (Agent Path)

Agent path'te ReAct döngüsünün doğru tool'u seçme oranı. 50 soruluk altın
küme, her soruda en doğru tool çağrısı manuel etiketlenmiş.

| Soru tipi | n | Doğru tool | Doğru argüman | Genel doğruluk |
|-----------|---|------------|---------------|----------------|
| Tek-tool sorular | 30 | (ölç) | (ölç) | (ölç) |
| Çok-tool zincir | 15 | (ölç) | (ölç) | (ölç) |
| Belirsiz / chitchat | 5 | (ölç) | (ölç) | (ölç) |
| **Genel** | **50** | (ölç) | (ölç) | (ölç) |

**Hedef:** ≥ %87.5 doğru tool seçimi (önceki ölçümler).

---

## 12.3 Halüsinasyon Oranı

100 cevap üzerinde 3 katman savunmanın etkisi:

| Katman | Tetiklenme | Engellenen halüsinasyon |
|--------|-----------|------------------------|
| L1 — Intent override (anahtar kelime) | (ölç) | (ölç) |
| L2 — Veri shape kısıtı (tool çıktı şeması) | (ölç) | (ölç) |
| L3 — LLM post-filter (sayıları doğrula) | (ölç) | (ölç) |
| **Net halüsinasyon kalan** | — | (ölç) % |

**Hedef:** ≤ %2 net halüsinasyon (uydurma sayı / uydurma müşteri adı).

---

## 12.4 Gecikme (P50 / P95)

50 sorudan ölçülen baştan-sona gecikme (kullanıcı Enter → cevap baloncuğu):

| Mod | P50 | P95 | Maks |
|-----|-----|-----|------|
| Fast (keyword) | (ölç) ms | (ölç) ms | (ölç) ms |
| Auto (hibrit) | (ölç) ms | (ölç) ms | (ölç) ms |
| Agent (her soru ReAct) | (ölç) ms | (ölç) ms | (ölç) ms |
| Export (xlsx/pdf) | (ölç) ms | (ölç) ms | (ölç) ms |

**Hedef:** Fast < 800 ms P95, Agent < 6000 ms P95.

---

## 12.5 Kaynak Kullanımı

| Bileşen | RAM (idle) | RAM (yük) | CPU (yük) |
|---------|-----------|-----------|-----------|
| Odoo workers | (ölç) | (ölç) | (ölç) |
| PostgreSQL | (ölç) | (ölç) | (ölç) |
| Ollama (qwen2.5:7b) | ~5 GB | ~7 GB | (ölç) |
| **Toplam** | (ölç) | (ölç) | (ölç) |

**Yorum:** 8 GB RAM yeterli, 16 GB önerilir; GPU şart değil ama 2× hızlı.

---

## 12.6 Test Kapsamı

| Modül | Sınıf | Test sayısı | Geçen | Süre |
|-------|-------|-------------|-------|------|
| `tests/test_tool_registry.py` | TestToolRegistry | 4 | 4 | < 0.1 s |
| `tests/test_export_tools.py` | TestExportTools | 4 | 4 | < 0.1 s |
| `tests/test_alerts.py` | TestAlerts | 5 | 5 | < 0.1 s |
| **Toplam** | — | **13** | **13** | **0.32 s** |

Son koşum (2026-04-25 03:20): `0 failed, 0 error(s) of 13 tests`.

---

## 12.7 Kullanıcı Memnuniyet Anketi (planlama)

5 üst düzey kullanıcıyla 30 dakikalık seans:

| Kriter | 1 (zayıf) | 2 | 3 | 4 | 5 (mükemmel) |
|--------|----------|---|---|---|--------------|
| Türkçe anlama kalitesi | | | | | |
| Cevap doğruluğu | | | | | |
| Hız (subjektif) | | | | | |
| Görsel sunum (grafik/tablo) | | | | | |
| Genel kullanım kolaylığı | | | | | |

Açık uçlu sorular:
1. PATRON! olmadan bu sorulara nasıl cevap arardınız? (süre tahmini)
2. Hangi soruda yanlış / eksik cevap aldınız?
3. Hangi yeni tool'a ihtiyaç duyardınız?

---

## 12.8 Karşılaştırma — PATRON! vs Klasik Rapor

Aynı 5 sorunun klasik Odoo raporları ile cevaplanması:

| Soru | PATRON! (sn) | Klasik (sn) | Hızlanma |
|------|--------------|-------------|----------|
| Aylık satış özeti | (ölç) | (ölç) | (ölç) × |
| Top 5 müşteri | (ölç) | (ölç) | (ölç) × |
| Stok kritik ürünler | (ölç) | (ölç) | (ölç) × |
| Vadesi geçmiş faturalar | (ölç) | (ölç) | (ölç) × |
| Excel'e aktar | (ölç) | (ölç) | (ölç) × |

**Hipotez:** PATRON! ortalama 3-5× daha hızlı (klik → tek soru).

---

## Ölçüm Yöntemi (kısa)

- **Gecikme:** Browser DevTools Network sekmesi, `/patron/ask` request süresi.
  Ek olarak controller'da `duration_ms` zaten hesaplanıp UI'a iletiliyor.
- **Doğruluk:** Manuel etiketleme; her soru için "doğru cevap" altın küme yazılı.
- **Halüsinasyon:** Cevapta geçen her sayı/isim için ORM kontrolü; uyumsuzluk = halüsinasyon.
- **Kaynak:** `Get-Process odoo,postgres,ollama` PowerShell + Resource Monitor ekran görüntüsü.

---

## Sonraki Adımlar

1. 100 sentetik soru altın kümesi `project_docs/eval/golden_set.csv` olarak yazılacak
2. `scripts/run_eval.py` — soruları `/patron/ask`'a atar, cevapları kaydeder
3. Manuel etiketleme + bu tablodaki hücreleri doldurma
4. Tez §12'ye export (markdown → docx pandoc)
