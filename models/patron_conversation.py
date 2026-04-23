# -*- coding: utf-8 -*-
# patron.conversation modeli.
# Bir kullanıcının PATRON! asistanıyla yaptığı oturumu temsil eder.
# İlk user mesajından otomatik başlık türetir, mesajları One2many ile tutar,
# toplam token/latency metriklerini derler. Record rule kullanıcıyı kendi
# konuşmalarıyla sınırlar; yönetici tümünü görür.

from odoo import api, fields, models, _
from odoo.exceptions import AccessError


class PatronConversation(models.Model):
    _name = "patron.conversation"
    _description = "PATRON! Konuşma Oturumu"
    _order = "last_message_date desc, id desc"
    _rec_name = "name"

    # --- Kimlik ---
    name = fields.Char(
        string="Başlık",
        required=True,
        default=lambda self: _("Yeni Konuşma"),
        help="İlk kullanıcı mesajından otomatik üretilen kısa başlık.",
    )
    user_id = fields.Many2one(
        comodel_name="res.users",
        string="Kullanıcı",
        required=True,
        index=True,
        default=lambda self: self.env.user,
        ondelete="restrict",
    )
    company_id = fields.Many2one(
        comodel_name="res.company",
        string="Şirket",
        default=lambda self: self.env.company,
        index=True,
    )
    session_token = fields.Char(
        string="Oturum Anahtarı",
        index=True,
        help="Frontend tarafında aynı sohbet penceresini eşlemek için kullanılır.",
    )
    active = fields.Boolean(
        string="Etkin",
        default=True,
        help="Pasif yapılan konuşmalar arşiv görünümünde kalır.",
    )

    # --- Mesajlar ---
    message_ids = fields.One2many(
        comodel_name="patron.message",
        inverse_name="conversation_id",
        string="Mesajlar",
    )
    message_count = fields.Integer(
        string="Mesaj Sayısı",
        compute="_compute_stats",
        store=True,
    )
    last_message_date = fields.Datetime(
        string="Son Mesaj",
        compute="_compute_stats",
        store=True,
        index=True,
    )
    total_tokens = fields.Integer(
        string="Toplam Token",
        compute="_compute_stats",
        store=True,
    )
    total_latency_ms = fields.Integer(
        string="Toplam Süre (ms)",
        compute="_compute_stats",
        store=True,
    )

    # =========================================================
    # COMPUTE
    # =========================================================
    @api.depends("message_ids", "message_ids.create_date",
                 "message_ids.token_usage", "message_ids.latency_ms")
    def _compute_stats(self):
        """Mesaj sayısı, son mesaj tarihi ve kümülatif metrikleri derler."""
        for conv in self:
            messages = conv.message_ids
            conv.message_count = len(messages)
            conv.last_message_date = max(messages.mapped("create_date") or [False]) or conv.create_date
            conv.total_tokens = sum(messages.mapped("token_usage"))
            conv.total_latency_ms = sum(messages.mapped("latency_ms"))

    # =========================================================
    # ORM OVERRIDE
    # =========================================================
    @api.model_create_multi
    def create(self, vals_list):
        """Yalnızca Patron grubundaki kullanıcılar konuşma açabilir."""
        if not self.env.user.has_group("patron.group_patron_user"):
            raise AccessError(_("Bu modülde konuşma oluşturma yetkiniz yok."))
        return super().create(vals_list)

    def name_get(self):
        """Liste görünümünde başlığı 60 karakterle kırpar."""
        result = []
        for rec in self:
            text = (rec.name or "").strip().replace("\n", " ")
            label = (text[:57] + "…") if len(text) > 60 else text
            result.append((rec.id, label or _("(Başlıksız)")))
        return result

    # =========================================================
    # YARDIMCI
    # =========================================================
    def update_title_from_first_user_message(self):
        """İlk user mesajından otomatik başlık türet (varsayılan başlığı değiştirmiyorsa)."""
        for conv in self:
            if conv.name and conv.name != _("Yeni Konuşma"):
                continue
            first_user = conv.message_ids.filtered(lambda m: m.role == "user")[:1]
            if not first_user:
                continue
            text = (first_user.content or "").strip().replace("\n", " ")
            conv.name = (text[:57] + "…") if len(text) > 60 else (text or _("Yeni Konuşma"))
