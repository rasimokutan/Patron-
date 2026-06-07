# §3 Literatür Taraması

Bu bölüm tezin durduğu literatür konumunu yedi eksende inceler:
(i) açık kaynak ERP sistemleri ve KOBİ bağlamı, (ii) Odoo'nun mimari
ve uygulama literatürü, (iii) Odoo custom module geliştirme ve
genişletilebilirlik, (iv) LLM-ERP entegrasyonları, (v) ReAct ve
tool-calling paradigmaları, (vi) anti-halüsinasyon teknikleri,
(vii) yerel/açık LLM ekosistemi. Her alt bölüm önce hâkim yaklaşımı
özetler, ardından PATRON!'un o yaklaşımdan ayrıştığı veya o temele
yaslandığı noktayı belirtir.

İlk üç eksen (3.1–3.3) tezin **platform temelini** — neden Odoo,
neden açık kaynak — literatürle gerekçelendirir. Sonraki dört eksen
(3.4–3.7) tezin **yapay zekâ katkısını** konumlandırır. Bu ayrım
bilinçlidir: PATRON! ne salt bir Odoo uygulaması ne de salt bir
LLM çalışmasıdır; iki literatürün **kesişiminde** durur ve §3.9'daki
boşluk analizi tam olarak bu kesişimin boş olduğunu gösterir.

---

## 3.1 Açık Kaynak ERP Sistemleri ve KOBİ Bağlamı

### 3.1.1 ERP'nin KOBİ'ler İçin Maliyet İkilemi
Kurumsal Kaynak Planlaması (ERP) sistemleri uzun süre büyük
işletmelerin ayrıcalığı olarak görülmüştür; SAP, Oracle ve benzeri
ticari paketlerin lisans, danışmanlık ve bakım maliyetleri KOBİ'ler
için çoğunlukla erişilemez seviyededir. Snider, da Silveira ve
Balakrishnan (2009) beş Kanadalı KOBİ üzerinde yürüttükleri çok-vaka
çalışmasında, ERP başarısının büyük işletmelere kıyasla **farklı
kritik başarı faktörlerine** bağlı olduğunu; özellikle bütçe kısıtı,
iç teknik kapasite eksikliği ve danışman bağımlılığının KOBİ'lerde
belirleyici olduğunu ortaya koymuştur. Bu bulgu, KOBİ'lerin maliyet
duyarlı, kendi kendine yetebilir çözümlere yönelmesinin akademik
gerekçesini oluşturur.

### 3.1.2 Açık Kaynak ERP'nin Yükselişi
Bu maliyet ikilemine yanıt olarak açık kaynak ERP (OSS-ERP) sistemleri
bir alternatif olarak literatüre girmiştir. Johansson ve Sudzina
(2008) açık kaynak ERP'nin KOBİ'ler için sunduğu olanakları erken
dönemde inceleyerek, **maliyetin** açık kaynak ERP tartışmalarında
en görünür faktör olsa da benimseme kararında çoğu zaman **ikincil**
kaldığını; esneklik, satıcı bağımsızlığı ve kaynak koda erişimin
asıl belirleyiciler olduğunu göstermiştir. Sonraki sistematik
literatür taramaları bu çıkarımı genişletmiştir: Yulianto, Meyliana,
Prabowo ve Hidayanto (2020) 51 makaleyi inceleyerek KOBİ'lerde ERP
seçim kriterlerini beş gruba ayırmış ve gelişmekte olan ülkelerde
**maliyet ve özelleştirilebilirliğin** seçimde öne çıktığını
raporlamıştır.

### 3.1.3 Açık Kaynak ERP Ekosistemi
Günümüz açık kaynak ERP alanı çoklu oyunculu bir ekosistemdir:
- **Odoo** (eski adıyla OpenERP / TinyERP) — Python tabanlı, modüler,
  topluluk (CE) + kurumsal (EE) ikili lisans modeli
