# -*- coding: utf-8 -*-
# patron.tool.query_database — Güvenli text-to-SQL fallback tool.
#
# Kullanıcının doğal dil sorusunu LLM'e (Ollama) verir, allowlist tablolar
# üzerinde SELECT-only SQL ürettirir, AST validasyonundan geçirir, ayrı bir
# read-only PostgreSQL kullanıcı (patron_readonly) ile çalıştırır ve sonucu
# standart {rows, chart_hint, aggregate} zarfına çevirir.
#
# Güvenlik: 5 katmanlı savunma — allowlist, AST, read-only role, LIMIT,
# statement_timeout. Her sorgu patron.query.log üzerinden audit edilir.

import json
import logging
import re
import time

from odoo import models, api
from odoo.tools import config

try:
    import requests
except ImportError:
    requests = None

try:
    import sqlparse
except ImportError:
    sqlparse = None

try:
    import psycopg2
except ImportError:
    psycopg2 = None

_logger = logging.getLogger(__name__)


# =========================================================
# ALLOWLIST: sadece bu tablolar sorgulanabilir
# =========================================================
ALLOWED_TABLES = {
    # Satış
    "sale_order", "sale_order_line",
    # Satınalma
    "purchase_order", "purchase_order_line",
    # Muhasebe
    "account_move", "account_move_line", "account_payment", "account_journal",
    # Stok
    "stock_quant", "stock_picking", "stock_move", "stock_move_line",
    "stock_location", "stock_warehouse",
    # Üretim
    "mrp_production", "mrp_bom", "mrp_bom_line",
    # Master
    "product_product", "product_template", "product_category", "product_uom",
    "res_partner", "res_company", "res_currency",
}

# product_template / product_category JSONB string kolonları — alias.kolon
# referansları otomatik ->>'en_US' ile yeniden yazılır. LLM hâlâ "pt.name"
# yazmaya devam ediyor; bu post-processor sessizce JSONB extract'ine çeviriyor.
JSONB_STRING_COLUMNS = {
    "product_template": {"name"},
    "product_category": {"name", "complete_name"},
}

# Bu tablolar için yaygın alias'lar. SQL'de "FROM product_template pt" görürsek
# pt'yi product_template'e bağlarız ve pt.name → pt.name->>'en_US' yaparız.
# Static alias tahmini geriye dönük olarak yetersiz kaldığı için
# _post_process_sql alias'ları SQL'in kendisinden çıkarır.


# Yasak SQL anahtar kelimeleri — bunlardan biri bile geçerse reddet
FORBIDDEN_TOKENS = {
    "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE", "TRUNCATE",
    "GRANT", "REVOKE", "COPY", "VACUUM", "ANALYZE", "EXPLAIN",
    "INTO", "RETURNING", "CALL", "EXECUTE", "DO ", "BEGIN", "COMMIT", "ROLLBACK",
    "PG_READ_FILE", "PG_WRITE_FILE", "PG_LS_DIR",
    ";--", "/*", "*/", "DBLINK",
}

# LLM'e gösterilecek şema özeti — her allowlist tablosunun anahtar sütunları
SCHEMA_HINTS = """
sale_order(id, name, partner_id→res_partner, date_order, state, amount_total, amount_untaxed)
sale_order_line(id, order_id→sale_order, product_id→product_product, product_uom_qty, price_unit, price_total)
purchase_order(id, name, partner_id→res_partner, date_order, state, amount_total)
purchase_order_line(id, order_id→purchase_order, product_id→product_product, product_qty, price_unit)
account_move(id, name, move_type, partner_id→res_partner, invoice_date, date, state, amount_total, amount_residual)
   move_type: 'out_invoice'(satış faturası), 'in_invoice'(tedarikçi), 'out_refund'(iade)
   state: 'draft'|'posted'|'cancel'
account_move_line(id, move_id→account_move, product_id, account_id, debit, credit, balance)
account_payment(id, partner_id, amount, date, state, journal_id→account_journal)
stock_quant(id, product_id→product_product, location_id→stock_location, quantity, reserved_quantity)
stock_picking(id, name, partner_id, scheduled_date, state, sale_id→sale_order, purchase_id→purchase_order)
mrp_production(id, name, product_id, product_qty, qty_producing, date_start, state)
   state: 'draft'|'confirmed'|'progress'|'done'|'cancel'
mrp_bom(id, product_id, product_tmpl_id, product_qty, active)
mrp_bom_line(id, bom_id→mrp_bom, product_id→product_product, product_qty)
product_product(id, product_tmpl_id→product_template, default_code, active)
product_template(id, name, list_price, standard_price, type, categ_id→product_category, active)
res_partner(id, name, city, email, customer_rank, supplier_rank, active)
   customer_rank>0 müşteri, supplier_rank>0 tedarikçi
"""

