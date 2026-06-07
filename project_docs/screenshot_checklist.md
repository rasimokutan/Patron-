# Tez — Ekran Görüntüsü Çekim Listesi (PATRON! + RAG Yardım Asistanı)

Tez metnine (KSBÜ formatında **Bölüm III: Bulgular**) eklenecek ekran
görüntülerinin **eksiksiz** ve **tutarlı** alınması için adım adım rehber.
Her görüntü çekildikten sonra ilgili satırın `[ ]`'ı `[x]` yapılır.

> **Güncelleme (2026-06-02):** Liste iki modülü kapsayacak ve güncel sürümleri
> yansıtacak şekilde yenilendi.
> - **PATRON!** `v19.0.5.10.0` — 42 araç (40 ERP veri + 2 export meta-tool),
>   13 birim test, 3 mod (Hızlı/Otomatik/Agent), routing pin motoru, Debug drawer.
> - **Odoo Yardım Asistanı (RAG)** `v19.0.1.2.0` — git-clone indeksleyici,
>   nomic-embed-text 768-dim, kosinüs top-3.

> **Çekim ortamı:** Chrome/Edge 130+, 1920×1080, %100 zoom, Patron grubuna
> atanmış kullanıcı, tekstil KOBİ verisi yüklü, Ollama çalışıyor (qwen2.5:7b +
> nomic-embed-text). Çekim klasörü: `project_docs/scenarios/screenshots/`.
> İşaretler: `[oto]` = Playwright/script ile otomatik alınabilir,
> `[manuel]` = elle/özel işlem gerekir.

---

# A) PATRON! — Yönetici Karar Destek Modülü

## A.1 — Genel Arayüz

| # | Görüntü | Adımlar | Dosya | Tip |
|---|---------|---------|-------|-----|
| 1 | Boş sohbet (karşılama + örnek soru çipleri) | PATRON! > Sohbet | `01_patron_bos_arayuz.png` | [oto] |
| 2 | Header detay (qwen2.5:7b çevrimiçi + 3 mod) | 1'den crop | `02_patron_header_modlar.png` | [oto] |
| 3 | Debug butonu + Debug drawer (tool_calls / tool_result) | Bir soru sor → sağ üst 🐛 Debug | `03_patron_debug_drawer.png` | [oto] |

## A.2 — Senaryo Çekimleri (canlı yanıt)

| # | Senaryo | Soru | Dosya | Tip |
|---|---------|------|-------|-----|
| 4 | Aylık satış özeti | "Bu ayki satışlarımız ne kadar?" | `04_patron_satis_ozeti.png` | [oto] |
| 5 | Sıralama + grafik + tablo | "Bu yıl en çok satış yapan 5 müşteri kim?" | `05_patron_top_musteri.png` | [oto] |
| 6 | Excel export butonu | Bir özetin ardından "Bunu Excel'e aktar" | `06_patron_excel_buton.png` | [oto] |
| 7 | İndirilen Excel dosyası | İndirileni LibreOffice/Excel'de aç | `07_patron_excel_dosya.png` | [manuel] |
| 8 | Kasa / nakit bakiyesi (get_cash_balance) | "Kasamızda ne kadar nakit var?" | `08_patron_kasa_bakiye.png` | [oto] |
| 9 | Nakit akışı (gelen/giden/net) | "Bu yılın gelen-giden para özeti nedir?" (get_cashflow_summary) | `09_patron_nakit_akisi.png` | [oto] ✅ routing fix sonrası (v600) doğru tool'a gidiyor |
| 9b | Tahsilat / alacak yaşlandırma (bonus) | "Bu yıl ne kadar tahsilat yaptık?" (get_aged_receivables) | `09_patron_alacak_yaslandirma.png` | [oto] · bare "tahsilat" doğru şekilde alacağa gidiyor |
| 10 | Çok-turlu / referans takip | "Geçen ay Ankara Bayi'ye ne sattık?" → "Detayını göster" | `10_patron_takip_sorusu.png` | [oto] |
| 11 | Proaktif uyarı banner | Stoğu eşik altına çek → `evaluate_all()` → yenile | `11_patron_alert_banner.png` | [oto/script] |