- **ERPNext** (Frappe) — tam açık kaynak, KOBİ odaklı
- **Dolibarr** — hafif, küçük işletme hedefli
- **Apache OFBiz**, **iDempiere/ADempiere** — kurumsal ölçek, Java

Karşılaştırmalı değerlendirmeler Odoo'yu **modülerlik, modern arayüz
ve geniş iş ortağı ekosistemi** ile orta-büyük KOBİ'ler için; ERPNext'i
ise tam açık kaynak lisansı ile maliyet-duyarlı küçük işletmeler için
öne çıkarır. PATRON!'un Odoo'yu hedef alması bu literatürle uyumludur:
Odoo'nun **Python web çerçevesi** ve **ORM tabanlı veri modeli**, dış
bir asistanın güvenli ve programatik biçimde okuma yapması için olgun
bir zemin sunar.

### 3.1.4 PATRON! ile İlişki
Bu literatür PATRON!'un platform seçimini doğrular: açık kaynak ERP,
KOBİ'lerin maliyet ikilemine yanıttır; fakat literatürdeki çalışmalar
**ERP'nin kurulması/uyarlanması** ile ilgilenir, kurulu ERP'den
**doğal dille bilgi alınması** ile değil. PATRON! tam da bu kullanım
sonrası katmanı — yöneticinin SQL/rapor bilmeden veriye erişmesi —
hedefler.

---

## 3.2 Odoo: Mimari ve Uygulama Çalışmaları

### 3.2.1 Odoo Uygulama Vaka Çalışmaları
Odoo'nun KOBİ'lerde uygulanması, özellikle gelişmekte olan ülkelerde,
zengin bir vaka çalışması literatürüne sahiptir:

- **Limantara ve Jingga (2017)** — Endonezya'da bir mikro işletmede
  (CV. XYZ, buz üretimi) Odoo'nun **satın alma ve üretim** modüllerini
  vaka çalışması yöntemiyle uygulamış; açık kaynak ERP'nin küçük
  ölçekte fizibil olduğunu göstermiştir.
- **Wu ve Chen (2020)** — Odoo'yu bir **iş zekâsı (BI)** aracıyla
  birleştirerek KOBİ için senaryo tabanlı bir vaka kurgulamış;
  Odoo'nun raporlama/analitik katmanının dış araçlarla
  zenginleştirilebileceğini ortaya koymuştur.
- **Ibrahim, Dharmawan ve Ngatini (2022)** — Odoo 15 üzerinde bir
  taşımacılık KOBİ'si için **filo yönetimi** çözümü geliştirmiş;
  açık kaynak ERP'nin sınırlı modül kapsamının özelleştirme ile
  aşılabildiğini göstermiştir.

Bu çalışmaların ortak deseni: Odoo standart modülleri **bir başlangıç
noktasıdır**, gerçek değer ise alana özgü uyarlama ve dış araç
entegrasyonu ile ortaya çıkar.

### 3.2.2 Odoo'nun Teknik Mimarisi
Odoo, akademik ve teknik literatürde üç katmanlı bir mimari ile
tanımlanır: (i) PostgreSQL veritabanı, (ii) Python sunucu katmanı
(ORM + iş mantığı), (iii) web istemcisi. Bu mimarinin PATRON! için
kritik özelliği **ORM soyutlamasıdır**: her iş nesnesi (`sale.order`,
`account.move`, `stock.quant` vb.) tutarlı bir model arayüzü sunar;
bu da bir dış asistanın veriye **ham SQL yerine model düzeyinde**
ve erişim haklarına saygılı biçimde ulaşmasını mümkün kılar.

### 3.2.3 Eğitsel ve Yerelleştirme Boyutu
Literatür Odoo'yu maliyetinin düşüklüğü, esnekliği ve tam kontrol
sunması nedeniyle üniversitelerde **ERP öğretimi için bir alternatif
platform** olarak da konumlandırır. Türkiye bağlamında ise Odoo'nun
Türkçe dil desteği, yerelleştirme paketleri (e-Fatura, e-Arşiv,
e-İrsaliye) ve büyüyen iş ortağı ekosistemi, platformu yerel KOBİ'ler
için cazip kılmaktadır. PATRON!'un **Türkçe öncelikli** tasarımı bu
yerel bağlamla doğrudan örtüşür.

