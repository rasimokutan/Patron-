# §4 Sistem Mimarisi

Bu bölüm PATRON!'un üst düzey bileşen yapısını, sorumluluk dağılımını
ve veri akışını tanımlar. Detaylı diyagramlar (Mermaid) ayrıca
`thesis/architecture.md` dosyasında verilmiştir; burada mimarinin
**sözel ve gerekçeli** tarifi yapılır.

## 4.1 Tasarım İlkeleri

PATRON! beş temel ilke etrafında inşa edilmiştir. Bu ilkeler hem
mimari kararları hem de tezde sıkça atıfta bulunulan kısıtları
oluşturur.

| İlke | Karşılığı | Doğrulama |
|------|-----------|-----------|
| **Yerellik** | Tüm zeka katmanı `localhost:11434` | `ollama_url` dışında dış API çağrısı yok |
| **Salt-okunurluk** | ORM `create/write/unlink` yasaklı (tools/) | `grep` kanıtı (§6.4) |
| **Türkçe öncelik** | UI + prompt + intent sözlük TR | `i18n/tr.po` + `system_prompt` |
| **Modülerlik** | 17 tool registry ile keşfedilir | `tools/__init__.py` auto-register |
| **Kısıtlı yetki** | Tüm menü/servis Patron grubuna | `security/patron_security.xml` |

## 4.2 Üst Düzey Bileşen Modeli

PATRON! üç katmanlı bir uygulama olarak modellenebilir; her katman
sorumluluğu net biçimde diğerlerinden ayrılır:

```
┌─────────────────────────────────────────────────┐
│  Sunum (UI)            OWL 2 + Chart.js + SCSS  │
│   • patron_chat.js  (sohbet bileşeni)           │
│   • patron_chart.js (grafik render)             │
│   • patron_alert_banner.js (proaktif uyarı)     │
├─────────────────────────────────────────────────┤
│  Uygulama (Backend)    Odoo 19 Python           │
│   • controllers/main.py  (HTTP /patron/ask)     │
│   • services/orchestrator.py (3 mod karar)      │
│   • services/agent.py    (ReAct döngüsü)        │
│   • services/llm_client.py (Ollama wrapper)     │
│   • services/intent_classifier.py (TR kw)       │
│   • services/post_filter.py (L3 sayı doğrulama) │
├─────────────────────────────────────────────────┤
│  Veri (ERP + State)    PostgreSQL via ORM       │
│   • tools/* (15 ERP read-only + 2 export)       │
│   • models/patron_conversation.py               │
│   • models/patron_message.py                    │
│   • models/patron_alert.py + alert_event        │
└─────────────────────────────────────────────────┘
              ↓ tek dış bağımlılık
   ┌──────────────────────────────────────────┐
   │  Ollama (localhost:11434, qwen2.5:7b)    │
   └──────────────────────────────────────────┘
```

Mermaid diyagramı: `architecture.md` D1.

### 4.2.1 Sunum Katmanı (OWL 2)
Odoo 19'un kendi reaktif çerçevesi olan OWL 2 ile yazılmıştır.
Hiyerarşi:
- `PatronChat` (kök bileşen) → mesaj listesi + giriş alanı + sağlık
  durumu + retry butonu
- `PatronChartCanvas` → Chart.js wrapper, JSON şemadan grafik üretir
- `PatronAlertBanner` → cron tarafından oluşturulan alert
  event'leri RPC ile çeker, üst banner olarak gösterir

Sunum katmanı **iş mantığı tutmaz**: tüm karar (hangi tool çağrılacak,
nasıl cevap verilecek) backend'te alınır. Bu ayrım, gelecek mobil/PWA
istemcisi için bütünlüğü korur (§14.2.7).

### 4.2.2 Uygulama Katmanı (Odoo Python Servisleri)
Servis sınıflarının her biri **tek bir sorumluluğa** sahiptir:

