# PATRON! — Değerlendirme Scriptleri

## run_eval.py

100 soruluk altın kümeyi `/patron/ask` uç noktasına gönderir, JSONL çıktı
ve özet metrik üretir.

### Önkoşullar
- Odoo 19 ayağa kalkmış (varsayılan `localhost:8069`)
- `patron` kullanıcısı oluşturulmuş, "Patron" grubuna atanmış
- `requests` paketi (Odoo'nun kendi venv'inde zaten var)

### Çalıştırma

```bash
# Linux / Git Bash
./venv/Scripts/python.exe custom_addons/patron/scripts/run_eval.py \
    --db odoo19_v1 \
    --login patron --password patron \
    --golden custom_addons/patron/project_docs/eval/golden_set.csv \
    --out custom_addons/patron/project_docs/eval/runs/run_$(date +%Y%m%d_%H%M)_auto.jsonl \
    --mode auto
```

```powershell
# PowerShell
$ts = Get-Date -Format "yyyyMMdd_HHmm"
.\venv\Scripts\python.exe .\custom_addons\patron\scripts\run_eval.py `
    --db odoo19_v1 `
    --login patron --password patron `
    --golden .\custom_addons\patron\project_docs\eval\golden_set.csv `
    --out .\custom_addons\patron\project_docs\eval\runs\run_${ts}_auto.jsonl `
    --mode auto
```

### Argümanlar
| Argüman | Açıklama | Varsayılan |
|---------|----------|------------|
| `--url` | Odoo base URL | `http://localhost:8069` |
| `--db` | Veritabanı adı | (zorunlu) |
| `--login` | Patron kullanıcısı | (zorunlu) |
| `--password` | Şifre | (zorunlu) |
| `--golden` | CSV altın küme | (zorunlu) |
| `--out` | JSONL çıktı | (zorunlu) |
| `--mode` | `fast` / `auto` / `agent` | `auto` |
| `--limit` | İlk N soru (0 = hepsi) | 0 |
| `--timeout` | Saniye | 120 |
| `--sleep` | Sorular arası bekleme | 0 |

### Çıktı
- `<out>.jsonl` — her satır: id, question, expected_*, mode, response
- `<out>.jsonl.summary.json` — toplam, başarı, P50/P95/Maks gecikme

### Sonraki Adım
JSONL'i elle aç (VSCode), her cevap için "doğru tool seçildi mi?",
"halüsinasyon var mı?" sorularını işaretle. Sonra
`project_docs/evaluation.md` hücrelerini doldur.
