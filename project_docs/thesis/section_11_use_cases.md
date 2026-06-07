# §11 Kullanım Senaryoları

Bu bölüm, önceki bölümlerde mimari ve algoritmik düzeyde tanımlanan
PATRON! ve Odoo Yardım Asistanı (RAG) sistemlerinin **çalışan
prototipler** olarak gerçek kullanımını ekran görüntüleriyle belgeler.
Amaç, sistemin yalnızca tasarımda değil, **canlı bir Odoo 19 kurulumu
üzerinde fiilen** doğal dil sorularını doğru araçlara yönlendirip
sayısal olarak sadık yanıtlar ürettiğini göstermektir. Sayısal/istatistiksel
değerlendirme (eval koşumları, ablation, gecikme metrikleri) ayrı olarak
§12'de raporlanır; bu bölüm **nitel, senaryo-temelli** bir gösterimdir.

## 11.1 Yöntem ve Çekim Ortamı

Tüm ekran görüntüleri tek ve tutarlı bir ortamda alınmıştır:

- **Platform:** Odoo 19 Community Edition, PostgreSQL, Windows
- **Veri:** Şubat–Mayıs 2026 tekstil KOBİ demo veri kümesi (gerçek
  müşteri/satış/üretim akışı simülasyonu; §5'teki seed)
- **LLM:** Ollama üzerinde `qwen2.5:7b` (PATRON!) ve `nomic-embed-text`
  (RAG embedding), tamamı `localhost` üzerinde — **internet bağımsız**
- **Sürümler:** PATRON! `v19.0.5.10.0` (42 araç, 3 mod, routing pin
  motoru, Debug drawer); Yardım Asistanı `v19.0.1.x` (git-clone
  indeksleyici, 768-boyutlu kosinüs top-3)
- **Çekim:** Playwright (Chromium, headless), viewport 1500×1150,
  device scale 2; light tema; ilgili UI öğeleri vurgulanmıştır

> **KVKK notu (KSBÜ kuralı):** Teslim nüshasında öğrenci no / e-posta /
> imza görünmemelidir. Aşağıdaki görüntülerde kullanıcı kimlik köşesi
> maskelenmiş/kırpılmış olarak yer alır.

Senaryolar bilinçli olarak bir **yöneticinin tipik bir iş gününde**
soracağı sorular etrafında kurgulanmıştır: "ne sattık", "kasada ne
var", "neyi ihmal ediyoruz". Her senaryo, sorunun doğal Türkçe biçimini,
sistemin seçtiği aracı ve döndürdüğü yanıtı birlikte gösterir.

---

## 11.2 PATRON! Arayüzü ve Çalışma Modları

### 11.2.1 Karşılama Ekranı
Modül açıldığında kullanıcıyı, örnek soru çipleri içeren boş bir sohbet
arayüzü karşılar. Çipler, sistemin neyi yanıtlayabileceğine dair
keşfedilebilirlik (discoverability) sağlar; yeni kullanıcı "ne
sorabilirim?" engelini aşar.

![PATRON! boş sohbet arayüzü ve örnek soru çipleri](../scenarios/screenshots/01_patron_bos_arayuz.png)

### 11.2.2 Üst Bilgi ve Mod Seçimi
Üst bilgi (header) iki kritik bilgiyi gösterir: (i) bağlı LLM modeli ve
çevrimiçi durumu (`qwen2.5:7b çevrimiçi`), (ii) üç çalışma modu —
**Hızlı / Otomatik / Agent**. Bu modlar §8'de tanımlanan hibrit
orchestrator'ın kullanıcıya açılan yüzüdür: Hızlı mod kural-tabanlı,
Agent mod tam ReAct, Otomatik mod ikisi arasında geçiş yapar.

![Üst bilgi — model durumu ve üç çalışma modu](../scenarios/screenshots/02_patron_header_modlar.png)

### 11.2.3 Şeffaflık: Debug Çekmecesi
Sağ üstteki 🐛 Debug butonu, son turun `tool_calls` ve `tool_result`
zincirini yapısal olarak gösteren bir çekmece açar (§12.6.6/§8). Bu,
hem geliştirme sırasında kök-neden analizini hızlandırmış hem de
sistemin "kara kutu" olmadığını, her yanıtın hangi araç çağrısına
dayandığını **denetlenebilir** kıldığını göstermiştir.

![Debug çekmecesi — tool_calls ve tool_result zinciri](../scenarios/screenshots/03_patron_debug_drawer.png)

---

## 11.3 Senaryo 1 — Aylık Satış Özeti

**Soru:** *"Bu ayki satışlarımız ne kadar?"*

Bu, baseline eval'inde (§12.2) sistemin tool çağırmadan rakam uydurduğu
(hallüsinasyon) ilk örnekti. Düzeltmeler sonrası sistem soruyu
`sales_summary` niyetine çözer, `get_sales_summary` aracını içinde
bulunulan ay penceresiyle çağırır ve yalnızca araç çıktısındaki gerçek
rakamları metne aktarır.

![Aylık satış özeti yanıtı](../scenarios/screenshots/04_patron_satis_ozeti.png)

Senaryonun önemi, sistemin "bu ay" gibi **göreli zaman ifadesini**
deterministik dönem çözücü (§12.8'de P0 olarak ele alınan
`_resolve_period`) ile doğru takvim penceresine bağlamasıdır.

---

## 11.4 Senaryo 2 — Sıralama, Grafik ve Tablo

**Soru:** *"Bu yıl en çok satış yapan 5 müşteri kim?"*

Bu senaryo sistemin tek yanıtta üç çıktı türünü birleştirme yeteneğini
gösterir: (i) doğal dil özeti, (ii) sıralı **tablo**, (iii) karşılaştırmalı
**grafik**. Soru `get_top_customers` aracına yönlenir; "5" sayısı limit
argümanı olarak geçirilir. Araya giren rakamların pin eşleşmesini
bozmaması için kullanılan `_DIGIT_STRIP_RE` mekanizması §12.6.5'te
açıklanır.

![En çok satış yapan 5 müşteri — özet + tablo + grafik](../scenarios/screenshots/05_patron_top_musteri.png)

---

## 11.5 Senaryo 3 — Excel'e Aktarma

**Soru (takip):** Bir özetin ardından *"Bunu Excel'e aktar"*

PATRON! yalnızca veri okumakla kalmaz, sonucu paylaşılabilir bir
biçime de dönüştürür. Bir özet üretildikten sonra "Excel'e aktar"
ifadesi `export_to_excel` meta-aracını tetikler; arayüzde bir indirme
butonu belirir.

![Excel'e aktar — indirme butonu](../scenarios/screenshots/06_patron_excel_buton.png)

İndirilen `.xlsx` dosyası, Odoo'nun gerçek `export_to_excel` boru
hattıyla üretilmiştir: başlık satırı, sütun biçimi ve Türkçe sayı
formatı korunur.

![İndirilen Excel dosyasının içeriği](../scenarios/screenshots/07_patron_excel_dosya.png)

---

## 11.6 Senaryo 4 — Finansal Ayrım: Kasa Bakiyesi ≠ Nakit Akışı

Bu senaryo, tezin **anlamsal yönlendirme** (semantic routing)
katkısının en somut örneğidir (§12.8, hata sınıfı P2). Yönetici dilinde
birbirine yakın görünen iki soru, finansal olarak **tamamen farklı**
büyüklükleri ister:

**Soru A — bakiye:** *"Kasamızda ne kadar nakit var?"*
Bu bir **anlık bakiye** sorusudur; `get_cash_balance` aracına yönlenir.

![Kasa / nakit bakiyesi](../scenarios/screenshots/08_patron_kasa_bakiye.png)

**Soru B — akış:** *"Bu yılın gelen-giden para özeti nedir?"*
Bu bir **dönemsel akış** sorusudur (gelen − giden = net);
`get_cashflow_summary` aracına yönlenir.

![Nakit akışı — gelen / giden / net](../scenarios/screenshots/09_patron_nakit_akisi.png)

Erken sürümlerde "kasa" anahtar kelimesi nakit-akışı pini tarafından
yutuluyor ve bakiye soruları yanlışlıkla akış aracına düşüyordu
(v600 routing düzeltmesi). İki ayrı aracın ve pin ayrımının varlığı,
küçük modelin bu finansal nüansı **kendi başına** ayırt etmesine
güvenilemeyeceğinin; deterministik yönlendirmenin gerekli olduğunun
kanıtıdır.

**Bonus — tahsilat:** *"Bu yıl ne kadar tahsilat yaptık?"* sorusu ise
çıplak "tahsilat" kelimesiyle `get_aged_receivables` (alacak
yaşlandırma) aracına doğru biçimde yönlenir.

![Tahsilat / alacak yaşlandırma](../scenarios/screenshots/09_patron_alacak_yaslandirma.png)

---

## 11.7 Senaryo 5 — Çok-Turlu Bağlam Takibi

**Tur 1:** *"Geçen ay Ankara Bayi'ye ne sattık?"*
**Tur 2:** *"Detayını göster"*

İkinci sorudaki "detayını" zamiri yalnızca önceki turun bağlamında
anlamlıdır. Sistem, konuşma geçmişinden (`patron.conversation`) önceki
niyeti ve varlıkları (Ankara Bayi, geçen ay) miras alarak takip
sorusunu doğru yorumlar (§8 bağlam guard'ı).

![Çok-turlu takip sorusu — "Detayını göster"](../scenarios/screenshots/10_patron_takip_sorusu.png)

Bu davranış, tek-turlu golden-set eval'inde hiç görünmeyen bir yetenektir;
yalnızca ardışık diyalogda ortaya çıkar ve §12.8'deki uzman stres-testi
metodolojisinin gerekçesini oluşturur.

---

## 11.8 Senaryo 6 — Proaktif Uyarı Mimarisi

PATRON! salt reaktif (sorulduğunda yanıtlayan) bir sistem değildir;
tanımlı uyarı kuralları (düşük stok, gecikmiş alacak vb.) eşik altına
düştüğünde arayüzün üstünde proaktif bir **uyarı banner'ı** belirir.
Aşağıdaki görüntü, bir ürün stoğu eşik altına çekilip `evaluate_all()`
çalıştırıldıktan sonra oluşan banner'ı gösterir.

![Proaktif uyarı banner'ı](../scenarios/screenshots/11_patron_alert_banner.png)

Bu, yöneticinin "doğru soruyu sormayı bilmesi" varsayımını gevşeten
bir UX katkısıdır (§15 yan katkı).

---

## 11.9 Hata ve Uç Durumlar

Bir karar-destek aracının güvenilirliği, mutlu yol kadar **başarısızlık
davranışıyla** da ölçülür.

### 11.9.1 LLM Çevrimdışı
Ollama erişilemez olduğunda sistem sessizce yanlış yanıt üretmek yerine,
açık bir çevrimdışı durumu (kırmızı durum noktası + "Tekrar Dene"
butonu + devre dışı bırakılmış girdi) gösterir.

![Ollama çevrimdışı — "Tekrar Dene" durumu](../scenarios/screenshots/12_patron_ollama_offline.png)

### 11.9.2 Aşırı Uzun Girdi
2000+ karakterlik girdi, token bütçesini koruyan bir uyarıyla
sınırlanır; sistem bağlam taşması yaşamadan kullanıcıyı bilgilendirir.

![Çok uzun soru uyarısı](../scenarios/screenshots/13_patron_uzun_soru.png)

---

## 11.10 Yönetim ve Denetim Ekranları

PATRON!'un veri katmanı (§5) standart Odoo görünümleriyle yönetilir;
bu, modülün ekosisteme **doğal bir custom module** olarak oturduğunu
(§3.3) somutlaştırır.

| Ekran | Görüntü |
|-------|---------|
| Konuşmalar listesi | ![Konuşmalar](../scenarios/screenshots/14_patron_konusmalar.png) |
| Uyarı kuralları listesi | ![Uyarı kuralları](../scenarios/screenshots/15_patron_uyari_kurallari.png) |
| Uyarı kuralı formu (tip / eşik / son çalışma) | ![Uyarı kuralı formu](../scenarios/screenshots/16_patron_uyari_form.png) |
| Uyarı olayları (onaylanmış) | ![Uyarı olayları](../scenarios/screenshots/17_patron_uyari_olaylari.png) |
| Sorgu geçmişi / denetim günlüğü | ![Sorgu günlüğü](../scenarios/screenshots/18_patron_sorgu_logu.png) |

Sorgu geçmişi (denetim günlüğü) özellikle kritiktir: salt-okunur bir
sistemde bile **her sorgunun izlenebilir** olması, kurumsal
hesap-verebilirlik ve §6'daki güvenlik modeli için gereklidir.

---

## 11.11 Kod, Test ve Mimari

Bu üç görüntü, çalışan prototipin mühendislik gerçekliğini belgeler.

**Araç kayıt defteri (kod):** 42 aracın merkezî olarak tanımlandığı
`tool_registry.py` (§7).

![Araç kayıt defteri kodu](../scenarios/screenshots/19_patron_tool_registry.png)

**Test çıktısı:** Tez veritabanına dokunulmadan alınan bir kopya
üzerinde çalıştırılan birim testleri — `0 failed, 0 error(s) of 13 tests`.

![Birim test çıktısı](../scenarios/screenshots/20_patron_test_sonucu.png)

**Sistem mimarisi:** Üç katmanlı yapı (Kullanıcı → OWL istemcisi →
PATRON!/RAG → ortak yerel altyapı: Odoo / PostgreSQL / Ollama) ve
"tamamen yerel" sınırı (§4).

![Sistem mimarisi diyagramı](../scenarios/screenshots/21_patron_mimari.png)

---

## 11.12 Odoo Yardım Asistanı (RAG) Senaryoları

İkincil sistem, PATRON!'un veri-sorgulama odağını tamamlayan bir
**bilgi-erişim** asistanıdır: Odoo'nun resmî dokümantasyonunu
indeksleyip kullanıcı sorularını kaynak-temelli (RAG) yanıtlar.

### 11.12.1 Sohbet Arayüzü
![RAG boş sohbet arayüzü](../scenarios/screenshots/22_rag_bos_arayuz.png)

**Soru:** *"Satış teklifini nasıl onaylarım?"* — sistem adım adım,
**kaynak-atıflı** bir yanıt verir; yanıt indekslenmiş dokümandan
türetildiği için halüsinasyon riski düşüktür.

![RAG kaynaklı soru-cevap](../scenarios/screenshots/23_rag_soru_cevap.png)

**İkinci senaryo (operasyonel):** *"Stok transferinde Doğrula butonu
neden yok?"*

![RAG ikinci senaryo](../scenarios/screenshots/24_rag_senaryo2.png)

### 11.12.2 İndeks ve Yönetim Ekranları
| Ekran | Görüntü |
|-------|---------|
| Geçmiş sohbetler | ![Geçmiş sohbetler](../scenarios/screenshots/25_rag_gecmis_sohbetler.png) |
| İndeksleme sihirbazı (branch / max_files) | ![İndeks sihirbazı](../scenarios/screenshots/26_rag_indeks_sihirbaz.png) |
| İndekslenmiş chunk listesi (768-dim) | ![Chunk listesi](../scenarios/screenshots/27_rag_chunk_listesi.png) |
| Ayarlar (Ollama URL / embed modeli / repo) | ![Ayarlar](../scenarios/screenshots/28_rag_ayarlar.png) |

RAG asistanının indeksleme katmanı (chunk + 768-boyutlu embedding +
kosinüs top-3), PATRON!'un araç katmanından farklı bir halüsinasyon
kontrol stratejisi temsil eder: **veriyi hesaplamak** yerine **kaynağı
getirmek**. İki sistem birlikte, açık kaynak ERP üzerinde yerel LLM'in
iki ayrı kullanım türünü (yapısal veri sorgulama + belge erişimi)
gösterir.

---

## 11.13 Senaryolardan Değerlendirmeye

Bu bölümdeki senaryolar sistemin **çalıştığını** nitel olarak gösterdi.
Ancak "çalışıyor" iddiası, ölçülebilir doğruluk, halüsinasyon oranı ve
gecikme rakamlarıyla desteklenmedikçe akademik olarak yetersizdir.
Bir sonraki bölüm (§12) tam da bunu yapar: 100 soruluk golden-set
üzerinde üç modun nicel değerlendirmesi, anti-halüsinasyon katmanlarının
ablation analizi ve gecikme dağılımları.