---

## 3.3 Odoo Custom Module Geliştirme ve Genişletilebilirlik

### 3.3.1 Modül Tabanlı Genişletilebilirlik
Odoo'nun en ayırt edici özelliği **eklenti (addon) mimarisidir**:
çekirdek değiştirilmeden, manifest dosyası, model, görünüm (view),
güvenlik kuralı ve controller içeren bağımsız modüller ile sistem
genişletilebilir. Bu desen, açık kaynak ERP'nin "sınırlı modül
kapsamı" eleştirisine (§3.1.2) yapısal yanıttır: eksik işlevsellik
bir custom module ile eklenir.

### 3.3.2 Modül Geliştirmenin Otomasyonu
Modül geliştirmenin tekrar eden ve hataya açık doğası, literatürde
otomasyon çabalarını tetiklemiştir. **Pichidtienthum, Pugsee ve
Cooharojananone (2021)** Odoo için **düşük-kodlu (low-code) bir modül
üreteci** önermiş; geliştiricilerin model ve görünüm tanımlarından
otomatik kod üretmesini sağlayarak hata yüzeyini azaltıp mantıksal
tasarıma odaklanmayı amaçlamıştır. Bu çalışma, modül geliştirmenin
**şablonlaştırılabilir** bir mühendislik pratiği olduğunu kanıtlar.

### 3.3.3 PATRON!'un Modül Olarak Konumu
PATRON! tam olarak bu genişletilebilirlik felsefesinin bir ürünüdür:
Odoo çekirdeğine dokunmadan, standart addon yapısında (model +
controller + güvenlik + statik varlıklar) geliştirilmiş bir
**v19.0** modülüdür. Literatürdeki modül geliştirme çalışmalarından
ayrıştığı nokta ise işlevidir: çoğu custom module yeni bir **iş
süreci** ekler (filo, depo, üretim vb.); PATRON! ise yeni bir
**etkileşim katmanı** — yerel LLM destekli doğal dil arayüzü — ekler.
Bilindiği kadarıyla literatürde Odoo'ya **salt-okunur, yerel LLM
tabanlı bir doğal dil sorgu modülü** olarak yaklaşan eşdeğer bir
akademik çalışma bulunmamaktadır; bu boşluk §3.9'da ele alınır.

---

## 3.4 LLM-ERP Entegrasyonları

### 3.4.1 Endüstriyel Yaklaşımlar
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

### 3.4.2 Akademik Çalışmalar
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
akademik çalışmalar büyük ölçüde bulut LLM kullanımı varsayar.

### 3.4.3 PATRON!'un Konumu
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

## 3.5 ReAct ve Tool-Calling Paradigmaları

### 3.5.1 ReAct (Yao vd. 2022)
ReAct (Reasoning + Acting), LLM'in adım-adım düşünme (Chain-of-Thought)
ile dış eylem yapma (Action) arasında dönüşüm yapmasını sağlayan
prompt tekniğidir. Tipik döngü:

```
Soru → Düşünce₁ → Eylem₁ → Gözlem₁ → Düşünce₂ → ... → Cevap
```

ReAct, salt CoT'a göre **dış araçlardan gelen geri bildirimi**
döngüye dâhil ettiği için sayısal/güncel bilgi içeren sorularda daha
yüksek doğruluk verir.

### 3.5.2 Function-Calling / Tool-Calling
OpenAI'nın 2023'te tanıttığı "function calling" desteği, LLM'in
JSON Schema ile tanımlı bir fonksiyonu çağırmak için yapılandırılmış
çıktı üretmesini sağlar. Bu desen artık hemen tüm LLM sağlayıcılarında
(Anthropic tools, Google function-calling, Ollama'nın `tools=`
parametresi) standartlaşmıştır.

