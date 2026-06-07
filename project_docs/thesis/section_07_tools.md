# §7 Tool Sistemi ve Registry

PATRON!'un LLM'i ERP veriyle buluşturan ara katmana **tool sistemi**
denir. Bu bölüm tool'ların ortak iskeleti, kayıt mekaniği, çağrı
sözleşmesi ve özel iki "meta-tool"un (`export_to_excel/pdf`)
tasarımını ele alır. Tüm 17 tool'un ayrıntılı kataloğu Ek A'dadır.

## 7.1 Tool Nedir?

PATRON! bağlamında bir **tool** şu üçlüdür:

1. **Şema** — JSON Schema ile tanımlı parametre listesi (ne sorulabilir)
2. **Açıklama** — LLM'in tool'u doğru durumlarda seçmesi için TR metin
3. **Yürütücü** — `run(**params)` Python fonksiyonu, salt-okunur ORM çağrısı yapar

Tool, OpenAI/Ollama "function calling" deseninin Odoo modülü içinde
yaşayan halidir. LLM doğrudan tool'u **çağırmaz**; sadece "şu adı şu
parametrelerle çağırın" der; gerçek çağrıyı orchestrator yapar.

## 7.2 BaseTool: Ortak İskelet

Tüm tool'lar `patron.base.tool` (Odoo `AbstractModel`) sınıfından
türer. Bu temel:

```python
class PatronBaseTool(models.AbstractModel):
    _name = "patron.base.tool"

    tool_name = ""                # "get_sales_summary"
    tool_description = ""         # LLM'e gösterilecek TR açıklama
    json_schema = {}              # parameters JSON Schema

    @api.model
    def get_schema(self):
        """Ollama tools listesinde tek bir girdi."""
        return {"type": "function", "function": {
            "name": self.tool_name,
            "description": self.tool_description,
            "parameters": self.json_schema,
        }}

    @api.model
    def execute(self, arguments):
        """Süre ölç, hatayı yakala, sözleşmeli dönüş üret."""
        ...

    @api.model
    def run(self, **params):
        raise NotImplementedError
```

`execute()`'in dönüşü her tool için **aynı şekildedir** (tek tip
sözleşme):

```json
{
  "status": "success" | "error",
  "data":   <tool-specific dict> | null,
  "error":  null | "<mesaj>",
  "latency_ms": <int>,
  "tool_name": "<adı>"
}
```

