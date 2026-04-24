# Senaryo 5 — Nakit Akışı Tahmini

**Kullanıcı Rolü:** Patron
**Veri Önkoşulu:** `account.move` (müşteri fat. + tedarikçi fat.) son 90 gün
**Beklenen Süre:** < 5 saniye

## Kullanıcı Sorusu

> "Önümüzdeki 30 günde nakit durumumuz ne olacak?"

## Beklenen Intent & Tool Çağrısı

- **Intent:** `cash_flow_forecast`
- **Tool:** `get_cash_flow`
- **Args:** `{"forecast_days": 30}`

## Beklenen Tool Çıktısı (özet)

```json
{
  "status": "success",
  "data": {
    "forecast_days": 30,
    "expected_inflow": 420000.00,
    "expected_outflow": 285000.00,
    "net_position": 135000.00,
    "overdue_receivables": 28500.00,
    "currency": "TRY"
  }
}
```

## Beklenen LLM Cevabı (şablon)

> Önümüzdeki 30 günde **420.000 ₺** tahsilat, **285.000 ₺** ödeme bekleniyor.
> Net nakit pozisyonu **+135.000 ₺**. Ancak **28.500 ₺** vadesi geçmiş alacak
> var, takip etmenizi öneririm.

## UI Kontrol Noktaları

- [ ] Net pozisyon pozitifse yeşil, negatifse kırmızı vurgu
- [ ] "Vadesi geçmiş" satırı ayrı uyarı rengi (sarı)
- [ ] "Detaylı liste ister misiniz?" follow-up önerisi
- [ ] Para birimi TRY olarak gösteriliyor

## Uç Durumlar

- **Veri yok** → "Son 30 günde kayıtlı fatura bulunamadı" yanıtı
- **Sadece çıkış var** → net negatif, kırmızı uyarı + tedbir önerisi
- **Çok büyük değer (> 10M)** → bilimsel notasyon yerine "10,5 Mn ₺" formatı

## Ekran Görüntüsü

[EKRAN GÖRÜNTÜSÜ: screenshots/senaryo_5_nakit_akisi.png — yanıt + renk kodlu değerler]

## Tez'de Vurgulanacak

- Zaman serisi projeksiyonu (mevcut vadeler baz alınır, ML tahmin yok)
- Birden fazla ORM kaynağı: `account.move` + `account.payment`
- Türkçe finansal terminoloji (tahsilat, vade, net pozisyon)
