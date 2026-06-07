# §10 Implementation Detayları

Bu bölüm PATRON!'un mimari kararlarının (§4-9) kod düzeyine nasıl
indirildiğini açıklar: Odoo 19 modül yapısı, OWL 2 chat bileşeni,
Ollama HTTP entegrasyonu, asset bundling, controller ve servis
katmanları.

## 10.1 Modül Yapısı

PATRON! standart bir Odoo 19 modülüdür; dosya organizasyonu Odoo
konvansiyonlarına sıkı sıkıya uyar:

```
custom_addons/patron/
├── __init__.py
├── __manifest__.py            # version 19.0.3.7.0
├── controllers/
│   └── main.py                # /patron/ask, /patron/health, /patron/download
├── data/
│   ├── patron_config_data.xml # singleton config seed
│   └── patron_alert_data.xml  # 3 built-in alert kuralı
├── i18n/                      # tr.po (Türkçe çeviriler)
├── migrations/                # 19.0.x.y/post-migration.py
├── models/
│   ├── patron_alert.py
│   ├── patron_conversation.py
│   ├── patron_message.py
│   └── patron_query_log.py    # legacy, kademeli kaldırılacak
├── security/
│   ├── ir.model.access.csv
│   └── patron_security.xml
├── services/                  # AbstractModel'ler (model değil servis)
│   ├── orchestrator.py
│   ├── agent.py
│   ├── llm_client.py
│   ├── intent_classifier.py
│   └── post_filter.py
├── static/
│   ├── lib/chart.min.js       # Chart.js (vendored)
│   └── src/
│       ├── js/patron_chat.js
│       ├── xml/patron_chat.xml
│       └── scss/patron_chat.scss
├── tests/                     # 13 birim test
├── tools/                     # 17 tool + base + registry
├── views/                     # 6 XML görünüm + menü
├── PROGRESS.md                # geliştirme audit trail
└── INSTALL.md                 # sıfırdan kurulum kılavuzu
```

## 10.2 `__manifest__.py`

Modülün kimliği; bağımlılıklar burada bildirilir:

```python
{
    "name": "PATRON! - Yönetici Karar Destek",
    "version": "19.0.3.7.0",
    "category": "Productivity/AI",
    "license": "LGPL-3",
    "depends": ["base", "web", "mail",
                "sale_management", "purchase", "stock", "account", "mrp"],
    "external_dependencies": {"python": ["requests"]},
    "data": [
        "security/patron_security.xml",
        "security/ir.model.access.csv",
        "data/patron_config_data.xml",
        "data/patron_alert_data.xml",
        "views/...",
    ],
    "assets": {
        "web.assets_backend": [
            "patron/static/lib/chart.min.js",
            "patron/static/src/scss/patron_chat.scss",
            "patron/static/src/js/**/*.js",
            "patron/static/src/xml/**/*.xml",
        ],
    },
    "application": True,
}
```

### 10.2.1 Sürüm Numaralandırma
Semantik versiyonlama: `<odoo>.<major>.<minor>.<patch>` →
`19.0.3.7.0`. Patch bump UI/küçük düzeltme; minor bump tool ekleme;
major bump şema değişikliği. Migration dosyaları `migrations/<v>/`
altına yerleşir.

### 10.2.2 Bağımlılıklar
- `sale_management`, `purchase`, `stock`, `account`, `mrp`: tool
  sorgularının ihtiyaç duyduğu modeller (sale.order, purchase.order,
  stock.quant, account.move, mrp.production)
- `mail`: gelecek bildirim entegrasyonu için (şimdilik kullanılmıyor
  ama kaldırmıyoruz)
- `requests`: Ollama HTTP istekleri için tek harici Python paketi

## 10.3 Controller Katmanı

`controllers/main.py` dış dünyaya **üç endpoint** açar:

| Endpoint | Method | Auth | Amaç |
|----------|--------|------|------|
| `/patron/ask` | POST (JSON-RPC) | user + Patron group | Soru → cevap |
| `/patron/health` | GET (JSON) | user | Ollama sağlık kontrolü |
| `/patron/download/<token>` | GET (binary) | user | Export dosyası indir |

