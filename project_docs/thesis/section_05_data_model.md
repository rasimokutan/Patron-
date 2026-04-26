# §5 Veri Modeli

PATRON! kendi veritabanı şemasını ERP'nin yanında değil, **içinde**
tutar — Odoo modülünün doğal `models/` mekanizması ile. Bu bölüm
beş ana modeli, ilişkilerini ve tasarım gerekçelerini açıklar.
ER diyagramı: `architecture.md` D6.

## 5.1 Genel Yaklaşım

PATRON!'un veri modeli **iki amaç** etrafında şekillenir:

1. **Konuşma durumu**: kullanıcının sohbet geçmişini, mesajları,
   tool çağrılarını ve sonuçlarını saklamak (audit + bağlam).
2. **Proaktif uyarı**: kullanıcı sormadan kritik durumları (düşük
   stok, vadesi geçmiş fatura, nakit düşüşü) tespit edip raporlamak.

Bu iki amaca hizmet eden 5 model:

| Model | Amaç | Kayıt Hacmi (tipik) |
|-------|------|---------------------|
| `patron.config` | Sistem yapılandırması (Ollama URL, model, prompt) | 1 |
| `patron.conversation` | Bir kullanıcı oturumu | onlarca/gün |
| `patron.message` | Konuşma içindeki tek mesaj | yüzlerce/gün |
| `patron.alert` | Uyarı kuralı tanımı | ~10 (sabit) |
| `patron.alert.event` | Tetiklenmiş uyarı kaydı | onlarca/gün |

Eski `patron.query.log` modeli kademeli olarak `patron.message`
ile değiştirilmektedir (geriye dönük uyumluluk için silinmedi —
§13.3 teknik borç).

---

## 5.2 `patron.config`

### Amaç
Modül-genel yapılandırma. Singleton yaklaşımı (`get_singleton()`)
ile her zaman tek kayıt döner.

### Önemli Alanlar
| Alan | Tip | Açıklama |
|------|-----|----------|
| `ollama_url` | Char | Varsayılan `http://localhost:11434` |
| `ollama_model` | Char | Varsayılan `qwen2.5:7b` |
| `system_prompt` | Text | Türkçe sistem prompt (uzun) |
| `max_tokens` | Integer | Cevap üst sınırı (varsayılan 800) |
| `default_mode` | Selection | `fast` / `auto` / `agent` |
| `enable_post_filter` | Boolean | L3 sayı doğrulama açık/kapalı (ablation için) |
| `enable_intent_override` | Boolean | L1 niyet override açık/kapalı |

### Tasarım Gerekçesi
- Singleton: çoklu kayıt karmaşıklığı pratik fayda getirmiyor
- Tüm prompt+model+toggle aynı yerde: ablation çalışmaları
  (§9.4) için kolay açıp kapatma
- Veritabanında saklanır (XML değil): kullanıcı/yönetici UI'dan
  değiştirebilir, restart gerekmez

---

## 5.3 `patron.conversation`

### Amaç
Bir kullanıcının PATRON! ile yaptığı tek bir oturumu temsil eder.
Tarayıcı session'a benzer ama backend'te kalıcıdır.

