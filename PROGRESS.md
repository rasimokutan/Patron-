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

### Seans 15 — 2026-04-25 (Hafta 4, Gün 15) — Test suite iskeleti → v0.3.2

**Yapılanlar:**
- ✅ **`tests/` klasörü** + `__init__.py` (3 test modülü import ediyor).
- ✅ **`test_tool_registry.py` (4 test):**
  - `test_known_tools_resolve` — KNOWN_TOOLS'daki 17 model env'de çözülüyor mu
  - `test_get_all_schemas_shape` — her schema Ollama function sözleşmesine uygun
  - `test_dispatch_unknown_tool` — bilinmeyen ad error döndürür, exception atmaz
  - `test_dispatch_sales_summary_runs` — uçtan uca data contract (period/rows/aggregate) doğrulaması
- ✅ **`test_export_tools.py` (4 test):**
  - `test_export_excel_produces_attachment` — xlsx bytes >100, mimetype doğru, ir.attachment mevcut
  - `test_export_pdf_produces_attachment` — pdf aynı kontroller
  - `test_export_invalid_source_tool` — hata yolu data.error'da
  - `test_export_cannot_target_itself` — export_to_excel kendini source olarak alamaz
- ✅ **`test_alerts.py` (5 test):**
  - `test_default_rules_installed` — 3 varsayılan kural (stock_low/overdue/revenue_drop) kurulu
  - `test_cron_is_registered` — `patron.ir_cron_patron_alert` günde 1 interval
  - `test_evaluate_all_returns_int` — last_run her aktif kural için set ediliyor
  - `test_acknowledge_flow` — event create → acknowledged=False → True
  - `test_stock_low_rule_with_impossible_threshold` — threshold=0 hit boş döner
- ✅ **Tüm testler yeşil:** `0 failed, 0 error(s) of 13 tests` — 0.31s, 140 query.
  - (init-only 6 test + post-install 13 test = 19 test toplam, 0 fail.)
- ✅ **Test-tag filtreleme:** `@tagged("post_install", "-at_install", "patron")` ile `--test-tags patron` çağrısı çalışıyor.
- ✅ **Manifest bump:** `19.0.3.1.0` → **`19.0.3.2.0`**

**Notlar:**
- Odoo 19'da `__manifest__.py`'a `"test_depends"` veya benzeri eklenmesi gerekmedi — tests/ klasörü + `--test-enable` otomatik keşfediyor.
- LLM bağımlı testler (agent.chat) burada **yok** çünkü ortam dışına çıkmamak için tasarım kararı — bunlar smoke script (`_smoke_*.py`) ile elle koşturulur, tez rapor ekine konur.
- `test_export_invalid_source_tool`: execute() {"error": ...} dict'i için status="success" döndürüyor — bu davranış test sözleşmesi olarak kodlandı (refactor yaparsak fail eder, iyi şeytan yakalar).
- Commit: `test: patron modulu icin 13 unit test (registry + export + alerts)`
- Git tag: `v0.3.2`

**Sonraki Seansın İlk Adımı (Hafta 4, Gün 16 — v1.0 yolu):**
- **UI cilası:** empty states (boş konuşma listesi, 0 uyarı), loading spinner tutarlılığı, error baloncuğu rengi/ikonları, SCSS dark-mode değişkenleri.
- **Tez dokümantasyonu:** rapor §11'e canlı senaryolar — "Bu ay satış özeti", "Vadesi geçen müşteriler excel", "Stok altı 500 uyarı" — ekran görüntüleri + transkriptleri klasör altında `project_docs/screenshots/`.
- **README.md** genişletme: kurulum, kullanıcı rolleri, örnek diyaloglar, ekran görüntüsü başlıkları.

---

### Seans 14 — 2026-04-24 (Hafta 3, Gün 14) — Alert banner + Download butonu → v0.3.1

**Yapılanlar:**
- ✅ **`/patron/alerts` endpoint'i:** `only_unacknowledged`, `limit` parametreli; `patron.alert.event` kayıtlarından id, alert_name, rule_type, triggered_at, summary, acknowledged döner. Patron grubu kontrolü korunuyor.
- ✅ **`/patron/alerts/acknowledge` endpoint'i:** event_ids listesi alır, `acknowledged=True` yapar.
- ✅ **Agent path'te download çıkarımı:** `_ask_via_agent` son başarılı tool mesajının `tool_result.data`'sında `download_url` + `filename` varsa response'a `download: {url, filename, size_bytes, source_tool}` ekliyor. Fast path'te default `null` (frontend korumalı).
- ✅ **OWL: Uyarı banner'ı** — `onWillStart`'ta `_loadAlerts()`, state.alerts.items[] ve dismissed flag. `patron_chat.xml`'de header altında kırmızı-turuncu gradient banner (5 satır gösterir, geri kalanını "… ve N uyarı daha" şeklinde). Her satırda Onayla butonu (✓), toplu "Hepsini Onayla" (✓✓) ve geçici "Gizle" (×).
- ✅ **OWL: İndirme butonu** — mesaj baloncuğunda `msg.download.url` varsa `<a btn-success>` render, `download` attribute + target=_blank. Dosya adı + boyut (KB/MB) gösterilir.
- ✅ **SCSS:** `.o_patron_alert_banner` (gradient + badge + list), `.o_patron_download` (yeşil button).
- ✅ **Uçtan uca test:**
  - Agent: "Bu yılın en çok satış yapan müşterilerini excel olarak indirir misin?" → LLM `export_to_excel` seçti, `/web/content/952?download=true`, `Yilin_En_Cok_Satis_Yapan_Musterileri.xlsx` döndü ✅
  - Alert feed: 16 unacknowledged event ✅
- ✅ **Manifest bump:** `19.0.3.0.0` → **`19.0.3.1.0`**

**Notlar:**
- Banner "dismissed" state bellekte — sayfa yenilenirse geri gelir. Kalıcı gizleme istenirse `acknowledged=True` uygun.
- Download button `download` attribute'u tarayıcı desteğine bağlı; bazı tarayıcılar `target=_blank` ile ID'yi yeni sekmede açar, manuel indirme de yapılabilir.
- Export sonrası LLM yanıt metninde zaten link var (agent kendiliğinden ekliyor). Buton ikinci bir görünür CTA — kullanıcı deneyimi için güçlü.
- Commit'ler: `feat(controller): /patron/alerts + acknowledge endpointleri + download extraction`, `feat(ui): alert banner + export download butonu`, `chore(release): v0.3.1`

**Sonraki Seansın İlk Adımı (Hafta 3, Gün 15 — Hafta 4 kapısı):**
- Hafta 4 kickoff: **test suite** (unit + integration). Odoo unit test iskeleti `tests/test_tools.py`, `tests/test_alerts.py`, `tests/test_export.py`.
- **UI cilası:** loading state'leri, empty state, hata mesaj tutarlılığı; SCSS dark-mode uyumu.
- **Tez dokümantasyonu** yönü: rapor §11 "Uygulama örnekleri" için 4-5 canlı senaryo ekran görüntüsü + transkript.

---

### Seans 13 — 2026-04-24 (Hafta 3, Gün 13) — Export (XLSX + PDF) + Alert sistemi → v0.3

**Yapılanlar:**
- ✅ **Doğru venv tespiti:** Odoo `venv/` (Python 3.11) kullanıyor, `.venv/` (Python 3.13) test için. xlsxwriter 3.0.2 + reportlab 3.6.12 + pillow 9.4.0 zaten kuruluydu.
- ✅ **Rapor servisi (`services/patron_report_service.py`):** AbstractModel `patron.report.service`. 3 metot:
  - `build_xlsx(title, rows, columns=None, aggregate=None, meta=None)` → bytes (xlsxwriter)
  - `build_pdf(title, rows, columns=None, aggregate=None, meta=None)` → bytes (reportlab, A4/landscape auto)
  - `save_attachment(file_bytes, filename, mimetype)` → `{id, url, filename, mimetype, size}` (ir.attachment)
  - Sütunlar `rows[0].keys()` ile infer edilir; Türkçe TR sayı biçimlendirme; agregat bloğu altta.
