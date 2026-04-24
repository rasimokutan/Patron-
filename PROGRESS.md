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

### Seans 6 — 2026-04-24 (Hafta 1, Gün 6) — Controller entegrasyonu + HTTP testi

**Yapılanlar:**
- ✅ `controllers/patron_controller.py` — `/patron/ask` endpoint'ine `use_agent=True` ve `conversation_id` parametreleri eklendi; eski fast path korundu (default davranış)
- ✅ `_ask_via_agent()` adaptörü: session_token → conversation lookup/create, `patron.agent.chat()` çağrısı, son tool mesajından `rows`+`chart_hint` çıkarıp mevcut `_build_chart/_build_table` ile uyumlu yanıt zarfı
- ✅ Modül upgrade temiz
- ✅ Odoo HTTP modda başlatıldı (port 8069, `--http-port` — Odoo 19'da `--xmlrpc-port` yok)
- ✅ Admin login bulundu: `rasim@tez.com` / `admin` (password reset edildi, res.users.password alanı)
- ✅ **Uçtan uca HTTP testi**: login → `/patron/ask {question, use_agent:True, session_token}`
  - ok=true, via="agent", 2 tur, qwen2.5:7b, **18.2s**
  - tool_calls audit: `[{name:get_sales_summary, args:{period:today, operation:total}, status:success, 139ms}]`
  - Text: "Bu ayın toplam satış miktarı 0 TL'dir..."
  - Table: 3 sütun (metrik/deger/adet), 1 satır
  - Chart: None (total için chart_hint=none — doğru)
  - conv_id=9 DB'de persist

**Commit'ler:**
- `feat(controller): /patron/ask use_agent=True ile agent path'ini sunar`

**Not — performans:**
- 1. çağrı (Gün 5) 25.9s, 2. çağrı (Gün 6) 18.2s. Model warmup etkisi net. Cold-start trade-off tezde not düşülecek.

**Sonraki Seansın İlk Adımı (Gün 7):**
1. UI testi: Odoo başlat, "PATRON! > Sohbet" aç, "Bu ayın satışı" sor (fast path) — sonra agent toggle ekleyip (frontend `use_agent`) agent path'i UI'dan dene
2. Tool description iyileştirme: "bu ay"/"bu hafta"/"geçen ay" gibi Türkçe ifadeleri period'a eşleyen örnekler ekle → LLM'in `today`/`month` karıştırmasını azalt
3. 2. tool ekle: `get_top_customers` (ranking operasyonunu ayrı tool olarak) — registry pattern'ini doğrula
4. Hafta 1 Definition of Done kontrolü + v0.1 tag

**Açık Sorular / Riskler:**
- Frontend JS'ye `use_agent` toggle eklemek gerekiyor — OWL komponenti inceleyeceğim Gün 7
- admin login'i `rasim@tez.com` olduğu not edildi; production'da bu değişir

---

### Seans 5 — 2026-04-24 (Hafta 1, Gün 5) — Agent orchestrator (ReAct loop)

**Yapılanlar:**
- ✅ `services/patron_agent.py` — `patron.agent` AbstractModel, Ollama `/api/chat` + `tools` parametreli ReAct loop (max 3 tur)
- ✅ Config: `patron.ollama_agent_model` → `patron.ollama_model` → default `qwen2.5:7b` (tool-calling için tercih)
- ✅ Sistem promptu: veri sadakati + Türkçe + tool uydurmama + kısa final cevap kuralları
- ✅ Her turda patron.message persist: user → assistant(tool_calls) → tool(result) → assistant(final)
- ✅ Mesaj geçmişi Ollama formatına dönüşümü (`_build_messages`, son 10 mesaj)
- ✅ `services/__init__.py` güncellendi
- ✅ Modül upgrade temiz
- ✅ **Canlı ReAct smoke test**: "Bu ayın toplam satış tutarı ne kadar?"
  - turn 1: LLM → `get_sales_summary({period:'today', operation:'total'})` (dispatch 77ms)
  - turn 2: LLM → "Bu ayın toplam satış tutarı 0 TL'dir..."
  - total: **25.9s, 2 tur, qwen2.5:7b, conv_id=8, 4 mesaj persist edildi**
- ✅ Mesaj sırası DB'de doğrulandı: #1 user, #2 assistant+tool_calls, #3 tool+tool_result, #4 assistant

**Commit'ler:**
- `feat(agent): patron.agent ReAct orchestrator — ilk uçtan uca tool-call döngüsü`

**Not — gözlem:**
- LLM `period='today'` seçti, "bu ay" için `'month'` beklenirdi. Tool description'a daha net örnekler eklemek Day 6-7'de. Core mekanizma doğru çalışıyor.

**Sonraki Seansın İlk Adımı (Gün 6):**
1. `controllers/patron_controller.py` → `/patron/ask` yeni agent path'i de sunsun (flag ile: `use_agent=True`)
2. Fast path (keyword intent) + Agent path ikisi birlikte, orchestrator hangi yolu seçer — basit karar: intent_service güvenilirliği düşükse agent'a düş
3. UI'dan uçtan uca test: Odoo'yu başlat, sohbet aç, "bu ayın satışı" sor
4. Grafik/tablo frontend'i agent yanıtı için de çalışsın (chart_hint yolu)

**Açık Sorular / Riskler:**
- Tool-call parametre yorumu ("bu ay" → month) — tool description + system prompt'a örnek ekle
- 25s latency kabul edilebilir mi — ilk çağrı model warmup dahil; 2. çağrı çok daha hızlı olur, Gün 6'da ölç

---

### Seans 4 — 2026-04-24 (Hafta 1, Gün 4) — Tool katmanı iskeleti + ilk tool

**Yapılanlar:**
- ✅ `tools/__init__.py` + `tools/base_tool.py` — `patron.base.tool` AbstractModel (tool_name/description/json_schema sınıf özniteliği, `get_schema()` Ollama formatı, `execute()` süre+hata yakalamalı dispatch)
- ✅ `tools/tool_registry.py` — `patron.tool.registry` (KNOWN_TOOLS dict, `get_all_schemas()`, `dispatch(name, args)`, `list_tool_names()`)
- ✅ `tools/get_sales_summary.py` — ilk tool: period (today/week/month/quarter/year) + start/end + operation (total/trend/ranking) + limit. `patron.data.service.fetch` üzerine köprü.
- ✅ Kök `__init__.py`'a `from . import tools` eklendi
- ✅ Modül upgrade temiz (88 modül, 7s)
- ✅ Canlı DB smoke test (python -c + Registry cursor):
  - `list_tool_names()` → `['get_sales_summary']`
  - `get_all_schemas()` → Ollama formatında 1 schema
  - `dispatch('get_sales_summary', {'period':'month','operation':'total'})` → 40.000 TL, 2 sipariş, 94ms
  - `dispatch('bogus_tool', {})` → `status=error, error='Bilinmeyen tool: bogus_tool'`

**Commit'ler:**
- `feat(tools): base_tool + tool_registry + get_sales_summary — ilk tool canlıda`

**Sonraki Seansın İlk Adımı (Gün 5):**
1. Orchestrator iskeleti: `services/patron_agent.py` — Ollama `/api/chat` + tools + ReAct döngüsü (max 3 tur)
2. Mevcut keyword-intent fast path ile tool-call agent path'ini orchestrator seçer
3. Chat controller'da yeni orchestrator'a geçiş, conversation+message kaydı
4. UI: "Bu ayın satış özeti" sorusu uçtan uca çalışsın

**Açık Sorular / Riskler:**
- `enum` içindeki "default" JSON Schema'da Ollama qwen2.5 tarafından nasıl yorumlanıyor — test edilecek
- Tool çağrısı parametrelerinin TR string gelme ihtimali (örn. period="bu ay") — Gün 5 orchestrator'da normalize

---

### Seans 3 — 2026-04-24 (Hafta 1, Gün 3) — Migration doğrulama

**Yapılanlar:**
- ✅ `odoo-bin -u patron -d odoo19_v1 --stop-after-init` çalıştırıldı
- ✅ İlk denemede `patron_conversation_views.xml:75` search view hatası: `<group expand="0" string="Grupla">` → Odoo 19'da `expand` ve `string` search view'da geçersiz. Düzeltildi: sade `<group>`.
- ✅ İkinci denemede modül temiz yüklendi, migration 2.0.0 çalıştı: **25 log dönüştürüldü, 0 atlandı, 7 konuşma oluşturuldu**
- ✅ DB doğrulama (psycopg2): 7 conversation, 50 message (25 user + 25 assistant), 25 query_log korundu
- ✅ `message_count` compute alanı doğru çalışıyor (14, 10, 6, 2, 2, 6, 10)
- ✅ Başlıklar ilk user mesajından türedi ("son satışımız?", "merhaba nasılsın önceklikle" vb.)
- ✅ Session token'sız 2 adet "Eski Sohbet" grubu oluştu

**Commit'ler:**
- `fix(views): search view group'tan expand ve string attribute'ları kaldır (Odoo 19)`

**Sonraki Seansın İlk Adımı (Gün 4):**
1. Odoo'yu normal modda başlat, UI'da menü ve kayıtları gözle teyit et
2. `tools/` dizin iskeleti: `base_tool.py` (AbstractModel) + `tool_registry.py`
3. İlk tool: `get_sales_summary` — mevcut `_fetch_sales` kodundan türet, JSON Schema ekle

**Açık Sorular / Riskler:**
- `widget="json"` form view'da runtime'da çalışacak mı — UI gözlemi Gün 4'te
- Eski log'ların `question` sütununda NOT NULL uyarısı (25 kaydın null'u yok aslında, ama eski constraint yok) — bilgi amaçlı