### Alanlar
| Alan | Tip | Açıklama |
|------|-----|----------|
| `name` | Char | Konuşmanın insanca adı (ilk soru'dan oluşturulur) |
| `user_id` | Many2one(res.users) | Sahip kullanıcı |
| `company_id` | Many2one(res.company) | Multi-company scope |
| `session_token` | Char | UUID benzeri benzersiz token |
| `active` | Boolean | Arşivlenmiş mi |
| `message_ids` | One2many(patron.message) | Tüm mesajlar |
| `message_count` | Integer (computed) | İndeksli sayım |
| `last_message_date` | Datetime (computed) | Sıralama için |
| `total_tokens` | Integer (computed) | Token muhasebesi |
| `total_latency_ms` | Integer (computed) | Performans metriği |

### Tasarım Gerekçesi
- **session_token**: tarayıcı yenilense bile aynı konuşmayı bul
- **company_id**: gelecekteki holding senaryosu için (§13.2.8)
- **computed alanlar**: liste görünümünde ek sorgu olmadan özet
- **active**: silmek yerine arşivle (audit trail bozulmasın)

### Record Rules
- Patron user → yalnızca kendi konuşmalarını okuma/yazma
- Patron Yöneticisi → tüm konuşmalar

---

## 5.4 `patron.message`

### Amaç
Bir konuşma içindeki tek bir mesaj. ChatML benzeri rol sistemi.

### Alanlar (özet)
| Alan | Tip | Açıklama |
|------|-----|----------|
| `conversation_id` | Many2one(patron.conversation) | Üst konuşma |
| `user_id` | Many2one(res.users) | Yazar (system için NULL) |
| `sequence` | Integer | Konuşma içi sıra |
| `role` | Selection | `user` / `assistant` / `tool` / `system` |
| `content` | Text | Metin gövdesi |
| `tool_calls` | Json | Assistant'ın istediği tool çağrıları |
| `tool_name` | Char | role=tool için tool adı |
| `tool_result` | Json | role=tool için ham sonuç |
| `chart_data` | Json | UI'da Chart.js render için |
| `table_data` | Json | UI'da tablo render için |
| `highlights` | Json | UI'da vurgulanacak kart verileri |
| `token_usage` | Integer | Bu mesajın LLM tüketimi |
| `latency_ms` | Integer | Üretim süresi |
| `llm_model` | Char | Hangi model kullanıldı |
| `status` | Selection | `pending` / `done` / `error` |
| `error_message` | Text | Hata varsa açıklama |

### Tasarım Gerekçesi
- **role enum**: ChatML standardı LLM tarafına yeniden gönderim
  için doğal
- **Json alanlar**: Postgres `jsonb`, hem esnek hem indekslenebilir
- **chart/table/highlights ayrı**: UI tarafının ham JSON'u parse
  etmek zorunda kalmaması, frontend basit kalır
- **token_usage + latency_ms**: §12.4 metrik raporları için
  doğrudan hazır veri
- **llm_model**: gelecekte çoklu model deneyimi (§13.2.5)
  karşılaştırma için audit sağlar

### Boyut Yönetimi
Mesaj sayısı zamanla artar; veritabanı boyutunu kontrol için:
- Eski konuşmaları arşivleme (`active=False`)
- Saklanan mesaj sayısı için yapılandırma (`max_messages_per_conversation`)
- Gelecek: rolling summary ile sıkıştırma (§13.2.4)

---

## 5.5 `patron.alert`

### Amaç
Proaktif uyarı kuralı tanımı. Cron tarafından düzenli olarak
değerlendirilir; eşik aşıldığında `patron.alert.event` kaydı üretir.

### Alanlar
| Alan | Tip | Açıklama |
|------|-----|----------|
| `name` | Char | Kullanıcıya görünen ad |
| `rule_type` | Selection | `stock_low` / `overdue_invoice` / `cash_drop` |
| `threshold` | Float | Eşik (rule'a göre anlam değişir) |
| `active` | Boolean | Açık/kapalı |
| `sequence` | Integer | Çalışma sırası |
| `last_run` | Datetime | Son değerlendirme zamanı |
| `last_hit_count` | Integer | Son turda kaç tetikleme |
| `notes` | Text | Yönetici notu |

### Built-in Kurallar (data XML)
1. **Düşük Stok** (`stock_low`, threshold=10) — `qty_available <
   threshold` olan ürün sayısı
2. **Vadesi Geçmiş Fatura** (`overdue_invoice`, threshold=7) —
   `invoice_date_due` üzerinden N gün geçmiş ödenmemiş fatura
3. **Nakit Düşüşü** (`cash_drop`, threshold=20.0) — son 7 günün
   nakit hareketi önceki 7 güne göre %X'ten fazla düşmüşse

### Tasarım Gerekçesi
- **rule_type enum**: yeni kural eklemek için tek bir yöntem
  (`_evaluate_<type>(record)`); açık-kapalı toggle güvenli
- **threshold tek alan**: pek çok kural için yeterli; bileşik
  parametreli kurallar için `params` JSON alanı eklenebilir
  (gelecek)
- **last_run + last_hit_count**: yönetici listede kuralın "yaşıyor
  mu" görmek için tek bakışta

---

## 5.6 `patron.alert.event`

### Amaç
Tetiklenmiş bir uyarının kaydı. UI banner bileşeni `acknowledged=False`
olanları gösterir.

### Alanlar
| Alan | Tip | Açıklama |
|------|-----|----------|
| `alert_id` | Many2one(patron.alert) | Üst kural |
| `triggered_at` | Datetime | Tetik zamanı |
| `summary` | Char | Banner için kısa metin |
| `payload` | Text | Ham debug verisi |
| `acknowledged` | Boolean | Kullanıcı gördü/kapattı |

### Tasarım Gerekçesi
- **summary** ayrı: UI banner ham JSON parse etmek zorunda kalmaz
- **payload** opsiyonel: yönetici sorun çıktığında ne tetiklediğini
  görür
- **acknowledged**: silmek yerine işaretle (audit trail)

---

## 5.7 İlişki Diyagramı (özet)

```
res.users  1───* patron.conversation  1───* patron.message
                       │
                       └── company_id ──→ res.company

patron.alert  1───* patron.alert.event
patron.config (singleton)
```

Tam ER diyagramı: `architecture.md` D6.

---

## 5.8 Veri Hacmi ve Performans Notları

100 aktif Patron kullanıcısı, kişi başı günde 30 soru varsayımıyla:
- 3,000 mesaj/gün → 1.1M mesaj/yıl
- Her mesaj ortalama 2 KB JSON → ~2.2 GB/yıl

PostgreSQL bu hacmi **rahatlıkla** yönetir. Kritik nokta:
- `patron.message.conversation_id` üzerinde index var (FK)
- `patron.alert.event.triggered_at` üzerinde index önerilir
  (banner sorgusu için) — §13.3 teknik borç
- `total_tokens / total_latency_ms` computed alanları `store=True`
  (her sorguda yeniden hesaplanmaz)

## 5.9 Migration Notu

PATRON! Odoo 19'un `migrations/<v>/post-migration.py` mekanizmasını
kullanır. v0.3 → v0.3.5 geçişinde `patron.query.log`'tan `patron.message`'a
veri taşıma kısmen tamamlanmıştır; tam tamamlama §13.3'te listelidir.

Migration güvenliği:
- `version` bump'ı bağlam dışı atlamak yapılmaz (her bump uygulanır)
- Patch versiyon (3.5 → 3.5.1) yeni schema değişikliği gerektirmez
- Schema-breaking değişiklik minor bump'ı zorunlu kılar (3.5 → 3.6)

## 5.10 Bölüm Çıkışı

Veri modeli üç tasarım sözünü tutar:
1. **Audit edilebilir**: her mesaj, her tool çağrısı, her uyarı kalır
2. **Esnek ama tipli**: JSON alanlar şema dışı veri için, enum'lar
   bütünlük için
3. **Performant**: computed alanlar `store=True`, FK'larda index

Sonraki bölüm bu modellerin **kim tarafından okunup yazılabileceğini**
güvence altına alan erişim katmanını anlatır.