# Few-shot örnek soru-SQL çiftleri (Türkçe ERP)
FEW_SHOT_EXAMPLES = """
SORU: Mart 2026'da en çok satan 5 ürünü ciroya göre listele
SQL: SELECT pt.name->>'en_US' AS urun, SUM(sol.price_total) AS ciro
     FROM sale_order_line sol
     JOIN sale_order so ON sol.order_id = so.id
     JOIN product_product pp ON sol.product_id = pp.id
     JOIN product_template pt ON pp.product_tmpl_id = pt.id
     WHERE so.state = 'sale' AND so.date_order >= '2026-03-01' AND so.date_order < '2026-04-01'
     GROUP BY pt.name->>'en_US'
     ORDER BY ciro DESC LIMIT 5;

SORU: Vadesi 30 günü geçmiş ödenmemiş müşteri faturaları
SQL: SELECT am.name AS fatura, rp.name AS musteri, am.invoice_date, am.amount_residual
     FROM account_move am
     JOIN res_partner rp ON am.partner_id = rp.id
     WHERE am.move_type = 'out_invoice' AND am.state = 'posted'
       AND am.amount_residual > 0
       AND am.invoice_date < CURRENT_DATE - INTERVAL '30 days'
     ORDER BY am.invoice_date ASC LIMIT 100;

SORU: Hangi tedarikçiye toplam ne kadar ödedik 2026 yılında?
SQL: SELECT rp.name AS tedarikci, SUM(am.amount_total) AS toplam_borc
     FROM account_move am JOIN res_partner rp ON am.partner_id = rp.id
     WHERE am.move_type = 'in_invoice' AND am.state = 'posted'
       AND am.invoice_date >= '2026-01-01' AND am.invoice_date < '2027-01-01'
     GROUP BY rp.name ORDER BY toplam_borc DESC LIMIT 50;

SORU: Basic T-Shirt için kaç adet üretim yapılmış son 4 ayda?
SQL: SELECT SUM(mp.qty_producing) AS toplam_uretim
     FROM mrp_production mp
     JOIN product_product pp ON mp.product_id = pp.id
     JOIN product_template pt ON pp.product_tmpl_id = pt.id
     WHERE pt.name->>'en_US' ILIKE 'Basic T-Shirt%' AND mp.state = 'done'
       AND mp.date_start >= CURRENT_DATE - INTERVAL '120 days';

SORU: Ödememiş ama sipariş veren bayilerimiz hangileri?
SQL: SELECT DISTINCT rp.name AS bayi,
            SUM(am.amount_residual) AS odenmemis_toplam
     FROM account_move am JOIN res_partner rp ON am.partner_id = rp.id
     WHERE am.move_type = 'out_invoice' AND am.state = 'posted'
       AND am.amount_residual > 0
     GROUP BY rp.name HAVING SUM(am.amount_residual) > 0
     ORDER BY odenmemis_toplam DESC LIMIT 50;
"""