### 10.3.1 `/patron/ask` İskelet
```python
@http.route("/patron/ask", type="json", auth="user", methods=["POST"])
def patron_ask(self, **payload):
    if not request.env.user.has_group("patron.group_patron_user"):
        raise AccessError(_("PATRON! erişimi yok."))

    question = (payload.get("question") or "").strip()
    mode = payload.get("mode")                      # "fast"/"auto"/"agent"/None
    session_token = payload.get("session_token")

    conversation = self._get_or_create_conversation(session_token)
    orchestrator = request.env["patron.orchestrator"]

    result = orchestrator.handle(question, mode=mode, conversation=conversation)
    self._persist_message(conversation, "user", question)
    self._persist_message(conversation, "assistant", result.text,
                          tool_name=result.tool_name,
                          chart=result.chart, table=result.table)

    return {
        "log_id": result.log_id,
        "session_token": conversation.session_token,
        "text": result.text,
        "highlights": result.highlights,
        "chart": result.chart,
        "table": result.table,
        "intent": result.intent_dict,
        "duration_ms": result.duration_ms,
        "tokens": result.tokens,
        "ok": True,
    }
```

### 10.3.2 İndirme Akışı
Export tool'ları `content_b64` döner; controller bu bytes'ı
geçici bir token ile saklar (`ir.attachment` veya bellek cache),
UI download butonu `/patron/download/<token>` ile çeker. MIME
type orijinal tool dönüşünden gelir.

## 10.4 Servis Katmanı (AbstractModel)

`services/` altındaki sınıflar Odoo `AbstractModel` türevidir;
veritabanı tablosu yoktur ama `env["patron.orchestrator"]` ile
çağrılırlar. Bu seçim:
- ORM bağlamına doğal erişim (`self.env`)
- Test/mock kolaylığı
- Modül bağımlılığı zinciri Odoo loader'a delege

### 10.4.1 `patron.orchestrator`
```python
class PatronOrchestrator(models.AbstractModel):
    _name = "patron.orchestrator"

    def handle(self, question, mode=None, conversation=None):
        config = self.env["patron.config"].get_singleton()
        mode = mode or config.default_mode

        if mode == "fast":
            return self._fast_path(question, config)
        if mode == "agent":
            return self._agent_path(question, conversation, config)
        return self._auto_path(question, conversation, config)
```

### 10.4.2 `patron.llm.client`
```python
class PatronLLMClient(models.AbstractModel):
    _name = "patron.llm.client"

    def chat(self, messages, tools=None, temperature=0.0, num_ctx=4096, timeout=60):
        config = self.env["patron.config"].get_singleton()
        payload = {
            "model": config.ollama_model,
            "messages": messages,
            "options": {"temperature": temperature, "num_ctx": num_ctx},
            "stream": False,
        }
        if tools:
            payload["tools"] = tools
        r = requests.post(f"{config.ollama_url}/api/chat",
                          json=payload, timeout=timeout)
        r.raise_for_status()
        return self._parse_response(r.json())
```

`_parse_response` Ollama'nın `message.tool_calls` ya da
`message.content` alanını standart bir Python objesine çevirir.

## 10.5 Frontend: OWL 2 Chat Bileşeni

`static/src/js/patron_chat.js` ana bileşen. Odoo 19 OWL 2
çerçevesinden faydalanır:

```javascript
import { Component, useState, onMounted, onWillStart } from "@odoo/owl";
import { rpc } from "@web/core/network/rpc";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";

export class PatronChat extends Component {
    static template = "patron.PatronChat";
    static components = { PatronChartCanvas };

    setup() {
        this.notification = useService("notification");
        this.state = useState({
            messages: [],
            input: "",
            isSending: false,
            mode: "auto",
            ollama: { ok: null, model: null, url: null },
            sessionToken: null,
        });
        onWillStart(() => this._healthcheck());
        onMounted(() => this._scrollToBottom());
    }

    async onSend() {
        const q = this.state.input.trim();
        if (!q || this.state.isSending) return;
        this.state.isSending = true;
        this.state.messages.push({ role: "user", content: q });
        this.state.input = "";
        try {
            const res = await rpc("/patron/ask", {
                question: q, mode: this.state.mode,
                session_token: this.state.sessionToken,
            });
            this.state.sessionToken = res.session_token;
            this.state.messages.push({
                role: "assistant", content: res.text,
                chart: res.chart, table: res.table,
                highlights: res.highlights,
            });
        } catch (e) {
            this.notification.add(_t("Cevap üretilemedi."), { type: "danger" });
        } finally {
            this.state.isSending = false;
            this._scrollToBottom();
        }
    }
}
```

