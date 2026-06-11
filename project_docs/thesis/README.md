# Tez Metin İskelesi

Bu klasör tez metnine **kopyala-yapıştır** ile alınacak hazır parçaları içerir.
Her dosya bağımsız okunabilir Markdown'dur; LaTeX/Word'e taşınırken yalnızca
biçim uyarlaması gerekir.

| Dosya | Tezdeki Karşılığı | Durum |
|-------|-------------------|-------|
| `section_01_introduction.md` | §1 Giriş | Hazır |
| `section_02_problem.md` | §2 Problem Tanımı | Hazır |
| `section_03_literature.md` | §3 Literatür Taraması (atıflar dahil) | Hazır |
| `section_04_architecture.md` | §4 Sistem Mimarisi (sözel) | Hazır |
| `section_05_data_model.md` | §5 Veri Modeli (5 model) | Hazır |
| `section_06_security.md` | §6 Güvenlik ve Erişim Modeli | Hazır |
| `section_07_tools.md` | §7 Tool Sistemi ve Registry | Hazır |
| `section_08_orchestrator.md` | §8 ReAct + Hibrit Orchestrator (3 mod) | Hazır |
| `section_09_anti_hallucination.md` | §9 Anti-Halüsinasyon (L1/L2/L3) | Hazır |
| `section_10_implementation.md` | §10 Uygulama Detayları (Odoo 19 + OWL 2 + Ollama) | Hazır |
| `section_11_use_cases.md` | §11 Kullanım Senaryoları (28 ekran görüntüsü) | Hazır |
| `section_12_evaluation.md` | §12 Sistem Değerlendirmesi (eval & iteratif iyileştirmeler) | Hazır |
| `section_13_text_to_sql.md` | §13 Hibrit Mimari (önceden tanımlı araçlar + Text-to-SQL) | Hazır |
| `section_14_limitations.md` | §14 Sınırlamalar ve Gelecek Çalışmalar | Hazır |
| `section_15_contributions.md` | §15 Akademik Katkılar | Hazır |
| `section_16_conclusion.md` | §16 Sonuç | Hazır |
| `kaynakca.md` | Kaynakça (31 kaynak — akademik + yazılım/ürün) | Hazır |
| `architecture.md` | §4 + §10 Mermaid diyagramları (6 adet) | Hazır |
| `appendix_a_tools.md` | Ek A — Tool Kataloğu (17 tool) | Hazır |
| `appendix_b_golden_set.md` | Ek B — Türkçe ERP Soru Altın Kümesi (örnekler) | Hazır |

## Eksik (kullanıcı tarafı işler)
- §12 tam eval koşumu (3 mod × 100) + manuel etiketleme ile sayısal tabloların kesinleştirilmesi

## Tamamlandı
- **KVKK denetimi** → 28 ekran görüntüsünün tamamı kontrol edildi (17'si görsel inceleme + tümü Windows Türkçe OCR ile e-posta/isim deseni taraması). **Gerçek kişisel veri bulunamadı:** özel PATRON/RAG arayüzleri kullanıcı kimliği göstermiyor; Odoo arka-uç görünümleri jenerik "Administrator" / "My Company" hesabıyla çekilmiş; müşteri adları kurgusal tekstil bayileri ("Mersin Bayii", "Ankara Bayi" vb.). Maskeleme gerekmedi.
- Kaynakça (`kaynakca.md`) → **APA** stiline biçimlendi (KSBÜ Yazım Kılavuzu zorunlu kıldı). Tüm çok yazarlı künyelerin yazar listeleri arXiv/DOI'den doğrulandı; ToolLLM ilk yazarı düzeltildi (Tang → Qin, §3 metin-içi atıf dahil). Dergi/kitap adları italik, makale başlıkları düz; metin-içi `(Soyad, yıl)`.

## Mermaid Render
GitHub doğal render eder. PDF için:
```bash
mmdc -i architecture.md -o architecture.png -w 1600 -H 1200
```