Bu sözleşmenin önemi:
- Orchestrator hiçbir tool'un iç detayını bilmek zorunda değil
- LLM'e tek tip JSON döner (parsing kolay)
- Hata yakalaması merkezde (her tool'da `try/except` tekrarlanmaz)
- Süre ölçümü tek noktada (P50/P95 metrikleri için doğal)

## 7.3 Yardımcı Soyutlamalar

`BaseTool` ek olarak iki tool-arası tekrarı önler:

### 7.3.1 `_resolve_period(period, start_date, end_date)`
ERP sorularının çoğu zaman aralığı parametresi alır. "today",
"week", "month", "prev_month", "year" enum değerlerini gerçek
tarih aralığına çevirir; enum tanınmazsa `start_date`/`end_date`
fallback. Bu yardımcı her tool'da aynı kodu tekrarlamayı önler.

### 7.3.2 Stratejik Logging
`_logger.info("PATRON! tool '%s' çalıştı (latency=%dms)", ...)`
ile ilan edilen log satırları, `patron.message.tool_result` JSON'unun
yanı sıra **işlemsel hata avı** için sistem yöneticisine açık
kanal sağlar.

## 7.4 Tool Registry

Tool'ları otomatik **keşfetmek** için bir registry servisi vardır:
`patron.tool.registry` (`tools/tool_registry.py`).

### 7.4.1 Yapı
```python
class PatronToolRegistry(models.AbstractModel):
    _name = "patron.tool.registry"

    KNOWN_TOOLS = {
        "get_sales_summary": "patron.tool.get_sales_summary",
        "get_top_customers": "patron.tool.get_top_customers",
        # ... 17 satır
        "export_to_excel": "patron.tool.export_to_excel",
        "export_to_pdf":   "patron.tool.export_to_pdf",
    }

    @api.model
    def get_all_schemas(self):
        return [self.env[m].get_schema() for m in self.KNOWN_TOOLS.values()]

    @api.model
    def dispatch(self, tool_name, arguments=None):
        if tool_name not in self.KNOWN_TOOLS:
            return {"status": "error", "error": f"Bilinmeyen tool: {tool_name}", ...}
        return self.env[self.KNOWN_TOOLS[tool_name]].execute(arguments or {})
```

### 7.4.2 Tek Doğru Yer Prensibi
"Magic" yok — yeni tool eklemek için **iki adım**:

1. `tools/get_<adı>.py` dosyası: `BaseTool` türevi, `tool_name`,
   `tool_description`, `json_schema`, `run()` doldur
2. `tool_registry.py` `KNOWN_TOOLS` sözlüğüne **tek satır** ekle

`__init__.py` Python import'u keşfeder; Odoo modeli kaydı otomatik;
LLM şeması otomatik; dispatch otomatik. Yeni tool eklemek için 30
dakikadan fazla sürmez.

### 7.4.3 Performans Notu
`get_all_schemas()` her ReAct turunda çağrılır. 17 tool için cost
ihmal edilebilir (~5 ms), ama tool sayısı 50+'ya çıktığında bir
class-level cache eklenmesi önerilir (§14.3 teknik borç).

## 7.5 Meta-Tool Pattern: `export_to_excel` / `export_to_pdf`

PATRON!'un en özgün tool deseni budur. Sıradan tool'lar ERP
verisini çeker; meta-tool **başka bir tool'un** çıktısını dönüştürür.

### 7.5.1 Sorun
"Bu ay en çok satılan 5 ürünü Excel olarak indir" sorgusu iki
işlem gerektirir:
1. Veriyi al (`get_sales_by_product`)
2. Excel'e dönüştür

İki ayrı endpoint yazsaydık, kullanıcının "az önce sorduğum
veriyi tekrar gönder" beklentisini frontend yönetmek zorunda kalırdı.

### 7.5.2 Çözüm: Re-Dispatch
`export_to_excel` parametre olarak `source_tool` ve onun argümanlarını
alır. İçinde **registry üzerinden** kaynak tool'u dispatch eder:

```python
class ExportToExcel(models.AbstractModel):
    _name = "patron.tool.export_to_excel"
    _inherit = "patron.base.tool"

    tool_name = "export_to_excel"
    json_schema = {
        "type": "object",
        "properties": {
            "source_tool": {"type": "string", "description": "Veri sağlayan tool adı"},
            "arguments":   {"type": "object", "description": "Kaynak tool argümanları"},
            "filename":    {"type": "string", "description": "İsteğe bağlı dosya adı"},
        },
        "required": ["source_tool"],
    }

    def run(self, source_tool, arguments=None, filename=None):
        if source_tool == self.tool_name:                  # self-reference koruması
            raise UserError("export_to_excel kendini çağıramaz.")
        if source_tool not in ["get_sales_summary", ...]:  # whitelist
            raise UserError(f"Desteklenmeyen kaynak tool: {source_tool}")

        result = self.env["patron.tool.registry"].dispatch(source_tool, arguments)
        if result["status"] != "success":
            return result                                  # hatayı şeffaf geçir

        # xlsxwriter ile data → bytes
        xlsx_bytes = self._to_xlsx(result["data"])
        return {
            "filename":  filename or f"{source_tool}.xlsx",
            "mimetype":  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "content_b64": base64.b64encode(xlsx_bytes).decode(),
            "row_count": len(result["data"].get("rows", [])),
        }
```

### 7.5.3 Tasarım Yenilikleri
- **Self-reference koruması**: `export_to_excel("export_to_excel")`
  sonsuz döngüye girmez
- **Whitelist**: meta-tool sadece "anlamı olan" kaynakları dispatch
  eder; rastgele tool çağrılamaz
- **Şeffaf hata**: kaynak tool error dönerse meta-tool aynı error
  şemasıyla geçirir
- **Composable**: gelecekte `export_to_pdf` aynı deseni izler;
  `compress_to_zip(export_to_excel(...))` gibi çok katlı zincir
  mümkün

### 7.5.4 LLM Açısından Faydası
Tek bir kullanıcı isteği = tek bir tool çağrısı. LLM iki ayrı tool'u
("önce veri, sonra Excel") doğru sırayla çağırma yükünden kurtulur.
Bu doğrudan **tool seçim doğruluğunu** artırır (§12.2).

`architecture.md` D5 sequence diyagramı tüm akışı görselleştirir.

## 7.6 17 Tool Kategori Özetleri

Detayları Ek A'da; burada özet:

| Kategori | Tool Sayısı | Örnekler |
|----------|-------------|----------|
| Satış | 4 | `get_sales_summary`, `get_sales_by_product`, `get_top_customers`, `get_recent_orders` |
| Stok | 2 | `get_stock_levels`, `get_low_stock_alert` |
| Satın alma | 1 | `get_purchase_summary` |
| Muhasebe | 4 | `get_accounting_summary`, `get_cashflow_summary`, `get_customer_balance`, `get_supplier_balance` |
| Vade | 1 | `get_overdue_invoices` |
| Fatura | 1 | `get_invoices_by_partner` |
| Üretim | 2 | `get_mrp_summary`, `get_production_pipeline` |
| Export (meta) | 2 | `export_to_excel`, `export_to_pdf` |

## 7.7 Tasarım Zorlukları ve Çözümleri

### 7.7.1 Zaman İfadelerinin Türkçe Çeşitliliği
"geçen ay" / "geçtiğimiz ay" / "bir önceki ay" / "önceki ay" hepsi
aynı niyettir. `_resolve_period` enum'da `prev_month` tek bir
değerdir; intent classifier ve LLM bu tek değere yönlendirir.
Bu birleştirme tezsel değil, mühendislik gerekliliği.

### 7.7.2 İsim Çıkarımı (Müşteri/Ürün)
"Acme Corp'a ne kadar fatura kestik" sorusu için
`get_invoices_by_partner(partner_name="Acme Corp")` bekleniyor.
LLM çoğunlukla doğru çıkarsar ama yazım hataları ve fuzzy match
sorunlu. Tool tarafında `name` üzerinden `ilike` araması yapılır;
birden fazla eşleşmede en yüksek skorlu döner. Kesin değil, ama
operasyonel olarak yeterli.

### 7.7.3 Çıktı Hacmi Sınırlaması
Bazı sorular binlerce satır döndürebilir. Her tool default `limit=50`
ve `max_limit=200` uygular. LLM'e gönderilen JSON makul boyutta kalır.

### 7.7.4 Çoklu Şirket Bağlamı
`env.company.id` üzerinden ORM domain'e otomatik eklenir; tek bir
kullanıcı yanlışlıkla başka şirketin verisini göremez.

## 7.8 Test Edilebilirlik

13 birim testin 7'si tool sistemini doğrular:
- `test_tool_registry.py` — `KNOWN_TOOLS` tutarlılığı, schema dönüşü
- `test_export_tools.py` — meta-tool re-dispatch + self-reference koruması
- Tool-spesifik testler dolaylı olarak smoke benzeri çalışır

Tool eklemek için yeni testin yazılması zorunlu değildir, ama
önerilir; en azından `dispatch(name, args)` smoke testi yeterlidir.

## 7.9 Bölüm Çıkışı

Tool sistemi PATRON!'un **genişletilebilirlik omurgasıdır**:
- Tek bir BaseTool sınıfı + standart sözleşme
- Registry ile O(1) dispatch
- Meta-tool ile composition (yeni dönüşümler ucuz)
- 30 dk'dan az "yeni tool ekle" döngüsü

Sonraki bölüm bu tool'ları **ne zaman ve hangi sırada** çağıracağına
karar veren orchestrator'ı anlatır.
