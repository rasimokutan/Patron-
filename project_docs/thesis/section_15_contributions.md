# §15 Akademik Katkılar

PATRON! tezsel anlamda üç ana katkı sunar. Her katkı, mevcut literatür
ve endüstri uygulamaları içinde **boş kalan bir konumda** durmaktadır.
Bu bölüm bu katkıları gerekçeleri, ölçülebilir etkileri ve tezdeki
referans bölümleri ile birlikte özetler.

---

## 15.1 Yerel + Türkçe + Salt-Okunur LLM-ERP Mimarisi

### Tanım
Açık kaynak Odoo 19 üzerine, **internetsiz** çalışan, tamamen Türkçe
prompt + UI sunan, **ERP'ye yazma yetkisi olmayan** AI asistan
mimarisi. Tüm zeka katmanı `localhost:11434` üzerinden Ollama ile
sunulan `qwen2.5:7b` modeline dayanır.

### Literatür İçindeki Konum
ERP-LLM entegrasyonları büyük çoğunlukla:
1. Bulut LLM (OpenAI, Anthropic) → veri sızıntısı riski
2. Yazma yetkili kopilot → yanlış komut riski
3. İngilizce odaklı eğitim → TR'de düşük doğruluk

PATRON! bu üçünü de ters yönden ele alır: **lokal + Türkçe-öncelikli +
read-only**. Tezdeki §3 (Literatür) bu boşluğu detaylı tartışır.

### Ölçülebilir Etki
- 0 GB dış trafik: tüm cevap üretimi kapalı ağda
- TR doğal dil intent doğruluğu fast path'te ≥%85 (hedef, ölçüm §12)
- Salt-okunur garantisi kod düzeyinde: `tools/` katmanında ORM `create/write/unlink` kullanımı **0** (bkz. `grep` denetimi)

### Tez Bölümleri
- §3 Literatür Taraması
- §4 Sistem Mimarisi
- §6 Güvenlik ve Erişim Modeli (Patron grubu, salt-okunur kanıt)

---

## 15.2 ReAct + Hibrit Orchestrator (3-Modlu Çalışma)

### Tanım
LLM-tabanlı sistemler genellikle iki uçtan birini seçer:
- **Salt keyword/rule**: hızlı ama esnek değil (yanlış soruda fallback yok)
- **Salt LLM tool-calling**: esnek ama yavaş ve halüsinasyona açık

PATRON! üç-modlu hibrit orchestrator önerir:
- **Fast path** — anahtar kelime → doğrudan tool (≤800 ms hedef)
- **Auto path** — chitchat fast'te kalır, ERP soruları agent'a düşer
- **Agent path** — her soru ReAct + tool-calling

### Algoritma (özet)
```
mode = user_setting()
if mode == "fast":
    intent = keyword_classifier(q)
    return tools[intent].run()
elif mode == "agent":
    return react_loop(q, tool_registry)
else:  # auto
    intent = quick_classifier(q)
    if is_chitchat(intent):
        return llm_simple(q)
    return react_loop(q, tool_registry)
```

### Ölçülebilir Etki (hedef metrikler)
- Fast modunda P95 < 800 ms
- Auto modunda chitchat P95 < 1.5 sn, ERP < 6 sn
- Agent modunda doğru tool seçimi ≥ %87.5 (bkz. §12.2)

### Tez Bölümleri
- §7 Tool Sistemi ve Registry
- §8 ReAct Döngüsü ve Hibrit Orchestrator
- §12.2 Tool Seçim Doğruluğu

---

## 15.3 3-Katmanlı Anti-Halüsinasyon Savunması

### Tanım
LLM çıktısının uydurma sayı/isim üretmesini en aza indirmek için
katmanlı bir savunma:

| Katman | Adı | Amaç | Müdahale |
|--------|-----|------|----------|
| **L1** | Intent override | LLM yanlış niyet tespit ederse anahtar kelime çoğunlukta tutar | Niyet seçimi |
| **L2** | Veri shape kısıtı | JSON Schema dışı veri reddedilir | Tool dönüşü |
| **L3** | Post-filter sayı doğrulama | Cevaptaki her sayı tool çıktısında bulunmalı | Final cevap |