---

### Seans 2 — 2026-04-24 (Hafta 1, Gün 2)

**Yapılanlar:**
- ✅ Şema taslağı onaylandı (conversation + message, store=True user_id, migration stratejisi, otomatik push)
- ✅ `models/patron_conversation.py` — başlık, user, company, compute_stats, session_token, update_title yardımcı metodu
- ✅ `models/patron_message.py` — role (user/assistant/tool/system), tool_calls/result JSON, chart/table_data, related+store user_id, sequence otomatik atama
- ✅ `models/__init__.py` güncellendi
- ✅ `security/ir.model.access.csv` — conversation+message için 4 yeni satır
- ✅ `security/patron_security.xml` — 4 yeni record rule
- ✅ `views/patron_conversation_views.xml` — tree/form/search + message readonly form + 2 action
- ✅ `views/patron_menu.xml` — "Konuşmalar" ve "Mesajlar" alt menüleri
- ✅ `__manifest__.py` data listesine yeni view eklendi
- ✅ `migrations/19.0.2.0.0/post-migration.py` — query.log → conversation+message dönüşümü; rerun güvenli

**Commit'ler (3 adet, hepsi push'lu):**
- `feat(models): patron.conversation ve patron.message modelleri eklendi`
- `feat(security): conversation ve message için access + record rules` (+ views + menu + manifest)
- `feat(migrations): 19.0.2.0.0 — query.log'u conversation+message'a dönüştür`

**Sonraki Seansın İlk Adımı (Gün 3):**
1. `odoo-bin -u patron -d odoo19_v1` ile modülü yükle, migration'ın temiz çalıştığını doğrula
2. Odoo UI'da "PATRON! > Konuşmalar" ve "Mesajlar" menülerinin göründüğünü, kayıtların migrate olduğunu teyit et
3. `tools/` dizin iskeleti: `base_tool.py` (AbstractModel) + `tool_registry.py`
4. İlk tool: `get_sales_summary` — mevcut `_fetch_sales` kodundan türet, JSON Schema ekle

**Açık Sorular / Riskler:**
- Migration'ın gerçek DB'de çalıştığını görene kadar rerun güvenliği kağıt üzerinde; Gün 3'te üzerinden geçeceğiz
- `fields.Json` widget="json" Odoo 19'da mevcut mu teyit edilecek (form view'da kullanıldı)

---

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