### 10.5.1 Odoo 19 RPC Notu
Odoo 19'da `rpc` artık `useService("rpc")` ile değil,
`@web/core/network/rpc`'den **doğrudan import** edilir. Bu
değişiklik 18→19 migrasyonunda en sık tökezleten noktadır.

### 10.5.2 Sağlık Kontrolü ve Retry
`_healthcheck()` ilk yüklemede `/patron/health` GET çağrısı yapar;
sonuç `state.ollama` üzerinde tutulur. Ollama down ise:
- Banner "Ollama bağlı değil" gösterir
- Textarea + send butonu disabled
- "Tekrar Dene" butonu `onRetryOllama()` ile sağlık kontrolünü
  yeniden çalıştırır

Bu pattern UI'nin Ollama olmadan **yapılı bir hata durumunda**
kalmasını sağlar — kullanıcı hata mesajını görür, körü körüne
istek atmaz.

### 10.5.3 Chart.js Entegrasyonu
`PatronChartCanvas` ayrı bir bileşen; `chart` prop'u JSON şema
alır, `chart.min.js` ile render eder. Chart.js global `Chart`
nesnesi olarak `web.assets_backend` üzerinden yüklenir (vendored,
`static/lib/`).

## 10.6 OWL Şablon (XML)

`static/src/xml/patron_chat.xml`:

```xml
<templates xml:space="preserve">
    <t t-name="patron.PatronChat">
        <div class="patron-chat">
            <div class="patron-chat__header">
                <span>PATRON!</span>
                <select t-model="state.mode">
                    <option value="fast">Hızlı</option>
                    <option value="auto">Otomatik</option>
                    <option value="agent">Ajan</option>
                </select>
                <span t-if="state.ollama.ok === false" class="text-danger">
                    Ollama bağlı değil
                    <button t-on-click="onRetryOllama">Tekrar Dene</button>
                </span>
            </div>
            <div class="patron-chat__messages" t-ref="msglist">
                <t t-foreach="state.messages" t-as="m" t-key="m_index">
                    <div t-att-class="'patron-msg patron-msg--' + m.role">
                        <pre t-esc="m.content"/>
                        <PatronChartCanvas t-if="m.chart" data="m.chart"/>
                        <PatronTable t-if="m.table" data="m.table"/>
                    </div>
                </t>
            </div>
            <div class="patron-chat__input">
                <textarea t-model="state.input"
                          t-on-keydown="onKeydown"
                          t-att-disabled="state.isSending or state.ollama.ok === false"/>
                <button t-on-click="onSend"
                        t-att-disabled="state.isSending or state.ollama.ok === false">
                    Gönder
                </button>
            </div>
        </div>
    </t>
</templates>
```

## 10.7 SCSS Düzeni

