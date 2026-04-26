# PATRON! — Tez Teslim Kontrol Listesi

Bu doküman tez teslimi öncesi tamamlanması gereken **her şeyi** tek
yerde tutar. Her madde tamamlandığında işaretlenir; hepsi `[x]` olduğunda
v1.0 sürümü hazırdır.

> **Hedef teslim tarihi:** Hafta 4 sonu (planlanıyor)

---

## A) Yazılım Çıktıları (kod)

- [x] PATRON! modülü `custom_addons/patron/` (Odoo 19 CE uyumlu)
- [x] 17 tool (15 ERP + 2 export) — registry ile keşfedilebilir
- [x] 3 alert kuralı + günlük cron
- [x] OWL 2 chat + alert banner + download butonu
- [x] 13 unit test, hepsi yeşil (son: 2026-04-25, 0 fail / 13)
- [x] `__manifest__.py` sürümü v0.3.5+ (semantik)
- [x] LGPL-3 lisans bilgisi
- [ ] v1.0 commit + tag (eval tamamlandığında)

## B) Dokümantasyon (modül)

- [x] `README.md` — tez-kalitesinde, mimari + örnekler + tool kataloğu
- [x] `INSTALL.md` — sıfırdan kurulum kılavuzu (Windows odaklı)
- [x] `PROGRESS.md` — günlük seans kayıtları (audit trail)
- [x] `project_docs/scenarios/` — 5 senaryo şablonu
- [x] `project_docs/evaluation.md` — §12 metrik tablo iskeleti
- [x] `project_docs/screenshot_checklist.md` — §11 çekim rehberi
- [x] `project_docs/DELIVERABLES.md` — bu dosya
- [x] `scripts/README.md` — eval ve build scriptleri

## C) Değerlendirme Çıktıları (ölçüm)

- [x] `golden_set.csv` — 100 sentetik soru
- [x] `run_eval.py` — toplu sorgu otomasyonu
- [x] `label_eval.py` — interaktif etiketleme yardımcısı (sayı kaçağı + tool uyumsuzluk otomatik öneri)
- [ ] Eval koşumu: 3 mod × 100 soru (fast / auto / agent)
- [ ] JSONL etiketleme (doğru tool / halüsinasyon flag)
- [ ] `evaluation.md` hücreleri tüm `(ölç)` etiketleri kaldırılacak şekilde dolduruldu
- [ ] P50/P95/Maks gecikme tabloları gerçek sayılarla

## D) Görsel Çıktılar

- [ ] 21 ekran görüntüsü (`screenshot_checklist.md` listesi)
- [ ] Tüm görüntüler `screenshots/` altında, isim standardına uygun
- [ ] Senaryo MD dosyalarındaki `[EKRAN GÖRÜNTÜSÜ: ...]` placeholder'ları gerçek `![]()` linkine çevrildi
- [ ] Mimari diyagram (PNG, README'deki ASCII'nin görsel hali)

## E) Tez Metni

- [x] §1 Giriş (`thesis/section_01_introduction.md`)
- [x] §2 Problem tanımı (`thesis/section_02_problem.md`)
- [x] §3 Literatür taraması (`thesis/section_03_literature.md`)
- [x] §4 Mimari (`thesis/section_04_architecture.md`)
- [x] §5 Veri modeli (`thesis/section_05_data_model.md`)
- [x] §6 Güvenlik ve erişim (`thesis/section_06_security.md`)
- [x] §7 Tool sistemi ve registry (`thesis/section_07_tools.md`)
- [x] §8 ReAct + hibrit orchestrator (`thesis/section_08_orchestrator.md`)
- [x] §9 Anti-halüsinasyon 3 katman (`thesis/section_09_anti_hallucination.md`)
- [ ] §10 Implementation detayları (Odoo 19 + OWL 2 + Ollama)
- [ ] §11 Kullanım senaryoları (5 örnek + ekran görüntüleri)
- [ ] §12 Sistem değerlendirmesi (`evaluation.md` tabloları aktarıldı)
- [ ] §13 Sınırlamalar ve gelecek çalışmalar
- [ ] §14 Akademik katkılar (3 madde özetli)
- [ ] §15 Sonuç
- [ ] Kaynakça (LangChain, ReAct paper, Odoo official, vb.)
- [ ] Ek A: Tool kataloğu tablosu
- [ ] Ek B: golden_set.csv örnek soruları

## F) Teslim Paketi

- [x] `scripts/build_zip.py` — temiz ZIP üreteci
- [x] Smoke build (v0.3.5): 74 dosya, 260 KB ✅
- [x] v0.3.7 ZIP prova: 76 dosya, 272.8 KB (`dist/patron-19.0.3.7.0.zip`) ✅
- [x] Teslim klasörü iskeleti hazır: `dist/patron-thesis-v1.0/` (ZIP + INSTALL.md + README + screenshots/)
- [ ] v1.0 ZIP final üret (eval + ekran tamamlandığında, sürüm `19.0.4.0.0`)
- [ ] `pg_dump` ile demo veritabanı yedeği (`patron_demo.dump`)
- [ ] Ekran kaydı (mp4, 5-7 dk) — özet demo
- [ ] Tez PDF (en son sürüm)
- [ ] Teslim klasör son hali:
  ```
  patron-thesis-v1.0/
  ├── patron-19.0.4.0.0.zip       # modül [şimdi: 19.0.3.7.0]
  ├── patron_demo.dump             # veritabanı [eksik]
  ├── INSTALL.md                   # kurulum ✅
  ├── README.md                    # paket özeti ✅
  ├── thesis.pdf                   # tez metni [eksik]
  ├── demo.mp4                     # ekran kaydı [eksik]
  └── screenshots/                 # 21 görsel [boş]
  ```

## G) Kalite Geçişleri (release gate)

- [ ] Tüm testler yeşil (`--test-tags=patron` 0 fail)
- [ ] `evaluation.md` hücrelerinin %90+ doldurulmuş
- [ ] Kurulum kılavuzu temiz bir Windows VM'de denenmiş
- [ ] `golden_set.csv` üzerinde fast modunda en az %85 başarı
- [ ] `golden_set.csv` üzerinde agent modunda en az %87 doğru tool
- [ ] Halüsinasyon oranı ≤ %2 (manuel etiketleme)
- [ ] Tez metni en az 1 kez tam okuma (proofread)

## H) Sürüm Yol Haritası

| Sürüm | Tarih | İçerik |
|-------|-------|--------|
| v0.3.5 | 2026-04-25 | Altın küme + eval scripti |
| v0.4 | (eval koşumu sonrası) | Gerçek metriklerle evaluation.md dolu |
| v0.5 | (ekranlar sonrası) | Senaryo MD dosyaları görsel referanslı |
| v1.0 | (tez teslimi) | Tüm G maddeleri ✅, paketleme ✅ |

---

## Hızlı Komutlar

```powershell
# Test koşumu
.\venv\Scripts\python.exe odoo-bin -c odoo.conf -d odoo19_v1 `
    --test-tags=patron --stop-after-init -u patron

# Eval koşumu (mod=auto)
.\venv\Scripts\python.exe .\custom_addons\patron\scripts\run_eval.py `
    --db odoo19_v1 --login patron --password patron `
    --golden .\custom_addons\patron\project_docs\eval\golden_set.csv `
    --out .\custom_addons\patron\project_docs\eval\runs\auto.jsonl `
    --mode auto

# Teslim ZIP'i
.\venv\Scripts\python.exe .\custom_addons\patron\scripts\build_zip.py `
    --output-dir .\custom_addons\patron\dist
```
