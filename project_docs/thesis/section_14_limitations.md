# §14 Sınırlamalar ve Gelecek Çalışmalar

PATRON! sistemi, çalışan bir prototipin ötesinde tezde tartışılan
mimari yaklaşımları doğrulasa da yapısal birkaç sınırlamaya sahiptir.
Bu bölüm o sınırlamaları ve önerilen iyileştirme yönlerini özetler.

## 14.1 Sınırlamalar

### 14.1.1 Salt-Okunur Tasarım
PATRON! ERP'ye yazma yapmaz. Bu mimari karar güvenlik (yanlış komutla
sipariş silme riski) ve sade tezsel sınır için bilinçli alınmıştır;
ancak gerçek operasyonel asistan senaryolarında "fatura onayla", "stok
ayarla" gibi yazma eylemleri talep edilebilir. Bu eylemler ileride
**yetki + insan-onayı** katmanı ile eklenmelidir.

### 14.1.2 Türkçe Tek Dil
Hem prompt'lar hem de UI Türkçe sabittir. Çok dilli (TR/EN) destek için
intent sınıflandırıcının iki dilli sözlüklere genişletilmesi ve LLM
sistem prompt'unun dinamik dil seçimine açılması gerekir.

### 14.1.3 LLM Boyutu ve Donanım
Önerilen `qwen2.5:7b` modeli 8 GB RAM gerektirir. Daha küçük (`3b`)
modeller hız avantajı sağlar fakat tool seçim doğruluğunda %15'e varan
kayıp gözlemlenir. Donanımı kısıtlı KOBİ kullanıcısı için bu eşik
problem yaratabilir; **kuantize edilmiş modeller** (`q4_K_M`) ve
sunucu-tarafı paylaşımlı Ollama ile hafifletme önerilir.

### 14.1.4 Tool Kapsamı
17 tool ile satış / stok / muhasebe / üretim ana ihtiyaçlar karşılansa
da CRM (lead, opportunity), HR (bordro, izin), proje yönetimi gibi
modüller kapsam dışıdır. Yeni tool eklemek mekanik olduğundan (Ek A.4),
bu sınırlama daha çok zaman/kapsam kararıdır.

### 14.1.5 Bellek
`patron.message` modeli son N mesajı tutar; uzun konuşma sürdürmek
için **özet sıkıştırma** (rolling summary) eklenmemiştir. 20-30 mesajdan
sonra system prompt token limitine yaklaşılır.

### 14.1.6 Tool Çağrısı Doğrulamasında Bağımlılık
ReAct döngüsü LLM'in tool seçimine güvenir. Yanlış tool seçimi
durumunda L2 (data shape) ve L3 (post-filter) yakalar fakat tool
**hiç çağrılmadığı** veya **yanlış argümanla çağrıldığı** durumda
kullanıcı yanıltıcı cevap alabilir. Daha güçlü bir önlem olarak
**çağrı öncesi LLM-bazlı argüman doğrulayıcı** mikro-tur eklenebilir.

### 14.1.7 Eşzamanlılık
Tek-süreçli Odoo (geliştirme modu) kullanılmıştır. Çoklu Patron
kullanıcısı eşzamanlı çalışınca Ollama tek hat üzerinden serileştirir
ve kuyruk gecikmesi yaşanabilir. Üretim için **Ollama replicas + load
balancer** (örn. `caddy` arkasında) önerilir.

### 14.1.8 Değerlendirme
Halüsinasyon ve doğruluk metrikleri 100 sentetik soru üzerinde
ölçülmüştür. Gerçek kullanıcı sorularındaki dağılım farklı olabilir;
**üretim ortamında pasif log + örnekleme + insan etiketleme**
metodolojisi sürekli iyileştirme için gereklidir.

## 14.2 Gelecek Çalışmalar

### 14.2.1 Yazma Yetkili Asistan (action mode)
Onay-akışlı eylemler: "Bu siparişi onayla?" → 2-aşamalı kullanıcı
onayı + audit trail. `patron.action.log` modeli + soft-undo desteği.

### 14.2.2 Çok-Dilli Genişletme
Intent sınıflandırıcının dil-bilinçli hale getirilmesi, sistem
prompt'unun `_("...")` çevirisi, sözlüklerin `i18n/tr.po + en.po`
formatına alınması.

### 14.2.3 Vektör Arama + RAG
Şirket dokümanlarını (politika, prosedür, sözleşme) embedding'leyip
**Chroma veya pgvector** üzerinden RAG sağlamak. PATRON! "vade politikamız
nedir?" gibi metin-bazlı sorulara da cevap verebilir.

### 14.2.4 Konuşma Özeti / Bellek Sıkıştırma
20+ mesajda dinamik **rolling summary**: ilk 10 mesajı LLM ile özetleyip
prompt'a tek paragraf olarak ekle.

### 14.2.5 Çoklu Model Karması
Hızlı sorular için `llama3.2:3b`, karmaşık tool-calling için `qwen2.5:7b`,
matematik için `qwen-math` — orchestrator karar verir. Maliyet (CPU)
optimizasyonu sağlar.

### 14.2.6 Kullanıcı Geri Bildirim Döngüsü
Her cevap altında 👍/👎 butonu; "yanlış" işaretlenenler `patron.feedback`
modeline kaydedilip aylık prompt iyileştirmesi için örneklenir.

### 14.2.7 Mobil İstemci
OWL chat 360 px altında bozuluyor. Responsive css + PWA manifest ile
mobilde de ofis dışında erişim mümkün olur.

### 14.2.8 Federe Multi-Şirket
Holding senaryosunda farklı `res.company` ID'lerini scope'layan multi
context. PATRON! "X şirketi için satış özeti" diyebilir, otomatik scope
geçişi yapar.

### 14.2.9 Akademik Devam
- Anti-halüsinasyon 3 katman savunmanın **resmi etki ölçümü** (ablation)
- Türkçe ERP NLU için **golden_set'in 1000'e büyütülmesi**
- ReAct vs function-calling vs ReWOO karşılaştırma çalışması

## 14.3 Teknik Borç (kısa vadeli)

| Madde | Aciliyet | Tahmin |
|-------|----------|--------|
| `patron.query.log` → `patron.message` migrasyonunun tamamlanması | Orta | 2 saat |
| Eval JSONL → tablo otomatik etiketleme yardımcı | Orta | 4 saat |
| Mobil responsive scss düzeltmesi | Düşük | 3 saat |
| Türkçe karakter encoding kontrolü (Windows konsol) | Düşük | 1 saat |
| `tool_registry.get_all_schemas()` cache'leme | Düşük | 1 saat |
