# -*- coding: utf-8 -*-
# patron.base.tool — Tüm PATRON! tool'larının soyut temeli.
# Her tool bu modeli _inherit eder; kendi `tool_name`, `tool_description`,
# `json_schema` sınıf özniteliklerini ve `run(**params)` metodunu sağlar.
# Registry, env.registry üzerinden bu modellere isim ile ulaşır.

import logging
import time
from datetime import date, timedelta

from odoo import models, api

_logger = logging.getLogger(__name__)


class PatronBaseTool(models.AbstractModel):
    _name = "patron.base.tool"
    _description = "PATRON! Base Tool (soyut temel)"

    # Alt sınıflar aşağıdaki üç sınıf özniteliğini üzerine yazar.
    tool_name = ""              # "get_sales_summary"
    tool_description = ""       # LLM'e gösterilecek kısa açıklama (TR)
    json_schema = {}            # Ollama tool schema: {"type":"object", "properties":{...}}

    # -----------------------------------------------------------
    # Ollama formatında tool tanımı
    # -----------------------------------------------------------
    @api.model
    def get_schema(self):
        """Ollama `/api/chat` tools listesinde kullanılacak tek bir tool girdisi."""
        return {
            "type": "function",
            "function": {
                "name": self.tool_name,
                "description": self.tool_description,
                "parameters": self.json_schema or {"type": "object", "properties": {}},
            },
        }

    # -----------------------------------------------------------
    # Çalıştırma iskeleti — registry bu metodu çağırır
    # -----------------------------------------------------------
    @api.model
    def execute(self, arguments):
        """Güvenli dispatch noktası; süre ölçer, hatayı yakalar, yapılandırılmış dict döner.

        Dönüş sözleşmesi:
            {
                "status": "success" | "error",
                "data": <tool-specific dict> | None,
                "error": str | None,
                "latency_ms": int,
                "tool_name": str,
            }
        """
        if not isinstance(arguments, dict):
            arguments = {}
        # Kucuk modeller schema'da olmayan keyword'leri (top_n, sort_by, kind...)
        # halusinasyon olarak ekliyor → TypeError. Schema'nin properties'ine gore
        # filtrele, bilinmeyenleri sessizce dus. v530.
        schema = getattr(self, "json_schema", None) or {}
        allowed_keys = set((schema.get("properties") or {}).keys())
        if allowed_keys:
            arguments = {k: v for k, v in arguments.items() if k in allowed_keys}
        t0 = time.monotonic()
        try:
            data = self.run(**arguments)
            return {
                "status": "success",
                "data": data,
                "error": None,
                "latency_ms": int((time.monotonic() - t0) * 1000),
                "tool_name": self.tool_name,
            }
        except Exception as exc:  # noqa: BLE001
            _logger.exception("PATRON! tool '%s' çalıştırma hatası", self.tool_name)
            return {
                "status": "error",
                "data": None,
                "error": str(exc),
                "latency_ms": int((time.monotonic() - t0) * 1000),
                "tool_name": self.tool_name,
            }

    # -----------------------------------------------------------
    # Alt sınıflar bu metodu override eder
    # -----------------------------------------------------------
    @api.model
    def run(self, **params):
        raise NotImplementedError("Tool '%s' run() metodu implement edilmemiş" % self.tool_name)

    # -----------------------------------------------------------
    # PAYLAŞIMLI YARDIMCI — period → (start_date, end_date)
    # -----------------------------------------------------------
    # Tool'ların çoğu dönem tabanlı çalışıyor. Tekrarı engellemek için burada
    # merkezi olarak çözülür. period geçerli bir enum ise o aralık, aksi halde
    # start_date/end_date verilmişse direkt onlar, hiçbiri yoksa "bu ay" fallback.
    @api.model
    def _resolve_period(self, period=None, start_date=None, end_date=None):
        today = date.today()
        # --- Devam eden (to-date) dönemler ---
        if period == "today":
            return today.isoformat(), today.isoformat()
        if period == "yesterday":
            y = today - timedelta(days=1)
            return y.isoformat(), y.isoformat()
        if period == "week":
            monday = today - timedelta(days=today.weekday())
            return monday.isoformat(), today.isoformat()
        if period == "month":
            return today.replace(day=1).isoformat(), today.isoformat()
        if period == "quarter":
            qm = ((today.month - 1) // 3) * 3 + 1
            return today.replace(month=qm, day=1).isoformat(), today.isoformat()
        if period == "year":
            return today.replace(month=1, day=1).isoformat(), today.isoformat()
        # --- Tamamlanmış önceki dönemler (prev_*) ---
        # Bunlar eskiden tanımsızdı: "geçen ay" gibi sorular sessizce "bu ay"
        # varsayılanına düşüp ayın 1'inde tek güne (start==end==bugün)
        # çöküyordu. Danışman stres-testi (#715/#716) bu bug'ı açığa çıkardı.
        if period == "prev_week":
            this_monday = today - timedelta(days=today.weekday())
            prev_monday = this_monday - timedelta(days=7)
            prev_sunday = this_monday - timedelta(days=1)
            return prev_monday.isoformat(), prev_sunday.isoformat()
        if period == "prev_month":
            last_prev = today.replace(day=1) - timedelta(days=1)
            return last_prev.replace(day=1).isoformat(), last_prev.isoformat()
        if period == "prev_quarter":
            qm = ((today.month - 1) // 3) * 3 + 1
            last_prev_q = today.replace(month=qm, day=1) - timedelta(days=1)
            qm_prev = ((last_prev_q.month - 1) // 3) * 3 + 1
            return (last_prev_q.replace(month=qm_prev, day=1).isoformat(),
                    last_prev_q.isoformat())
        if period == "prev_year":
            y = today.year - 1
            return date(y, 1, 1).isoformat(), date(y, 12, 31).isoformat()
        # --- Açık tarih aralığı ---
        if start_date and end_date:
            return start_date, end_date
        # Varsayılan: bu ay. Tanınmayan ama boş olmayan label gözlemlenebilir
        # olsun diye uyar (sessiz yutma yerine).
        if period:
            _logger.warning(
                "PATRON! _resolve_period: taninmayan period '%s' -> bu ay'a dusuldu",
                period,
            )
        return today.replace(day=1).isoformat(), today.isoformat()
