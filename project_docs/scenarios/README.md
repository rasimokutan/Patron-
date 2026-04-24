# PATRON! Canlı Senaryo Transkriptleri

Bu klasör tez §11 (Kullanım Senaryoları) için hazırlanan referans diyaloglarını içerir.
Her senaryo gerçek bir yönetici sorusunu, PATRON! tarafından seçilmesi beklenen
aracı (tool), aracın döndürdüğü veri şeklini ve UI üzerinde kullanıcının gördüğü
cevabı ekran görüntüsü referanslarıyla birlikte belgeler.

## İçindekiler

| # | Senaryo | Dosya | Ana Tool |
|---|---------|-------|----------|
| 1 | Aylık Satış Özeti | [01_satis_ozeti.md](01_satis_ozeti.md) | `get_sales_summary` |
| 2 | En Çok Satan Ürünler + Grafik | [02_top_urunler_grafik.md](02_top_urunler_grafik.md) | `get_top_products` + `generate_chart` |
| 3 | Excel Rapor İndirme | [03_excel_export.md](03_excel_export.md) | `export_to_excel` (meta-tool) |
| 4 | Proaktif Stok Uyarısı | [04_stok_uyarisi.md](04_stok_uyarisi.md) | `patron.alert` cron |
| 5 | Nakit Akışı Tahmini | [05_nakit_akisi.md](05_nakit_akisi.md) | `get_cash_flow` |

## Ekran Görüntüsü Kuralları

- Dosya adı: `senaryo_{numara}_{kisa_ad}.png` (örn. `senaryo_1_satis_ozeti.png`)
- Klasör: `screenshots/`
- Çözünürlük: 1440×900 minimum, WebP / PNG
- Hassas veri (müşteri adı, KDV numarası) **blur** edilmeli

## Doldurma Rehberi

Her şablonda `[EKRAN GÖRÜNTÜSÜ: ...]` yer tutucuları vardır. Tez ekranlarını
aldıktan sonra bu satırları `![Satış özeti](screenshots/senaryo_1_satis_ozeti.png)`
formatıyla değiştirin.
