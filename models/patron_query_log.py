# -*- coding: utf-8 -*-
# patron.query.log modeli.
# Her kullanıcı sorusunu, tespit edilen niyeti, çalıştırılan ORM domain'ini,
# Ollama yanıtını ve performans metriklerini kayıt altına alan salt-eklemeli audit log.
# Sohbet geçmişi de (kullanıcı mesajı + asistan cevabı) bu modelden beslenir.

from odoo import models, fields, api, _
from odoo.exceptions import AccessError


class PatronQueryLog(models.Model):
    _name = "patron.query.log"
    _description = "PATRON! Sorgu ve Konuşma Kaydı"
    _order = "create_date desc, id desc"
    _rec_name = "question"

    # --- Oturum / kullanıcı ---
    user_id = fields.Many2one(
        comodel_name="res.users",
        string="Kullanıcı",
        required=True,
        index=True,
        default=lambda self: self.env.user,
        ondelete="restrict",
    )
    session_token = fields.Char(
        string="Oturum Anahtarı",
        index=True,
        help="Aynı sohbet penceresine ait mesajları gruplamak için istemci tarafında üretilen kimlik.",
    )

    # --- Soru ---
    question = fields.Text(
        string="Soru",
        required=True,
        help="Kullanıcının Türkçe doğal dil sorusu.",
    )
    question_hash = fields.Char(
        string="Soru Hash",
        index=True,
        help="Cache ve tekrar tespiti için SHA-256 özeti.",
    )

    # --- Niyet tespiti ---
    intent_domain = fields.Selection(
        selection=[
            ("sales", "Satış"),
            ("purchase", "Satın Alma"),
            ("stock", "Stok"),
            ("accounting", "Muhasebe"),
            ("mrp", "Üretim"),
            ("mixed", "Karma"),
            ("chitchat", "Sohbet"),
            ("unknown", "Belirsiz"),
        ],
        string="Veri Alanı",
        default="unknown",
    )
    intent_operation = fields.Selection(
        selection=[
            ("trend", "Trend"),
            ("ranking", "Sıralama"),
            ("total", "Toplam"),
            ("comparison", "Karşılaştırma"),
            ("detail", "Detay"),
            ("forecast", "Tahmin"),
            ("other", "Diğer"),
        ],
        string="İşlem Türü",
        default="other",
    )
    intent_payload = fields.Json(
        string="Niyet Verisi",
        help="Çıkarılan tarih aralığı, varlıklar (ürün, müşteri) ve ek parametreler.",
    )

    # --- Veri erişimi ---
    data_model = fields.Char(
        string="Okunan Model",
        help="Sorgu sırasında erişilen Odoo modeli, örn. sale.order.",
    )
    data_domain = fields.Text(
        string="ORM Domain",
        help="Kullanılan domain listesinin string temsili.",
    )
    row_count = fields.Integer(
        string="Satır Sayısı",
        default=0,
    )
    raw_data = fields.Json(
        string="Ham Veri",
        help="Ollama'ya gönderilen özetlenmiş veri seti.",
    )

    # --- LLM yanıtı ---
    llm_model = fields.Char(
        string="LLM Modeli",
        help="Ollama üzerinde kullanılan model adı (örn. llama3.2).",
    )
    llm_prompt = fields.Text(
        string="LLM Prompt",
        help="Ollama'ya gönderilen tam prompt metni.",
    )
    answer_text = fields.Text(
        string="Yanıt Metni",
    )
    chart_data = fields.Json(
        string="Grafik Verisi",
        help="Chart.js formatında hazırlanmış veri: {type, labels, datasets}",
    )
    table_data = fields.Json(
        string="Tablo Verisi",
        help="Görüntülenecek tablo satırları.",
    )

    # --- Performans / hata ---
    duration_ms = fields.Integer(
        string="Süre (ms)",
        default=0,
        help="Soru alındığından yanıt üretildiğine kadar geçen toplam süre.",
    )
    tokens_used = fields.Integer(
        string="Token Sayısı",
        default=0,
    )
    status = fields.Selection(
        selection=[
            ("success", "Başarılı"),
            ("partial", "Kısmi"),
            ("error", "Hata"),
        ],
        string="Durum",
        default="success",
        index=True,
    )
    error_message = fields.Text(
        string="Hata Mesajı",
    )

    # --- Özel metotlar ---
    @api.model
    def create(self, vals):
        """Kullanıcının Patron grubuna ait olduğunu garanti eder."""
        if not self.env.user.has_group("patron.group_patron_user"):
            raise AccessError(_("Bu modüle erişim yetkiniz bulunmamaktadır."))
        return super().create(vals)

    def write(self, vals):
        """Standart kullanıcıların mevcut logları değiştirmesini engeller."""
        if self and not self.env.user.has_group("patron.group_patron_manager"):
            raise AccessError(_("Sorgu kayıtları değiştirilemez."))
        return super().write(vals)

    def unlink(self):
        """Yalnızca Patron Yöneticisi log silebilir."""
        if not self.env.user.has_group("patron.group_patron_manager"):
            raise AccessError(_("Sorgu kayıtlarını silme yetkiniz yoktur."))
        return super().unlink()

    def name_get(self):
        """Listelerde kısa başlık olarak soru metninin ilk 60 karakterini göster."""
        result = []
        for rec in self:
            text = (rec.question or "").strip().replace("\n", " ")
            label = (text[:57] + "…") if len(text) > 60 else text
            result.append((rec.id, label or _("(Boş soru)")))
        return result