| Servis | Sorumluluk | Bağımlılık |
|--------|-----------|-----------|
| `IntentClassifier` | TR anahtar kelime → niyet kategorisi | yok |
| `LLMClient` | Ollama HTTP `chat`/`generate` çağrısı | requests |
| `Orchestrator` | Mod (fast/auto/agent) seçimi + dispatch | IntentClassifier, LLMClient, Agent |
| `Agent` | ReAct döngüsü (think→act→observe) | LLMClient, ToolRegistry |
| `PostFilter` | L3 cevap-içi sayı doğrulama | yok |

Bu yatay servis modeli, **birim test yazılabilirliği** ve **mod
ekleme/değiştirme** kolaylığı sağlar.

### 4.2.3 Veri Katmanı (Odoo ORM + Tool katmanı)
İki alt grup:

- **Tool katmanı** (`tools/*.py`): salt-okunur ERP sorguları. Her
  tool `BaseTool` sınıfından türeyip `name`, `description`,
  `parameters_schema`, `run(env, **kwargs)` arayüzünü doldurur. Detay §7.
- **State modelleri** (`models/*.py`): konuşma, mesaj, alert, alert
  event. Detay §5.

## 4.3 Veri Akışı: Bir ERP Sorusunun Anatomisi

Aşağıda kullanıcı "Bu ay en çok satılan 5 ürün?" sorusunu sorduğunda
tetiklenen tam akış adımları verilmiştir. (Sequence diyagramı:
`architecture.md` D2.)

1. **UI** — Kullanıcı OWL chat alanına soruyu yazar, `Enter` veya
   gönder butonu → `rpc("/patron/ask", {question, mode, session_token})`.
2. **Controller** — `/patron/ask` JSON-RPC handler:
   - Patron grubu kontrolü (`request.env.user.has_group("patron.group_patron_user")`)
   - Konuşmayı bul/oluştur (`session_token`)
   - `Orchestrator.handle(question, mode)` çağırır
3. **Orchestrator** — Modu okur:
   - Fast → IntentClassifier ile niyet → tool dispatch
   - Auto → quick classify; chitchat ise LLMClient (kısa), ERP ise Agent
   - Agent → ReAct döngüsüne tam yetki
4. **Agent (ReAct)** — Tek bir tur örneği:
   - LLMClient.chat(messages, tools=ToolRegistry.schemas())
   - Yanıt: `tool_calls=[get_sales_by_product(period="this_month", limit=5)]`
   - Tool dispatch → ORM read-only sorgu (`account.move.line` aggregate)
   - Sonuç JSON → mesaj listesine `{role: "tool", content: ...}` eklenir
   - LLMClient.chat tekrar → final cevap metni
5. **PostFilter (L3)** — Cevap metnindeki her sayı tool çıktısında
   var mı kontrol edilir; yoksa cevap yeniden üretilir (max 3 deneme)
6. **Persist** — `patron.message` (role=assistant) + `patron.message`
   (role=tool) + `patron.query.log` (audit trail)
7. **Response** — Controller `{text, table, chart, highlights, ...}`
   JSON döner
8. **UI** — OWL bileşen mesajı listeye ekler; `chart` varsa
   `PatronChartCanvas` Chart.js ile render eder

## 4.4 İki Bağımsız Yan Akış

### 4.4.1 Proaktif Uyarı Akışı
- `ir.cron` günlük tetik → `patron.alert._cron_evaluate_all()`
- Her aktif kural (`stock_low`, `overdue_invoice`, `cash_drop`):
  - ORM read-only sorgu
  - Eşik aşıldıysa `patron.alert.event` kaydı
- UI banner bileşeni yeni event'leri RPC ile çeker, kullanıcıya
  gösterir

Detay §11.8 ve §15.4.3.

### 4.4.2 Export Akışı (Meta-Tool)
- Kullanıcı "Bunu Excel olarak indir" der
- Orchestrator `export_to_excel` tool'unu seçer
- `export_to_excel` **kaynak tool'u** (örn. `get_sales_by_product`)
  registry'den dispatch eder, sonucu xlsxwriter ile dönüştürür