class QueryDatabase(models.AbstractModel):
    _name = "patron.tool.query_database"
    _inherit = "patron.base.tool"
    _description = "PATRON! Tool — Güvenli Text-to-SQL Fallback"

    DEFAULT_OLLAMA_URL = "http://localhost:11434"
    DEFAULT_MODEL = "qwen2.5:7b"
    DEFAULT_TIMEOUT = 60
    DEFAULT_LIMIT = 200
    MAX_ATTEMPTS = 3  # 1 ilk deneme + 2 retry. SQL hata aldığında LLM'e hatayı geri besleyip düzeltme istiyoruz.

    tool_name = "query_database"
    tool_description = (
        "DİĞER tool'ların kapsamadığı ad-hoc, türetilmiş veya birden fazla "
        "tabloyu birleştiren özel ERP sorularını çözer. Doğal dil sorusunu "
        "güvenli read-only SQL'e çevirir. KULLANILACAK SORULAR: 'mart ayında "
        "1000 TL üzeri sipariş veren ödememiş bayiler', 'X kategori ürünlerin "
        "stok devir hızı', 'iki dönemi birleştiren özel kıyaslama', 'spesifik "
        "filtreler içeren karmaşık liste'. KULLANILMAYACAK SORULAR: standart "
        "satış özeti / stok listesi / fatura listesi gibi mevcut tool'ların "
        "kapsadığı sorular — onlar için kendi tool'larını seç. Bu tool SADECE "
        "FALLBACK; mevcut bir tool yeterliyse onu tercih et."
    )
    json_schema = {
        "type": "object",
        "properties": {
            "question": {
                "type": "string",
                "description": (
                    "Çözülecek doğal dil sorusu (Türkçe). Kullanıcının "
                    "orijinal sorusunu olduğu gibi geçirebilirsin."
                ),
            },
            "limit": {
                "type": "integer",
                "description": "Maksimum satır sayısı (varsayılan 200, üst sınır 500).",
                "default": 200,
            },
        },
        "required": ["question"],
    }

    # ---------------------------------------------------------
    # Ana giriş
    # ---------------------------------------------------------
    @api.model
    def run(self, question=None, limit=None):
        if not question or not str(question).strip():
            return self._err("Soru boş olamaz.")
        if requests is None:
            return self._err("'requests' kütüphanesi yüklü değil.")
        if sqlparse is None:
            return self._err("'sqlparse' kütüphanesi yüklü değil.")
        if psycopg2 is None:
            return self._err("'psycopg2' kütüphanesi yüklü değil.")

        try:
            limit_val = int(limit or self.DEFAULT_LIMIT)
        except (TypeError, ValueError):
            limit_val = self.DEFAULT_LIMIT
        limit_val = max(1, min(500, limit_val))

        q_text = str(question).strip()
        attempts = []
        last_error = None
        rows, columns, cleaned = None, None, None

        for attempt_idx in range(self.MAX_ATTEMPTS):
            attempt_no = attempt_idx + 1
            retry_context = [
                {"sql": a["sql"], "error": a["error"]}
                for a in attempts if a.get("error") and a.get("sql")
            ]

            sql = self._generate_sql(q_text, retry_context=retry_context)
            if not sql:
                attempts.append({"attempt": attempt_no, "sql": None, "error": "LLM SQL üretemedi"})
                last_error = "LLM SQL üretemedi"
                continue

            # Post-process: JSONB rewrite + tarih validation
            processed_sql, pp_error = self._post_process_sql(sql)
            if pp_error:
                attempts.append({"attempt": attempt_no, "sql": sql, "error": f"post-process: {pp_error}"})
                last_error = f"post-process: {pp_error}"
                continue
            sql = processed_sql

            valid, reason, candidate = self._validate(sql, limit_val)
            if not valid:
                _logger.info("PATRON query_database deneme %s reddedildi: %s | sql=%s",
                             attempt_no, reason, sql[:200])
                attempts.append({"attempt": attempt_no, "sql": sql, "error": f"validation: {reason}"})
                last_error = f"validation: {reason}"
                continue

            r_rows, r_cols, exec_err = self._execute(candidate)
            if exec_err:
                _logger.info("PATRON query_database deneme %s execution hatası: %s | sql=%s",
                             attempt_no, exec_err, candidate[:200])
                attempts.append({"attempt": attempt_no, "sql": candidate, "error": f"execution: {exec_err}"})
                last_error = f"execution: {exec_err}"
                continue

            # Başarılı
            attempts.append({"attempt": attempt_no, "sql": candidate, "error": None})
            rows, columns, cleaned = r_rows, r_cols, candidate
            break
        else:
            return self._err(
                f"{self.MAX_ATTEMPTS} deneme başarısız. Son hata: {last_error}",
                attempts=attempts,
            )

        # Sonucu zarfla
        if not rows:
            return {
                "rows": [],
                "row_count": 0,
                "message": "Sorgu sonuç döndürmedi.",
                "sql": cleaned,
                "chart_hint": "none",
                "attempts": attempts,
            }

        normalized = [dict(zip(columns, r)) for r in rows]
        chart_hint = self._guess_chart_hint(normalized)
        return {
            "rows": normalized,
            "row_count": len(normalized),
            "message": f"{len(normalized)} satır döndü.",
            "sql": cleaned,
            "chart_hint": chart_hint,
            "aggregate": {
                "row_count": len(normalized),
                "columns": list(columns),
            },
            "attempts": attempts,
        }

    # ---------------------------------------------------------
    # SQL üret (Ollama)
    # ---------------------------------------------------------
    def _generate_sql(self, question, retry_context=None):
        ICP = self.env["ir.config_parameter"].sudo()
        url = (ICP.get_param("patron.ollama_url") or self.DEFAULT_OLLAMA_URL).rstrip("/")
        model = (
            ICP.get_param("patron.ollama_agent_model")
            or ICP.get_param("patron.ollama_model")
            or self.DEFAULT_MODEL
        )
        timeout = self.DEFAULT_TIMEOUT
        try:
            timeout = int(ICP.get_param("patron.ollama_timeout") or timeout)
        except (TypeError, ValueError):
            pass

        from datetime import date
        today = date.today().isoformat()
        system = (
            "Sen PostgreSQL üzerinde çalışan bir Odoo veritabanı için SADECE "
            "SELECT sorgusu üreten bir asistansın. Aşağıda tabloların özeti "
            "var. Asla INSERT/UPDATE/DELETE/DROP/ALTER yazma. Asla allowlist "
            "dışı tablolara dokunma. SADECE SQL döndür, açıklama yazma.\n\n"
            f"BUGÜNÜN TARİHİ: {today}. 'Bu ay', 'geçen ay', 'son 30 gün' gibi "
            "ifadelerde bu tarihten geriye yürü. Eğer kullanıcı belirli bir "
            "yıl belirtmezse VARSAYILAN olarak içinde bulunduğumuz yılı kullan.\n\n"
            "KRİTİK KURALLAR (DİKKAT — YAYGIN HATALAR):\n"
            "- product_product (pp) tablosunda 'name' KOLONU YOKTUR. Ürün adını "
            "almak için MUTLAKA product_template'e JOIN at: "
            "JOIN product_template pt ON pp.product_tmpl_id = pt.id, ve "
            "pt.name->>'en_US' kullan.\n"
            "- product_template.name JSONB tipindedir. 'pt.name' YANLIŞ, "
            "doğrusu: pt.name->>'en_US' AS urun_adi\n"
            "- product_category.name de JSONB → cat.name->>'en_US' kullan\n"
            "- Tarih literalleri takvimde GERÇEK olmalı. '2026-02-29' YOK "
            "(Şubat 2026 = 28 gün). '2026-04-31' YOK (Nisan = 30 gün).\n\n"
            "DOMAIN İPUÇLARI:\n"
            "- 'müşteri / bayi / mağaza' → res_partner WHERE customer_rank>0 + sale_order\n"
            "- 'tedarikçi' → res_partner WHERE supplier_rank>0 + purchase_order\n"
            "- 'ödememiş' → account_move WHERE move_type='out_invoice' AND amount_residual>0\n"
            "- 'satıldı / sipariş verdi' → sale_order WHERE state='sale'\n"
            "- 'üretildi / yapıldı' → mrp_production WHERE state='done'\n"
            "- 'stokta' → stock_quant + stock_location WHERE usage='internal'\n\n"
            "İZİNLİ TABLOLAR: " + ", ".join(sorted(ALLOWED_TABLES)) + "\n\n"
            "ŞEMA:\n" + SCHEMA_HINTS + "\n\n"
            "ÖRNEKLER:\n" + FEW_SHOT_EXAMPLES + "\n\n"
            "Şimdi aşağıdaki soru için SADECE PostgreSQL SELECT sorgusu yaz, "
            "başka hiçbir şey yazma. Cevabı tek bir SQL deyimi olarak ver."
        )
        # Retry context — önceki başarısız denemeleri LLM'e geri besle.
        # Hata mesajı + üretilen SQL gösterilerek modelin aynı hatayı tekrarlaması engellenir.
        user_content = question
        if retry_context:
            retry_block = "\n\nÖNCEKİ BAŞARISIZ DENEMELERİN:\n"
            for i, ctx in enumerate(retry_context, 1):
                prev_sql = (ctx.get("sql") or "").strip()
                prev_err = (ctx.get("error") or "").strip()
                retry_block += (
                    f"Deneme {i}:\n"
                    f"  Ürettiğin SQL: {prev_sql[:500]}\n"
                    f"  PostgreSQL hatası: {prev_err[:300]}\n"
                )
            retry_block += (
                "\nLÜTFEN HATAYI ANALİZ ET ve düzeltilmiş SQL'i yaz. "
                "Sık karşılaşılan hatalar:\n"
                "- product_template.name JSONB tipindedir → 'pt.name' yerine \"pt.name->>'en_US'\" kullan\n"
                "- Geçersiz tarih (örn. '2026-02-29') → Şubat 2026 = 28 gün, doğru tarih kullan\n"
                "- Yanlış kolon adı → ŞEMA bölümündeki gerçek kolon adlarını kontrol et\n"
                "- Eksik JOIN → ilişkili tabloları doğru ON şartıyla bağla\n"
                "- Yanlış state değeri → sale_order için 'sale', account_move için 'posted'\n"
                "Aynı hatayı tekrarlama. SADECE düzeltilmiş tek SELECT sorgusu yaz."
            )
            user_content = question + retry_block
        try:
            r = requests.post(
                f"{url}/api/chat",
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user_content},
                    ],
                    "stream": False,
                    "options": {"temperature": 0.1},
                },
                timeout=timeout,
            )
            r.raise_for_status()
            data = r.json()
            text = (data.get("message") or {}).get("content") or ""
        except Exception as e:
            _logger.warning("Ollama SQL gen hatası: %s", e)
            return None

        # SQL'i metinden ayıkla — kod bloğu varsa onu al
        m = re.search(r"```(?:sql)?\s*(.+?)```", text, re.DOTALL | re.IGNORECASE)
        if m:
            sql = m.group(1).strip()
        else:
            sql = text.strip()
        return sql

    # ---------------------------------------------------------
    # Post-processor — JSONB rewrite + tarih validator
    # ---------------------------------------------------------
    def _post_process_sql(self, sql):
        """LLM SQL'i çalıştırılmadan önce iki tipik hata otomatik düzeltilir:

        1) JSONB string kolonları — product_template.name JSONB. LLM hâlâ
           "pt.name ILIKE '%x%'" yazıyor. Bunu sessizce "pt.name->>'en_US' ILIKE"
           formatına çeviriyoruz.
        2) Geçersiz takvim tarihleri (Şubat 29/30/31, Nisan 31 vb.) → hatayı
           erkenden döndür ki retry'da LLM doğru tarih üretsin.

        Dönüş: (yeni_sql, hata) — hata None ise düzeltme uygulanmıştır.
        """
        if not sql:
            return sql, None

        # 1) Alias eşleştirmesi — "FROM/JOIN <table> [AS] <alias>" desenini bul
        alias_to_table = {}
        for m in re.finditer(
            r"\b(?:FROM|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_]*)\s+(?:AS\s+)?([a-zA-Z_][a-zA-Z0-9_]*)\b",
            sql, re.IGNORECASE,
        ):
            table = m.group(1).lower()
            alias = m.group(2).lower()
            # AS dışında "ON", "WHERE", "GROUP" gibi anahtar kelimelerin alias zannedilmesini engelle
            if alias in {"on", "where", "group", "order", "having", "limit", "join", "inner", "left", "right", "full", "cross"}:
                continue
            alias_to_table[alias] = table

        # 2) JSONB string kolonlarını otomatik rewrite et
        new_sql = sql
        for alias, table in alias_to_table.items():
            cols = JSONB_STRING_COLUMNS.get(table)
            if not cols:
                continue
            for col in cols:
                # alias.col → alias.col->>'en_US' (ama daha önce ->> ile sarılmışsa atla)
                pat = re.compile(
                    rf"\b{re.escape(alias)}\.{re.escape(col)}\b(?!\s*->)",
                    re.IGNORECASE,
                )
                new_sql = pat.sub(f"{alias}.{col}->>'en_US'", new_sql)

        # 3) Geçersiz takvim tarihlerini ara
        from datetime import date
        for dm in re.finditer(r"'(\d{4})-(\d{2})-(\d{2})'", new_sql):
            y, mo, d = int(dm.group(1)), int(dm.group(2)), int(dm.group(3))
            try:
                date(y, mo, d)
            except ValueError:
                return None, f"geçersiz tarih: {dm.group(0)} (takvimde yok)"

        return new_sql, None

    # ---------------------------------------------------------
    # Validator — 5 katmanlı kontrol
    # ---------------------------------------------------------
    def _validate(self, sql, limit_val):
        if not sql:
            return False, "boş sorgu", None
        if len(sql) > 4000:
            return False, "sorgu çok uzun (>4000 char)", None

        sql_clean = sql.strip().rstrip(";").strip()

        # 1) Tek deyim olmalı
        statements = sqlparse.parse(sql_clean)
        if len(statements) != 1:
            return False, "sadece tek SELECT sorgusu izinli", None
        stmt = statements[0]
        stmt_type = stmt.get_type().upper()
        if stmt_type != "SELECT":
            return False, f"sadece SELECT izinli (bulunan: {stmt_type})", None

        # 2) Yasak tokenları kontrol et (case-insensitive)
        upper = sql_clean.upper()
        for forbidden in FORBIDDEN_TOKENS:
            # Word-boundary ile ara — false-positive'i azalt
            if forbidden.startswith(";") or forbidden.startswith("/") or forbidden.startswith("*"):
                if forbidden in upper:
                    return False, f"yasak token: {forbidden}", None
            else:
                if re.search(r"\b" + re.escape(forbidden) + r"\b", upper):
                    return False, f"yasak token: {forbidden}", None

        # 3) Tablo adlarının allowlist'te olduğunu doğrula
        tables = self._extract_table_names(stmt)
        for t in tables:
            t_lower = t.lower()
            if t_lower not in ALLOWED_TABLES:
                return False, f"izinsiz tablo: {t}", None
        if not tables:
            return False, "FROM tablosu bulunamadı", None

        # 4) LIMIT zorla — yoksa ekle, varsa max ile sınırla
        if not re.search(r"\bLIMIT\s+\d+", upper):
            sql_clean = f"{sql_clean} LIMIT {limit_val}"
        else:
            # mevcut LIMIT'i kontrol et, üst sınırı 500 yap
            def cap_limit(m):
                n = int(m.group(1))
                return f"LIMIT {min(n, 500)}"
            sql_clean = re.sub(r"\bLIMIT\s+(\d+)", cap_limit, sql_clean, flags=re.IGNORECASE)

        return True, "ok", sql_clean

    def _extract_table_names(self, stmt):
        """sqlparse stmt'ten tablo adlarını ayıkla.

        ÖNEMLI: JOIN/FROM sonrası gelen ilk identifier tablodur; varsa onu izleyen
        bir identifier alias'tır (AS opsiyonel). Sadece tablo adını döndür, alias'ı
        yok say.
        """
        names = set()
        sql_text = str(stmt)
        # FROM/JOIN <table> [[AS] <alias>]  — sadece <table> grubunu topla
        pattern = re.compile(
            r"\b(?:FROM|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_]*)"
            r"(?:\s+(?:AS\s+)?[a-zA-Z_][a-zA-Z0-9_]*)?",
            re.IGNORECASE,
        )
        for m in pattern.finditer(sql_text):
            names.add(m.group(1))
        return names

    # ---------------------------------------------------------
    # Read-only kullanıcı ile çalıştır
    # ---------------------------------------------------------
    def _execute(self, sql):
        host = config.get("db_host") or "localhost"
        port = int(config.get("db_port") or 5432)
        dbname = self.env.cr.dbname
        try:
            conn = psycopg2.connect(
                host=host, port=port,
                user="patron_readonly", password="patron_readonly_2026",
                database=dbname,
                connect_timeout=5,
            )
        except Exception as e:
            return [], [], f"DB bağlantısı: {e}"
        try:
            conn.set_session(readonly=True, autocommit=True)
            with conn.cursor() as cur:
                # Statement timeout 5s
                cur.execute("SET LOCAL statement_timeout = 5000")
                cur.execute(sql)
                rows = cur.fetchall()
                columns = [d[0] for d in cur.description] if cur.description else []
            return rows, columns, None
        except Exception as e:
            return [], [], str(e)[:300]
        finally:
            try: conn.close()
            except Exception: pass

    # ---------------------------------------------------------
    # Yardımcılar
    # ---------------------------------------------------------
    def _guess_chart_hint(self, rows):
        if not rows: return "none"
        if len(rows) <= 1: return "none"
        first = rows[0]
        # 2 sütun + biri sayısal → bar
        keys = list(first.keys())
        if len(keys) == 2:
            for k in keys:
                v = first[k]
                if isinstance(v, (int, float)):
                    return "bar"
        return "table"

    def _err(self, msg, attempts=None):
        out = {
            "rows": [],
            "row_count": 0,
            "message": msg,
            "chart_hint": "none",
            "error": msg,
        }
        if attempts is not None:
            out["attempts"] = attempts
        return out
