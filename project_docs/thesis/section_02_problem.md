# §2 Problem Tanımı

## 2.1 Problem Bağlamı: ERP'nin Yönetim Diyaloğundan Kopukluğu

ERP sistemleri "tek doğru veri kaynağı" (single source of truth) olarak
konumlanır, fakat bu verinin kullanım bağlamı çoğunlukla **operasyonel**
düzeyde kalır: muhasebeci faturayı keser, stok sorumlusu sayım yapar,
satıcı sipariş açar. Yönetim katmanı ise aynı veriden farklı bir şey
ister — özet, eğilim, sapma, soru-cevap. Bu beklenti ERP'nin doğal
çıktısı değildir; rapor ekranları, dashboard'lar ve özel sorgular bu
boşluğu doldurmak için sonradan eklenir, ancak şu sürtünme noktaları
kalmaya devam eder:

| Sürtünme | Sonuç |
|----------|-------|
| Sezgisel olmayan menü yapısı | "Bu rapor nerede?" sorusu, BT desteği |
| Sabit raporlar yetersiz | Özelleştirme için geliştirici talebi |
| Filtre/parametre yorucu | Yöneticinin kendi kendine ulaşamaması |
| Veri büyük, görselleştirme statik | İçgörü için uzman aracı (Power BI vb.) |
| Anlık soru → ekran navigasyonu | Karar gecikmesi |

Bu sürtünmenin kümülatif etkisi, ERP'nin **yönetim için kullanım
sıklığını** azaltır. Yönetici "geçen ay vade dışı alacak ne kadar?"
sorusunu sormak yerine muhasebeden e-posta ile cevap bekler. Bu
döngü ERP'yi günlük karar diyaloğunun dışına iter.

## 2.2 LLM'in Sunduğu Çözüm Vaadi ve Yeni Sorunlar

LLM'ler doğal dilde sorulan bir soruyu **yapısal işleme** çevirebilir;
sonucu yine doğal dilde özetleyebilir. Bu kapasiteyle bir LLM-ERP
asistanı, yukarıdaki sürtünme listesini büyük ölçüde ortadan kaldırma
potansiyeli taşır. Ancak doğrudan kurulan bir entegrasyon yeni
problemler doğurur:

### 2.2.1 Veri Gizliliği Problemi
Ticari LLM API'leri (OpenAI, Anthropic, Google) sorgular sırasında
veriyi internet üzerinden alır. ERP içindeki müşteri ismi, ciro,
tedarikçi koşulları, üretim takvimi gibi bilgiler bu yolla **kuruluş
dışına çıkar**. KVKK 6. madde, sektörel düzenlemeler (BDDK, EPDK) ve
işletme gizlilik politikaları bu sızıntıyı çoğunlukla kabul edilemez
kılar.

### 2.2.2 Yazma Yetkisi Problemi
LLM tabanlı kopilotlar (ör. Microsoft Dynamics Copilot, SAP Joule)
yazma eylemlerini destekler: "Bu siparişi onayla", "Bu faturayı
ödeme bekleyenler kuyruğuna al". Bu yetkinin yanlış kullanımı doğrudan
operasyonel hasara yol açar — silinen sipariş, yanlış tutarda fatura,
stok sayım ezilmesi gibi. LLM'in olasılıksal doğası, %0 hata garantisi
veremez. Ek olarak audit trail ve onay akışları eklemek mimariyi
hızla karmaşıklaştırır.

### 2.2.3 Türkçe Doğal Dil İşleme Zayıflığı
Çoğu temel model İngilizce ağırlıklı veriyle eğitilmiştir. Bu
durumun pratik etkileri:

- "Geçen ay" / "geçtiğimiz ay" / "bir önceki ay" gibi eşanlamlı
  zaman ifadeleri farklı niyet sınıflarına düşebilir.
- Türkçe morfolojisi nedeniyle "müşterilerimiz" → "müşteri" kök
  çıkarımı bazı modellerde tutarsızdır.
- Ürün/müşteri isimleri Türkçe karakterli olduğunda model
  metinde bunları parametre olarak ayırt etmekte zorlanabilir.
- Sayı formatı (`40.000,00`) İngilizce eğitilmiş modelde
  `40.0` olarak yorumlanabilir.