- ✅ **Export tool'ları (meta-tool pattern):**
  - `export_to_excel(source_tool, source_args, title)` → kaynak tool'u registry.dispatch ile çalıştır → XLSX üret → ir.attachment'a kaydet → download_url döndür.
  - `export_to_pdf(source_tool, source_args, title)` → aynı davranış PDF için.
  - Smoke test: `get_top_customers` → Excel 5858 byte, 5 müşteri ✅; `get_overdue_invoices` → PDF 3878 byte, 16 satır ✅.
  - Registry'de KNOWN_TOOLS 15 → **17 tool**.
- ✅ **Alert sistemi (`models/patron_alert.py`):**
  - `patron.alert` — kural kaydı (name, rule_type: stock_low/overdue/revenue_drop, threshold, active, last_run, last_hit_count).
  - `patron.alert.event` — tetiklenmiş olay kaydı (alert_id, triggered_at, summary, payload, acknowledged).
  - `evaluate_all()` — tüm aktif kuralları değerlendirir, her hit için event oluşturur.
  - Günlük cron (`ir_cron_patron_alert`, 1 gün interval, code state) → `model.evaluate_all()`.
  - 3 varsayılan kural (noupdate=1): stock_low thr=10, overdue thr=7, revenue_drop thr=%20.
  - View'lar: list/form + menüde Yönetici grubuna "Uyarı Kuralları" + tüm Patron'a "Uyarı Olayları".
  - Smoke: evaluate_all() 16 event üretti (tümü vade geçen faturalar).
- ✅ **Odoo 19 cron gotcha:** `ir.cron.numbercall` alanı Odoo 19'da kalkmış — XML'den kaldırıldı.
- ✅ **Manifest bump:** `19.0.2.1.0` → **`19.0.3.0.0`**; yeni data/view dosyaları eklendi.

**Notlar:**
- Export tool'larının "meta-tool" tasarımı (başka tool'u invoke etmek) session state bulundurma derdini ortadan kaldırdı — LLM source_tool'u tek çağrıda söyleyebilir. Alternatif (son tool çıktısını session'da tutmak) daha karışıktı.
- PDF üretiminde sütun sayısı >5 ise otomatik yatay sayfa. Türkçe karakterler Helvetica font'unda sorunsuz.
- Alert cron'u şu an loglama yapıyor; ileri adım mail.message/Patron grubu bildirimi (Hafta 3 içinde v0.3.x).
- Commit'ler: `feat(service): patron_report_service (xlsx + pdf)`, `feat(tools): export_to_excel + export_to_pdf`, `feat(alert): patron.alert + cron + 3 default kural`, `chore(release): v0.3`

**Hafta 3 ilerleme:**
- Export (XLSX + PDF) ✅
- Alert modeli + cron ✅
- Alert bildirim kanalı (mail/notification) — bekliyor
- Uzun metin özetleme / insight üretimi — bekliyor

