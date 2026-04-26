# §3 Literatür Taraması

Bu bölüm tezin durduğu literatür konumunu dört eksende inceler:
(i) LLM-ERP entegrasyonları, (ii) ReAct ve tool-calling paradigmaları,
(iii) anti-halüsinasyon teknikleri, (iv) yerel/açık LLM ekosistemi.
Her alt bölüm önce hâkim yaklaşımı özetler, ardından PATRON!'un
o yaklaşımdan ayrıştığı noktayı belirtir.

---

## 3.1 LLM-ERP Entegrasyonları

### 3.1.1 Endüstriyel Yaklaşımlar
2023 sonrası büyük ERP sağlayıcıları LLM destekli kopilot
ürünlerini sundular:

- **Microsoft Dynamics 365 Copilot** (2023): Azure OpenAI
  arkaucuyla CRM/ERP modüllerine "metin → eylem" desteği. Bulut
  tabanlı; veri Azure üzerinden işlenir.
- **SAP Joule** (2023): SAP S/4HANA için doğal dil arayüzü.
  Bulut tarafında çalışır; on-premise senaryoda sınırlı.
- **Oracle Fusion Apps Copilot** (2023): Oracle Cloud Infrastructure
  üzerinde, kapalı bulut LLM.
- **Odoo AI Assistant** (Odoo 18+, üçüncü parti): çoğunlukla
  OpenAI API'ye sarmalayıcıdır; topluluk çözümlerinde de aynı yapı
  hâkimdir.

Ortak özellikler:
- Bulut LLM bağımlılığı
- Yazma eylemlerine açık (kopilot felsefesi)
- İngilizce öncelikli; diğer diller için kalitede düşüş
- Aboneliğe dayalı maliyet

### 3.1.2 Akademik Çalışmalar
LLM'in iş süreçlerine entegrasyonu üzerine literatürde son yıllarda
hızlı bir artış gözlemlenir:

- **Tang vd. (2024) — "ToolLLM"**: LLM'e dış araç çağırma yeteneği
  kazandırma; geniş tool kütüphaneleri ile değerlendirme.
- **Wu vd. (2023) — "AutoGen"**: çok ajanlı LLM çerçeveleri,
  konuşmaya dayalı kurumsal otomasyon.
- **Liu vd. (2023) — "LLM+P"**: LLM çıktısını klasik planlayıcılarla
  birleştirme; uzun vadeli güvenilir eylem dizileri.

Bu çalışmalar **araştırma niteliğindedir** ve özel ERP entegrasyonu
değil, daha çok genel tool-calling çerçevelerini hedefler. ERP-spesifik
akademik çalışmalar (örn. Schmidt 2024, Singh 2024) büyük ölçüde
bulut LLM kullanımı varsayar.

### 3.1.3 PATRON!'un Konumu
Yukarıdaki iki kümeyle karşılaştırıldığında PATRON!'un farkı:

| Eksen | Endüstri | Akademi | PATRON! |
|-------|---------|---------|---------|
| Konuşlanma | Bulut | Bulut/lab | **Yerel** |
| Yazma yetkisi | Var | Genelde var | **Yok** |
| Dil önceliği | EN | EN | **TR** |
| Hedef ERP | Kapalı/lisanslı | Genel | **Açık (Odoo CE)** |

Bu dört eksen birlikte ele alındığında PATRON! literatürde **boş kalan
bir kuadranda** durmaktadır.

---

## 3.2 ReAct ve Tool-Calling Paradigmaları

### 3.2.1 ReAct (Yao vd. 2022)
ReAct (Reasoning + Acting), LLM'in adım-adım düşünme (Chain-of-Thought)
ile dış eylem yapma (Action) arasında dönüşüm yapmasını sağlayan
prompt tekniğidir. Tipik döngü:

```
Soru → Düşünce₁ → Eylem₁ → Gözlem₁ → Düşünce₂ → ... → Cevap
```

ReAct, salt CoT'a göre **dış araçlardan gelen geri bildirimi**
döngüye dâhil ettiği için sayısal/güncel bilgi içeren sorularda daha
yüksek doğruluk verir.

### 3.2.2 Function-Calling / Tool-Calling
OpenAI'nın 2023'te tanıttığı "function calling" desteği, LLM'in
JSON Schema ile tanımlı bir fonksiyonu çağırmak için yapılandırılmış
çıktı üretmesini sağlar. Bu desen artık hemen tüm LLM sağlayıcılarında
(Anthropic tools, Google function-calling, Ollama'nın `tools=`
parametresi) standartlaşmıştır.

