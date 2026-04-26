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
JSONL'i elle açmak yerine `label_eval.py` interaktif yardımcısını kullan
(aşağıda).

---

## label_eval.py

`run_eval.py` çıktısını sırayla gösterip 4 etiket toplar:
`tool_correct`, `hallucination`, `response_quality (1-5)`, `notes`.

### Otomatik analiz (öneri olarak gösterilir)
- **Sayı kaçağı**: Cevap metnindeki her sayı tool çıktısında **birebir**
  bulunmuyorsa "uydurma sayı adayı" olarak işaretlenir (TR sayı formatı:
  `40.000,00` → 40000.00 normalize).
- **Tool uyumsuzluğu**: `expected_tool` adı ile fiili `intent.domain /
  operation` arasında basit string eşleşmesi yapar; uyumsuzluk varsa
  varsayılan etiketi `n` olarak önerir.

### Kullanım

```bash
# Sıfırdan etiketle (varsayılan: <in>.labeled.jsonl)
./venv/Scripts/python.exe custom_addons/patron/scripts/label_eval.py \
    --in custom_addons/patron/project_docs/eval/runs/auto.jsonl

# Otomatik tool eşleşmesi varsa elle sormadan 'y' işaretle (tek seferde 100 soru hızlanır)
./venv/Scripts/python.exe custom_addons/patron/scripts/label_eval.py \
    --in custom_addons/patron/project_docs/eval/runs/auto.jsonl \
    --auto-tool

# Sadece 20 satır etiketle, sonra dur (resume desteklenir, kaldığı yerden devam eder)
./venv/Scripts/python.exe custom_addons/patron/scripts/label_eval.py \
    --in ... --limit 20
```

### Resume
Etiketlenen ID'ler `<out>.labeled.jsonl` içinden okunur; tekrar
çalıştırıldığında bu ID'ler atlanır. Ctrl+C güvenle durdurur (her satır
yazıldıktan sonra `flush()` edilir).

### Çıktı
- `<in>.jsonl.labeled.jsonl` — her satır bir etiket kaydı
- `<in>.jsonl.labeled.jsonl.summary.json` — `tool_correct_rate_pct`,
  `hallucination_rate_pct`, `avg_response_quality`, breakdown

### evaluation.md ile köprü
Özet JSON'daki yüzdeler doğrudan `project_docs/evaluation.md` §12.2 ve
§12.3 hücrelerine yazılır.
