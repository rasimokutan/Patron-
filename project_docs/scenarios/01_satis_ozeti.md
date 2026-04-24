# Senaryo 1 — Aylık Satış Özeti

**Kullanıcı Rolü:** Üst düzey yönetici (Patron grubu)
**Veri Önkoşulu:** En az 10 onaylı `sale.order` (son 30 gün)
**Beklenen Süre:** < 4 saniye (qwen2.5:7b, localhost)

## Kullanıcı Sorusu

> "Bu ayki satışlarımız nasıl?"

## Beklenen Intent & Tool Çağrısı

- **Intent:** `sales_summary`
- **Tool:** `get_sales_summary`
- **Args:** `{"period": "month"}`

## Beklenen Tool Çıktısı (özet)

```json
{
  "status": "success",
  "data": {
    "period": "month",
    "order_count": 42,
    "total_amount": 284500.75,
    "average_order": 6773.83,
    "currency": "TRY"
  }
}
```

## Beklenen LLM Cevabı (şablon)

> Bu ay **42 satış siparişi** onaylandı, toplam **284.500,75 ₺** ciro elde edildi.
> Ortalama sipariş tutarı **6.773,83 ₺**. Geçen ayla kıyaslamak ister misiniz?

## UI Kontrol Noktaları

- [ ] Mesaj baloncuğu ≤ 3 satır
- [ ] Para birimi TR formatında (`.` bin ayıracı, `,` ondalık)
- [ ] Alt satırda "Kaynak: 42 sale.order" referansı gözükmeli
- [ ] Cevap < 4 sn içinde tamamlanmalı

## Ekran Görüntüsü

[EKRAN GÖRÜNTÜSÜ: screenshots/senaryo_1_satis_ozeti.png — kullanıcı sorusu + PATRON! cevabı aynı karede]

## Tez'de Vurgulanacak

- Doğal dilden yapılandırılmış tool çağrısına geçiş (ReAct)
- Türkçe para birimi formatlama
- Salt-okunur ORM erişimi, LLM'e veri dışı şey aktarılmıyor
