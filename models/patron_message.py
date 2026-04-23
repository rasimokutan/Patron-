# -*- coding: utf-8 -*-
# patron.message modeli.
# Bir patron.conversation içindeki tek mesajı temsil eder. ReAct döngüsünde
# user → assistant (tool_calls) → tool → assistant (final) şeklinde dört role
# zinciri oluşturulabilir. user_id related+store sayesinde record rule domain'leri
# konuşma tablosuna JOIN atmadan çalışır.

from odoo import api, fields, models, _
from odoo.exceptions import AccessError


class PatronMessage(models.Model):
    _name = "patron.message"
    _description = "PATRON! Mesaj"
    _order = "conversation_id, sequence, id"

    # --- Konuşmaya bağ ---
    conversation_id = fields.Many2one(
        comodel_name="patron.conversation",
        string="Konuşma",
        required=True,
        index=True,
        ondelete="cascade",
    )
    # Record rule'un konuşmaya JOIN atmadan filtrelemesi için store edildi.
    user_id = fields.Many2one(
        comodel_name="res.users",
        string="Kullanıcı",
        related="conversation_id.user_id",
        store=True,
        index=True,
    )
    sequence = fields.Integer(
        string="Sıra",
        default=1,
        help="Aynı konuşma içinde kronolojik sıra (1'den başlar).",
    )

    # --- Rol ve içerik ---
    role = fields.Selection(
        selection=[
            ("user", "Kullanıcı"),
            ("assistant", "Asistan"),
            ("tool", "Tool"),
            ("system", "Sistem"),
        ],
        string="Rol",
        required=True,
        default="user",
        index=True,
    )
    content = fields.Text(
        string="İçerik",
        help="Kullanıcı sorusu veya asistan yanıtının düz metin gövdesi.",
    )

    # --- Tool-calling alanları ---
    tool_calls = fields.Json(
        string="Tool Çağrıları",
        help="Asistanın bu turda çağırmak istediği tool listesi (role=assistant).",
    )
    tool_name = fields.Char(
        string="Tool Adı",
        index=True,
        help="Bu mesaj bir tool sonucuysa (role=tool) çalıştırılan tool'un adı.",
    )
    tool_result = fields.Json(
        string="Tool Sonucu",
        help="Tool'un döndürdüğü yapılandırılmış veri (role=tool).",
    )

    # --- Görselleştirme / UI alanları ---
    chart_data = fields.Json(
        string="Grafik Verisi",
        help="Chart.js yapılandırması: {type, data, options}.",
    )
    table_data = fields.Json(
        string="Tablo Verisi",
        help="Frontend'de liste olarak gösterilecek satırlar.",
    )
    highlights = fields.Json(
        string="İçgörüler",
        help="LLM'in veriden çıkardığı 1-5 kısa gözlem maddesi.",
    )

    # --- Performans / durum ---
    token_usage = fields.Integer(
        string="Token",
        default=0,
    )
    latency_ms = fields.Integer(
        string="Süre (ms)",
        default=0,
    )
    llm_model = fields.Char(
        string="LLM Modeli",
        help="Yanıtı üreten Ollama modelinin adı.",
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

    # =========================================================
    # ORM OVERRIDE
    # =========================================================
    @api.model_create_multi
    def create(self, vals_list):
        """Patron grubu dışındaki kullanıcıları engeller, sequence'i otomatik atar,
        ilk user mesajından konuşma başlığını günceller."""
        if not self.env.user.has_group("patron.group_patron_user"):
            raise AccessError(_("Bu modülde mesaj oluşturma yetkiniz yok."))

        # Sequence'i vals başına çek: aynı konuşmaya ait mevcut max sequence + offset
        # Birden fazla vals gelirse her birine 1'er artan değer verilir.
        conv_ids = {v.get("conversation_id") for v in vals_list if v.get("conversation_id")}
        next_seq = {}
        if conv_ids:
            existing = self.search_read(
                [("conversation_id", "in", list(conv_ids))],
                fields=["conversation_id", "sequence"],
            )
            for row in existing:
                cid = row["conversation_id"][0] if row["conversation_id"] else None
                if cid is None:
                    continue
                next_seq[cid] = max(next_seq.get(cid, 0), row["sequence"] or 0)

        for vals in vals_list:
            cid = vals.get("conversation_id")
            if cid and not vals.get("sequence"):
                next_seq[cid] = next_seq.get(cid, 0) + 1
                vals["sequence"] = next_seq[cid]

        records = super().create(vals_list)

        # İlk user mesajı ise konuşma başlığını bir defaya mahsus güncelle.
        for rec in records:
            if rec.role == "user":
                rec.conversation_id.update_title_from_first_user_message()
        return records

    def write(self, vals):
        """Kullanıcılar mesajları düzenleyemez; yalnızca yöneticiler düzenleyebilir."""
        if self and not self.env.user.has_group("patron.group_patron_manager"):
            raise AccessError(_("Mesajlar üzerinde değişiklik yapma yetkiniz yok."))
        return super().write(vals)

    def name_get(self):
        """Listelerde 'Rol · ilk 40 karakter' şeklinde göster."""
        result = []
        role_map = dict(self._fields["role"].selection)
        for rec in self:
            text = (rec.content or "").strip().replace("\n", " ")
            snippet = (text[:37] + "…") if len(text) > 40 else text
            label = "%s · %s" % (role_map.get(rec.role, rec.role), snippet or "—")
            result.append((rec.id, label))
        return result
