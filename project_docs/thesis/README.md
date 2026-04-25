# Tez Metin İskelesi

Bu klasör tez metnine **kopyala-yapıştır** ile alınacak hazır parçaları içerir.
Her dosya bağımsız okunabilir Markdown'dur; LaTeX/Word'e taşınırken yalnızca
biçim uyarlaması gerekir.

| Dosya | Tezdeki Karşılığı | Durum |
|-------|-------------------|-------|
| `architecture.md` | §4 Mimari + §10 Implementation diyagramları (6 Mermaid) | Hazır |
| `appendix_a_tools.md` | Ek A — Tool Kataloğu (17 tool) | Hazır |
| `section_13_limitations.md` | §13 Sınırlamalar ve Gelecek Çalışmalar | Hazır |
| `section_14_contributions.md` | §14 Akademik Katkılar | Hazır |

## Eksik (sonraki seanslarda)
- §1-3 Giriş, Problem Tanımı, Literatür → mevcut tez taslağında
- §11 Kullanım Senaryoları → ekran görüntüsü çekimi sonrası
- §12 Sistem Değerlendirmesi → eval koşumu sonrası `evaluation.md`'den

## Mermaid Render
GitHub doğal render eder. PDF için:
```bash
mmdc -i architecture.md -o architecture.png -w 1600 -H 1200
```
