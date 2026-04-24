# Senaryo 2 — En Çok Satan Ürünler + Grafik

**Kullanıcı Rolü:** Patron
**Veri Önkoşulu:** En az 5 farklı ürün içeren onaylı sipariş geçmişi
**Beklenen Süre:** < 6 saniye (2 tool + grafik render)

## Kullanıcı Sorusu

> "En çok satan 5 ürünü grafikle göster."

## Beklenen Intent & Tool Zinciri

1. **Tool:** `get_top_products`
   - **Args:** `{"limit": 5, "period": "month"}`
2. **Tool:** `generate_chart`
   - **Args:** `{"type": "bar", "labels": [...], "data": [...], "title": "En Çok Satan 5 Ürün"}`

## Beklenen Tool Çıktısı

```json
{
  "status": "success",
  "data": {
    "products": [
      {"name": "Ürün A", "qty": 128, "revenue": 45200.00},
      {"name": "Ürün B", "qty": 97, "revenue": 38450.00}
    ],
    "chart_config": { "type": "bar", "data": { "labels": [...], "datasets": [...] } }
  }
}
```

## Beklenen LLM Cevabı (şablon)

> Son 30 günün en çok satan 5 ürünü aşağıdaki grafikte görülüyor. **Ürün A**
> 128 adetle lider, onu **Ürün B** 97 adetle takip ediyor. Detaylı tablo isterseniz
> Excel'e aktarabilirim.

## UI Kontrol Noktaları

- [ ] Chart.js canvas render oluyor (bar chart)
- [ ] Tooltip TR para birimi gösteriyor
- [ ] Ürün etiketleri 20 karakter sonra kırpılıyor
- [ ] Cevaba "Excel'e aktar" çağrısı ekli

## Ekran Görüntüsü

[EKRAN GÖRÜNTÜSÜ: screenshots/senaryo_2_top_urunler.png — chat baloncuğu içinde bar chart]

## Tez'de Vurgulanacak

- Multi-tool ReAct zinciri (veri + görselleştirme)
- OWL 2 içinde Chart.js entegrasyonu
- Agent'ın doğru metrik (qty vs revenue) seçmesi
