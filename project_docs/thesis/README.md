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
| `architecture.md` | §4 + §10 Mermaid diyagramları (6 adet) | Hazır |
| `appendix_a_tools.md` | Ek A — Tool Kataloğu (17 tool) | Hazır |
| `section_13_limitations.md` | §13 Sınırlamalar ve Gelecek Çalışmalar | Hazır |
| `section_14_contributions.md` | §14 Akademik Katkılar | Hazır |

## Eksik (sonraki seanslarda)
- §5-9 Veri modeli, güvenlik, tool sistemi, orchestrator, anti-halüsinasyon detay
- §11 Kullanım Senaryoları → ekran görüntüsü çekimi sonrası
- §12 Sistem Değerlendirmesi → eval koşumu sonrası `evaluation.md`'den
- §15 Sonuç

## Mermaid Render
GitHub doğal render eder. PDF için:
```bash
mmdc -i architecture.md -o architecture.png -w 1600 -H 1200
```