### Bu Mimaride Yenilik
Tek katman savunma (örn. yalnızca prompt instruction "halüsinasyon yapma")
düşük güvenilirliktir. **Birden fazla bağımsız katman, her biri farklı
sınıf hatayı yakalar:**
- L1 sistematik niyet sapmasını
- L2 yapısal cevap kirlenmesini
- L3 sayısal uydurmayı

L3'ün özelliği basit ama etkili olmasıdır: cevap metni içindeki her
sayı, tool dönüş JSON'unda **birebir** bulunmuyorsa cevap yeniden
üretilir (max 3 deneme), aksi halde güvenli özete düşer.

### Ölçülebilir Etki (hedef)
- Toplam halüsinasyon oranı ≤ %2 (manuel etiketleme, 100 sorgu)
- L1+L2+L3 birlikte: tek katman savunmaya göre ~%80 azalma (ablation hedefi)

### Tez Bölümleri
- §9 Anti-Halüsinasyon Tasarımı
- §12.3 Halüsinasyon Oranı (3 katman ablation tablosu)

---

## 15.4 Yan Katkılar

Birincil 3 katkı dışında belgelenmesi gereken yan çıktılar:

### 15.4.1 Türkçe ERP Soru Altın Kümesi
`golden_set.csv` (100 satır) — Türkçe doğal dilde ERP soruları,
beklenen niyet ve tool etiketleri. Açık kaynak (LGPL-3 ile dağıtılır)
ve gelecek araştırmalarda **benchmark** olarak kullanılabilir.

### 15.4.2 Meta-Tool Pattern
`export_to_excel` ve `export_to_pdf`'in **başka bir tool'u dispatch
ederek** çıktı dönüştürmesi, tool composition için sade bir desen.
Kullanıcının session state'ini tekrar göndermek zorunda kalmaması ve
self-reference koruması içerir.

### 15.4.3 Proaktif Uyarı Mimarisi
`patron.alert` + `patron.alert.event` + cron + UI banner zinciri,
**kullanıcı sormadan değer üreten** asistan deseni. ERP tarafında
şablon `ir.cron` ile çalıştığından kolay yeniden kullanılabilir.

### 15.4.4 Uzman Stres-Testi ve Çok-Turlu Hata Taksonomisi
Otomatik tek-turlu golden-set eval'ine ek olarak, tez danışmanının canlı
çok-turlu testinden (§12.8) türetilen **dört-sınıflı hata taksonomisi**
(dönem-çözücü, tool-öncesi uydurma, anlamsal eşleşme, eko/mazeret). Her sınıf
kanıt → kök neden → düzeltme → **saf-fonksiyon önce/sonra kanıt scripti** zinciriyle
belgelenir. Katkı niteliği: çok-turlu bağlam hatalarının, nicel eval'in
yapısal olarak kaçırdığı ayrı bir değerlendirme yüzeyi olduğunu ve uzman nitel
değerlendirmesinin bu yüzeyi açığa çıkardığını gösterir — küçük-model ERP
asistanları için tekrar kullanılabilir bir QA yöntemi.

---

## Özet Tablosu

| Katkı | Yenilik Eksen | Ölçüm Yeri |
|-------|--------------|------------|
| Yerel/TR/RO LLM-ERP | Mimari | §12.5, §6 |
| ReAct + Hibrit Orchestrator | Algoritma | §12.2, §12.4 |
| 3-Katman Anti-Halüsinasyon | Güvenlik | §12.3 |
| TR Altın Küme (yan) | Kaynak/dataset | Ek B |
| Meta-Tool Pattern (yan) | Yazılım deseni | §7 |
| Proaktif Uyarı Mimarisi (yan) | UX deseni | §11.8, §15.4.3 |
| Uzman Stres-Testi + Hata Taksonomisi (yan) | Değerlendirme yöntemi | §12.8 |
