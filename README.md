# PATRON! — Yönetici Karar Destek Modülü

> Odoo 19 Community için **tamamen Türkçe**, **yerel** ve **salt-okunur** çalışan,
> yerel Ollama LLM'i üzerinden doğal dilde ERP sorgusu üreten karar destek asistanı.

![version](https://img.shields.io/badge/version-19.0.3.2.0-blue)
![odoo](https://img.shields.io/badge/Odoo-19.0%20Community-875A7B)
![license](https://img.shields.io/badge/license-LGPL--3-green)
![tests](https://img.shields.io/badge/tests-13%20passing-brightgreen)
![llm](https://img.shields.io/badge/LLM-Ollama%20qwen2.5%3A7b-orange)

---

## İçerik

- [Amaç](#amaç)
- [Temel Özellikler](#temel-özellikler)
- [Mimari](#mimari)
- [Kurulum](#kurulum)
- [Kullanıcı Rolleri](#kullanıcı-rolleri)
- [Örnek Diyaloglar](#örnek-diyaloglar)
- [Tool Katalogu](#tool-katalogu)
- [Uyarı Sistemi](#uyarı-sistemi)
- [Export (XLSX / PDF)](#export-xlsx--pdf)
- [Testler](#testler)
- [Geliştirme](#geliştirme)
- [Tez Bağlamı](#tez-bağlamı)

---

## Amaç

Üst düzey yöneticilere ERP raporlarını menüler arasında aramak yerine sohbet ederek
almayı sağlar. "Bu ayın en çok satış yapan 5 müşterisi kim?" gibi Türkçe sorular
doğrudan Satış, Satın Alma, Stok, Muhasebe ve Üretim verilerinden yanıtlanır; hiçbir
veri buluta gitmez, LLM `localhost:11434` üzerinde çalışır.

## Temel Özellikler

- **WhatsApp benzeri OWL 2 sohbet arayüzü** (Odoo backend içinde client action).
- **3-state mod seçici:** Hızlı (anahtar-kelime dispatch) / Otomatik (hibrit) / Agent (ReAct tool-calling).
- **17 tool** — satış, satın alma, stok, muhasebe, üretim, müşteri/tedarikçi bakiyesi,
  vadesi geçen fatura, üretim pipeline'ı + **XLSX/PDF export**.
- **Proaktif uyarı sistemi:** `patron.alert` kuralları (stok altı, vade geçen, ciro
  düşüşü), günlük cron, sohbet arayüzünde banner + onay akışı.
- **Chart.js v4** ile bar/line/pie grafik üretimi.
- **Anti-halüsinasyon 3 katmanı:** intent override + data shape kontrolü + LLM post-filter.
- **Konuşma geçmişi** `patron.conversation` + `patron.message` modellerinde
  tamamen loglanır.
- **İnternet bağımsız** — tek harici bağlantı localhost Ollama.
- **Salt okunur:** ERP verisine hiçbir `create/write/unlink` yapmaz.

## Mimari

```
┌─────────────────────────────────────────────────────────────┐
│ OWL 2 PatronChat (static/src/js/patron_chat.js)             │
│  ├── state.messages[], state.alerts, state.mode             │
│  └── Chart.js 4.4.1 render                                  │
└─────────┬─────────────────────────────────┬─────────────────┘
          │ rpc /patron/ask                 │ rpc /patron/alerts
          ▼                                 ▼
┌─────────────────────────────────┐  ┌──────────────────────┐
│ PatronController                │  │ patron.alert.event   │
│  ├─ ask()  → fast path          │  │ (banner feed)        │
│  ├─       → agent path          │  └──────────────────────┘
│  └─ alerts()                    │
└────────┬────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────┐
│ patron.agent (services/patron_agent.py) — ReAct loop        │
│   → Ollama /api/chat (tools=...)                            │
│   → max 3 turn                                              │
└────────┬────────────────────────────────────────────────────┘
         │ dispatch(tool_name, args)
         ▼
┌─────────────────────────────────────────────────────────────┐
│ patron.tool.registry (tools/tool_registry.py)               │
│   KNOWN_TOOLS = { "get_sales_summary": "patron.tool....",   │
│                   "export_to_excel":  "patron.tool...." }   │
└─────────┬───────────────────────────────────────────────────┘
          │ AbstractModel run(**args)
          ▼
┌─────────────────────────────────────────────────────────────┐
│ 17 tool (tools/get_*.py, tools/export_to_*.py)              │
│   ├── patron.data.service (ORM read_group + chart_hint)     │
│   └── patron.report.service (xlsxwriter + reportlab)        │
└─────────────────────────────────────────────────────────────┘
```

**Tek yönlü zincir:** UI → Controller → Agent → Registry → Tool → Data/Report service → ORM.
Tool katmanında `sudo` kullanımı yoktur (tek istisna `ir.config_parameter.sudo()` —
sistem ayarı okuma).

## Kurulum

### Gereksinimler

- Odoo 19.0 Community
- PostgreSQL 14+
- Python 3.11+ (Odoo venv)
- [Ollama](https://ollama.com) (yerel) + `qwen2.5:7b` modeli
- Python paketleri: `requests`, `xlsxwriter`, `reportlab` (export için)

### Adımlar

```bash
# 1. Modülü addons_path altına kopyala (custom_addons/patron)
# 2. Python paketleri:
pip install xlsxwriter reportlab

# 3. Ollama + model:
ollama pull qwen2.5:7b
ollama serve

# 4. Odoo'yu başlat ve modülü yükle
./odoo-bin -c odoo.conf -d <db> -i patron --stop-after-init

# 5. Test suite'i koştur
./odoo-bin -c odoo.conf -d <db> -u patron --test-enable --test-tags patron --stop-after-init
```

### Yapılandırma

`Ayarlar → Teknik → Parametreler → Sistem Parametreleri` altında:

| Anahtar | Varsayılan | Açıklama |
|---|---|---|
| `patron.ollama_url` | `http://localhost:11434` | Ollama API uç noktası |
| `patron.ollama_model` | `qwen2.5:7b` | Kullanılan model |
| `patron.ollama_timeout` | `120` | Saniye |

## Kullanıcı Rolleri

| Grup | Yetki |
|---|---|
| `patron.group_patron_user` | Sohbet, kendi konuşmaları, uyarı olaylarını görme |
| `patron.group_patron_manager` | Uyarı kurallarını düzenleme, sorgu logu, tüm konuşmalar |

PATRON! dışındaki kullanıcılar menüyü **hiç göremez**.

## Örnek Diyaloglar

### 1. Basit satış özeti
```
👤 Patron: Bu ayın satış özeti nasıl?
🤖 PATRON: Bu ay toplam 24 sipariş, toplam ciro 40.000 TL...
   [Tool: get_sales_summary(period="month") — 680 ms]
```

### 2. Müşteri sıralaması + grafik
```
👤 Patron: Bu yılın en çok alışveriş yapan 5 müşterisi kim?
🤖 PATRON: Bu yılın en çok alışveriş yapan müşterileri:
   1. Mağaza 4 — 8.680 TL
   2. Mağaza 2 — 6.940 TL
   ...
   [Bar chart: 5 müşteri × ciro]
```

### 3. Excel export
```
👤 Patron: Vadesi geçen faturaları excel olarak indir
🤖 PATRON: Vadesi geçen 16 faturanız için Excel dosyası hazır.
   [📥 Vadesi_Gecen_Faturalar.xlsx (5.8 KB) — indir]
```

### 4. Proaktif uyarı (banner)
```
⚠ Dikkat edilmesi gereken 16 uyarı
   [overdue] Vade aştı: SFAT/2026/00005 — 99 gün, kalan 676.00 TL ✓
   [overdue] Vade aştı: SFAT/2026/00007 — 99 gün, kalan 800.00 TL ✓
   [Hepsini Onayla]
```

## Tool Katalogu

| Tool | Amaç |
|---|---|
| `get_sales_summary` | Dönemlik satış özeti (toplam / trend / sıralama) |
| `get_top_customers` | En çok satış yapılan müşteriler |
| `get_purchase_summary` | Satın alma siparişleri özeti |
| `get_stock_levels` | Stok seviyeleri (toplam / sıralama / detay) |
| `get_accounting_summary` | Fatura/ciro / giren-çıkan |
| `get_mrp_summary` | Üretim özet / sıralama |
| `get_recent_orders` | Son siparişler (müşteri filtreli) |
| `get_invoices_by_partner` | Müşteri bazında faturalar |
| `get_sales_by_product` | Ürün kırılımında satış |
| `get_low_stock_alert` | Eşiğin altındaki stoklar |
| `get_cashflow_summary` | Nakit akışı (gelen / giden / net) |
| `get_customer_balance` | Müşteri alacakları |
| `get_supplier_balance` | Tedarikçi borçları |
| `get_overdue_invoices` | Vadesi geçen faturalar |
| `get_production_pipeline` | Üretim emri durumu dağılımı |
| `export_to_excel` | Herhangi bir tool çıktısını XLSX olarak üret |
| `export_to_pdf` | Herhangi bir tool çıktısını PDF olarak üret |

## Uyarı Sistemi

`PATRON! → Uyarı Kuralları` altında 3 varsayılan kural yüklenir:

| Ad | Tip | Eşik |
|---|---|---|
| Stok Altı (10 adet eşik) | `stock_low` | 10 |
| Vadesi 7+ Gün Geçen Faturalar | `overdue` | 7 |
| Ciro Düşüşü %20 | `revenue_drop` | 20 |

Günlük cron (`PATRON! Uyarı Değerlendirme`) her kuralı değerlendirir ve eşik aşılırsa
`patron.alert.event` oluşturur. Olaylar sohbet arayüzünde banner olarak gösterilir ve
tek tıkla veya toplu onaylanır (acknowledged=True).

Kullanıcı yeni kural ekleyebilir, eşikleri değiştirebilir.

## Export (XLSX / PDF)

LLM kullanıcıdan "excel indir", "pdf olarak", "kaydet" türü istekler aldığında
`export_to_excel` / `export_to_pdf` tool'unu çağırır. Bu tool'lar **meta-tool**
pattern'iyle çalışır: kaynak tool'u yeniden invoke eder, çıktısını formatlar, dosyayı
`ir.attachment`'a kaydeder, indirme URL'ini sohbet baloncuğunda yeşil butonla sunar.

```python
# Örnek: Excel olarak bu yılın en çok satış yapan müşterileri
export_to_excel(
    source_tool="get_top_customers",
    source_args={"period": "year"},
    title="Bu Yılın En Çok Satış Yapan Müşterileri",
)
# → /web/content/952?download=true
```

## Testler

13 unit test (`tests/`) modülü temel kontratlarını doğrular:

| Modül | Test sayısı | Kapsam |
|---|---|---|
| `test_tool_registry.py` | 4 | schema şekli, 17 tool mevcut, dispatch error |
| `test_export_tools.py`  | 4 | xlsx+pdf üretim, hata yolu, self-referans engeli |
| `test_alerts.py`        | 5 | varsayılan 3 kural, cron, evaluate_all, ack akışı |

```bash
./odoo-bin -c odoo.conf -d <db> -u patron \
           --test-enable --test-tags patron --stop-after-init
# Ran 13 tests in 0.31s
# OK — 0 failed, 0 error(s)
```

## Geliştirme

### Yeni tool eklemek

```python
# tools/get_something.py
from odoo import models, api

class GetSomething(models.AbstractModel):
    _name = "patron.tool.get_something"
    _inherit = "patron.base.tool"

    tool_name = "get_something"
    tool_description = "Türkçe, anahtar-kelime zengin açıklama..."
    json_schema = {"type": "object", "properties": {...}}

    @api.model
    def run(self, **kwargs):
        return {"rows": [...], "aggregate": {...}, "chart_hint": "bar"}
```

Ardından `tools/__init__.py` ve `tools/tool_registry.py` → `KNOWN_TOOLS` sözlüğüne ekle.

### Altın kurallar

- **Hiç sudo yok** (tek istisna sistem parametresi okuma).
- **Salt okunur** — tool katmanı asla `create/write/unlink` yapmaz.
- **Türkçe** açıklamalar, **İngilizce** kod ve sınıf adları.
- **Conventional Commits** Türkçe açıklama ile: `feat(tools): ...`, `fix(ui): ...`.

## Tez Bağlamı

Bu modül, **Rasim Okutan** tarafından yürütülen "Yerel LLM ile Türkçe ERP Karar
Destek Asistanı" başlıklı yüksek lisans tez çalışmasının uygulama katmanıdır.

- **Referans doküman:** `project_docs/PATRON_Teknik_Rapor.docx` (§10 sprint planı, §11
  senaryolar, §14 tartışma).
- **Süreç günlüğü:** [`PROGRESS.md`](PROGRESS.md) — her seans güncellenmiş detaylı
  ilerleme kaydı (15+ seans).
- **Sürümler:** `baseline-v19.0.1.3.1` → `v0.1` → `v0.2` → `v0.3` → `v0.3.2`.

### Akademik katkı

1. **Yerel, Türkçe, salt-okunur** bir LLM-ERP entegrasyon mimarisi önerisi (açık
   kaynak Odoo 19 + Ollama stack'i).
2. **ReAct tool-calling + hybrid orchestrator** yaklaşımının 17 tool üzerinde
   ölçümlü analizi (Gün 10 smoke matrix: %87.5 doğruluk).
3. **Üç katmanlı anti-halüsinasyon** savunması (intent override + data shape + LLM
   post-filter).

## Lisans

LGPL-3.

## İletişim

Rasim Okutan — `rasim.okutann@gmail.com`
