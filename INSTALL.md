# PATRON! — Kurulum Kılavuzu

Bu kılavuz, sıfırdan bir Windows 11 sisteminde PATRON! modülünü ayağa
kaldırmanın adımlarını içerir. Tüm bağımlılıklar **internetsiz** çalışır;
yalnızca ilk kurulum sırasında dosya indirme gerekir.

---

## 1. Sistem Gereksinimleri

| Bileşen | Minimum | Önerilen |
|---------|---------|----------|
| İşletim sistemi | Windows 10 22H2 / Windows 11 | Windows 11 23H2+ |
| RAM | 8 GB | 16 GB |
| Disk | 12 GB boş | 25 GB SSD |
| CPU | 4 çekirdek x86_64 | 8 çekirdek + AVX2 |
| GPU | (gerekmez) | NVIDIA 8 GB+ (Ollama hızlandırma) |

---

## 2. Bağımlılıkları Kur

### 2.1 PostgreSQL 16

1. https://www.postgresql.org/download/windows/ üzerinden EDB installer
2. Kurulumda **Stack Builder**'ı atla
3. `postgres` parolasını kaydet
4. Veritabanı kullanıcısı oluştur:

```powershell
& "C:\Program Files\PostgreSQL\16\bin\psql.exe" -U postgres -c "CREATE USER odoo WITH CREATEDB PASSWORD 'odoo';"
& "C:\Program Files\PostgreSQL\16\bin\psql.exe" -U postgres -c "CREATE DATABASE odoo19_v1 OWNER odoo;"
```

### 2.2 Python 3.11

1. https://www.python.org/downloads/release/python-3119/ — Windows installer
2. Kurarken **"Add to PATH"** seç
3. Doğrula: `python --version` → `Python 3.11.x`

### 2.3 Odoo 19 Community

1. https://github.com/odoo/odoo branch `19.0` clone et:
   ```powershell
   git clone --depth 1 -b 19.0 https://github.com/odoo/odoo.git C:\odoo-19.0
   ```
2. Sanal ortam:
   ```powershell
   cd C:\odoo-19.0
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   pip install xlsxwriter==3.0.2 reportlab==3.6.12 requests
   ```
3. `odoo.conf` oluştur (proje kökünde):
   ```ini
   [options]
   admin_passwd = admin
   db_host = localhost
   db_port = 5432
   db_user = odoo
   db_password = odoo
   addons_path = addons,custom_addons
   logfile = odoo.log
   xmlrpc_port = 8069
   ```

### 2.4 Ollama

1. https://ollama.com/download/windows
2. Kurulum sonrası modeli indir:
   ```powershell
   ollama pull qwen2.5:7b
   ollama pull llama3.2:3b   # opsiyonel — hafif fallback
   ```
3. Doğrula:
   ```powershell
   curl http://localhost:11434/api/tags
   ```

---

## 3. PATRON! Modülünü Yerleştir

Modülü `custom_addons/patron/` altına yerleştir (proje deposunu doğru
konuma klonlamak yeterli):

```powershell
cd C:\odoo-19.0\custom_addons
git clone https://github.com/rasimokutan/Patron-.git patron
```

Doğrula: `C:\odoo-19.0\custom_addons\patron\__manifest__.py` mevcut.

---

## 4. Veritabanını Başlat

```powershell
cd C:\odoo-19.0
.\venv\Scripts\python.exe odoo-bin -c odoo.conf -d odoo19_v1 --init=base --stop-after-init
```

İlk çalıştırma birkaç dakika sürer. Ardından:

```powershell
.\venv\Scripts\python.exe odoo-bin -c odoo.conf -d odoo19_v1 -u patron --stop-after-init
```

PATRON! modülünü yükler.

---

## 5. Patron Kullanıcısı Oluştur

1. Odoo'yu başlat:
   ```powershell
   .\venv\Scripts\python.exe odoo-bin -c odoo.conf -d odoo19_v1
   ```
2. Tarayıcıda http://localhost:8069 → admin / admin (varsayılan)
3. **Ayarlar → Kullanıcılar ve Şirketler → Kullanıcılar → Oluştur**
   - Ad: `Patron`
   - Login: `patron`
   - Yeni kullanıcı kaydet → şifreyi Reset Password ile belirle
4. Kullanıcı formunda **Yetkiler** sekmesi:
   - **PATRON!** kategorisi → **Patron** rolü işaretli
   - Diğer ERP modüllerine (Satış, Stok, Muhasebe vb.) en az okuma yetkisi
5. Çıkış yap → `patron` ile yeniden giriş yap

---

## 6. İlk Sohbet

1. Sol menüde **PATRON!** simgesine tıkla
2. Header'da yeşil nokta + "Çevrimiçi — qwen2.5:7b" görünmeli
3. Soru: "Bu ayki satışlarımız nasıl?" yaz, Enter
4. ~3-4 saniye sonra cevap baloncuğu çıkmalı

Eğer "Ollama bağlantısı yok" görüyorsan:
- `ollama list` ile model var mı doğrula
- `curl http://localhost:11434/api/tags` 200 dönmeli
- "Tekrar Dene" butonuna tıkla

---

## 7. Test Koşumu (opsiyonel)

```powershell
.\venv\Scripts\python.exe odoo-bin -c odoo.conf -d odoo19_v1 `
    --test-tags=patron --stop-after-init -u patron
```

Beklenen çıktı: `0 failed, 0 error(s) of 13 tests`.

---

## 8. Sorun Giderme

| Belirti | Olası neden | Çözüm |
|---------|-------------|-------|
| `requirements.txt` "wheel" hatası | Eski pip | `python -m pip install -U pip wheel setuptools` |
| Modül listede görünmüyor | Apps güncel değil | Geliştirici Modu aç → Apps → "Update Apps List" |
| `ir.cron` numbercall hatası | Eski sürüm | `git pull` + tekrar `-u patron` |
| Cevap çok yavaş | Model RAM'de değil | `ollama run qwen2.5:7b "merhaba"` ile ısıt |
| Türkçe karakter bozuk | Konsol code page | PowerShell: `chcp 65001` |
| Port 8069 dolu | Başka süreç | `netstat -ano | findstr 8069` ve sonlandır |

---

## 9. Yedekleme

```powershell
& "C:\Program Files\PostgreSQL\16\bin\pg_dump.exe" -U odoo -F c odoo19_v1 -f patron_yedek_$(Get-Date -Format yyyyMMdd).dump
```

Geri yükleme:

```powershell
& "C:\Program Files\PostgreSQL\16\bin\pg_restore.exe" -U odoo -d yeni_db patron_yedek.dump
```

---

## 10. Sonraki Adım

Kurulum tamamlandı. `README.md` ana belgesini ve
`project_docs/scenarios/` altındaki 5 senaryoyu inceleyerek modülün
yeteneklerini görebilirsin.