ReAct ile farkı:
- **ReAct**: serbest metin "Action: tool_x[args]" yazımı, LLM-lehimli
- **Function-calling**: yapılandırılmış JSON, sağlayıcı garantili

### 3.5.3 ReWOO (Xu vd. 2023)
ReWOO, ReAct'ın "her gözlemde LLM'i tekrar çağırma" maliyetini azaltmak
için **plan-execute-summarize** desenini önerir: tüm araç çağrıları
bir planda baştan listelenir, sonra paralel/seri çalıştırılır,
sonuç tek seferde özetlenir.

### 3.5.4 PATRON!'un Hibrit Yaklaşımı
PATRON! orchestrator'ı tek bir desen değil, **üç desenin geçişli
kombinasyonudur**:

- **Fast mod** ≈ kural tabanlı (anahtar kelime → tool); ReAct döngüsü yok
- **Auto mod** ≈ chitchat fast'te kalır, ERP sorusu agent'a geçer
- **Agent mod** ≈ tam ReAct (LLM tool-calling + observation döngüsü)

Bu tasarımın gerekçesi §8'de işlenir; özetle: tek desen "tüm sorulara"
optimal değildir, soru sınıfına göre uygun deseni seçmek hem hız hem
doğruluk kazandırır.

---

## 3.6 Halüsinasyon ve Karşı Tedbirler

### 3.6.1 Halüsinasyonun Tanımı ve Tipleri
LLM halüsinasyonu literatürde (Ji vd. 2023; Huang vd. 2023):
- **Faithfulness halüsinasyonu**: kaynak bağlamla tutarsız üretim
- **Factuality halüsinasyonu**: dünya bilgisiyle çelişen üretim
- **Sayısal halüsinasyon**: kaynak veride olmayan rakamlar üretme

ERP bağlamı için en kritik tip **sayısal halüsinasyondur** — yöneticinin
kararına doğrudan etki eder.

### 3.6.2 Yaygın Karşı Tedbirler

| Yöntem | Mekanizma | Sınırlama |
|--------|-----------|-----------|
| Sıcaklık 0 | Deterministik üretim | Halüsinasyonu azaltır ama bitirmez |
| RAG (Retrieval-Augmented Generation) | Bağlamı kaynak doc'tan zorunlu kılma | Sayısal hesaplamada zayıf |
| Sistem prompt talimatı | "Halüsinasyon yapma" | Düşük güvenilir |
| Self-consistency (Wang vd. 2022) | Çoklu örneklem oylaması | Maliyet artışı |
| Constrained decoding | Çıktıyı şemaya zorla | Esnekliği azaltır |
| Output verification | Çıktıyı kaynağa karşı doğrula | Genelde tek katman |

### 3.6.3 PATRON!'un 3-Katmanlı Yaklaşımı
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

## 3.7 Yerel ve Açık LLM Ekosistemi

### 3.7.1 Açık Modeller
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

### 3.7.2 Yerel Çalıştırma Çerçeveleri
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

### 3.7.3 Yerel LLM'in Akademik Bağlamı
Touvron vd. (2023, LLaMA paper) açık modellerin "yetkin ama daha küçük"
alternatif olarak değerlendirilebileceğini ortaya koymuştur. Sonraki
çalışmalar (Mistral 2023, Qwen 2024) 7B sınıfı modellerin pek çok
görevde GPT-3.5 seviyesine yaklaştığını göstermiştir. Bu çalışma
kollektif olarak **yerel LLM'in mühendislik fizibilitesini** kanıtlar
ve PATRON! gibi mimarilerin akademik temelini sağlar.

---

## 3.8 Türkçe Doğal Dil İşleme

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

## 3.9 Boşluk Analizi

Yukarıdaki yedi alt eksen birlikte değerlendirildiğinde, iki ayrı
literatür kümesi belirir:

