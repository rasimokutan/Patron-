# §1 Giriş

## 1.1 Çalışmanın Bağlamı

Kurumsal Kaynak Planlaması (ERP) sistemleri 1990'lardan bu yana
işletmelerin satış, satın alma, stok, muhasebe ve üretim süreçlerini
tek bir veri tabanı altında yöneten omurga yazılımlarıdır. Bu
sistemler işletme verisinin çoğunu üretir, ancak bu verinin **karar
destek aracına** dönüşmesi büyük ölçüde uzman raporcuların elinde
kalmıştır. Standart bir ERP'de bir yöneticinin "geçen ay en çok satılan
beş ürün" gibi sıradan bir soruyu yanıtlaması için ya bir rapor
ekranını açması, ya filtre ayarlamak için BT desteği istemesi ya da
özel bir SQL sorgusu yazdırması gerekir. Bu sürtünme, ERP'nin günlük
yönetim diyaloğunda kullanım sıklığını düşürür.

2022 sonrası yaygınlaşan büyük dil modelleri (Large Language Models —
LLM) bu sürtünmeyi azaltma vaadini taşır. Doğal dilde sorulan bir
soruyu yapısal bir sorguya dönüştürebilen, sonucu yine doğal dilde
özetleyebilen bir asistan, ERP'yi ekran-tabanlı bir uygulama olmaktan
çıkarıp **konuşmaya dayalı bir karar destek sistemine** dönüştürebilir.
Ancak bu vaadin önünde üç ana engel vardır:

1. **Veri gizliliği**: bulut tabanlı LLM API'lerine ERP verisi göndermek
   pek çok kurum için kabul edilemezdir (KVKK, sektörel düzenlemeler).
2. **Yazma yetkisi riski**: LLM'in yanlış komut üretmesi ("yanlış sipariş
   onaylandı", "stok sıfırlandı") ciddi operasyonel hasarlara yol açabilir.
3. **Türkçe doğal dil işleme zayıflığı**: çoğu LLM İngilizce ağırlıklı
   eğitilmiştir; Türkçe niyet sınıflandırma ve isim çıkarımı doğruluğu
   düşüktür ve bu durum doğrudan "yanlış soruya doğru cevap" hatalarına
   yol açar.

Bu üç engel birlikte ele alındığında, **yerel + Türkçe + salt-okunur**
bir LLM-ERP entegrasyonu için açık bir tasarım boşluğu doğar. Bu tez
bu boşluğa yönelik bir prototipi (PATRON!) ve onun mimari kararlarını
ortaya koyar.

## 1.2 Çalışmanın Amacı

Tezin amacı şunu göstermektir:

> Açık kaynak bir ERP (Odoo 19 Community Edition) üzerinde, internet
> bağlantısı olmadan çalışan, tamamen Türkçe arayüz sunan ve veriye
> yalnızca **okuma** erişimi olan bir LLM destekli yönetim asistanı
> tasarlanabilir, uygulanabilir ve halüsinasyon oranı kabul edilebilir
> sınırlar içinde tutulabilir.

Bu amaç üç ölçülebilir alt hedefe bölünür:

- **H1 — Mimari uygulanabilirlik**: yerel `qwen2.5:7b` modeli ile
  Odoo 19 ORM arasında salt-okunur bir tool katmanı kurulabilir;
  17 tool 5 ana ERP alanını (satış, satın alma, stok, muhasebe,
  üretim) kapsar.
- **H2 — Doğru tool seçimi**: doğal dilde Türkçe sorulara karşılık
  fast modunda ≥ %85, agent modunda ≥ %87 doğru tool çağrılır
  (100 soruluk sentetik altın küme).
- **H3 — Halüsinasyon kontrolü**: çok katmanlı savunma ile cevaplarda
  uydurma sayı oranı ≤ %2'de tutulabilir.

## 1.3 Çalışmanın Katkıları

Detayları §15'te işlenen üç ana katkı şunlardır:

1. **Yerel + Türkçe + Salt-okunur LLM-ERP mimarisi**: literatürde
   bulut LLM, yazma yetkili kopilot ve İngilizce-öncelikli
   yaklaşımların hâkim olduğu ortamda tersi yönde tasarlanmış
   bir referans uygulama.
2. **ReAct + Hibrit 3-modlu orchestrator**: anahtar kelime tabanlı
   hızlı yol, LLM tabanlı tool-calling ve ikisinin otomatik karması
   arasında geçiş yapan bir karar mekanizması; her sorunun gerektirdiği
   karmaşıklık seviyesinde işlem yapılır.
