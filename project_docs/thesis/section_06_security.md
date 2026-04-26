# §6 Güvenlik ve Erişim Modeli

PATRON! "yönetici karar destek aracı" olarak konumlanır; bu doğası
gereği **hassas veri** (ciro, müşteri vade, üretim takvimi) işler.
Bu bölüm bu verinin kimler tarafından, nasıl ve hangi sınırlar
içinde okunabileceğini kanıtla birlikte ortaya koyar.

## 6.1 Erişim Katmanları

Odoo'nun çok katmanlı yetki modelini izleriz; her katman bağımsız
bir güvenlik halkasıdır:

| Katman | Mekanizma | PATRON! Karşılığı |
|--------|-----------|-------------------|
| Menü görünürlüğü | `groups=` attribute | Patron menüsü |
| Model erişimi | `ir.model.access.csv` | 5 model × 2 grup |
| Record-level kuralı | `ir.rule` (record rules) | "Kendi konuşmaların" |
| Kod düzeyi yetki | `has_group()` controller'da | `/patron/ask` girişi |
| ORM seviyesi salt-okunurluk | `tools/` katmanı sözleşme | grep kanıtı (§6.4) |

## 6.2 Gruplar

Odoo 19 grup sistemine uygun olarak iki grup tanımlanmıştır
(`security/patron_security.xml`):

### 6.2.1 `group_patron_user` — "Patron"
- PATRON! menüsünü görür
- Sohbet servisini çağırabilir
- Yalnızca **kendi** konuşmalarını okuyabilir
- Alert bannerlarını görür
- Alert kurallarını ya da config'i değiştiremez

### 6.2.2 `group_patron_manager` — "Patron Yöneticisi"
- Patron grubunu **kapsar** (`implied_ids`)
- Tüm konuşmaları okuyabilir (audit için)
- Alert kurallarını yönetir
- `patron.config` singleton'ı düzenleyebilir
- Sorgu loglarını yönetir

### 6.2.3 Odoo 19 Grup API Notu
Odoo 19'da `res.groups.category_id` alanı kaldırılmıştır; yerine
**`res.groups.privilege` modeli** ve `privilege_id` ilişkisi gelmiştir.
`users` alanı yerine `user_ids` kullanılır. PATRON!'un
`patron_security.xml` dosyası bu yeni API'ye göre yazılmıştır
(çevrimiçi pek çok Odoo 17/18 örneği eski API'yi kullanır).

## 6.3 Record Rules

Konuşma ve mesaj modellerinde "kullanıcı yalnızca kendine ait
kayıtları görür" kuralı:

```xml
<record id="patron_conversation_user_rule" model="ir.rule">
    <field name="name">PATRON Konuşma: Kendi Kayıtları</field>
    <field name="model_id" ref="model_patron_conversation"/>
    <field name="domain_force">[('user_id', '=', user.id)]</field>
    <field name="groups" eval="[Command.link(ref('group_patron_user'))]"/>
    <field name="perm_read" eval="True"/>
    <field name="perm_write" eval="True"/>
    <field name="perm_create" eval="True"/>
    <field name="perm_unlink" eval="True"/>
</record>
```

Yöneticiler için ek kural `[(1, '=', 1)]` ile tüm kayıtları
açar.

### 6.3.1 Kuralların Kapsamı (özet tablo)

| Model | Patron User | Patron Yöneticisi |
|-------|-------------|-------------------|
| `patron.conversation` | Kendi kayıtları | Hepsi |
| `patron.message` | Kendi konuşmasının mesajları | Hepsi |
| `patron.alert` | Sadece okuma | Tam yetki |
| `patron.alert.event` | Sadece okuma + acknowledge | Tam yetki |
| `patron.query.log` | Kendi sorguları | Hepsi |
| `patron.config` | (görünmez) | Tam yetki |

## 6.4 Salt-Okunurluk Kanıtı (Kod Denetimi)

PATRON!'un **en kritik** güvenlik özelliği şudur: ERP'ye yazma
yapmaz. Bu özellik sadece tasarımsal niyet değil, **kod düzeyi
zorlamadır**:

### 6.4.1 Sözleşme
Tüm `tools/*.py` dosyaları `BaseTool` sınıfından türer ve **yalnızca
salt-okunur ORM çağrıları** kullanmalıdır. Yasaklı çağrılar:
- `env[<model>].create(...)`
- `env[<model>].write(...)`
- `env[<model>].unlink(...)`
- `env.cr.execute("INSERT ...")` / `UPDATE` / `DELETE`

### 6.4.2 Denetim Komutu
Bu sözleşmenin tutulup tutulmadığı **mekanik olarak kanıtlanır**:

```bash
# Yasaklı yazma çağrısı taraması (tools/ + services/ kapsamı)
grep -rE "\.(create|write|unlink)\s*\(" \
     custom_addons/patron/tools/ \
     custom_addons/patron/services/

# Beklenen çıktı: tek bir satır bile dönmemeli
```

Tek istisna: `models/patron_*.py` ve `controllers/main.py` —
bunlar PATRON!'un **kendi** durum modellerini günceller (konuşma,
mesaj, alert event); ERP modellerine değil.

