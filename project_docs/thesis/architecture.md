# PATRON! Mimari Diyagramları (Mermaid)

Tezde §4 (Mimari) ve §10 (Implementation) bölümlerinde kullanılacak
diyagramlar. Mermaid sözdiziminde — GitHub doğal render eder; PDF
ihtiyacı için `mmdc -i architecture.md -o ...` ile PNG/SVG çıkarılabilir.

---

## D1 — Bileşen Diyagramı (yüksek seviye)

```mermaid
graph TB
    subgraph "Tarayıcı (Patron kullanıcısı)"
        UI[OWL 2 Chat<br/>patron_chat.js]
    end

    subgraph "Odoo 19 Backend"
        CTRL[Controller<br/>/patron/ask, /patron/alerts]
        AGENT[Agent<br/>patron.agent — ReAct döngüsü]
        ORCH[Orchestrator<br/>fast / auto / agent]
        REG[Tool Registry<br/>17 KNOWN_TOOLS]
        TOOLS[Tools<br/>get_*, export_*]
        DATA[Data Service<br/>patron.data.service]
        REPORT[Report Service<br/>xlsxwriter + reportlab]
        ALERT[Alert<br/>patron.alert + cron]
        MEM[Conversation<br/>patron.message]
        ORM[(Odoo ORM<br/>sale, stock, account, mrp, purchase)]
        ATT[(ir.attachment)]
    end

    subgraph "Yerel servis"
        OLLAMA[Ollama<br/>qwen2.5:7b @ :11434]
    end

    UI -- "JSON-RPC" --> CTRL
    CTRL --> ORCH
    ORCH -- "fast" --> DATA
    ORCH -- "agent / auto" --> AGENT
    AGENT --> REG
    REG --> TOOLS
    TOOLS --> DATA
    TOOLS --> REPORT
    DATA --> ORM
    REPORT --> ATT
    AGENT -- "LLM çağrı" --> OLLAMA
    ALERT -- "cron tetikleme" --> ORM
    ALERT -- "event kaydı" --> ORM
    CTRL -- "uyarılar" --> UI
    AGENT --> MEM

    classDef readonly fill:#e8f5e9,stroke:#2e7d32
    classDef llm fill:#fff3e0,stroke:#ef6c00
    class ORM readonly
    class OLLAMA llm
```

---

## D2 — Tek Sorgu Sequence (auto modu, ERP sorusu)

```mermaid
sequenceDiagram
    participant U as Kullanıcı
    participant UI as OWL Chat
    participant C as Controller
    participant O as Orchestrator
    participant A as Agent
    participant T as Tool (get_sales_summary)
    participant D as Data Service
    participant L as Ollama (qwen2.5)

    U->>UI: "Bu ayki satışlarımız?"
    UI->>C: POST /patron/ask
    C->>O: route(question, mode=auto)
    O-->>O: intent=sales_summary (ERP)
    O->>A: handle_with_agent
    A->>L: ReAct prompt + tool list
    L-->>A: tool_call(get_sales_summary, {period:"month"})
    A->>T: dispatch
    T->>D: fetch(intent="sales_summary")
    D-->>T: {order_count, total_amount, ...}
    T-->>A: {status:success, data:{...}}
    A->>L: tool_result + "Şimdi cevap üret"
    L-->>A: TR doğal dil cevap
    A-->>C: {text, highlights, table}
    C-->>UI: response.json
    UI-->>U: Baloncukta cevap (≤4 sn)
```

---

## D3 — ReAct Döngüsü (Agent içi)

