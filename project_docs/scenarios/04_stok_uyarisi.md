# Senaryo 4 — Proaktif Stok Uyarısı

**Kullanıcı Rolü:** Patron (arayüze giriş yaptığında)
**Veri Önkoşulu:** En az bir `product.product` için `qty_available < threshold`
**Tetikleyici:** `ir.cron.ir_cron_patron_alert` (günlük) + sayfa açılışı (`_loadAlerts`)

## Arka Plan Akışı

1. Gece 00:00 — cron `patron.alert.evaluate_all()` çalışır.
2. `_eval_stock_low` stok eşiğin altındaki ürünleri listeler.
3. Her hit için `patron.alert.event` kaydı oluşur (`acknowledged=False`).
4. Sabah kullanıcı PATRON! sekmesini açar.
5. `/patron/alerts` çağrısı `onWillStart` içinde yapılır.
6. OWL bileşeni üstte kırmızı-turuncu gradient banner gösterir.

## Beklenen Banner İçeriği

```
⚠ 3 yeni uyarı
  • Stok kritik: Ürün X (kalan 4, eşik 10)
  • Stok kritik: Ürün Y (kalan 2, eşik 10)
  • Vadesi geçmiş: 2 fatura (toplam 18.400 ₺)
[Hepsini onayla]  [Kapat]
```

## UI Kontrol Noktaları

- [ ] Banner mesaj listesinin **üstünde**, chat input'un altında değil
- [ ] Her satırda bireysel "onayla" linki var
- [ ] "Hepsini onayla" → `/patron/alerts/acknowledge` POST
- [ ] Onaydan sonra banner `state.alerts.dismissed=true` ile kaybolur
- [ ] 5'ten fazla uyarı varsa "N tane daha" alt satırı çıkar
- [ ] 0 uyarı → banner hiç render edilmez (`t-if="state.alerts.items.length"`)

## Test Senaryosu (manuel)

1. Admin olarak bir üründe `qty_available` = 3 yap (eşik 10).
2. Patron kullanıcısıyla shell'den: `self.env['patron.alert'].evaluate_all()`
3. PATRON! sekmesini aç → banner görünmeli.
4. "Hepsini onayla" tıkla → banner kaybolsun.
5. Ayarlar > Uyarı Olayları menüsünde `acknowledged=True` kontrol et.

## Ekran Görüntüsü

[EKRAN GÖRÜNTÜSÜ: screenshots/senaryo_4_banner.png — sohbet üstünde kırmızı banner]
[EKRAN GÖRÜNTÜSÜ: screenshots/senaryo_4_event_list.png — arka ofis uyarı olay listesi]

## Tez'de Vurgulanacak

- **Proaktif AI**: kullanıcı sormadan bilgi sunma
- Cron + ORM + OWL entegrasyonu
- Olay-temelli denetim izi (audit trail)