- **Odoo / açık kaynak ERP literatürü** (3.1–3.3): ERP'nin kurulması,
  uyarlanması ve custom module ile genişletilmesi üzerinedir; doğal
  dil / LLM boyutu yoktur.
- **LLM-ERP / tool-calling literatürü** (3.4–3.7): doğal dil arayüzü
  ve halüsinasyon kontrolü üzerinedir; fakat çoğunlukla bulut LLM,
  yazma yetkisi ve İngilizce varsayar; somut bir **açık kaynak ERP**
  zemini nadiren ele alır.

Bu iki kümenin **kesişiminde**, yani aşağıdaki beş özelliği aynı anda
sağlayan bir referans uygulama literatürde bulunmamaktadır:

1. Yerel (kuruluş ağında, internet bağımsız) çalışan LLM
2. Türkçe öncelikli (UI + prompt + dataset)
3. Salt-okunur (yazma riski sıfır)
4. Açık ERP (Odoo Community Edition) üzerinde, standart custom module
   olarak konuşlanan
5. Sayısal halüsinasyona karşı çok-katmanlı savunma içeren

Bu beş eksen, tezde §15'te özetlenen birinci akademik katkıyı
oluşturur. PATRON! bu kesişimde **somut, çalışan ve değerlendirilebilir**
bir prototip sunar: hem Odoo custom module geliştirme pratiğine
(3.3) yeni bir kullanım türü ekler, hem de LLM-ERP literatürüne
(3.4) yerel/salt-okunur/Türkçe bir referans noktası katar.

---

## 3.10 Atıflar (özet)

> Tam atıf listesi tezin "Kaynakça" bölümünde verilmiştir; aşağıdaki
> liste bu bölümde geçen ana referansların kısa kimliğidir.

**Açık kaynak ERP, Odoo ve KOBİ:**
- Snider, B., da Silveira, G. J. C. & Balakrishnan, J. (2009). *ERP implementation at SMEs: analysis of five Canadian cases.* International Journal of Operations & Production Management, 29(1), 4–29. DOI:10.1108/01443570910925343
- Johansson, B. & Sudzina, F. (2008). *ERP systems and open source: an initial review and some implications for SMEs.* Journal of Enterprise Information Management, 21(6), 649–658. DOI:10.1108/17410390810911230
- Yulianto, N., Meyliana, Prabowo, H. & Hidayanto, A. N. (2020). *ERP System Selection for Small Medium Enterprises (SMEs): A Systematic Literature Review.* International Journal of Mechanical Engineering and Technology (IJMET), 11(12), 1–11.
- Limantara, N. & Jingga, F. (2017). *Open source ERP: ODOO implementation at micro small medium enterprises (A case study approach at CV. XYZ in module purchasing and production).* 2017 International Conference on Information Management and Technology (ICIMTech), 340–344. DOI:10.1109/ICIMTech.2017.8273562
- Wu, J. Y. & Chen, L. T. (2020). *Odoo ERP with Business Intelligence Tool for a Small-Medium Enterprise: A Scenario Case Study.* Proceedings of the 2020 11th International Conference on E-Education, E-Business, E-Management, and E-Learning (IC4E). DOI:10.1145/3377571.3377607
- Ibrahim, Dharmawan, Y. S. & Ngatini (2022). *Implementation of Open-Source ERP-Based Fleet Management System on SMEs Transportation Service Provider.* Jurnal RESTI (Rekayasa Sistem dan Teknologi Informasi), 6(5), 883–890.
- Pichidtienthum, S., Pugsee, P. & Cooharojananone, N. (2021). *Developing Module Generation for Odoo Using Concept of Low-Code Development Platform and Automation Systems.* 2021 IEEE 8th International Conference on Industrial Engineering and Applications (ICIEA), 529–533. DOI:10.1109/ICIEA52957.2021.9436754

**LLM, ReAct, tool-calling ve halüsinasyon:**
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