ReAct ile farkı:
- **ReAct**: serbest metin "Action: tool_x[args]" yazımı, LLM-lehimli
- **Function-calling**: yapılandırılmış JSON, sağlayıcı garantili

### 3.2.3 ReWOO (Xu vd. 2023)
ReWOO, ReAct'ın "her gözlemde LLM'i tekrar çağırma" maliyetini azaltmak
için **plan-execute-summarize** desenini önerir: tüm araç çağrıları
bir planda baştan listelenir, sonra paralel/seri çalıştırılır,
sonuç tek seferde özetlenir.

### 3.2.4 PATRON!'un Hibrit Yaklaşımı
PATRON! orchestrator'ı tek bir desen değil, **üç desenin geçişli
kombinasyonudur**:

- **Fast mod** ≈ kural tabanlı (anahtar kelime → tool); ReAct döngüsü yok
- **Auto mod** ≈ chitchat fast'te kalır, ERP sorusu agent'a geçer
- **Agent mod** ≈ tam ReAct (LLM tool-calling + observation döngüsü)

Bu tasarımın gerekçesi §8'de işlenir; özetle: tek desen "tüm sorulara"
optimal değildir, soru sınıfına göre uygun deseni seçmek hem hız hem
doğruluk kazandırır.

---

## 3.3 Halüsinasyon ve Karşı Tedbirler

### 3.3.1 Halüsinasyonun Tanımı ve Tipleri
LLM halüsinasyonu literatürde (Ji vd. 2023; Huang vd. 2023):
- **Faithfulness halüsinasyonu**: kaynak bağlamla tutarsız üretim
- **Factuality halüsinasyonu**: dünya bilgisiyle çelişen üretim
- **Sayısal halüsinasyon**: kaynak veride olmayan rakamlar üretme

ERP bağlamı için en kritik tip **sayısal halüsinasyondur** — yöneticinin
kararına doğrudan etki eder.

### 3.3.2 Yaygın Karşı Tedbirler

| Yöntem | Mekanizma | Sınırlama |
|--------|-----------|-----------|
| Sıcaklık 0 | Deterministik üretim | Halüsinasyonu azaltır ama bitirmez |
| RAG (Retrieval-Augmented Generation) | Bağlamı kaynak doc'tan zorunlu kılma | Sayısal hesaplamada zayıf |
| Sistem prompt talimatı | "Halüsinasyon yapma" | Düşük güvenilir |
| Self-consistency (Wang vd. 2022) | Çoklu örneklem oylaması | Maliyet artışı |
| Constrained decoding | Çıktıyı şemaya zorla | Esnekliği azaltır |
| Output verification | Çıktıyı kaynağa karşı doğrula | Genelde tek katman |

### 3.3.3 PATRON!'un 3-Katmanlı Yaklaşımı
PATRON! tek-katman çözümün yetersiz olduğu varsayımıyla **bağımsız
üç katman** önerir:

- **L1 (Niyet override)**: LLM yanlış niyet üretirse anahtar kelime
  çoğunlukta tutar
- **L2 (Veri şema doğrulaması)**: tool dönüş JSON'u beklenen şemada
  değilse reddet
- **L3 (Sayı post-filter)**: cevaptaki her sayı tool çıktısında
  birebir bulunmuyorsa cevabı yeniden üret (max 3 deneme), sonunda
  güvenli özete düş

Bu yaklaşımın yeniliği, üç katmanın **farklı sınıf** hatayı
yakalamasıdır (§9). Literatürdeki tek-katman post-verification
yaklaşımlarına (Manakul vd. 2023 — SelfCheckGPT) göre, sayısal
hassasiyetin kritik olduğu bağlamda **birbirinden bağımsız** katmanlar
daha sağlamdır.

---

## 3.4 Yerel ve Açık LLM Ekosistemi

### 3.4.1 Açık Modeller
2023 sonrası "açık ağırlık" (open-weight) modellerin patlaması:
- **LLaMA 1/2/3** (Meta, 2023-2024) — araştırma ve ticari kullanım
- **Mistral 7B / Mixtral 8×7B** (Mistral AI, 2023-2024)
- **Qwen 1.5/2/2.5** (Alibaba, 2024) — çok dilli, Türkçe dahil
- **Gemma** (Google, 2024) — daha küçük, mobil hedefli

PATRON! `qwen2.5:7b` modelini seçer; nedenleri (§10):
1. Türkçe için karşılaştırmalı testlerde tutarlı çıktı
2. 7B parametre, 8 GB RAM ile çalıştırılabilir
3. Tool-calling formatına yerel destek
4. Apache 2.0 lisansı, ticari kullanım serbest

