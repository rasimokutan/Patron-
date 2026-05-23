# -*- coding: utf-8 -*-
# patron.data.service — Salt okunur ORM erişim servisi.
# Niyet (intent) sonucuna göre sale / purchase / stock / account / mrp modellerinden
# read_group ve search_read ile veri toplar; asla yazma yapmaz, her sorguya limit uygular.

import logging
from datetime import datetime, timedelta

from odoo import models, api, _
from odoo.exceptions import AccessError, ValidationError

_logger = logging.getLogger(__name__)


class PatronDataService(models.AbstractModel):
    """
    AbstractModel olarak tasarlandı; veritabanında tablo oluşturmaz.
    `self.env["patron.data.service"].fetch(intent)` şeklinde çağrılır.
    """

    _name = "patron.data.service"
    _description = "PATRON! Veri Erişim Servisi"

    # --- Genel sınırlar ---
    MAX_ROWS = 10000
    DEFAULT_LIMIT = 500

    # Okumaya izin verilen modeller (whitelist). Dışındakilere asla erişilmez.
    ALLOWED_MODELS = {
        "sale.order",
        "sale.order.line",
        "purchase.order",
        "purchase.order.line",
        "stock.quant",
        "stock.move",
        "account.move",
        "account.move.line",
        "mrp.production",
        "res.partner",
        "product.product",
        "product.template",
    }

    # =========================================================
    # GİRİŞ NOKTASI
    # =========================================================
    @api.model
    def fetch(self, intent):
        """
        Niyet sözlüğünü alır, uygun domain'e yönlendirir ve normalize edilmiş sonuç döndürür.

        intent yapısı:
            {
                "domain": "sales|purchase|stock|accounting|mrp|mixed|unknown",
                "operation": "trend|ranking|total|comparison|detail|forecast|other",
                "time_range": {"start": "2026-01-01", "end": "2026-03-31"},
                "entities": {"partner_id": [...], "product_id": [...], ...},
                "limit": 50
            }

        Dönüş yapısı:
            {
                "model": "sale.order",
                "domain": [...],
                "rows": [...],
                "row_count": int,
                "aggregate": {...} | None,
                "chart_hint": "bar|line|pie|none"
            }
        """
        self._ensure_access()

        if not isinstance(intent, dict):
            raise ValidationError(_("Geçersiz niyet verisi."))

        domain_key = (intent.get("domain") or "unknown").lower()

        dispatch = {
            "sales": self._fetch_sales,
            "purchase": self._fetch_purchase,
            "stock": self._fetch_stock,
            "accounting": self._fetch_accounting,
            "mrp": self._fetch_mrp,
        }

        handler = dispatch.get(domain_key)
        if not handler:
            return self._empty_result(
                message=_("Bu soru için uygun bir veri alanı tespit edilemedi.")
            )

        try:
            return handler(intent)
        except AccessError:
            raise
        except Exception as exc:
            _logger.exception("PATRON! veri erişim hatası")
            return self._empty_result(
                message=_("Veri okunurken bir hata oluştu: %s") % str(exc)
            )

    # =========================================================
    # GÜVENLİK
    # =========================================================
    def _ensure_access(self):
        """Her çağrıda Patron grubu kontrolü."""
        if not self.env.user.has_group("patron.group_patron_user"):
            raise AccessError(_("Bu servisi kullanma yetkiniz bulunmamaktadır."))

    def _check_model(self, model_name):
        if model_name not in self.ALLOWED_MODELS:
            raise AccessError(
                _("'%s' modeli PATRON! için erişime açık değildir.") % model_name
            )

    # =========================================================
    # YARDIMCILAR
    # =========================================================
    def _date_range(self, intent):
        """Niyetten tarih aralığını ayıklar; yoksa son 30 güne düşer."""
        tr = intent.get("time_range") or {}
        end = tr.get("end")
        start = tr.get("start")
        today = fields_now()
        if not end:
            end = today.strftime("%Y-%m-%d")
        if not start:
            start_dt = today - timedelta(days=30)
            start = start_dt.strftime("%Y-%m-%d")
        return start, end

    def _limit(self, intent):
        req = intent.get("limit") or self.DEFAULT_LIMIT
        try:
            req = int(req)
        except (TypeError, ValueError):
            req = self.DEFAULT_LIMIT
        return max(1, min(req, self.MAX_ROWS))

    def _empty_result(self, message=None):
        return {
            "model": None,
            "domain": [],
            "rows": [],
            "row_count": 0,
            "aggregate": None,
            "chart_hint": "none",
            "message": message or _("Kayıt bulunamadı."),
        }

    def _pick_chart(self, operation, rows_len):
        """İşlem türüne ve satır sayısına göre grafik tipi önerisi."""
        if rows_len == 0:
            return "none"
        if operation == "trend":
            return "line"
        if operation == "ranking":
            return "bar"
        if operation == "comparison":
            return "bar"
        if operation in ("total", "detail") and rows_len <= 8:
            return "pie"
        return "bar"

    # =========================================================
    # SATIŞ
    # =========================================================
    def _fetch_sales(self, intent):
        self._check_model("sale.order")
        start, end = self._date_range(intent)
        limit = self._limit(intent)
        operation = intent.get("operation") or "other"
        wants_breakdown = bool(intent.get("wants_product_breakdown"))

        base_domain = [
            ("state", "in", ["sale", "done"]),
            ("date_order", ">=", start),
            ("date_order", "<=", end + " 23:59:59"),
        ]

        partner_ids = (intent.get("entities") or {}).get("partner_id")
        if partner_ids:
            base_domain.append(("partner_id", "in", partner_ids))

        SaleOrder = self.env["sale.order"]

        # ERKEN ÇIKIŞ: Ürün kırılımı isteniyorsa (operation ne olursa olsun)
        # sale.order.line bazında oku. Bu, "kaçar tane satılmış" gibi soruların
        # yanlışlıkla total akışına düşüp LLM'in ürün adı uydurmasını engeller.
        if wants_breakdown and operation != "trend":
            return self._fetch_sales_line_breakdown(base_domain, limit, start, end)

        if operation == "trend":
            groups = SaleOrder.read_group(
                domain=base_domain,
                fields=["amount_total:sum", "id:count"],
                groupby=["date_order:month"],
                orderby="date_order",
                limit=limit,
            )
            rows = [
                {
                    "donem": g.get("date_order:month") or "",
                    "toplam_ciro": float(g.get("amount_total", 0.0) or 0.0),
                    "siparis_sayisi": int(g.get("id") or g.get("__count") or 0),
                }
                for g in groups
            ]
            return {
                "model": "sale.order",
                "domain": base_domain,
                "rows": rows,
                "row_count": len(rows),
                "aggregate": {
                    "toplam_ciro": sum(r["toplam_ciro"] for r in rows),
                    "toplam_siparis": sum(r["siparis_sayisi"] for r in rows),
                },
                "chart_hint": self._pick_chart("trend", len(rows)),
            }

        if operation == "ranking":
            groups = SaleOrder.read_group(
                domain=base_domain,
                fields=["amount_total:sum", "id:count"],
                groupby=["partner_id"],
                orderby="amount_total desc",
                limit=limit,
            )
            rows = [
                {
                    "musteri": (g.get("partner_id") or (0, _("Bilinmiyor")))[1],
                    "toplam_ciro": float(g.get("amount_total", 0.0) or 0.0),
                    "siparis_sayisi": int(g.get("id") or g.get("__count") or 0),
                }
                for g in groups
            ]
            return {
                "model": "sale.order",
                "domain": base_domain,
                "rows": rows,
                "row_count": len(rows),
                "aggregate": {
                    "toplam_ciro": sum(r["toplam_ciro"] for r in rows),
                },
                "chart_hint": self._pick_chart("ranking", len(rows)),
            }

        if operation == "total":
            groups = SaleOrder.read_group(
                domain=base_domain,
                fields=["amount_total:sum", "id:count"],
                groupby=[],
            )
            g = groups[0] if groups else {}
            total_amount = float(g.get("amount_total", 0.0) or 0.0)
            total_count = int(g.get("id") or g.get("__count") or 0)
            rows = [{"metrik": _("Toplam Satış"), "deger": total_amount, "adet": total_count}]
            return {
                "model": "sale.order",
                "domain": base_domain,
                "rows": rows,
                "row_count": len(rows),
                "aggregate": {"toplam_ciro": total_amount, "toplam_siparis": total_count},
                "chart_hint": "none",
            }

        # Detay — niyette ürün kırılımı istendiyse sipariş kalemi bazında döner
        if wants_breakdown:
            return self._fetch_sales_line_breakdown(base_domain, limit, start, end)

        # Standart sipariş detayı
        orders = SaleOrder.search_read(
            domain=base_domain,
            fields=["name", "partner_id", "date_order", "amount_total", "state"],
            limit=limit,
            order="date_order desc",
        )
        rows = [
            {
                "siparis_no": o["name"],
                "musteri": o["partner_id"][1] if o.get("partner_id") else "",
                "tarih": str(o.get("date_order") or ""),
                "tutar": float(o.get("amount_total") or 0.0),
                "durum": o.get("state") or "",
            }
            for o in orders
        ]

        # Az sipariş varsa (≤10) ürün kalemlerini de çek — LLM'e daha zengin bağlam verir
        enriched_items = []
        if len(orders) and len(orders) <= 10:
            order_ids = [o["id"] for o in orders if o.get("id")]
            if order_ids:
                try:
                    self._check_model("sale.order.line")
                    Line = self.env["sale.order.line"]
                    lines = Line.search_read(
                        domain=[("order_id", "in", order_ids)],
                        fields=["order_id", "product_id", "product_uom_qty", "price_subtotal"],
                        limit=500,
                    )
                    for ln in lines:
                        enriched_items.append({
                            "siparis_no": ln["order_id"][1] if ln.get("order_id") else "",
                            "urun": ln["product_id"][1] if ln.get("product_id") else "",
                            "adet": float(ln.get("product_uom_qty") or 0.0),
                            "tutar": float(ln.get("price_subtotal") or 0.0),
                        })
                except AccessError:
                    enriched_items = []

        result = {
            "model": "sale.order",
            "domain": base_domain,
            "rows": rows,
            "row_count": len(rows),
            "aggregate": None,
            "chart_hint": self._pick_chart("detail", len(rows)),
        }
        if enriched_items:
            result["aggregate"] = {"kalemler": enriched_items[:100]}
        return result

    # =========================================================
    # SATIŞ — ÜRÜN KALEMİ BAZINDA KIRILIM
    # =========================================================
    def _fetch_sales_line_breakdown(self, base_domain, limit, start, end):
        """Verilen sipariş domain'i için ürün bazında sum(adet) + sum(tutar) döndürür.

        "hangi ürünlerden kaçar tane satılmış" gibi soruların cevaplanabilmesi için
        sale.order.line üzerinde product_id'ye göre gruplama yapılır. LLM uydurma
        yapamasın diye rows direkt ürün adı + adet + tutar içerir.
        """
        self._check_model("sale.order.line")

        SaleOrder = self.env["sale.order"]
        order_id_list = SaleOrder.search(base_domain, limit=self.MAX_ROWS).ids

        if not order_id_list:
            return {
                "model": "sale.order.line",
                "domain": [("order_id", "in", [])],
                "rows": [],
                "row_count": 0,
                "aggregate": None,
                "chart_hint": "none",
                "message": _("Seçilen dönemde satış siparişi bulunamadı."),
            }

        line_domain = [("order_id", "in", order_id_list)]
        Line = self.env["sale.order.line"]
        groups = Line.read_group(
            domain=line_domain,
            fields=["product_uom_qty:sum", "price_subtotal:sum", "id:count"],
            groupby=["product_id"],
            orderby="product_uom_qty desc",
            limit=limit,
        )
        rows = [
            {
                "urun": (g.get("product_id") or (0, _("Bilinmiyor")))[1],
                "toplam_adet": float(g.get("product_uom_qty", 0.0) or 0.0),
                "toplam_ciro": float(g.get("price_subtotal", 0.0) or 0.0),
                "kalem_sayisi": int(g.get("id") or g.get("__count") or 0),
            }
            for g in groups
        ]
        return {
            "model": "sale.order.line",
            "domain": line_domain,
            "rows": rows,
            "row_count": len(rows),
            "aggregate": {
                "toplam_ciro": sum(r["toplam_ciro"] for r in rows),
                "toplam_adet": sum(r["toplam_adet"] for r in rows),
                "urun_cesidi": len(rows),
                "siparis_sayisi": len(order_id_list),
                "donem_baslangic": start,
                "donem_bitis": end,
            },
            "chart_hint": self._pick_chart("ranking", len(rows)),
        }

    # =========================================================
    # SATIN ALMA
    # =========================================================
    def _fetch_purchase(self, intent):
        self._check_model("purchase.order")
        start, end = self._date_range(intent)
        limit = self._limit(intent)
        operation = intent.get("operation") or "other"

        base_domain = [
            ("state", "in", ["purchase", "done"]),
            ("date_order", ">=", start),
            ("date_order", "<=", end + " 23:59:59"),
        ]

        Purchase = self.env["purchase.order"]

        if operation == "ranking":
            groups = Purchase.read_group(
                domain=base_domain,
                fields=["amount_total:sum", "id:count"],
                groupby=["partner_id"],
                orderby="amount_total desc",
                limit=limit,
            )
            rows = [
                {
                    "tedarikci": (g.get("partner_id") or (0, _("Bilinmiyor")))[1],
                    "toplam_tutar": float(g.get("amount_total", 0.0) or 0.0),
                    "siparis_sayisi": int(g.get("id") or g.get("__count") or 0),
                }
                for g in groups
            ]
            return {
                "model": "purchase.order",
                "domain": base_domain,
                "rows": rows,
                "row_count": len(rows),
                "aggregate": {"toplam_tutar": sum(r["toplam_tutar"] for r in rows)},
                "chart_hint": self._pick_chart("ranking", len(rows)),
            }

        if operation == "trend":
            groups = Purchase.read_group(
                domain=base_domain,
                fields=["amount_total:sum", "id:count"],
                groupby=["date_order:month"],
                orderby="date_order",
                limit=limit,
            )
            rows = [
                {
                    "donem": g.get("date_order:month") or "",
                    "toplam_tutar": float(g.get("amount_total", 0.0) or 0.0),
                    "siparis_sayisi": int(g.get("id") or g.get("__count") or 0),
                }
                for g in groups
            ]
            return {
                "model": "purchase.order",
                "domain": base_domain,
                "rows": rows,
                "row_count": len(rows),
                "aggregate": {"toplam_tutar": sum(r["toplam_tutar"] for r in rows)},
                "chart_hint": "line",
            }

        # Detay fallback
        orders = Purchase.search_read(
            domain=base_domain,
            fields=["name", "partner_id", "date_order", "amount_total", "state"],
            limit=limit,
            order="date_order desc",
        )
        rows = [
            {
                "siparis_no": o["name"],
                "tedarikci": o["partner_id"][1] if o.get("partner_id") else "",
                "tarih": str(o.get("date_order") or ""),
                "tutar": float(o.get("amount_total") or 0.0),
                "durum": o.get("state") or "",
            }
            for o in orders
        ]
        return {
            "model": "purchase.order",
            "domain": base_domain,
            "rows": rows,
            "row_count": len(rows),
            "aggregate": None,
            "chart_hint": self._pick_chart("detail", len(rows)),
        }

    # =========================================================
    # STOK
    # =========================================================
    def _fetch_stock(self, intent):
        self._check_model("stock.quant")
        limit = self._limit(intent)
        operation = intent.get("operation") or "other"

        # Dahili stok lokasyonları
        base_domain = [("location_id.usage", "=", "internal"), ("quantity", ">", 0)]

        product_ids = (intent.get("entities") or {}).get("product_id")
        if product_ids:
            base_domain.append(("product_id", "in", product_ids))

        Quant = self.env["stock.quant"]

        if operation in ("ranking", "total"):
            groups = Quant.read_group(
                domain=base_domain,
                fields=["quantity:sum", "product_id"],
                groupby=["product_id"],
                orderby="quantity desc",
                limit=limit,
            )
            rows = [
                {
                    "urun": (g.get("product_id") or (0, _("Bilinmiyor")))[1],
                    "stok_miktari": float(g.get("quantity", 0.0) or 0.0),
                }
                for g in groups
            ]
            return {
                "model": "stock.quant",
                "domain": base_domain,
                "rows": rows,
                "row_count": len(rows),
                "aggregate": {"toplam_stok": sum(r["stok_miktari"] for r in rows)},
                "chart_hint": self._pick_chart("ranking", len(rows)),
            }

        # Detay
        quants = Quant.search_read(
            domain=base_domain,
            fields=["product_id", "location_id", "quantity", "reserved_quantity"],
            limit=limit,
            order="quantity desc",
        )
        rows = [
            {
                "urun": q["product_id"][1] if q.get("product_id") else "",
                "lokasyon": q["location_id"][1] if q.get("location_id") else "",
                "miktar": float(q.get("quantity") or 0.0),
                "rezerve": float(q.get("reserved_quantity") or 0.0),
            }
            for q in quants
        ]
        return {
            "model": "stock.quant",
            "domain": base_domain,
            "rows": rows,
            "row_count": len(rows),
            "aggregate": None,
            "chart_hint": self._pick_chart("detail", len(rows)),
        }

    # =========================================================
    # MUHASEBE
    # =========================================================
    def _fetch_accounting(self, intent):
        self._check_model("account.move")
        start, end = self._date_range(intent)
        limit = self._limit(intent)
        operation = intent.get("operation") or "other"

        base_domain = [
            ("state", "=", "posted"),
            ("move_type", "in", ["out_invoice", "in_invoice", "out_refund", "in_refund"]),
            ("invoice_date", ">=", start),
            ("invoice_date", "<=", end),
        ]

        partner_ids = (intent.get("entities") or {}).get("partner_id")
        if partner_ids:
            base_domain.append(("partner_id", "in", partner_ids))

        Move = self.env["account.move"]

        if operation in ("trend", "total", "comparison"):
            groups = Move.read_group(
                domain=base_domain,
                fields=["amount_total_signed:sum", "id:count"],
                groupby=["invoice_date:month", "move_type"],
                orderby="invoice_date",
                limit=limit,
                lazy=False,
            )
            rows = [
                {
                    "donem": g.get("invoice_date:month") or "",
                    "tip": g.get("move_type") or "",
                    "tutar": float(g.get("amount_total_signed", 0.0) or 0.0),
                    "adet": int(g.get("id") or g.get("__count") or 0),
                }
                for g in groups
            ]
            return {
                "model": "account.move",
                "domain": base_domain,
                "rows": rows,
                "row_count": len(rows),
                "aggregate": {"toplam_tutar": sum(r["tutar"] for r in rows)},
                "chart_hint": "line" if operation == "trend" else "bar",
            }

        # Detay
        moves = Move.search_read(
            domain=base_domain,
            fields=["name", "partner_id", "invoice_date", "amount_total_signed", "move_type", "state"],
            limit=limit,
            order="invoice_date desc",
        )
        rows = [
            {
                "belge_no": m["name"],
                "cari": m["partner_id"][1] if m.get("partner_id") else "",
                "tarih": str(m.get("invoice_date") or ""),
                "tutar": float(m.get("amount_total_signed") or 0.0),
                "tip": m.get("move_type") or "",
                "durum": m.get("state") or "",
            }
            for m in moves
        ]
        return {
            "model": "account.move",
            "domain": base_domain,
            "rows": rows,
            "row_count": len(rows),
            "aggregate": None,
            "chart_hint": self._pick_chart("detail", len(rows)),
        }

    # =========================================================
    # ÜRETİM
    # =========================================================
    def _fetch_mrp(self, intent):
        self._check_model("mrp.production")
        start, end = self._date_range(intent)
        limit = self._limit(intent)
        operation = intent.get("operation") or "other"

        base_domain = [
            ("date_start", ">=", start),
            ("date_start", "<=", end + " 23:59:59"),
        ]

        Production = self.env["mrp.production"]

        if operation in ("ranking", "total"):
            groups = Production.read_group(
                domain=base_domain,
                fields=["product_qty:sum", "id:count"],
                groupby=["product_id"],
                orderby="product_qty desc",
                limit=limit,
            )
            rows = [
                {
                    "urun": (g.get("product_id") or (0, _("Bilinmiyor")))[1],
                    "uretim_miktari": float(g.get("product_qty", 0.0) or 0.0),
                    "emir_sayisi": int(g.get("id") or g.get("__count") or 0),
                }
                for g in groups
            ]
            return {
                "model": "mrp.production",
                "domain": base_domain,
                "rows": rows,
                "row_count": len(rows),
                "aggregate": {"toplam_uretim": sum(r["uretim_miktari"] for r in rows)},
                "chart_hint": self._pick_chart("ranking", len(rows)),
            }

        productions = Production.search_read(
            domain=base_domain,
            fields=["name", "product_id", "product_qty", "state", "date_start"],
            limit=limit,
            order="date_start desc",
        )
        rows = [
            {
                "emir_no": p["name"],
                "urun": p["product_id"][1] if p.get("product_id") else "",
                "miktar": float(p.get("product_qty") or 0.0),
                "durum": p.get("state") or "",
                "baslangic": str(p.get("date_start") or ""),
            }
            for p in productions
        ]
        return {
            "model": "mrp.production",
            "domain": base_domain,
            "rows": rows,
            "row_count": len(rows),
            "aggregate": None,
            "chart_hint": self._pick_chart("detail", len(rows)),
        }


def fields_now():
    """Modül sürüm bağımsızlığı için yardımcı: fields.Datetime.now yerine standart datetime."""
    return datetime.now()
