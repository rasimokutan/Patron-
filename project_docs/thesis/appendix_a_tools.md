# Ek A — PATRON! Tool Kataloğu (17 Tool)

PATRON! sistemindeki tüm araçların (tool) tezdeki referans kataloğudur.
Her tool tek bir veri/işlem alanına yoğunlaşır, salt okunur ORM erişimi
yapar (yalnızca export tool'ları yeni `ir.attachment` kaydı oluşturur),
JSON Schema ile parametrelenir ve standart `{status, data, error}` döner.

> **Kaynak:** `custom_addons/patron/tools/*.py` (sürüm v0.3.6)
> **Registry:** `tools/tool_registry.py` — `KNOWN_TOOLS` listesi

---

## A.1 — Tool Sınıflandırması

| Kategori | Tool sayısı | Amaç |
|----------|-------------|------|
| Satış | 4 | Ciro, müşteri, ürün satış kırılımı |
| Stok | 2 | Anlık seviye + düşük stok |
| Satın Alma | 1 | Tedarikçi alımları özeti |
| Muhasebe | 4 | Bakiye, vade, fatura, P&L |
| Nakit | 1 | İleri yön nakit akışı |
| Üretim | 2 | MRP özeti + pipeline |
| Sipariş | 1 | Son siparişler |
| Export | 2 | Meta-tool: XLSX / PDF |
| **Toplam** | **17** | |

---

## A.2 — Detay Katalog

### A.2.1 Satış (4)

#### `get_sales_summary`
- **Açıklama:** Belirli dönemde satış özeti (sipariş sayısı, toplam, ortalama)
- **Parametreler:** `period` ∈ {today, week, month, quarter, year}
- **ORM kaynak:** `sale.order` (`state=sale|done`)
- **Dönüş:** `{period, order_count, total_amount, average_order, currency}`

#### `get_sales_by_product`
- **Açıklama:** Ürün bazında satış kırılımı (en çok / en az satan)
- **Parametreler:** `period`, `limit` (varsayılan 10), `order_by` ∈ {qty, revenue}
- **ORM kaynak:** `sale.order.line`
- **Dönüş:** `{products: [{name, qty, revenue, ...}], total_revenue}`

#### `get_top_customers`
- **Açıklama:** Ciroya göre en yüksek müşteriler
- **Parametreler:** `period`, `limit` (varsayılan 10)
- **ORM kaynak:** `sale.order` group by `partner_id`
- **Dönüş:** `{customers: [{name, order_count, total_revenue}]}`

#### `get_recent_orders`
- **Açıklama:** Son N satış siparişi (zaman sıralı)
- **Parametreler:** `limit` (varsayılan 10), opsiyonel `partner`
- **ORM kaynak:** `sale.order`
- **Dönüş:** `{orders: [{name, partner, date, amount, state}]}`

### A.2.2 Stok (2)

#### `get_stock_levels`
- **Açıklama:** Anlık ürün stok seviyeleri (qty_available)
- **Parametreler:** `limit`, `min_qty` (filtre)
- **ORM kaynak:** `product.product`
- **Dönüş:** `{products: [{name, qty_available, uom}]}`

#### `get_low_stock_alert`
- **Açıklama:** Stoğu kritik seviyede ürünler
- **Parametreler:** `threshold` (eşik altı miktar)
- **ORM kaynak:** `product.product` where `qty_available < threshold and > 0`
- **Dönüş:** `{critical_products: [{name, qty_available, threshold}]}`

### A.2.3 Satın Alma (1)

#### `get_purchase_summary`
- **Açıklama:** Tedarikçilerden alımların dönem özeti
- **Parametreler:** `period`
- **ORM kaynak:** `purchase.order` (`state in (purchase, done)`)
- **Dönüş:** `{period, order_count, total_amount, currency}`

### A.2.4 Muhasebe (4)

#### `get_customer_balance`
- **Açıklama:** Müşteri alacak bakiyesi
- **Parametreler:** opsiyonel `partner_name`
- **ORM kaynak:** `res.partner` + `account.move.line` (open AR)
- **Dönüş:** `{customers: [{name, total_due, overdue}]}`

#### `get_supplier_balance`
- **Açıklama:** Tedarikçi borç bakiyesi
- **Parametreler:** opsiyonel `partner_name`
- **ORM kaynak:** `res.partner` + `account.move.line` (open AP)
- **Dönüş:** `{suppliers: [{name, total_due, overdue}]}`

#### `get_overdue_invoices`
- **Açıklama:** Vadesi geçmiş faturalar
- **Parametreler:** `min_days_overdue`
- **ORM kaynak:** `account.move` (`invoice_date_due < today` ve ödenmemiş)
- **Dönüş:** `{invoices: [{name, partner, due_date, days_overdue, residual}]}`

#### `get_invoices_by_partner`
- **Açıklama:** Bir cariye ait tüm faturalar
- **Parametreler:** `partner_name` (zorunlu), `limit`
- **ORM kaynak:** `res.partner` + `account.move`
- **Dönüş:** `{partner, invoices: [{name, date, amount, state}]}`

### A.2.5 Muhasebe Özet & Nakit (2)

#### `get_accounting_summary`
- **Açıklama:** Yüksek seviye finansal özet (P&L benzeri)
- **Parametreler:** `period`
- **ORM kaynak:** `account.move` agregasyonları
- **Dönüş:** `{period, revenue, expense, profit, currency}`

#### `get_cashflow_summary`
- **Açıklama:** Mevcut vadelere dayalı ileri yön nakit akışı
- **Parametreler:** `forecast_days` (varsayılan 30)
- **ORM kaynak:** `account.move` (AR + AP)
- **Dönüş:** `{forecast_days, expected_inflow, expected_outflow, net_position, overdue_receivables, currency}`

### A.2.6 Üretim (2)

#### `get_mrp_summary`
- **Açıklama:** MRP üretim emirlerinin dönem özeti
- **Parametreler:** `period`
- **ORM kaynak:** `mrp.production`
- **Dönüş:** `{period, total_orders, completed, in_progress, total_qty}`

#### `get_production_pipeline`
- **Açıklama:** Açık üretim emirlerinin akış durumu
- **Parametreler:** `state_filter` opsiyonel
- **ORM kaynak:** `mrp.production`
- **Dönüş:** `{pipeline: [{name, product, qty, state, scheduled_date}]}`

### A.2.7 Export Meta-Tool (2)

#### `export_to_excel`
- **Açıklama:** Başka bir tool'un çıktısını XLSX'e dönüştürür ve `ir.attachment` üretir
- **Parametreler:**
  - `source_tool` (zorunlu): registry'de var olan başka bir tool adı
  - `source_args`: source tool'un kabul ettiği argümanlar
  - `title`: rapor başlığı
- **Akış:** `dispatch(source_tool, source_args)` → `patron.report.service.build_xlsx()` → attachment
- **Self-reference koruması:** `source_tool == "export_to_excel"` reddedilir
- **Dönüş:** `{download_url, filename, size_bytes, attachment_id, source_tool, message}`

#### `export_to_pdf`
- **Açıklama:** `export_to_excel` ile simetrik, PDF üretir (reportlab)
- **Parametreler:** Aynı
- **Dönüş:** Aynı şema, `mimetype=application/pdf`

---

## A.3 — Genel Çıktı Şeması

Tüm tool'lar registry üzerinden `dispatch` edilince standart sarmalayıcı uygular:

```json
{
  "status": "success" | "error",
  "data":   { /* tool-specific payload */ },
  "error":  "<exception message if status=error>"
}
```

**Hata yakalama:** Registry düzeyinde try/except; tool kendisi exception
fırlatabilir, dispatcher loglar ve `status=error` döndürür.

---

## A.4 — Yeni Tool Eklemek

1. `tools/get_my_thing.py` oluştur:
   ```python
   class GetMyThing(models.AbstractModel):
       _name = "patron.tool.get_my_thing"
       _inherit = "patron.tool.base"
       tool_name = "get_my_thing"
       tool_description = "..."
       json_schema = { ... }
       def run(self, **kwargs): ...
   ```
2. `tools/__init__.py` import et.
3. `tools/tool_registry.py` `KNOWN_TOOLS` listesine ekle.
4. `tests/test_tool_registry.py` `assertGreaterEqual` sayısını güncelle (gerekirse).
5. Modülü `-u patron` ile yenile.