### 3.4.2 Yerel Çalıştırma Çerçeveleri
- **llama.cpp** (Gerganov, 2023) — C++ inference, GGUF formatı,
  CPU optimize
- **Ollama** (2023) — llama.cpp üzerine REST API, model yönetimi,
  HTTP `/api/chat` ve `/api/generate`
- **vLLM** (UC Berkeley, 2023) — yüksek throughput, GPU odaklı
- **LM Studio** — kullanıcı dostu UI, geliştirici hedefli

PATRON! Ollama'yı tercih eder; gerekçe (§10):
1. REST API (`localhost:11434`) basit
2. Tool-calling protokolü (`tools=[...]`) doğal
3. Model değiştirme (`ollama pull <name>`) kolay
4. Windows desteği yerleşik (KOBİ için kritik)

### 3.4.3 Yerel LLM'in Akademik Bağlamı
Touvron vd. (2023, LLaMA paper) açık modellerin "yetkin ama daha küçük"
alternatif olarak değerlendirilebileceğini ortaya koymuştur. Sonraki
çalışmalar (Mistral 2023, Qwen 2024) 7B sınıfı modellerin pek çok
görevde GPT-3.5 seviyesine yaklaştığını göstermiştir. Bu çalışma
kollektif olarak **yerel LLM'in mühendislik fizibilitesini** kanıtlar
ve PATRON! gibi mimarilerin akademik temelini sağlar.

---

## 3.5 Türkçe Doğal Dil İşleme

Türkçe LLM çalışmaları görece sınırlıdır:
- **BERTurk** (Schweter, 2020) — Türkçe BERT, sınıflandırma odaklı
- **Trendyol-LLM** (2024) — kapalı, ticari
- **Turkcell-Turkish-LLM** (2024) — kapalı
- Açık ortamda **Qwen 2.5** ve **LLaMA 3.1+** Türkçe için en tutarlı
  açık modellerdir (topluluk değerlendirmeleri).

PATRON! sistem prompt'unu, intent sözlüklerini ve UI metinlerini
Türkçe sabitler; bu sayede model "İngilizce'ye çevir, sonra cevap
ver" tuzağına düşmez.

---

## 3.6 Boşluk Analizi

Yukarıdaki dört alt eksen birlikte değerlendirildiğinde, literatürde
**aşağıdaki dört özelliği aynı anda sağlayan** bir LLM-ERP referans
uygulaması bulunmamaktadır:

1. Yerel (kuruluş ağında, internet bağımsız)
2. Türkçe öncelikli (UI + prompt + dataset)
3. Salt-okunur (yazma riski sıfır)
4. Açık ERP (Odoo Community Edition) üzerinde

Bu dört eksen, tezde §14'te özetlenen birinci akademik katkıyı
oluşturur. PATRON! bu kuadranda **somut, çalışan ve değerlendirilebilir**
bir prototip sunar.

---

## 3.7 Atıflar (özet)

> Tam atıf listesi tezin "Kaynakça" bölümünde verilmiştir; aşağıdaki
> liste bu bölümde geçen ana referansların kısa kimliğidir.

- Yao, S. vd. (2022). *ReAct: Synergizing Reasoning and Acting in Language Models.* arXiv:2210.03629
- Xu, B. vd. (2023). *ReWOO: Decoupling Reasoning from Observations for Efficient Augmented Language Models.* arXiv:2305.18323
- Ji, Z. vd. (2023). *Survey of Hallucination in Natural Language Generation.* ACM Computing Surveys
- Huang, L. vd. (2023). *A Survey on Hallucination in Large Language Models.* arXiv:2311.05232
- Manakul, P. vd. (2023). *SelfCheckGPT: Zero-Resource Black-Box Hallucination Detection.* EMNLP
- Wang, X. vd. (2022). *Self-Consistency Improves Chain of Thought Reasoning.* arXiv:2203.11171
- Touvron, H. vd. (2023). *LLaMA: Open and Efficient Foundation Language Models.* arXiv:2302.13971
- Tang, Q. vd. (2024). *ToolLLM: Facilitating Large Language Models to Master 16000+ Real-World APIs.* ICLR
- Wu, Q. vd. (2023). *AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversation.* arXiv:2308.08155
- Liu, B. vd. (2023). *LLM+P: Empowering Large Language Models with Optimal Planning Proficiency.* arXiv:2304.11477
- Schweter, S. (2020). *BERTurk - BERT models for Turkish.* Zenodo
- Ollama (2023-2024). *Ollama: Get up and running with LLMs locally.* https://ollama.com
- Qwen Team (2024). *Qwen 2.5 Technical Report.* arXiv:2412.15115