3. **3-katmanlı anti-halüsinasyon savunması**: niyet override (L1),
   veri şeması doğrulama (L2) ve cevap-içi sayı doğrulama (L3) — her
   katman farklı sınıf hatayı yakalar.

Yan çıktılar olarak (§15.4) Türkçe ERP soru altın kümesi (`golden_set.csv`,
100 soru), meta-tool çıktı dönüştürme deseni (`export_to_excel/pdf`)
ve proaktif uyarı mimarisi (`patron.alert` + cron + UI banner) sunulur.

## 1.4 Çalışmanın Yöntemi

Tasarım-uygulama-değerlendirme döngüsü kullanılmıştır:

1. **Tasarım**: literatür taraması ile boşluk tespiti (§3), ardından
   3-modlu orchestrator ve 3-katmanlı savunmanın mimari kararı (§4).
2. **Uygulama**: 23 günlük geliştirme sürecinde Odoo 19 modülü olarak
   inşa (`PROGRESS.md` audit trail), 17 tool + 13 birim test +
   eval altyapısı (`run_eval.py` + `label_eval.py`).
3. **Değerlendirme**: 100 soruluk altın küme üzerinde 3 mod ölçümü;
   doğruluk, gecikme, kaynak tüketimi metriklerinin karşılaştırılması
   (§12).

## 1.5 Tezin Yapısı

| Bölüm | İçerik |
|-------|--------|
| §1 | Giriş — bu bölüm |
| §2 | Problem tanımı — sorulan sorular ve mevcut ERP kullanım sürtünmesi |
| §3 | Literatür taraması — açık kaynak ERP/Odoo, custom module geliştirme, LLM+ERP, ReAct, anti-halüsinasyon, yerel LLM |
| §4 | Sistem mimarisi — bileşen şeması, veri akışı |
| §5 | Veri modeli — `patron.config`, `patron.conversation`, `patron.message`, `patron.alert` |
| §6 | Güvenlik ve erişim — Patron grubu, salt-okunur kanıt |
| §7 | Tool sistemi ve registry — kayıt mekaniği, JSON Schema, meta-tool deseni |
| §8 | ReAct döngüsü ve hibrit orchestrator — fast/auto/agent algoritması |
| §9 | Anti-halüsinasyon tasarımı — L1/L2/L3 katmanları |
| §10 | Implementation detayları — Odoo 19 + OWL 2 + Ollama entegrasyonu |
| §11 | Kullanım senaryoları — örnek diyaloglar + ekran görüntüleri |
| §12 | Sistem değerlendirmesi — eval sonuçları, ablation |
| §13 | Hibrit mimari — önceden tanımlı araçlar + emergent Text-to-SQL |
| §14 | Sınırlamalar ve gelecek çalışmalar |
| §15 | Akademik katkılar |
| §16 | Sonuç |
| Kaynakça | Akademik kaynaklar + yazılım/ürünler (31 kayıt) |
| Ek A | Tool kataloğu (17 tool şeması) |
| Ek B | Altın küme örnek soruları |

## 1.6 Terminoloji Notu

- **LLM** (Large Language Model): büyük dil modeli; bu çalışmada
  `qwen2.5:7b` (Alibaba, 2024) kullanılmıştır.
- **ReAct** (Reasoning + Acting, Yao vd. 2022): LLM'in düşünme ve
  araç çağırma adımlarını birleştiren prompt deseni.
- **Tool-calling**: LLM'in JSON şeması ile tanımlı bir aracı (genelde
  bir fonksiyonu) çağırması.
- **Halüsinasyon**: LLM'in kaynakta bulunmayan bilgiyi sanki gerçekmiş
  gibi üretmesi.
- **Salt-okunur (read-only)**: ERP veritabanına `INSERT/UPDATE/DELETE`
  yapmayan, yalnızca `SELECT` benzeri sorgular gerçekleştiren erişim.
- **Patron grubu**: Odoo'nun `res.groups` mekanizması ile tanımlı,
  PATRON! menüsünü ve servislerini görme yetkisi olan kullanıcı seti.
- **Fast / Auto / Agent modları**: PATRON! orchestrator'ın çalışma
  modları (§8); sırayla deterministik anahtar kelime, hibrit ve tam
  ReAct döngüsü.