**Sonraki Seansın İlk Adımı (Hafta 3, Gün 14):**
- Alert olaylarını Patron grubuna `mail.message` ile bildirim (veya chat penceresinde "Dikkat çeken uyarılar" banner'ı).
- Export tool'larını OWL chat'te download butonu olarak render — `download_url`'i indirilebilir şekilde sun.
- Alert `rule_type` için 1-2 ek şablon: low_cash (banka bakiyesi), stuck_mo (MO 3+ gündür aynı aşamada).

---

### Seans 12 — 2026-04-24 (Hafta 2, Gün 12) — Chart.js + 3-state UI mod seçici → v0.2 kapanış

**Yapılanlar:**
- ✅ **Chart.js kütüphanesi eklendi:** `__manifest__.py` `static/lib/chart.min.js`'e referans veriyordu ama dosya eksikti; Chart.js v4.4.1 UMD build (205125 byte) jsdelivr'den indirildi. Grafik render artık tarayıcıda sessizce düşmüyor.
- ✅ **Controller `_build_chart()` doğrulaması:** smoke test ile ranking verisi üzerinden çağrıldı — bar chart `type=bar`, labels `[Polo, Yaka, Dikiş]`, datasets doğru şekillendi.
- ✅ **UI 3-state mod seçici (Fast / Otomatik / Agent):**
  - `patron_chat.js`: eski `useAgent: false` boolean toggle yerine `mode: "auto"` (3 değer); `onSetMode()` ile mod değişimi ve Türkçe notification.
  - RPC'de mod→parametre çevirisi: `agent` → `true`, `auto` → `"auto"` (hybrid), `fast` → `false`. Controller tarafında zaten hybrid dalı var.
  - `patron_chat.xml`: tek buton yerine `btn-group` — 3 buton (`fa-bolt` Hızlı, `fa-magic` Otomatik, `fa-robot` Agent). Aktif mod `btn-primary`, diğerleri `btn-outline-secondary`.
- ✅ **Manifest bump:** `19.0.2.0.0` → **`19.0.2.1.0`** (Hafta 2 feature tamamı + UI).
- ✅ **PROGRESS.md** — bu seans + Hafta 2 Checklist + v0.2 tag girişi.

**Notlar:**
- Otomatik mod (hybrid) artık default. Kullanıcı deneyimi: chitchat ("merhaba", "teşekkürler") fast path'te anında yanıtlanır, ERP soruları agent ReAct'a düşer. Bu, hem gecikmeyi düşürür hem kalite yükseltir.
- UI'daki tooltip'ler modların farkını kullanıcıya açıklıyor — "Anahtar kelime hızlı yolu (en düşük gecikme)", "Hibrit: chitchat hızlı, ERP soruları agent'a", "Her soru ReAct tool-calling ile yanıtlanır".
- Chart.js UMD seçildi çünkü Odoo asset pipeline ESM çözmekte sorunlu olabiliyor; UMD + `window.Chart` güvenli yol.
- Commit'ler: `chore(assets): chart.min.js (Chart.js 4.4.1 UMD) eklendi`, `feat(ui): 3-state mod seçici (Hızlı / Otomatik / Agent)`, `chore(release): v0.2 — 15 tool + Chart.js + hybrid orchestrator`

**Hafta 2 Kapanış — v0.2 DoD karşılandı:**
- 15 tool (hedef 15+) ✅
- Chart.js bağlı + render hazır ✅
- Hybrid orchestrator (chitchat fast, ERP agent) ✅
- 3-state UI mod seçici ✅
- Smoke matrix %87.5 başarı, purchase retest 2/2 ✅

**Sonraki Seansın İlk Adımı (Hafta 3, Gün 13 — v0.3 kickoff):**
- **PDF/Excel export** planı: Odoo venv'inde `xlsxwriter` ve `matplotlib` kurulum teyidi.
- Rapor servisinin iskeleti: `patron_report_service.py` — tool çıktılarını .xlsx/.pdf olarak üretip `ir.attachment` üzerinden indirilebilir yap.
- **Proaktif uyarı sistemi** için kanca tasarımı: cron + `patron.alert` modeli taslağı.
- Hafta 3 scope netleştirme: alert tipleri (stok altı, vade geçen, ciro düşüşü) ve tetikleme eşikleri.

---

### Seans 11 — 2026-04-24 (Hafta 2, Gün 11) — 4 yeni tool → toplam 15, Hafta 2 hedefi tamam

**Yapılanlar:**
- ✅ **4 yeni tool (data_service bypass, doğrudan ORM):**
  - `get_customer_balance` → res.partner.credit üzerinden müşteri alacakları. 5 müşteri, toplam 29.356 TL alacak (Mağaza 4 en yüksek 8.680 TL).
  - `get_supplier_balance` → res.partner.debit üzerinden tedarikçi borçları. Test DB'de şu an 0 bakiye (veri yok, tool doğru çalışıyor).
  - `get_overdue_invoices` → account.move vade<today + payment_state in [not_paid, partial]. 5 fatura geç, en yaşlı 99 gün, toplam 9.016 TL kalan.
  - `get_production_pipeline` → mrp.production state groupby + lazy=False. Test DB'de 5 emir hepsi 'done', 800 adet.
- ✅ **Purchase tool düzeltmesi — retest 2/2 başarılı:**
  - Description sertleştirildi: "tedarikçiye ödeme", "alım" gibi anahtarlar açıkça purchase kapsamında belirtildi; accounting_summary'nin sadece fatura/ciro için olduğu not edildi.
  - Default operation `total`→`ranking` yapıldı (çoğu sorunun beklentisi bu).
  - LLM retest: "Yılın en çok alım yaptığımız tedarikçilerini sırala" ✅ ve "Bu ay tedarikçilere ne kadar ödeme yapıldı?" ✅ — ikisi de doğru tool'u seçti.
- ✅ Registry KNOWN_TOOLS 11 → **15**.
- ✅ Upgrade temiz (6.5s registry yükleme, hata yok).

**Notlar:**
- **Hafta 2 DoD'den "15+ tool" kısmı tamamlandı.** v0.2 için kalan tek iş Chart.js görselleştirme ve UI hybrid toggle.
- Yeni tool'lar data_service'i bypass ediyor — basit ORM okumalar için abstraction gereksiz. Karmaşık group by + chart_hint lazım olanlar data_service'ten gidiyor. İki yollu yaklaşım pragmatik.
- `get_supplier_balance` 0 döndü çünkü test DB'sinde debit alanı sıfır. Bunu "bug" değil, "veri yok" olarak kabul etmek için tool message'ı uygun: "Bakiyesi pozitif tedarikçi bulunamadı."
- Odoo 19 read_group lazy sorunu mrp için de var — proactive olarak `lazy=False` eklendi.
- Commit'ler: `feat(tools): customer_balance + supplier_balance + overdue_invoices + production_pipeline`, `docs(tools): purchase description sertleştirildi + default ranking`

**Sonraki Seansın İlk Adımı (Hafta 2, Gün 12 — v0.2 finali):**
- **Chart.js** render: controller'da zaten _build_chart var; OWL'de Chart.js bağla ve chart_hint'e göre render et. v0.2 DoD'nin görselleştirme ayağı.
- UI'da 3-state toggle: Fast / Auto / Agent (şu an sadece Fast/Agent var).
- v0.2 tag'i ve HAFTA 2 DoD checklist'i güncelle.
- Hafta 3 kickoff: PDF/Excel export planı (xlsxwriter/matplotlib kurulumu).

---

### Seans 10 — 2026-04-24 (Hafta 2, Gün 10) — smoke matrix + hybrid + 3 yeni tool (11 toplam)

**Yapılanlar:**
- ✅ **Smoke matrix — 16 Türkçe soru × 8 tool:** 14/16 doğru (%87.5), ortalama 22s. Hatalar ikisi de `get_purchase_summary`'de: "ödeme yapıldı" → accounting'e kaydı, "alım yaptığımız tedarikçiler" → tool None. Purchase description'ı güçlendirildi (alım/ödeme/tedarikçi anahtarları belirgin; ödemenin purchase kapsamında olduğu not edildi).
- ✅ **Hybrid orchestrator:** `use_agent="auto"` modu controller'a eklendi. Chitchat fast path'te kalıyor (llm_service.chat), diğer her şey patron.agent'a yönleniyor. `True/False` eski davranış; default yine False (geri uyumluluk).
- ✅ **3 yeni tool:**
  - `get_sales_by_product` → data_service `wants_product_breakdown=True` yoluyla ürün bazında adet+ciro. 5 ürün, 971 adet, 261.160 TL toplam.
  - `get_low_stock_alert` → stock ranking + python-side threshold filtre. threshold=500 ile 5 ürün < 500 adet döndürdü.
  - `get_cashflow_summary` → accounting comparison op. İlk denemede 0 döndü — Odoo 19 `read_group` çoklu groupby'ı **lazy=True** ile tek seviye veriyor. `lazy=False` eklendi ve çalıştı: Gelen 224.340 TL, Giden 137.378,4 TL, Net 86.961,6 TL.
- ✅ **LLM end-to-end (3/4 başarılı):**
  - cashflow → doğru seçti + tam sayılarla özetledi (35s)
  - sales_by_product → Polo 353/112.960 TL, Basic 312/68.640 TL, Oversize 306/79.560 TL (27s)
  - low_stock → tool seçti ama threshold=500 yerine default 50 kullandı → description sertleştirildi
  - purchase "alım yaptığımız tedarikçiler" hâlâ tool None — kalıcı iyileştirme Gün 11'de
- ✅ Modül upgrade temiz (1.08s), registry 351 query.

**Notlar:**
- **Tool sayısı 11.** Hafta 2 hedefi 15+ → 4 tool kaldı, Gün 11–12'de tamamlanır.
- Odoo 19 `read_group` lazy davranışı önemli bir gotcha — başka yerlerde çoklu groupby varsa kontrol edilmeli. Şu an sadece accounting'de vardı.
- Purchase tool'u qwen2.5:7b için zor kaldı; alternatif: description'a 2-3 few-shot örneği eklemek veya intent_service yardımı (hybrid'in fast path bacağını zorlamak). Gün 11 eksperimanı.
- Hybrid modun UI'dan default olarak mı çalışacağı — şimdilik frontend eski toggle'ı (True/False) kullanıyor; "Otomatik" seçeneği için UI güncellemesi Gün 11.
- Commit'ler: `feat(tools): get_sales_by_product + get_low_stock_alert + get_cashflow_summary`, `feat(controller): hybrid (use_agent=auto) orchestrator`, `fix(data-service): accounting read_group lazy=False`, `docs(tools): purchase/low_stock description sertleştirildi`

**Sonraki Seansın İlk Adımı (Hafta 2, Gün 11):**
- 4 yeni tool: `get_customer_balance`, `get_supplier_balance`, `get_overdue_invoices`, `get_production_pipeline` — Hafta 2 hedefi 15+'a ulaşır.
- Purchase tool için few-shot örneği veya intent_service pre-route
- UI'da "Otomatik (Hybrid)" radio seçeneği
- Chart.js görselleştirmesi (v0.2 DoD): chart_hint → gerçek render

---

### Seans 9 — 2026-04-24 (Hafta 2, Gün 9) — 3 yeni tool daha (mrp + recent + invoices_by_partner)

**Yapılanlar:**
- ✅ `tools/get_mrp_summary.py` — Üretim emirleri özeti (total/ranking/detail). data_service `_fetch_mrp` hazırdı, tool adaptörü eklendi.
- ✅ `tools/get_recent_orders.py` — Son N onaylı satış siparişi (dönemi year'a sabitliyor, partner_name filtresi opsiyonel).
- ✅ `tools/get_invoices_by_partner.py` — Cari adı → `res.partner.ilike` → `entities.partner_id` → accounting detail. Partner bulunamazsa anlamlı mesaj.
- ✅ `patron_data_service._fetch_accounting` — `entities.partner_id` filtresi eklendi (invoices_by_partner buna ihtiyaç duyuyordu).
- ✅ `tool_registry.KNOWN_TOOLS` — 5'ten 8'e çıktı.
- ✅ Modül upgrade temiz, hata yok. Registry 7.86s'de yüklendi.
- ✅ **Direkt dispatch smoke (3/3 başarılı):**
  - `get_mrp_summary(year, ranking, 5)` → Oversize 350, Polo 250, Basic 200 — 77 ms
  - `get_recent_orders(limit=5)` → S00004 Ankara Bayi 29.000 TL — 31 ms
  - `get_invoices_by_partner("a", 5)` → SFAT/2026/00043 Ankara Bayi 29.000 TL — 46 ms
- ✅ **LLM end-to-end (qwen2.5:7b, 2 tur, 28s):** "Bu yıl en çok üretilen 3 ürün nedir?" → `get_mrp_summary(period=year, operation=ranking, limit=3)` → "Oversize T-Shirt 350, Polo Yaka 250, Basic 200, toplam 800 adet". Uydurma yok, sayılar veriye uyuyor.

**Notlar:**
- Tool sayısı 8. Hafta 2 hedefi 15+ — henüz yarısındayız, Gün 10–12 için 7 tool gerek.
- Hybrid orchestrator (intent_service unknown → agent fallback) Gün 10'a ertelendi; önce smoke matrix'i genişletmek öncelikli.
- `get_recent_orders` state filtresini `sale/done` ile kısıtlıyor (data_service'te gömülü); draft teklifleri göstermiyor. Gerekirse Hafta 3'te `state_in` entity'si ile esnetilir.
- Commit'ler: `feat(tools): get_mrp_summary + get_recent_orders + get_invoices_by_partner`, `feat(data-service): accounting'e partner_id entity filtresi`

**Sonraki Seansın İlk Adımı (Hafta 2, Gün 10):**
- Smoke matrix: 8 tool × ~15 Türkçe soru → LLM tool seçim doğruluğu ve latency tablosu
- Hybrid orchestrator: intent_service sonucu 'unknown' veya confidence<eşik → agent path
- 2–3 yeni tool daha: `get_sales_by_product`, `get_cashflow_summary`, `get_low_stock_alert`

---

### Seans 8 — 2026-04-24 (Hafta 2, Gün 8) — 3 yeni tool + base_tool DRY refactor

**Yapılanlar:**
- ✅ `tools/base_tool.py` — `_resolve_period()` shared helper (period → start/end). Tekrar önlendi.
- ✅ `get_sales_summary.py` + `get_top_customers.py` — dublikat period metotları kaldırıldı
- ✅ `tools/get_purchase_summary.py` — 3. tool: purchase total/ranking/trend
- ✅ `tools/get_stock_levels.py` — 4. tool: anlık stok ranking/detail (dönem yok)
- ✅ `tools/get_accounting_summary.py` — 5. tool: onaylanmış fatura total/trend/comparison
- ✅ Registry + `__init__` güncellemeleri (hep tek satır)
- ✅ Upgrade temiz, 5 tool registry'de: **['get_accounting_summary', 'get_purchase_summary', 'get_sales_summary', 'get_stock_levels', 'get_top_customers']**
- ✅ **Direct dispatch smoke test** (3 yeni tool):
  - `get_purchase_summary(month, total)` → P00015, Ege Trim, 7200 TL (78ms)
  - `get_stock_levels(ranking, 5)` → toplam 3305 birim, top Polo Düğmesi 1650 (46ms)
  - `get_accounting_summary(year, total)` → 4 aylık kırılım, 86.961 TL (46ms)
- ✅ **LLM end-to-end test**:
  - "Stokta en çok bulunan 3 ürün?" → `get_stock_levels(mode=ranking, limit=3)` ✅ otomatik seçim → Polo 1650, Yaka 640, Dikiş 433, **19.4s**

**Commit'ler:**
- `refactor(tools): _resolve_period base_tool'a taşındı (DRY)`
- `feat(tools): get_purchase_summary + get_stock_levels + get_accounting_summary`

**Not — gözlem:**
- purchase `operation=total` → data_service'de explicit branch yok, detail fallback'e düştü. Blocker değil, tool hâlâ anlamlı satır veriyor; Hafta 3'te isterse data_service'e total branch eklenebilir.
- accounting 'tip' alanı boş geldi (move_type read_group çıktısında eksik) — data_service tarafında küçük bir düzeltme işi, bugün kapsam dışı.

**Sonraki Seansın İlk Adımı (Gün 9):**
1. `get_mrp_summary` (üretim) + `get_recent_orders` (son N satış siparişi detay) + `get_invoices_by_partner`
2. Hibrit orchestrator: intent_service `unknown`/düşük güven → agent'a otomatik fallback
3. Controller'da `use_agent` default'unu hybrid moduna çekme kararı

**Açık Sorular / Riskler:**
- 8-9 tool sonrası LLM'in yanlış tool seçme oranı — Hafta 2 ortasında küçük bir smoke matris çalıştırılacak
- UI toggle hâlâ tarayıcıda gözle test edilmedi — Gün 10'da UI cilası turunda toplu test

---

### Seans 7 — 2026-04-24 (Hafta 1, Gün 7) — Tool iyileştirme + 2. tool + UI toggle + v0.1

**Yapılanlar:**
- ✅ `tools/get_sales_summary.py` — description'a Türkçe dönem eşlemeleri ('bu ay'→month, 'bu çeyrek'→quarter, 'bu yıl'→year vb.) eklendi
- ✅ `tools/get_top_customers.py` — 2. tool: ranking operasyonuyla top_n müşteri ciro desc
- ✅ `tools/tool_registry.py::KNOWN_TOOLS` — yeni tool tek satırla kayıtlandı
- ✅ `static/src/js/patron_chat.js` — state.useAgent + onToggleAgent + rpc'ye use_agent pass-through
- ✅ `static/src/xml/patron_chat.xml` — Agent Açık/Kapalı toggle butonu (btn-primary/btn-outline)
- ✅ Modül upgrade temiz
- ✅ **Canlı test (2 soru, agent path)**:
  - Q1 "Bu ayın toplam satış tutarı?" → `get_sales_summary(period=month, operation=total)` ✅ (Gün 5'te 'today' seçmişti, description iyileştirmesi işe yaradı) → **40.000 TL, 2 sipariş, 11.3s**
  - Q2 "Bu ay en çok satış yapan 3 müşteri?" → `get_top_customers(period=month, top_n=3)` → **Ankara Bayi 29K, Kütahya Bayi 11K, 23.7s**
  - LLM 3 istendi ama 2 döndü → "2 müşteri" dedi, uydurmadı ✅ veri sadakati
- ✅ Hafta 1 Definition of Done kontrolü: 5/6 ✅ (Ollama otomatik açılım prod doc'da)
- ✅ **v0.1 tag atıldı ve push'landı**

**Commit'ler:**
- `feat(tools): get_top_customers + get_sales_summary description Türkçe dönem eşlemeleri`
- `feat(ui): Agent Açık/Kapalı toggle — frontend use_agent flag'i`
- tag `v0.1`

**Sonraki Seansın İlk Adımı (Hafta 2, Gün 8):**
1. `get_purchase_summary`, `get_stock_level`, `get_account_balance` — 3. 4. 5. tool
2. Chart.js render'ı agent path için UI'da doğrula (Gün 7 UI gözle test edilmedi)
3. LLM intent fallback: intent_service `unknown` dönerse use_agent otomatik açılsın (hibrit orchestrator)

**Açık Sorular / Riskler:**
- UI toggle kodu yazıldı ama tarayıcıdan gözle doğrulanmadı — Gün 8 başında test
- qwen2.5:7b bazen Türkçe'de küçük bükümler yapıyor ("Bu ayda" yerine "Bu ay") — kabul edilebilir

---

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

- [ ] Ollama servisi, sistem yeniden başladığında otomatik açılır (Windows servisi, prod doc'da)
- [x] Odoo'da "PATRON!" menüsü görünür
- [x] Chat widget'ı açılır (client action)
- [x] "Bu ayın satış özeti" sorusu tool-calling ile yanıtlanır (Gün 7 canlı: 40.000 TL, 11.3s)
- [x] Her konuşma veritabanına kaydedilir (patron.conversation + patron.message)
- [x] v0.1 git tag'i atılır

---

## 🧭 Hafta 2 Checklist (Definition of Done)

Rapor §10.2'den + proje içi hedeflerden:

- [x] Tool sayısı ≥ 15 (ulaşıldı: 15 tool — sales, purchase, stock, accounting, mrp, recent, invoices_by_partner, sales_by_product, low_stock, cashflow, customer_balance, supplier_balance, overdue, production_pipeline + top_customers)
- [x] Smoke matrix Türkçe × tool kapsaması %85+ (Gün 10: 14/16 = %87.5; Gün 11 purchase retest 2/2)
- [x] Hybrid orchestrator — chitchat fast path, ERP soruları agent ReAct (`use_agent="auto"`)
- [x] Chart.js kütüphanesi entegre (`static/lib/chart.min.js` v4.4.1) + controller `_build_chart()` doğrulandı
- [x] OWL'de Chart.js render hattı (canvas + `_renderChart` hazır)
- [x] UI 3-state mod seçici (Fast / Otomatik / Agent)
- [x] v0.2 git tag'i atılır

---

## 🧭 Hafta 3 Checklist (Definition of Done)

Rapor §10.3'ten + proje içi hedeflerden:

- [x] XLSX export tool'u (`export_to_excel`) — kaynak tool sonucunu ir.attachment'a kaydeder + indirme linki
- [x] PDF export tool'u (`export_to_pdf`) — aynı davranış PDF için, yatay/dikey otomatik
- [x] Generic rapor servisi (`patron.report.service`) — xlsxwriter + reportlab arkasında tek arayüz
- [x] `patron.alert` modeli: rule_type (stock_low, overdue, revenue_drop), threshold, evaluate_all()
- [x] `patron.alert.event` modeli + kayıt akışı
- [x] Günlük değerlendirme cron'u (`ir_cron_patron_alert`)
- [x] 3 varsayılan kural (noupdate=1): stok 10, vade 7 gün, ciro düşüşü %20
- [x] Yönetici menüsünde "Uyarı Kuralları" + tüm Patron'a "Uyarı Olayları"
- [x] v0.3 git tag'i atılır
- [x] Alert → sohbet banner'ı (/patron/alerts + acknowledge endpoint + OWL banner)
- [x] Export download butonu (agent response → UI baloncukta yeşil indirme butonu)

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
- `v0.1` — 2026-04-24, Hafta 1 kapanış: agent ReAct loop + 2 tool + UI toggle
- `v0.2` — 2026-04-24, Hafta 2 kapanış: 15 tool + Chart.js + hybrid orchestrator + 3-state UI
- `v0.3` — 2026-04-24, Hafta 3 kapanış: 17 tool + XLSX/PDF export + alert sistemi (3 kural + cron)
- `v0.3.1` — 2026-04-24, alert banner + export download butonu (UI entegrasyonu)
- `v0.3.2` — 2026-04-25, 13 unit test (registry + export + alerts), tüm testler yeşil
- `v0.3.3` — 2026-04-24, Hafta 4 başlangıç: tez-kalitesinde README + 5 senaryo şablonu (project_docs/scenarios/) + UI polish (Ollama offline → send disable + "Tekrar Dene" butonu)
- `v0.3.4` — 2026-04-25, regresyon yeşil (13/13) + tez §12 değerlendirme tabloları + §11 ekran görüntüsü çekim listesi
- `v0.3.5` — 2026-04-25, 100 soruluk altın küme (`golden_set.csv`) + `run_eval.py` toplu sorgu otomasyonu + script README
- `v0.3.6` — 2026-04-25, teslim iskelesi: INSTALL.md (Windows kurulum) + build_zip.py (74 dosya, 260 KB ZIP) + DELIVERABLES.md (8 başlıklı tez teslim listesi) + .gitignore güncellemesi
- `v0.3.7` — 2026-04-25, tez metin iskelesi: 6 Mermaid mimari diyagram + Ek A 17 tool kataloğu + §13 sınırlamalar + §14 akademik katkılar
- `v1.0` — planlanıyor (Hafta 4 sonu, teslim)

---

## 🗓️ Seans 29 — 2026-06-01/02 — Danışman Stres-Testi Düzeltmeleri (P0–P3) + Tez Taksonomisi

**Odak:** Tez danışmanının canlı çok-turlu testinde (`patron.conversation` #715/#716)
açığa çıkan 4 hata sınıfını sırayla kapatmak; her birine saf-fonksiyon önce/sonra
kanıtı + commit/push + tez belgesi.

### Yapılanlar (her biri ayrı commit + push)
- **P0 — Tarih/dönem çözücü** (v19.0.5.7.0 / `2294a30`): `base_tool._resolve_period`
  prev_week/month/quarter/year + yesterday eklendi (eskiden "geçen ay" sessizce
  "bu ay"a düşüp ayın 1'inde tek güne çöküyordu). 6 zaman-tool şemasına prev_* enum
  + TR eşleme. Kanıt: `proof_resolve_period.py`. İş etkisi: "geçen ay" artık Mayıs
  (121 fatura +5,33M) — eski tek fatura −4.593 TL değil.
- **P1 — Tool-öncesi uydurma guard** (v19.0.5.8.0 / `e429656`): `_content_looks_fabricated`
  = 4+ basamak VEYA `[...]` şablon; başarılı-tool-yok dalı 3 yola ayrıldı. Bracket
  `[Son değeri girin]` artık yakalanıyor. Kanıt: `proof_fabrication_guard.py` (10/10).
- **P2 — `get_cash_balance` tool'u** (v19.0.5.9.0 / `59f034b`): kasa BAKİYE ≠ cashflow
  AKIŞ. Bank/cash journal posted likit hesap net bakiye = 4,96M TL. Pin ayrımı +
  authoritative + intent kw. Kanıt: smoke 35/35. **Tool sayısı 39→40.**
- **P3 — Echo + tool-mazeret guard** (v19.0.5.10.0 / `4488ecf`): `_is_stale_echo`
  (difflib ≥%92, min_len 80, başarılı tool yoksa) + `_TOOL_EXCUSE_PHRASES` sınıf
  sabiti (all-failed dalı mazerette de fallback, 4. halü kalıbı). Kanıt:
  `proof_echo_excuse_guard.py` (9/9).
- **Tez (§11.7c + §14.4.4)**: "Danışman Stres-Testi ve Hata Taksonomisi" — 4-sınıflı
  tablo (kanıt→kök neden→düzeltme), uzman nitel değerlendirme metodolojisi.

### Kabul Kriterleri
- [x] 4 hata sınıfı (P0–P3) kapandı, her biri yeşil kanıt scripti
- [x] smoke_pin 35/35 (regresyonsuz), tüm dosyalar py_compile OK
- [x] Tez §11.7c + §14 güncellendi

### Bir Sonraki Seans
- **Odoo restart + modül upgrade** → biriken P0–P3'ü canlı doğrula (#715/#716 tekrar)
- P4 (eksik yetenek): ödenmemiş satış/alacak intent'i, çalışan sayısı tool'u
- 100-soru eval'i v19.0.5.10.0 ile tazele (özellikle "geçen ay" tipli dönem soruları)

---

## 🗓️ Seans 28 — 2026-06-01 — v490→v560 Konsolidasyon (Halü Guard + Routing Pin + Debug Drawer)

**Odak:** Baseline (Aksiyon D) sonrası gerçek-diyalog iterasyonlarının teslim sürümüne
toparlanması, commit/push ve tez §8/§11 güncellemesi.

> Not: Bu kayıt, Seans 17–27 ile bu kayıt arasında PROGRESS.md'ye işlenmemiş ama
> commit + memory'de izlenen v490→v560 yayını özetler. Detaylı kararlar git geçmişi
> ve `memory/` dosyalarında.

### Yapılanlar
- **v490–v540 (anti-halüsinasyon yayı):** `is_certain_erp_question` + text↔tool-data
  tutarlılık (v490); dict-period crash + tool-mazeret + chitchat fix (v500);
  `excuse_phrases` + prior-tool fallback özet (v530); read_group `__count→id` (v530.1);
  tüm-fail audit + 4+ basamak placeholder guard (v540). v540 eval: 100/100 çalıştı,
  halü 29→14 (−%52), P95 −%37.
- **v541–v560 (deterministik routing pin):** keyword-pin + `_AUTHORITATIVE_PINS`
  enjeksiyon + `forced_tool` direktifi + auto-execute (v541, 4 tool grubu 29/29);
  `any`/`all`-mode AND-pin + `_DIGIT_STRIP_RE` + 5 yeni pin + "kâr" daraltma (v560).
- **v550 (gözlemlenebilirlik):** 🐛 Debug drawer + `/patron/trace` endpoint
  (son turun tool_calls/tool_result zinciri).
- **Commit/push:** kod `e32394a` (v550+v560, 7 dosya, smoke 29/29 yeşil).
- **Tez:** §11'e "11.7b Baseline Sonrası İterasyon Yayı" (halü guard + routing pin +
  observability); §8'e "8.9b Deterministik Keyword-Pin Katmanı" + "8.9c Debug Drawer".
- **Manifest:** `19.0.5.4.1` → **`19.0.5.6.0`**

### Kabul Kriterleri
- [x] `smoke_pin_v550_offline.py` 29/29 doğru
- [x] Kod commit + push (e32394a)
- [x] Tez §8 + §11 son güncellemelerle uyumlu

### Bir Sonraki Seans (Verim Artırma)
- 4. halü kalıbı: tool `status=error` + LLM mazeret → deterministik hata özeti (v510 TODO)
- `get_purchase_summary` `siparis_count=0` field mapping (v530 yan TODO)
- UI `conv_id` gönderimi (context guard tam çalışması — v510 frontend TODO)

---

## 🗓️ Seans 27 — 2026-04-26 (Gün 27, Hafta 4) — Tez §10 + §15 + Ek B Drafts (Implementation, Sonuç, Golden Set)

**Odak:** E bölümü kapanış üçlüsü — bağımsız üçü tek seansta.

### Yapılanlar
- `thesis/section_10_implementation.md` (~270 satır):
  - 10.1 Modül dizin yapısı (76 dosya tam ağaç)
  - 10.2 `__manifest__.py` (deps, assets, semantik sürüm)
  - 10.3 Controller katmanı (3 endpoint kod örneğiyle)
  - 10.4 Service katmanı (AbstractModel + orchestrator + llm_client snippet)
  - 10.5-10.7 OWL 2 chat component + XML şablon + SCSS layout
  - 10.8 Ollama entegrasyon detayları (endpoint seçimi, tool-calling formatı, donanım profili)
  - 10.9 Test altyapısı (13 test, ~12 sn) + 10.10 eval altyapısı + 10.11 geliştirme pratiği
- `thesis/section_15_conclusion.md` (~180 satır):
  - 15.1 Çalışma özeti + 15.2 hipotezlere dönüş (H1 ✅, H2/H3 ölçüm bekliyor)
  - 15.3 Beş ana bulgu/içgörü
  - 15.4 Akademik katkı özeti (§14 cross-ref) + 15.5 gelecek çalışma top-3
  - 15.6 Bilimsel katkı niteliği + 15.7 kişisel değerlendirme + 15.8 kapanış
- `thesis/appendix_b_golden_set.md` (~150 satır):
  - B.1 CSV şema + B.2 niyet sınıfı dağılımı (22 sınıf tablosu)
  - B.3 8 kategoride örnek sorular + B.4 etiketleme süreci
  - B.5 LGPL-3 lisans + B.6 tam liste referansı
- Index güncellemeleri: `thesis/README.md` (15/15 + 2 Ek), `DELIVERABLES.md` E bölümü §10/§13/§14/§15/Ek A/Ek B ✅

### Kabul Kriterleri
- [x] 3 yeni MD dosyası bağımsız okunabilir, kopyala-yapıştır hazır
- [x] §10 implementasyon detayları gerçek kod referanslarıyla
- [x] §15 hipotez sonuçları (H1 kabul, H2/H3 ölçüm metodolojisi hazır)
- [x] Ek B golden_set dağılım tablosu doğru sayılarla

### Bir Sonraki Seans
- Tam eval koşumu (3 mod × 100 soru) ve etiketleme — kullanıcı tarafı
- §11 senaryolar için ekran görüntüsü çekimi (21 görsel)
- §12 evaluation.md tablolarının gerçek metriklerle doldurulması

---

## 🗓️ Seans 26 — 2026-04-26 (Gün 26, Hafta 4) — Tez §7-9 Drafts (Tool + Orchestrator + Anti-Halüsinasyon)

**Odak:** E bölümü devam — teknik kalp üçlü.

### Yapılanlar
- `thesis/section_07_tools.md` (~210 satır):
  - 7.2 BaseTool iskeleti + standart `{status, data, error, latency_ms, tool_name}` sözleşmesi
  - 7.3 _resolve_period yardımcısı, 7.4 Registry (KNOWN_TOOLS dict)
  - **7.5 Meta-tool deseni** (export_to_excel re-dispatch + self-reference koruması + whitelist)
  - 7.7 Tasarım zorlukları (TR zaman ifadeleri, isim çıkarımı, çıktı sınırı, multi-company)
- `thesis/section_08_orchestrator.md` (~220 satır):
  - 8.1 Neden hibrit (salt-keyword vs salt-LLM)
  - 8.2 3 mod (fast/auto/agent) + 8.3 algoritma pseudocode
  - 8.4 Hızlı sınıflandırıcı (auto modun kalbi)
  - 8.7 Ollama LLM çağrısı (temperature=0, num_ctx=4096)
  - 8.8 Mod karşılaştırma + ablation tasarımı
  - 8.9 Hata fallback tablosu
- `thesis/section_09_anti_hallucination.md` (~230 satır):
  - 9.2 L1 niyet override (kw_score >= 2 eşik)
  - 9.3 L2 şema doğrulaması (`ToolShapeError`)
  - 9.4 L3 sayı post-filter (TR format normalize, max 3 retry, safe summary)
  - 9.5 Üç katman karşılıklı senaryo tablosu
  - **9.6 Ablation tasarımı** (4 konfigürasyon × hedef değer)
  - 9.7 Yarı-otomatik etiketleme (label_eval.py ile uyum)
  - 9.9 Bilinen sınırlar (kavramsal halüsinasyon, argüman halüsinasyonu)
- thesis/README.md indeksi: 13/15 bölüm hazır
- DELIVERABLES.md E: §1-§9 ✅ (9/12)

### Bir Sonraki Seans
- Tez §10 (Implementation: Odoo 19 + OWL 2 + Ollama detayları)
- Tez §15 (Sonuç) + Ek B (golden_set örnekleri)
- Geri kalan §11/§12 ekran ve eval'a bağımlı

---

## 🗓️ Seans 25 — 2026-04-26 (Gün 25, Hafta 4) — Tez §4-6 Drafts (Mimari + Veri + Güvenlik)

**Odak:** E bölümü devam — mimari temel üçlü.

### Yapılanlar
- `thesis/section_04_architecture.md`:
  - 4.1 5 tasarım ilkesi (yerellik / read-only / TR / modülerlik / kısıtlı yetki)
  - 4.2 3 katmanlı bileşen modeli (sunum / uygulama / veri + Ollama)
  - 4.3 ERP sorusu tam akış (8 adım, sequence ile uyumlu)
  - 4.4 İki yan akış (proaktif uyarı + meta-tool export)
  - 4.5 Tek dış bağımlılık + 4.6 bilinçli yapılmayanlar
  - 4.7 Mimari karar tablosu (10 AD, alternatifle birlikte)
- `thesis/section_05_data_model.md`:
  - 5 model (config / conversation / message / alert / alert_event)
  - Her biri için: alanlar tablosu + tasarım gerekçesi + record rules
  - 5.8 veri hacmi (100 user × 30 q/gün → 1.1M mesaj/yıl)
  - 5.9 migration güvenliği (patch vs minor bump kuralı)
- `thesis/section_06_security.md`:
  - 5 erişim katmanı (menü / model / rule / kod / ORM)
  - 2 grup (Patron + Yönetici) + Odoo 19 privilege API notu
  - **6.4 salt-okunurluk grep kanıtı** (denetim komutu dahil)
  - 6.7 saldırı yüzeyi tablosu (8 saldırı + karşı önlem)
  - 6.8 audit trail + 6.9 açık sınırlar
- thesis/README.md indeksi güncellendi: 10/15 bölüm hazır
- DELIVERABLES.md E: §1-§6 ✅ (6/12)

### Bir Sonraki Seans
- Tez §7 (tool sistemi/registry/meta-tool), §8 (orchestrator), §9 (anti-halüsinasyon detay)
- Veya §10 (implementation), §15 (sonuç)

---

## 🗓️ Seans 24 — 2026-04-26 (Gün 24, Hafta 4) — Tez §1-3 Drafts

**Odak:** E bölümü — tez metni ön bölümleri (§1 Giriş / §2 Problem / §3 Literatür).

### Yapılanlar
- `thesis/section_01_introduction.md` (~150 satır):
  - 1.1 Bağlam (ERP-yönetim diyaloğu kopukluğu)
  - 1.2 Amaç (H1/H2/H3 ölçülebilir hipotezler)
  - 1.3 Katkılar (3 ana + 3 yan, §14 ile çapraz)
  - 1.4 Yöntem (tasarım-uygulama-değerlendirme döngüsü)
  - 1.5 Tezin yapısı (15 bölüm + 2 ek tablo)
  - 1.6 Terminoloji
- `thesis/section_02_problem.md` (~140 satır):
  - 2.1 ERP'nin yönetim diyaloğundan kopukluğu (sürtünme tablosu)
  - 2.2 LLM'in vaadi ve 5 yeni problem (gizlilik / yazma / TR NLP / halüsinasyon / gecikme)
  - 2.3 Birleşik problem ifadesi + kısıt-tasarım eşleşmesi
  - 2.4 4 alternatif çözüm yaklaşımı + eksiklikleri
  - 2.5 Ölçülebilir başarı kriterleri (§12 ile bağ)
- `thesis/section_03_literature.md` (~250 satır, 13 atıf):
  - 3.1 LLM-ERP entegrasyonları (endüstri vs akademi vs PATRON! kuadran tablosu)
  - 3.2 ReAct + Tool-calling + ReWOO + PATRON! hibrit
  - 3.3 Halüsinasyon teorisi + 6 karşı tedbir + 3-katman yenilik
  - 3.4 Yerel/açık LLM ekosistemi (qwen2.5 seçim gerekçesi)
  - 3.5 Türkçe NLP literatür durumu
  - 3.6 Boşluk analizi (4 eksende kuadran)
  - 3.7 Atıflar (Yao, Xu, Ji, Huang, Manakul, Wang, Touvron, Tang, Wu, Liu, Schweter, Ollama, Qwen)
- `thesis/README.md` indeksi güncellendi: 7 dosya hazır
- `DELIVERABLES.md` E: §1/§2/§3 ✅ (3/12)

### Bir Sonraki Seans
- Tez §4-9 (Mimari, veri modeli, güvenlik, tool sistemi, orchestrator, anti-halüsinasyon detay)
- Veya: §10 Implementation, §15 Sonuç

---

## 🗓️ Seans 23 — 2026-04-26 (Gün 23, Hafta 4) — Eval Etiketleme Yardımcısı

**Odak:** C bölümü — 100 soruluk eval JSONL'lerini interaktif etiketlemek için araç.

### Yapılanlar
- `scripts/label_eval.py` (245 satır):
  - 4 etiket: `tool_correct`, `hallucination`, `response_quality (1-5)`, `notes`
  - **Otomatik analiz öneriler**:
    - Sayı kaçağı: cevaptaki her sayıyı tool table/highlights ile karşılaştır,
      eşleşmeyenleri uyarı olarak göster (TR `40.000,00` → 40000.00 normalize)
    - Tool uyumsuzluğu: `expected_tool` adı `intent.domain/operation` ile
      string eşleşmesi yapmıyorsa varsayılan etiketi `n`
  - Resume desteği: `<out>.labeled.jsonl` içindeki ID'ler atlanır
  - `--auto-tool`, `--limit N` opsiyonları
  - Her satır sonrası `flush()` (Ctrl+C güvenli)
  - Özet JSON: `tool_correct_rate_pct`, `hallucination_rate_pct`,
    `avg_response_quality`, breakdown
- `scripts/README.md` güncellendi: label_eval.py bölümü + evaluation.md köprüsü
- `DELIVERABLES.md` C: `label_eval.py` ✅

### Doğrulama
- Helper fonksiyonlar smoke test:
  - `extract_numbers("40.000,00 TL ve 2 kayıt")` → `{40000.00, 2.00}` ✓
  - `detect_tool_mismatch("get_sales_summary", chitchat/reply)` → mismatch raporu ✓
- `--help` çıktısı temiz

### Bir Sonraki Seans
- E: tez §1-3 (Giriş, Problem Tanımı, Literatür) drafts
- Kullanıcı tam evali koştuğunda label_eval.py ile 3 × 100 = 300 satır etiketle

---

## 🗓️ Seans 22 — 2026-04-26 (Gün 22, Hafta 4) — v1.0 Teslim Paketi Provası

**Odak:** F bölümü (DELIVERABLES.md): teslim klasörü iskeleti + v0.3.7 ZIP prova.

### Yapılanlar
- `dist/patron-19.0.3.7.0.zip` üretildi: **76 dosya, 272.8 KB**
  - `__manifest__.py` ✓, test/pycache/eval-runs hariç ✓
  - Boyut hedefi (< 1 MB) **ikiye katlanarak karşılandı** (272.8 KB)
- `dist/patron-thesis-v1.0/` teslim klasörü iskeleti:
  ```
  patron-thesis-v1.0/
  ├── patron-19.0.3.7.0.zip     # modül ✅
  ├── INSTALL.md                 # kurulum ✅
  ├── README.md                  # paket içerik özeti ✅
  └── screenshots/               # 21 görsel (boş .gitkeep)
  ```
- `README.md` (deliverable kökü): içerik tablosu, kurulum akışı,
  doğrulama checklist, bilinen eksikler (eval/ekran/§1-3).
- `DELIVERABLES.md` F bölümü güncellendi: 5/9 (önceki 2/8)
  - v1.0 final ZIP `19.0.4.0.0` sürümünde olacak (eval+ekran sonrası)

### Doğrulama
- ZIP içeriği zipfile.ZipFile.namelist() ile kontrol edildi
- Manifest mevcut, test/__pycache__/eval-runs **yok**

### Bir Sonraki Seans
- C: eval etiketleme yardımcısı (`scripts/label_eval.py`)
- E: tez §1-3 (Giriş, Problem, Literatür) drafts
- Eksikler kullanıcı tamamlayacak: pg_dump, demo.mp4, screenshots, thesis.pdf

---

## 🗓️ Seans 20 — 2026-04-25 (Gün 20, Hafta 4)

**Odak:** Odoo kapalıyken tez metni iskelesi (offline).

### Yapılanlar
- `project_docs/thesis/architecture.md` — 6 Mermaid diyagram:
  - D1 Bileşen (UI / Backend / Ollama 3 sub-graph, ORM read-only renkli)
  - D2 Tek-soru sequence (auto modu, ReAct turu)
  - D3 ReAct döngüsü flowchart (L2/L3 savunma vurgulu)
  - D4 3-katman anti-halüsinasyon (L1/L2/L3 ayrı düğüm)
  - D5 Export meta-tool sequence (self-reference engelleme dahil)
  - D6 ER diyagram (config, conversation, message, alert, event)
- `project_docs/thesis/appendix_a_tools.md` — Ek A:
  - 17 tool tek tek: ad, açıklama, parametreler, ORM kaynak, dönüş şeması
  - Sınıflandırma tablosu (Satış 4 / Stok 2 / Satın 1 / Muhasebe 4 /
    Nakit 1 / Üretim 2 / Sipariş 1 / Export 2)
  - Genel `{status, data, error}` çıktı şeması
  - "Yeni tool eklemek" 5 adımlı rehber
- `project_docs/thesis/section_13_limitations.md` — §13:
  - 8 sınırlama (salt-okunur tasarım, TR tek dil, LLM RAM, kapsam,
    bellek sıkıştırma yok, tool çağrı doğrulama, eşzamanlılık, eval kapsamı)
  - 9 gelecek çalışma (yazma yetkili mod, çok-dilli, RAG, rolling summary,
    çoklu model, geri bildirim, mobil, multi-şirket, akademik devam)
  - 5 maddeli teknik borç tablosu
- `project_docs/thesis/section_14_contributions.md` — §14:
  - 3 ana katkı detaylı (Yerel-TR-RO mimari / ReAct hibrit orchestrator /
    3-katman anti-halüsinasyon)
  - Her biri: tanım, literatürdeki konum, ölçülebilir etki, tez §referansı
  - 3 yan katkı (TR altın küme, meta-tool deseni, proaktif uyarı mimarisi)
  - Özet tablo
- `project_docs/thesis/README.md` — index + render notu (Mermaid → PNG)

### Kabul Kriterleri
- [x] Tüm Mermaid blokları GitHub render edilebilir sözdiziminde
- [x] 17 tool kataloğu kod ile tutarlı (ORM kaynak, parametre adları)
- [x] §13 ve §14 tek-tek dosyalar, tezde direkt kopyalanabilir
- [x] Index README hangi tez §'sine karşılık geldiğini gösterir

### Bir Sonraki Seans
- ~~Odoo açık olduğunda gerçek eval koşumu~~ — **scripti doğruladık** (2026-04-25 smoke: 3/3 OK, P50 42 sn)
- Tam eval kullanıcı zaman bulduğunda elle koşacak
- Ekran görüntüsü çekim seansı (21 görsel)
- v1.0 paketleme: ZIP + DB dump + tez PDF + demo MP4

### Eval Doğrulama Notu (2026-04-25)
Odoo + Ollama canlı; `run_eval.py` admin login (rasim@tez.com) ile
3 soru × fast modu smoke: hepsi `ok=True`, gerçek tutarlar (40K, 261K ₺).
Q2 ("Geçen ay ne kadar sattık?") chitchat fallback'ine düşmüş — fast
keyword classifier "geçen ay" ifadesini period=prev_month olarak
tanımıyor. Tam koşumda bu tarz soruların auto modunda nasıl davrandığı
ölçülmeli.

**Latency:** Fast modunda P50 ≈ 42 sn — LLM cevap kompozisyonu
süresinden geliyor (intent classification fast olsa da çıktıyı LLM
yaz­ıyor). Tez §13.1.3'te "qwen2.5:7b 8 GB RAM" sınırlamasıyla tutarlı.
P95 hedefi (< 800 ms fast) bu donanımda gerçekçi değil; tezde donanım
profilinin etkisi tartışılmalı.

---

## 🗓️ Seans 19 — 2026-04-25 (Gün 19, Hafta 4)

**Odak:** v1.0 teslim paketi iskelesi (Odoo kapalıyken non-runtime işler).

### Yapılanlar
- `INSTALL.md` — sıfırdan kurulum kılavuzu:
  - 9 bölüm: gereksinimler, PostgreSQL/Python/Odoo/Ollama, modül yerleştirme,
    veritabanı init, Patron kullanıcısı, ilk sohbet, test koşumu, sorun giderme,
    yedekleme. Komutlar PowerShell formatında.
- `scripts/build_zip.py` — temiz ZIP üreteci:
  - `__manifest__.py` AST okumasıyla sürüm; `__pycache__`, `.git`, `dist`,
    `eval/runs/`, `_smoke_*.py` hariç tutulur; `--include-tests` opsiyonel
  - Smoke build: 74 dosya, 259.7 KB → `dist/patron-19.0.3.5.0.zip` ✅
- `project_docs/DELIVERABLES.md` — tez teslim kontrol listesi:
  - 8 başlık (Yazılım / Doküman / Eval / Görsel / Tez Metni / Paket / Kalite / Yol Haritası)
  - Mevcut durum: A (8/9), B (8/8), C (2/6), D (0/4), F (2/8) — eval ve ekran çekimi pending
  - Hızlı komutlar bloğu (test, eval, build)
- `.gitignore` güncellemesi: `dist/`, `build/`, `*.zip`, `project_docs/eval/runs/`

### Kabul Kriterleri
- [x] INSTALL.md okuyan kişi sıfırdan kurabilir (varsayım: Win11 + 8GB RAM)
- [x] build_zip.py tek komutla temiz ZIP üretiyor, hariç tutulanlar doğru
- [x] DELIVERABLES.md release gate'i tek bakışta görünür
- [x] dist/ commit'lenmiyor

### Bir Sonraki Seans
- Odoo açıldığında: 3 mod × 100 soru gerçek eval (3 JSONL üretir)
- Manuel etiketleme + `evaluation.md` doldurma
- Tez §11 ekran görüntüsü çekim seansı
- v1.0 paketleme (eval + görsel tamam olunca)

---

## 🗓️ Seans 18 — 2026-04-25 (Gün 18, Hafta 4)

**Odak:** Tez ölçümlerini otomatize edecek altın küme ve eval scripti.

### Yapılanlar
- `project_docs/eval/golden_set.csv` — 100 satır soru altın kümesi:
  - Satış özeti 10, top ürün 10, top müşteri 7, müşteri-bakiye/fatura 3,
    stok-overview 5, low-stock 5, satın alma 5, supplier-balance 2,
    overdue 5, cash-flow 6, accounting 4, recent-orders 4, manufacturing 5,
    export-excel 3, export-pdf 3, multi-tool chart 5, chitchat 11, unknown 6
  - Sütunlar: id, question, expected_intent, expected_tool, notes
- `scripts/run_eval.py` — argparse tabanlı toplu eval scripti:
  - `requests.Session` + `/web/session/authenticate` + `/patron/ask` JSON-RPC
  - `--mode fast|auto|agent` ile use_agent seçimi
  - JSONL çıktı (her satır: id, question, expected_*, mode, response)
  - `<out>.summary.json` — toplam, başarı, P50/P95/Maks gecikme
  - `--limit`, `--sleep`, `--timeout` parametreleri
- `scripts/README.md` — kullanım rehberi (Bash + PowerShell örneği)
- py_compile + `--help` doğrulaması yeşil
- `__manifest__.py` → `19.0.3.5.0`

### Kabul Kriterleri
- [x] 100 soru CSV — duplicate yok, expected_tool gerçek tool adlarıyla eşleşiyor
- [x] Script tek komutla çalışır, JSONL + özet üretir
- [x] Eval JSONL elle etiketlenebilir formatta (her satır self-contained)

### Bir Sonraki Seans
- Demo veri yüklenip eval scripti gerçek koşulur (3 mod × 100 soru)
- JSONL'lerden manuel etiketleme + `evaluation.md` hücreleri doldurulur
- v1.0 paketleme: ZIP + dağıtım talimatı + tez teslim kontrol listesi

---

## 🗓️ Seans 17 — 2026-04-25 (Gün 17, Hafta 4)

**Odak:** Regresyon doğrulaması + tez ölçüm/dokümantasyon iskelesi.

### Yapılanlar
- Regresyon koşumu: `--test-tags=patron -u patron`, `0 failed, 0 error(s) of 13 tests` (0.32 s)
- `project_docs/evaluation.md` — Tez §12 için 8 alt-bölümlü değerlendirme tablosu iskeleti:
  intent doğruluk, tool seçim doğruluk, halüsinasyon (3 katman), gecikme P50/P95,
  kaynak kullanımı, test kapsamı (13/13 dolu), kullanıcı memnuniyeti, klasik-rapor
  karşılaştırması. Boş hücreler **(ölç)** etiketli, ölçüm yöntemi belgelendi
- `project_docs/screenshot_checklist.md` — Tez §11 için 21 ekran görüntüsünün
  adım-adım çekim rehberi: genel arayüz (3), 5 senaryo (7), hata/uç durumlar (4),
  yönetim ekranları (4), kod görüntüleri (3); çekim standartları + kontrol listesi

### Kabul Kriterleri
- [x] 13/13 test yeşil (regression koşumu sonrası)
- [x] Değerlendirme metrikleri ve hedef değerler belgelendi
- [x] Ekran görüntüsü listesi adım-adım talimatla hazır

### Bir Sonraki Seans
- `project_docs/eval/golden_set.csv` — 100 sentetik soru altın küme
- `scripts/run_eval.py` — otomatik soru → cevap toplama
- Manuel etiketleme + evaluation.md hücrelerini doldurma
- Ekran görüntüsü çekim seansı (canlı veriyle)
- v1.0 paketleme: zip, dağıtım talimatı, son rötuşlar

---

## 🗓️ Seans 16 — 2026-04-24 (Gün 16, Hafta 4 Başlangıç)

**Odak:** Tez dokümantasyonu + senaryo şablonları + UI son-mil cilası.

### Yapılanlar
- `README.md` sıfırdan tez-kalitesinde yeniden yazıldı: badges, içindekiler, mimari ASCII, kurulum, roller, 4 diyalog örneği, 17 tool kataloğu, alert ve export sistem özeti, test tablosu (13 yeşil), geliştirme rehberi, tez bağlamı.
- `project_docs/scenarios/` klasörü oluşturuldu:
  - `README.md` — 5 senaryonun indeks ve doldurma rehberi
  - `01_satis_ozeti.md` — aylık satış özeti (`get_sales_summary`)
  - `02_top_urunler_grafik.md` — top ürün + `generate_chart`
  - `03_excel_export.md` — meta-tool export akışı
  - `04_stok_uyarisi.md` — proaktif alert banner testi
  - `05_nakit_akisi.md` — nakit akışı tahmini
  - Her şablon: kullanıcı sorusu, beklenen tool çağrısı, tool çıktısı şeması, beklenen LLM cevabı, UI kontrol listesi, ekran görüntüsü placeholder'ı, tez vurgusu
- UI cilası:
  - Ollama offline iken `textarea` + send butonu disable; placeholder bilgilendirme metniyle değişir
  - Header'da "Ollama bağlantısı yok" yanına "Tekrar Dene" butonu (`onRetryOllama`)
  - `_healthcheck` `state.ollama` için null/false ayrımını netleştirir; retry başarılı olursa notification
  - `.o_patron_retry` stili SCSS'e eklendi
- `__manifest__.py` → `19.0.3.3.0`

### Kabul Kriterleri
- [x] README'yi tez danışmanı okuyup anlayabilir durumda
- [x] 5 senaryo şablonu tutarlı format (Kullanıcı Sorusu / Tool / Çıktı / UI / Ekran / Tez vurgusu)
- [x] 0 uyarı → banner görünmüyor (`t-if="items.length"`)
- [x] Ollama offline → send disable + retry butonu görünüyor
- [x] Retry başarılı olduğunda disable kalkıyor

### Bir Sonraki Seans
- Tüm testleri tekrar çalıştır (regresyon kontrolü)
- v0.3.3 commit + tag + push
- Hafta 4 kalan işler: tez §11 ekran görüntüleri (senaryolar canlı çekim), §12 değerlendirme tabloları, v1.0 teslim paketi
