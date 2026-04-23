# PATRON! — İlerleme Günlüğü (PROGRESS.md)

Bu dosya her seans sonu güncellenir. Amaç: seans başında nerede kaldığımızı tek
bakışta görmek, bir sonraki seansın ilk adımını belirlemek.

- **Proje:** PATRON! — Odoo 19 Community için yerel LLM tabanlı ERP asistanı
- **Tez öğrencisi:** Rasim Okutan
- **Başlangıç:** 2026-04-24
- **Hedef teslim:** 30 gün (2026-05-24)
- **Referans doküman:** `PATRON_Teknik_Rapor.docx`

---

## 🎯 Genel Haftalık Hedefler

| Hafta | Tarih Aralığı | Hedef | Sürüm |
|---|---|---|---|
| 1 | 2026-04-24 → 2026-04-30 | Temel: Ollama bağlantısı + ilk tool + chat döngüsü | v0.1 |
| 2 | 2026-05-01 → 2026-05-07 | 15+ tool + Chart.js görselleştirme | v0.2 |
| 3 | 2026-05-08 → 2026-05-14 | PDF/Excel export + proaktif uyarı sistemi | v0.3 |
| 4 | 2026-05-15 → 2026-05-24 | Test, UI cilası, dokümantasyon, tez bölümü | v1.0 |

---

## 📅 Seans Günlüğü

### Seans 1 — 2026-04-24 (Hafta 1, Gün 1)

**Yapılanlar:**
- ✅ Rapor (PATRON_Teknik_Rapor.docx) baştan sona okundu, Anlama Doğrulaması onaylandı
- ✅ Gap analizi tamamlandı — mevcut v19.0.1.3.1 modülü ile rapor hedefi arasındaki eksik/yanlış/fazla çıkarıldı
- ✅ Karar alındı: mevcut modül revize, dev Windows + prod doc Ubuntu, chitchat + anti-halüsinasyon korunur
- ✅ Git repo başlatıldı (`main` branch), `baseline-v19.0.1.3.1` tag'i atıldı
- ✅ `services/patron_data_service.py`'da 8 yerde `.sudo(False)` kaldırıldı (Kural 1 temizliği)
- ✅ Manifest versiyonu `19.0.1.3.1 → 19.0.2.0.0` yükseltildi (major feature hattı)
- ✅ PROGRESS.md oluşturuldu (bu dosya)
- ✅ Ollama healthcheck yapıldı:
  - Yüklü modeller: `qwen2.5:7b` (4.68 GB, Q4_K_M, 7.6B), `nomic-embed-text`, `llama3.2:3b`
  - Tool-calling API (`/api/chat` + `tools`) doğrulandı — "Bu ayın satış özeti" sorusu → `get_sales_summary(period="month")` doğru seçildi
  - Türkçe yanıt kalitesi makul: 32 token, 6.4 sn (ilk çağrı, model yükleme dahil)

**Commit'ler:**
- `chore: v19.0.1.3.1 baseline`
- `fix(security): tool katmanında sudo(False) kullanımını kaldır`
- `chore(manifest): versiyon 19.0.1.3.1 → 19.0.2.0.0`

**Sonraki Seansın İlk Adımı:**
1. Ollama healthcheck: `curl localhost:11434/api/tags` ile qwen2.5:7b yüklü mü doğrula
2. `patron.conversation` + `patron.message` modellerinin şema taslağını çıkar, onay al
3. `tools/` dizin iskeletini oluştur (`base_tool.py`, `tool_registry.py`)
4. İlk tool: `get_sales_summary` — mevcut `_fetch_sales` kodundan türetilir, JSON Schema ile

**Açık Sorular / Riskler:**
- `xlsxwriter` ve `matplotlib` Odoo'nun Python venv'inde yüklü mü? Hafta 3 başında teyit + pip install gerekebilir
- Fast path (keyword intent) + Agent path (tool-calling) ikili mimari kararı alındı — orchestrator bu ikisini nasıl yönetecek, Gün 3-4'te netleşecek

---

## 🧭 Hafta 1 Checklist (Definition of Done)

Rapor §10.1'den:

- [ ] Ollama servisi, sistem yeniden başladığında otomatik açılır
- [ ] Odoo'da "PATRON!" menüsü görünür (mevcut)
- [ ] Chat widget'ı sağ alt köşede açılır (mevcut — ama rapor konumuyla uyumu Gün 5'te)
- [ ] "Bu ayın satış özeti" sorusu tool-calling ile yanıtlanır
- [ ] Her konuşma veritabanına kaydedilir (mevcut; conversation+message refactor Gün 2)
- [ ] v0.1 git tag'i atılır

---

## 📐 Mimari Kararlar (alındığı gibi buraya yazılır)

### K1 — 2026-04-24: İkili yol mimarisi
**Karar:** Fast path (keyword intent dispatch, mevcut) + Agent path (LLM tool-calling) paralel.  
**Gerekçe:** Keyword yüksek güvenilirlikse hızlı; belirsizse orchestrator'a düşer. Tez katkısı (§14.2) için tool-calling gerekli, ama mevcut çalışan kodu atmaya gerek yok.

### K2 — 2026-04-24: Sudo istisnaları
**Karar:** `ir.config_parameter.sudo()` tek meşru istisna (sistem ayarı okuma). Tool/data katmanında hiçbir sudo yok.

### K3 — 2026-04-24: Git repo kökü
**Karar:** `custom_addons/patron/` — sadece modül kendi repo'su.  
**Gerekçe:** Odoo core zaten github'da, modülü ayrı paylaşmak/tez ekine eklemek kolay.

### K4 — 2026-04-24: `patron.query.log` kaderi
**Karar:** Yeni `patron.message` geldiğinde `patron.query.log` onun eşanlamlısı olacak; field map + migration ile dönüştürülecek. Veri kaybı yok.

---

## 🏷️ Sürüm / Tag Takibi

- `baseline-v19.0.1.3.1` — 2026-04-24, mevcut çalışan modülün ilk snapshot'ı
- `v0.1` — planlanıyor (Hafta 1 sonu)
- `v0.2` — planlanıyor (Hafta 2 sonu)
- `v0.3` — planlanıyor (Hafta 3 sonu)
- `v1.0` — planlanıyor (Hafta 4 sonu, teslim)