## A.3 — Hata ve Uç Durumlar

| # | Görüntü | Adımlar | Dosya | Tip |
|---|---------|---------|-------|-----|
| 12 | Ollama offline + "Tekrar Dene" | Ollama'yı durdur, sayfayı yenile | `12_patron_ollama_offline.png` | [oto/script] |
| 13 | Çok uzun soru uyarısı | 2000+ karakter yapıştır | `13_patron_uzun_soru.png` | [oto] |

## A.4 — Yönetim Ekranları

| # | Görüntü | Adımlar | Dosya | Tip |
|---|---------|---------|-------|-----|
| 14 | Konuşmalar listesi | PATRON! > Konuşmalar | `14_patron_konusmalar.png` | [oto] |
| 15 | Uyarı Kuralları listesi | PATRON! > Uyarı Kuralları | `15_patron_uyari_kurallari.png` | [oto] |
| 16 | Uyarı Kuralı formu (rule_type/threshold/last_run) | Bir kuralı aç | `16_patron_uyari_form.png` | [oto] |
| 17 | Uyarı Olayları (acknowledged) | PATRON! > Uyarı Olayları | `17_patron_uyari_olaylari.png` | [oto] |
| 18 | Sorgu Geçmişi / audit log | PATRON! > Sorgu Geçmişi (Eski) | `18_patron_sorgu_logu.png` | [oto] |

## A.5 — Kod / Mimari (opsiyonel ama önerilir)

| # | Görüntü | İçerik | Dosya | Tip |
|---|---------|--------|-------|-----|
| 19 | Araç kayıt defteri (kod) | `tools/tool_registry.py` (42 araç) | `19_patron_tool_registry.png` | [manuel] |
| 20 | Test çıktısı (terminal) | `--test-tags=patron` "0 failed of 13" | `20_patron_test_sonucu.png` | [oto/terminal] |
| 21 | Mimari diyagram | README / tez mimari görseli | `21_patron_mimari.png` | [manuel] |

---

# B) Odoo Yardım Asistanı — RAG Modülü

## B.1 — Sohbet Arayüzü

| # | Görüntü | Adımlar | Dosya | Tip |
|---|---------|---------|-------|-----|
| 22 | Boş sohbet (örnek sorular) | Yardım Asistanı > Sohbet | `22_rag_bos_arayuz.png` | [oto] |
| 23 | Soru-cevap (kaynaklı, adım adım) | "Satış teklifini nasıl onaylarım?" | `23_rag_soru_cevap.png` | [oto] |
| 24 | İkinci senaryo (operasyonel soru) | "Stok transferinde Doğrula butonu neden yok?" | `24_rag_senaryo2.png` | [oto] |

## B.2 — Yönetim / İndeks Ekranları

| # | Görüntü | Adımlar | Dosya | Tip |
|---|---------|---------|-------|-----|
| 25 | Geçmiş sohbetler listesi | Yardım Asistanı > Geçmiş Sohbetler | `25_rag_gecmis_sohbetler.png` | [oto] |
| 26 | RAG indeksleme sihirbazı (branch/max_files) | İndeksleme sihirbazını aç | `26_rag_indeks_sihirbaz.png` | [oto] ✅ (bug düzeltildi: DB bayat view → `-u` ile eşitlendi) |
| 27 | İndekslenmiş chunk listesi (768-dim) | RAG Chunks listesi | `27_rag_chunk_listesi.png` | [oto] |
| 28 | Ayarlar (Ollama URL / embed modeli / repo) | Ayarlar > Yardım Asistanı | `28_rag_ayarlar.png` | [oto] |

---

## Çekim Standartları