```mermaid
flowchart TB
    START([Kullanıcı sorusu]) --> SYS[System prompt + tool listesi]
    SYS --> LLM1[LLM çağrısı 1<br/>think + plan]
    LLM1 -- "tool_call var" --> EXEC[Registry.dispatch]
    LLM1 -- "doğrudan cevap" --> END1([Cevap döndür])
    EXEC --> RESULT[Tool sonucu]
    RESULT --> SHAPE[L2: Veri şekli kısıtı]
    SHAPE --> LLM2[LLM çağrısı 2<br/>cevap üret]
    LLM2 --> POSTFILTER[L3: Sayı doğrulama]
    POSTFILTER -- "uyumlu" --> END2([Cevap döndür])
    POSTFILTER -- "halüsinasyon" --> RETRY{<3 deneme}
    RETRY -- evet --> LLM2
    RETRY -- hayır --> SAFE[Güvenli özet]
    SAFE --> END3([Cevap döndür])

    classDef defense fill:#ffebee,stroke:#c62828
    class SHAPE,POSTFILTER defense
```

---

## D4 — Anti-Halüsinasyon 3 Katman Savunma

```mermaid
graph LR
    INPUT[Kullanıcı sorusu] --> L1{L1<br/>Intent override<br/>anahtar kelime}
    L1 -- "kesin niyet" --> SKIP[Doğrudan tool seç]
    L1 -- "belirsiz" --> AGENT
    AGENT[Agent → tool sonucu] --> L2{L2<br/>Veri shape kısıtı<br/>JSON Schema}
    L2 -- "geçerli" --> LLM[LLM cevap üret]
    L2 -- "hatalı" --> ERR1[Hata cevabı]
    LLM --> L3{L3<br/>Post-filter<br/>sayı doğrula}
    L3 -- "uyumlu" --> OUT[Final cevap]
    L3 -- "uydurma" --> RETRY[Yeniden üret]
    RETRY --> LLM

    classDef def fill:#ffebee,stroke:#c62828
    class L1,L2,L3 def
```

---

## D5 — Export (meta-tool) Akışı

```mermaid
sequenceDiagram
    participant A as Agent
    participant E as export_to_excel
    participant R as Registry
    participant S as get_sales_summary
    participant RS as Report Service
    participant AT as ir.attachment

    A->>E: dispatch(source_tool="get_sales_summary", title=...)
    E->>R: KNOWN_TOOLS["get_sales_summary"]?
    R-->>E: ✓ var
    E->>R: dispatch source
    R->>S: run(period="month")
    S-->>R: rows
    R-->>E: rows
    E->>RS: build_xlsx(title, rows, columns)
    RS-->>E: bytes
    E->>AT: create({datas, name, mimetype})
    AT-->>E: id
    E-->>A: {download_url, filename, size_bytes, attachment_id}
```

---

## D6 — Veri Modeli (ER, basitleştirilmiş)

```mermaid
erDiagram
    PATRON_CONFIG ||--o{ PATRON_QUERY_LOG : "kayıt"
    PATRON_MESSAGE }|--|| PATRON_CONVERSATION : "ait"
    PATRON_ALERT ||--o{ PATRON_ALERT_EVENT : "tetikler"
    PATRON_QUERY_LOG }|..|{ RES_USERS : "kullanıcı"

    PATRON_CONFIG {
        char ollama_url
        char ollama_model
        int max_history_messages
    }
    PATRON_CONVERSATION {
        char session_token PK
        many2one user_id
        datetime started_at
    }
    PATRON_MESSAGE {
        many2one conversation_id FK
        selection role "user|assistant|tool"
        text content
        json payload
    }
    PATRON_ALERT {
        char name
        selection rule_type "stock_low|overdue|revenue_drop"
        float threshold
        boolean active
        datetime last_run
        int last_hit_count
    }
    PATRON_ALERT_EVENT {
        many2one alert_id FK
        datetime triggered_at
        char summary
        json payload
        boolean acknowledged
    }
```

---

## Render

```bash
# Markdown'dan PNG'e (Node 18+ + mermaid-cli)
npm install -g @mermaid-js/mermaid-cli
mmdc -i project_docs/thesis/architecture.md -o project_docs/scenarios/screenshots/21_mimari.png
```