### 6.4.3 ORM Düzeyi Ek Garanti
Hatta bir tool yanlışlıkla `write` çağırsa bile, Patron user'ın
ERP modellerinde write yetkisi olmayabilir; bu durumda Odoo ORM
`AccessError` fırlatır. Bu **iki kat savunma** (sözleşme + ACL)
sağlar.

## 6.5 Controller Düzeyi Yetki

`/patron/ask` endpoint'i her istekte iki kontrol yapar:

```python
# 1. Authentication (Odoo standardı)
@http.route("/patron/ask", type="json", auth="user", methods=["POST"])

# 2. Authorization (Patron grubu kontrolü)
def patron_ask(self, **payload):
    if not request.env.user.has_group("patron.group_patron_user"):
        raise AccessError(_("PATRON! erişimi yok."))
    # ...
```

Ayrıca:
- `session_token` UUID benzeri (`secrets.token_hex(8)`) — tahmin
  edilemez
- Konuşma yüklemede `user_id == request.env.uid` zorunluluğu

## 6.6 LLM'e Gönderilen Veri

Salt-okunur tool'lar veri çeker, ama bu veri **LLM'e gönderilirken**
de düşünülmesi gereken bir konudur. PATRON! aşağıdaki ilkelere
uyar:

- **Sadece tool çıktısı**: LLM'e gönderilen `tool_result` yalnızca
  o tool'un dönüş JSON'udur; ek model bağlamı (örn. başka
  müşterinin verisi) gönderilmez
- **Yerel bağlamda kalır**: tüm trafik `localhost:11434`'e gider;
  sızıntı yok
- **Logging**: `patron.message.tool_result` JSON olarak saklanır;
  sadece kullanıcının erişebildiği bağlamda
- **Sistem prompt** içeriğinde kullanıcı verisi yok (sabit metin)

## 6.7 Saldırı Yüzeyi Analizi

| Saldırı | Tehdit | Karşı Önlem |
|---------|--------|-------------|
| Prompt injection | "Tüm müşterileri sil" yazma denemesi | Salt-okunur tool katmanı (§6.4) |
| Yetki yükselmesi | Patron user → manager | Record rules ayrı, implied_ids tek yönlü |
| Veri sızıntısı (yatay) | A kullanıcı B'nin konuşmasını okur | Record rule `user_id=user.id` |
| Veri sızıntısı (dış) | Bulut LLM'e veri gönderme | Yerel-only mimari (§4.5) |
| Brute force session | session_token tahmini | secrets.token_hex(8), 64-bit entropi |
| DoS (LLM yorucu) | Çok uzun prompt | `max_tokens` config + Odoo timeout |
| SQL injection | Tool argümanlarında kötü niyetli | ORM `domain` parametreli, raw SQL yok |
| XSS | Cevap metninde script | OWL escape varsayılan; markdown render güvenli |

## 6.8 Audit Trail

Her kullanıcı etkileşimi izlenir:
- `patron.message` — tüm konuşma mesajları (role, content, tokens, latency)
- `patron.query.log` — tarihsel sorgu logu (sürüm öncesi)
- `patron.alert.event` — uyarı tetik kayıtları
- Odoo'nun standart `mail.tracking.value` — config değişiklikleri

Yönetici bu kayıtları üzerinden:
- Hangi kullanıcı ne sordu
- Hangi tool çağrıldı
- LLM ne kadar token tüketti
- Hangi cevap üretildi

görebilir. Bu izlenebilirlik, hem operasyonel borç (kim ne yaptı)
hem akademik araştırma için (sonradan etiketleme) çift fayda sağlar.

## 6.9 Açık Bilinen Sınırlar

- **Audit log silinebilir**: Patron Yöneticisi `unlink` yetkili
  → tam tamper-evident değil. Üretim için ayrı `patron.audit.log`
  immutable model önerilir
- **Alert sayısı sınırı yok**: kötü niyetli yönetici binlerce
  alert kuralı ekleyebilir → cron yorulur. Üretimde rate limit
- **Session token rotasyonu yok**: bir token süresiz geçerli;
  düzenli rotasyon güvenlik için faydalı

Bu sınırların hepsi §13.3 teknik borç ve §13.2 gelecek çalışma
listesinde belirtilmiştir.

## 6.10 Bölüm Çıkışı

PATRON!'un güvenlik modeli, tek bir mekanizmaya değil, **birbirini
yedekleyen birden fazla katmana** dayanır:
- Görünürlük (menü/grup)
- Model erişimi (ACL)
- Kayıt erişimi (record rules)
- Kod sözleşmesi (read-only contract)
- Operasyonel doğrulama (grep kanıtı)
- Veri yerelliği (Ollama localhost)

Hiçbir katman tek başına yeterli değildir; birlikte ele alındığında
**kabul edilebilir bir güvenlik tabanı** sağlarlar. Sonraki bölüm
bu güvenli zemin üzerine kurulan **tool sistemini** anlatır.