### 2.2.4 Halüsinasyon Problemi
LLM'in en bilinen sorunu: kaynakta olmayan bilgiyi sanki gerçekmiş
gibi üretmesi. ERP gibi **sayısal doğruluğun kritik** olduğu bir
bağlamda, "geçen ay 50 milyon ₺ sattınız" cevabının uydurma olması
yöneticinin yanlış karar almasına yol açar. Halüsinasyon, LLM
tarafının değil, sistem tasarımının çözmesi gereken bir problemdir.

### 2.2.5 Gecikme ve Donanım Problemi
LLM çıkarımı CPU üzerinde 7B parametreli bir model için saniyeler
sürer. "Anında" beklentisi olan bir sohbet arayüzünde bu gecikme
deneyimi bozar. GPU her kuruluşta mevcut olmayabilir; KOBİ
hedefleyen bir çözüm CPU üzerinde kabul edilebilir performans
göstermelidir.

## 2.3 Birleşik Problem İfadesi

Yukarıdaki beş alt problem birlikte ele alındığında, çözülmesi gereken
problem aşağıdaki gibi özetlenebilir:

> **Türkçe konuşan bir yöneticiye, ERP verisini doğal dilde sorma
> imkânı vermek; bunu kuruluş ağı dışına veri sızdırmadan, ERP'ye
> yazma yetkisi vermeden, ekonomik bir donanım üzerinde yapmak ve
> halüsinasyon oranını ölçülebilir bir eşiğin altında tutmak.**

Bu birleşik problem, çözüm uzayında kasıtlı kısıtlamalar yapmayı
zorunlu kılar:

| Kısıt | Tasarım Sonucu |
|-------|---------------|
| Veri kuruluş içinde kalmalı | Yerel LLM (Ollama, `qwen2.5:7b`) |
| Yazma yetkisi yok | Tool katmanında ORM `create/write/unlink` yasaklı |
| Türkçe öncelik | Sistem prompt + tool şemaları + UI Türkçe |
| KOBİ donanımı | 8 GB RAM yeterli; GPU isteğe bağlı |
| Halüsinasyon ≤ %2 | 3 katman savunma (L1/L2/L3) |

## 2.4 Çözüm Uzayında Tipik Yaklaşımlar ve Eksiklikleri

### 2.4.1 Salt Kural Tabanlı (Anahtar Kelime + Sabit Şablon)
- **Avantaj**: hızlı, deterministik, ucuz
- **Eksik**: esnek değil; "geçen ay X ürünü kim aldı" gibi
  birleşik soruyu işleyemez

### 2.4.2 Salt LLM Tool-Calling
- **Avantaj**: esnek, doğal dilde kapsam geniş
- **Eksik**: yavaş (her soru için LLM turu), halüsinasyona açık,
  yanlış tool seçimi sıklığı yüksek

### 2.4.3 Bulut LLM + ERP REST
- **Avantaj**: hızlı kurulum, güçlü model
- **Eksik**: veri sızıntısı, abonelik maliyeti, internet bağımlılığı

### 2.4.4 Yazma Yetkili Kopilot
- **Avantaj**: tam otomasyon vaadi
- **Eksik**: tek hata operasyonel risk, denetim karmaşıklığı

PATRON! bu dört yaklaşımın **hibrit + kısıtlanmış** bir alternatifini
önerir: salt-okunur, yerel, üç-modlu (kural + hibrit + LLM).

## 2.5 Ölçülebilir Başarı Kriterleri

Bu problemi "çözülmüş" saymak için tezde aşağıdaki eşikler
tanımlanmıştır (§12'de değerlendirilir):

| Kriter | Eşik | Ölçüm Yeri |
|--------|------|-----------|
| Doğru tool seçimi (fast) | ≥ %85 | §12.2 |
| Doğru tool seçimi (agent) | ≥ %87 | §12.2 |
| Halüsinasyon oranı (3 katman) | ≤ %2 | §12.3 |
| Cevap gecikmesi P50 (auto, ERP sorusu) | ≤ 6 sn | §12.4 |
| Salt-okunur kanıt (kod denetimi) | 0 yazma çağrısı | §6 |
| Donanım profili | 8 GB RAM, CPU yeterli | §10 |

Bu eşikler, problemin "kabul edilebilir bir prototiple çözüldüğünü"
göstermek için tasarlanmıştır. Tezdeki eşikler endüstriyel ürün
seviyesini değil, **mimari fizibilite** kanıtını temsil eder.