- **Çözünürlük:** 1920×1080; tarayıcı pencere ~1500 px genişlikte, device scale 2.
- **Format:** PNG (kayıpsız). Gerekirse `pngquant`/Pillow ile sıkıştır.
- **Maskeleme:** Tekstil KOBİ demo verisi kullanılır; gerçek/özel isim varsa blur.
- **KVKK (KSBÜ kuralı):** Teslim nüshasında öğrenci no / mail / imza GÖRÜNMEMELİ —
  ekran görüntülerinde de kullanıcı mail/isim köşesini maskele veya kırp.
- **Vurgu:** İlgili UI öğesi ince kırmızı çerçeveyle işaretlenebilir.
- **Tutarlılık:** Tüm görüntüler aynı zoom, aynı tema (light), aynı pencere boyutu.

---

## Durum (2026-06-06 güncel)

**Çekildi (28/28 — TAMAMLANDI)** — `screenshots/` altında:
`01,02,03,04,05,06,07,08,09,10,11,12,13,14,15,16,17,18,19,20,21` (PATRON) +
`22,23,24,25,26,27,28` (RAG).
- **#22/#23/#24** (2026-06-06): RAG arayüzü modernleşince (v19.0.1.3.0) yeniden çekildi.
  #24 ilk seferinde #23 kopyası çıkmıştı (eski `.o_odoo_help_assistant__` selektörü);
  `redo24.py` ile yeni `.o_oha__` selektörleri + taze sohbet + farklı soru ile düzeltildi.
- **#19** (2026-06-06): `render_test_shot.py` benzeri Pygments ile `tool_registry.py`
  1-67. satır (42 araçlık KNOWN_TOOLS), monokai + satır numaralı kod görseli.
- **#20** (2026-06-06): `odoo19_v1` kopyası `odoo19_test` üzerinde gerçek koşum
  → `0 failed, 0 error(s) of 13 tests`; `render_test_shot.py` ile terminal görseli.
  (Not: `read_group` Odoo 19'da deprecated → log'a stack basıyor ama çalışıyor;
  `_read_group`'a geçiş ileride bu uyarıyı susturur. Tez DB'sine dokunulmadı.)
- **#12** (2026-06-06): `capture_offline12.py` — `/patron/healthcheck` yanıtı `ok:false`'a
  çevrilerek uygulamanın GERÇEK offline UI'i (kırmızı nokta + "Tekrar Dene" + devre
  dışı composer) render edildi. (Ollama'yı durdurmak güvenilmez: tepsi uygulaması
  sunucuyu otomatik yeniden başlatıyor.)

**#07 / #21 (2026-06-06 tamamlandı):**
- [x] **#07** `export07_run.py` ile gerçek `export_to_excel` pipeline'ı (get_top_customers,
      5 müşteri) → xlsx üretildi (rollback, kalıcı ek yok); `render_export07.py` ile
      elektronik-tablo görünümlü PNG (sütun A/B/C, satır no, Türkçe sayı formatı, Özet).
- [x] **#21** `render_arch21.py` ile 3 katmanlı sistem mimarisi diyagramı (Kullanıcı →
      OWL → PATRON/RAG → Ortak Altyapı; "tamamen yerel" sınırı, KVKK ribbonu).

**Sonraki (içerik işi):** KVKK maskeleme, Bulgular bölümüne yerleştirme + açıklama
paragrafları, senaryo MD'lerindeki `[EKRAN GÖRÜNTÜSÜ: ...]` yer tutucularını `![]()` yap.

**Sonraki adımlar:**
- [ ] KVKK maskeleme (görsellerde mail/isim köşesi)
- [ ] Tez Bulgular bölümüne her görüntü 1-2 paragraf açıklama ile yerleştir
- [ ] Senaryo MD dosyalarındaki `[EKRAN GÖRÜNTÜSÜ: ...]` yer tutucuları gerçek `![]()` ile değiştir

**Geliştirme fazına taşınan bulgular:** (a) `odoo.rag.index.wizard` açılış hatası;
(b) saf "nakit akışı" (gelen/giden/net) sorusu agent'ta `get_cashflow_summary`
yerine `get_aged_receivables`'a yönleniyor (routing).
