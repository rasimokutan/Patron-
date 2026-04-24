# Senaryo 3 — Excel Rapor İndirme (Meta-Tool)

**Kullanıcı Rolü:** Patron
**Veri Önkoşulu:** Senaryo 1 veya 2 çalıştırılmış olmalı (aynı konuşma)
**Beklenen Süre:** < 3 saniye

## Kullanıcı Sorusu

> "Bunu Excel olarak ver."

## Beklenen Intent & Tool Çağrısı

- **Intent:** `export_request`
- **Tool:** `export_to_excel`
- **Args:** `{"source_tool": "get_sales_summary", "source_args": {"period": "month"}, "title": "Aylık Satış Özeti"}`

## Meta-Tool Akışı

```
LLM → export_to_excel
         └─ dispatch(get_sales_summary, {period: month})
              └─ data.service ORM
         └─ patron.report.service.build_xlsx(rows, columns)
         └─ save_attachment(bytes, ".xlsx")
         └─ return {download_url, filename, size_bytes}
```

## Beklenen Tool Çıktısı

```json
{
  "status": "success",
  "data": {
    "download_url": "/web/content/1234?download=true",
    "filename": "Aylik_Satis_Ozeti_20260424.xlsx",
    "size_bytes": 5858,
    "attachment_id": 1234,
    "source_tool": "get_sales_summary",
    "message": "Rapor hazır: 42 satır, 5 sütun."
  }
}
```

## Beklenen UI Davranışı

- Mesaj baloncuğu altında yeşil **"Excel İndir (5.7 KB)"** butonu
- Buton tıklandığında tarayıcı indirme tetiklenir
- `ir.attachment` kaydı kalıcı (session kapatılsa da erişilebilir)

## UI Kontrol Noktaları

- [ ] Buton `btn-success` stiliyle render
- [ ] Dosya boyutu KB/MB cinsinden formatlanıyor
- [ ] `download` attribute mevcut → inline açılmıyor
- [ ] Dosya açıldığında başlık + tablo + meta satırı görünür

## Ekran Görüntüsü

[EKRAN GÖRÜNTÜSÜ: screenshots/senaryo_3_excel_export.png — baloncuk + indir butonu]
[EKRAN GÖRÜNTÜSÜ: screenshots/senaryo_3_excel_dosya.png — LibreOffice/Excel'de açılmış hali]

## Tez'de Vurgulanacak

- **Meta-tool deseni**: bir tool, diğerini dispatch ile çağırıyor
- `xlsxwriter` + `ir.attachment` entegrasyonu
- Self-reference koruması (`export_to_excel` kendini çağıramaz)