`patron_chat.scss` WhatsApp benzeri bir sohbet kartı oluşturur:
- Kullanıcı mesajları sağa yaslı, mavi balon
- Asistan mesajları sola yaslı, gri balon
- Tool/sistem mesajları küçük, italik
- Maksimum yükseklik + scroll
- Mobil < 480px responsive sınırlı (§14.2.7'de gelecek iyileştirme)

## 10.8 Ollama Entegrasyon Detayları

### 10.8.1 Endpoint Seçimi
- `/api/generate` (eski, tekil) yerine `/api/chat` (mesaj listesi)
  kullanılır — ChatML uyumlu, tool-calling destekli
- `stream=False` ile tek seferde tam yanıt alınır (UX'te streaming
  yerine "yazıyor..." indikator)

### 10.8.2 Tool-Calling Formatı
Ollama, OpenAI function-calling formatına yakındır:
```json
{
  "model": "qwen2.5:7b",
  "messages": [...],
  "tools": [
    {"type": "function", "function": {"name": "...", "parameters": {...}}}
  ]
}
```
Yanıt:
```json
{"message": {"role": "assistant",
             "tool_calls": [{"function": {"name": "...", "arguments": {...}}}]}}
```

### 10.8.3 Donanım Profili
Geliştirme: Windows 11, 16 GB RAM, CPU only, NVIDIA GPU yok.
- Model yükleme: ~10 sn (ilk istek)
- 7B inference: ~3-5 sn / kısa cevap, 8-15 sn / uzun
- Modelleri preload etmek için Ollama background process açık tutulur

## 10.9 Test Altyapısı

`tests/` altındaki 13 birim test Odoo standart `TransactionCase`
kullanır:

```bash
.\venv\Scripts\python.exe odoo-bin -c odoo.conf -d odoo19_v1 \
    --test-tags=patron --stop-after-init -u patron
```

Sonuç (son koşum 2026-04-25): **0 fail, 0 error / 13 test**.

Test kapsamı:
- `test_tool_registry.py` — registry tutarlılığı, schema dönüşü
- `test_export_tools.py` — meta-tool re-dispatch + self-reference
- `test_alerts.py` — alert kural değerlendirme

LLM çağrıları mock'lanır (Ollama'ya bağımlılık yok). Test koşumu
~12 saniye.

## 10.10 Eval Altyapısı

`scripts/run_eval.py` — toplu sorgu otomasyonu:
- 100 soruluk altın kümeyi sırayla `/patron/ask`'a gönderir
- JSONL çıktı + `summary.json` (count, success, P50/P95/Max)

`scripts/label_eval.py` — interaktif etiketleme:
- 4 etiket: `tool_correct`, `hallucination`, `quality (1-5)`, `notes`
- Otomatik öneri: sayı kaçağı + tool uyumsuzluğu
- Resume desteği

`scripts/build_zip.py` — paketleme:
- AST ile manifest sürüm okuma
- `__pycache__`, `.git`, `dist`, `eval/runs/` exclusion
- Smoke build: 76 dosya, 272.8 KB

## 10.11 Uygulama Bağlamı: Geliştirme Pratikleri

### 10.11.1 Geliştirme Döngüsü
1. Odoo dev mode (`--dev=all`) başlat
2. Kod değiştir
3. F5 (browser) — XML/JS değişikliklerinde modül upgrade gerekmez
4. Python değişiklikleri için `-u patron` ile restart

### 10.11.2 Audit Trail (PROGRESS.md)
Her geliştirme seansı `PROGRESS.md`'ye yazılır:
- Tarih, gün numarası, sürüm hedefi
- Yapılanlar listesi
- Bir sonraki seans planı

26 seans / 23 gün boyunca toplam ~700 satırlık bir kayıt birikti.
Bu pratiğin tezsel değeri: süreç şeffaflığı, atlanmış kararların
geri kazanılması, "neden bu kararı aldık" sorusuna ham log cevabı.

### 10.11.3 Conventional Commits (Türkçe)
Commit mesajları TR konvansiyon: `belge:`, `ekle:`, `düzelt:`,
`refaktör:`, `test:`. Her commit doğrudan push (auto-push pattern).

### 10.11.4 Memory ve CLAUDE.md
Geliştirme sürecinde Claude Code AI asistanı kullanıldı; pattern'ler
ve kararlar `~/.claude/memory/` altında tutuldu (Odoo 19 grup API,
RPC import değişikliği, migration kuralları). Bu memory dosyaları
projenin **tekrarlanabilirliği** için akademik açıdan ilginçtir
ancak ana tezin kapsamı dışındadır.

## 10.12 Bölüm Çıkışı

Implementation tarafı şu mesajı verir: PATRON!'un mimari kararları
**kod düzeyinde uygulanabilirdir**, ezici operasyonel karmaşıklık
gerektirmez. Standart Odoo modül anatomisi + OWL 2 reaktif UI +
HTTP Ollama çağrısı = çalışan, test edilebilir, paketlenebilir
bir sistem. Sonraki bölüm bu sistemin gerçek senaryolardaki
davranışını gösterir.