- Self-reference koruma: `export_to_excel` kendisini çağıramaz
- Sonuç base64 file → controller download endpoint'inden indirilir

Detay §7.5 ve `architecture.md` D5.

## 4.5 Tek Dış Bağımlılık: Ollama

PATRON! mimarisinin en az bağımlı tarafı şudur: **HTTP üzerinden
tek bir dış servise bağlanır** — `localhost:11434` Ollama. Bu:

- **Kapatılabilir**: Ollama kapalıyken UI sağlık durumu uyarı
  gösterir, kullanıcı engellenmez (gracefull degradation)
- **Değiştirilebilir**: `patron.config.ollama_url` ile başka bir
  endpoint'e (uzak Ollama, vLLM vb.) yönlendirilebilir
- **Test edilebilir**: birim testlerde `LLMClient` mock'lanır;
  ERP tarafı Ollama'dan bağımsız test edilir (13/13 test geçer)

Bu tasarım kararı, mimariyi **lock-in'siz** yapar — model veya
çerçeve değişimi yalnızca `LLMClient` katmanını etkiler.

## 4.6 Mimarinin Mimari-Olmayanı: Bilinçli Olarak Yapmadıklarımız

Mimari tartışmaları bazen "ne **eklenmedi** ve neden" üzerine
yapıldığında daha aydınlatıcıdır. PATRON!'un bilinçli reddiyleri:

- **RAG (vektör arama)**: §5'teki state modelleri yeterli; doküman
  tabanlı RAG §14.2.3'te gelecek çalışma
- **Çoklu LLM havuzu**: tek model basit; çoklu model §14.2.5'te
  gelecek
- **Görev kuyruğu (Celery, RQ)**: senkron HTTP yeterli; gerçek
  yük geldiğinde §14.1.7
- **Mikroservis**: Odoo monolitiyle tam entegre; mikroservis
  ayırma operasyonel karmaşıklığı haklı çıkarmıyor
- **WebSocket / SSE**: HTTP request-response yeterli; akış
  cevap UX'i için sonra eklenebilir

Bu "yapılmayanlar" listesi, mimarinin **ölçek kararları** hakkında
şeffaflık sağlar.

## 4.7 Mimari Karar Tablosu (özet)

Tezdeki tüm büyük kararlar tek bir tabloda referans için:

| ID | Karar | Alternatif | Gerekçe | Kaynak |
|----|-------|-----------|---------|--------|
| AD-1 | Yerel Ollama | Bulut LLM | Veri gizliliği | §2.2.1 |
| AD-2 | Salt-okunur | Yazma yetkili | Operasyonel risk | §2.2.2 |
| AD-3 | qwen2.5:7b | LLaMA-3 8B | TR doğruluk + RAM | §3.7 |
| AD-4 | OWL 2 | Vue/React | Odoo native | §10 |
| AD-5 | 3-modlu orchestrator | Tek mod | Hız+esneklik | §8 |
| AD-6 | 3-katman halüsinasyon | Tek katman | Sınıf çeşitliliği | §9 |
| AD-7 | Registry-tabanlı tool | Sabit dispatch | Genişletilebilir | §7 |
| AD-8 | Meta-tool export | Ayrı endpoint | Tool composition | §7.5 |
| AD-9 | Patron group | Public | Yetki kısıtı | §6 |
| AD-10 | Senkron HTTP | WebSocket | Yeterli + basit | §4.6 |

## 4.8 Bölüm Çıkışı

Bu bölüm "ne nereye konuldu ve neden" sorusunu üst düzeyde yanıtlar.
Sonraki üç bölüm bu mimarinin parçalarını detaylandırır:
- §5 — veri katmanı modelleri (state + alert)
- §6 — güvenlik ve erişim kanıtları
- §7-8 — tool sistemi ve orchestrator'ın iç işleyişi
