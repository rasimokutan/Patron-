# PATRON! — Tez §11 Ekran Görüntüsü Çekim Listesi

Tez metnine eklenecek ekran görüntülerinin **eksiksiz** ve **tutarlı**
alınması için adım adım rehber. Her görüntü çekildikten sonra ilgili
satırın `[ ]`'ı `[x]` yapılır ve dosya yolu eklenir.

> **Çekim ortamı:** Chrome 130+, 1920×1080 ekran, %100 zoom,
> Patron grubuna atanmış kullanıcı, demo + Senaryo 1-5 verileri yüklü.

---

## Ön Hazırlık

- [ ] Demo veri + 30 günlük satış/satın alma kayıtları yüklendi
- [ ] Ollama çalışıyor (`ollama list` qwen2.5:7b var)
- [ ] PATRON! 19.0.3.3.0 yüklü, testler yeşil
- [ ] Tarayıcı DevTools kapalı, gizli sekme açık (toolbar gürültüsüz)
- [ ] Ekran kaydı klasörü: `project_docs/scenarios/screenshots/`

---

## §11.1 — Genel Arayüz

| # | Görüntü | Adımlar | Dosya |
|---|---------|---------|-------|
| 1 | Boş chat (greet + öneri çipleri) | Ana sayfada PATRON! menüsüne tıkla | `01_genel_bos_arayuz.png` |
| 2 | Header detay (online + 3 mod) | 1'den crop | `02_header_modlar.png` |
| 3 | Mod değiştirme bildirimi | "Agent" moduna geç → toast | `03_mod_bildirim.png` |

---

## §11.2 — Senaryo Çekimleri

| # | Senaryo | Adım | Dosya |
|---|---------|------|-------|
| 4 | S1 — Aylık satış özeti | "Bu ayki satışlarımız?" sor | `senaryo_1_satis_ozeti.png` |
| 5 | S2 — Top 5 ürün | "En çok satan 5 ürünü grafikle göster" | `senaryo_2_top_urunler.png` |
| 6 | S3a — Excel butonu | S1'den sonra "Bunu Excel'e aktar" | `senaryo_3_excel_export.png` |
| 7 | S3b — Açılmış Excel | İndirilen dosyayı LibreOffice'te aç | `senaryo_3_excel_dosya.png` |
| 8 | S4 — Alert banner | Bir ürünün stoğunu eşik altına çek, `evaluate_all()` koş, sayfayı yenile | `senaryo_4_banner.png` |
| 9 | S4 — Alert event listesi | Ayarlar > Uyarı Olayları | `senaryo_4_event_list.png` |
| 10 | S5 — Nakit akışı | "Önümüzdeki 30 gün nakit?" sor | `senaryo_5_nakit_akisi.png` |

---

## §11.3 — Hata ve Uç Durumlar

| # | Görüntü | Adımlar | Dosya |
|---|---------|---------|-------|
| 11 | Ollama offline + Tekrar Dene | Ollama servisini durdur, sayfayı yenile | `11_ollama_offline.png` |
| 12 | Ollama bağlantısı kuruldu (toast) | Ollama'yı başlat → Tekrar Dene'ye tıkla | `12_ollama_retry_basari.png` |
| 13 | Çok uzun soru uyarısı | 2000+ karakter yapıştır | `13_uzun_soru_uyari.png` |
| 14 | Cevap "error" durumu (yapay) | Geçici olarak ORM kuralı bozulmuş hata baloncuğu | `14_hata_baloncuk.png` |

---

## §11.4 — Yönetim Ekranları

| # | Görüntü | Adımlar | Dosya |
|---|---------|---------|-------|
| 15 | Uyarı Kuralları list | Ayarlar > Patron > Uyarı Kuralları | `15_uyari_kurallari.png` |
| 16 | Uyarı Kuralı form | Bir kuralı aç (rule_type, threshold, last_run) | `16_uyari_kural_form.png` |
| 17 | Sorgu Logu | Ayarlar > Patron > Sorgu Logu (son 20) | `17_sorgu_logu.png` |
| 18 | Konfigürasyon | Ayarlar > Genel > Patron bölümü | `18_config.png` |

---

## §11.5 — Kod / Mimari Görüntüleri (opsiyonel)

| # | Görüntü | İçerik | Dosya |
|---|---------|--------|-------|
| 19 | Tool registry (kod) | `tools/tool_registry.py` 17 tool listesi | `19_tool_registry.png` |
| 20 | Test sonucu terminal | `--test-tags=patron` "0 failed of 13" | `20_test_sonucu.png` |
| 21 | Mimari diyagram (README) | README'deki ASCII diyagramın render hali | `21_mimari.png` |

---

## Çekim Standartları

- **Çözünürlük:** 1920×1080 görüntüde, tarayıcı pencere 1440 px genişlikte
- **Format:** PNG (kayıpsız), max 800 KB; gerekirse `pngquant` ile sıkıştır
- **Maskeleme:** Müşteri / tedarikçi adları (`Demo Müşteri 1` gibi olmalı; gerçek isim varsa blur)
- **Vurgu:** İlgili UI öğesi ince kırmızı çerçeveyle (Snipping Tool / Greenshot) işaretlenebilir
- **Mouse imleci:** Tıklama anı için kırmızı daire (opsiyonel, yalnızca akış ekranlarında)
- **Tarayıcı:** Adres çubuğu görünür ama URL `localhost:8069/web` standardında

---

## Kontrol Listesi (özet)

- [ ] 21 görüntü tamamlandı
- [ ] Hepsi `screenshots/` altında, isim standardına uygun
- [ ] Her senaryo MD dosyasındaki `[EKRAN GÖRÜNTÜSÜ: ...]` satırları gerçek `![]()` linkleriyle değiştirildi
- [ ] Tez §11 metnine her görüntü 1-2 paragraf açıklama ile yerleştirildi
