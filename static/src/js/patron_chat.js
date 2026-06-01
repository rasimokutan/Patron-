/** @odoo-module **/
// PATRON! OWL 2 sohbet komponenti.
// Odoo 19 backend içinde bağımsız bir client action olarak açılır; kullanıcı
// Türkçe soru sorar, /patron/ask uç noktasından yanıt alır ve metin + tablo + Chart.js
// grafiği ile WhatsApp benzeri baloncuk arayüzde gösterir.

import { Component, useState, useRef, onMounted, onWillStart, onWillUnmount } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { rpc } from "@web/core/network/rpc";
import { _t } from "@web/core/l10n/translation";

export class PatronChat extends Component {
    static template = "patron.Chat";
    static props = { "*": true };

    // =========================================================
    // KURULUM
    // =========================================================
    setup() {
        this.rpc = rpc;
        this.notification = useService("notification");
        this.orm = useService("orm");

        this.state = useState({
            messages: [],           // [{id, role, text, highlights, chart, table, status, at}]
            input: "",
            sessionToken: this._newSessionToken(),
            // Backend'in döndürdüğü patron.conversation.id; v510 context guard
            // (follow-up cue + intent mirası) bu id olmadan tetiklenmez.
            conversationId: null,
            isSending: false,
            // mode: "fast" | "auto" | "agent"
            //   fast  → anahtar kelime hızlı yol (use_agent=false)
            //   auto  → hybrid: chitchat fast, diğerleri agent (use_agent="auto")
            //   agent → her soru ReAct tool-calling (use_agent=true)
            mode: "auto",
            ollama: { ok: null, model: null, url: null },
            alerts: { items: [], dismissed: false },
            // Debug drawer: sağdan açılır panel, son turun tool izini gösterir
            debug: {
                open: false,
                loading: false,
                messages: [],   // /patron/trace dönen yapılandırılmış mesajlar
                expandedIds: {},// { [msg.id]: true } — ham JSON'ı genişletilmişler
            },
            suggestions: [
                _t("Bu ay en çok satış yapan 5 müşteri kim?"),
                _t("Geçen çeyrekte aylık ciro trendi nasıl?"),
                _t("Stokta en çok bulunan 10 ürün hangisi?"),
                _t("Son 30 günde toplam satın alma tutarı ne kadar?"),
                _t("Bu yıl üretilen en çok ürünü sırala"),
            ],
        });

        this.listRef = useRef("messageList");
        this.inputRef = useRef("input");
        this.charts = new Map();   // canvasId -> Chart instance

        onWillStart(async () => {
            await this._ensureChartJs();
            this._greet();
            this._healthcheck();
            this._loadAlerts();
        });

        onMounted(() => {
            this._scrollToBottom();
            if (this.inputRef.el) this.inputRef.el.focus();
        });

        onWillUnmount(() => {
            this._destroyAllCharts();
        });
    }

    // =========================================================
    // OLAY YAKALAYICILAR
    // =========================================================
    onInput(ev) {
        this.state.input = ev.target.value;
    }

    onKeyDown(ev) {
        // Enter: gönder, Shift+Enter: yeni satır
        if (ev.key === "Enter" && !ev.shiftKey) {
            ev.preventDefault();
            this.sendMessage();
        }
    }

    async onSuggestion(text) {
        this.state.input = text;
        await this.sendMessage();
    }

    async onNewSession() {
        this._destroyAllCharts();
        this.state.messages = [];
        this.state.sessionToken = this._newSessionToken();
        this.state.conversationId = null;
        this.state.input = "";
        this._greet();
        if (this.inputRef.el) this.inputRef.el.focus();
    }

    onSetMode(mode) {
        if (!["fast", "auto", "agent"].includes(mode)) return;
        this.state.mode = mode;
        const labels = {
            fast: _t("Hızlı (anahtar kelime)"),
            auto: _t("Otomatik (hibrit)"),
            agent: _t("Agent (tool-calling)"),
        };
        this.notification.add(_t("Mod: %s").replace("%s", labels[mode]), { type: "info" });
    }

    // =========================================================
    // MESAJ GÖNDERME
    // =========================================================
    async sendMessage() {
        const question = (this.state.input || "").trim();
        if (!question || this.state.isSending) {
            return;
        }
        if (question.length > 2000) {
            this.notification.add(_t("Soru çok uzun (en fazla 2000 karakter)."), { type: "warning" });
            return;
        }

        // Kullanıcı baloncuğu
        this._pushMessage({
            role: "user",
            text: question,
            status: "success",
        });
        this.state.input = "";
        this.state.isSending = true;

        // Asistan yazıyor göstergesi
        const typingId = this._pushMessage({
            role: "assistant",
            text: "",
            typing: true,
            status: "pending",
        });

        try {
            // mode → use_agent parametresi (controller'ın beklediği 3 form)
            const useAgentParam =
                this.state.mode === "agent" ? true :
                this.state.mode === "auto"  ? "auto" : false;
            const result = await this.rpc("/patron/ask", {
                question: question,
                session_token: this.state.sessionToken,
                conversation_id: this.state.conversationId,
                use_agent: useAgentParam,
            });

            this._removeMessage(typingId);

            if (!result || result.ok === false) {
                const msg = (result && result.error) || _t("Bilinmeyen bir hata oluştu.");
                this._pushMessage({
                    role: "assistant",
                    text: msg,
                    status: "error",
                });
                this.notification.add(msg, { type: "danger" });
                return;
            }

            // Backend conversation_id döndürdüyse sakla — sonraki istek context guard için kullanır
            if (result.conversation_id) {
                this.state.conversationId = result.conversation_id;
            }

            // Başarılı yanıt
            const assistantId = this._pushMessage({
                role: "assistant",
                text: result.text || _t("Yanıt üretilemedi."),
                highlights: result.highlights || [],
                chart: result.chart || null,
                table: result.table || null,
                download: result.download || null,
                status: result.status || "success",
                duration_ms: result.duration_ms,
                tokens: result.tokens,
            });

            // Grafik render
            if (result.chart) {
                // DOM render tamamlansın
                await Promise.resolve();
                setTimeout(() => this._renderChart(assistantId, result.chart), 30);
            }

            // Debug drawer açıksa son turun izini yenile
            if (this.state.debug.open) {
                this._refreshTrace();
            }
        } catch (err) {
            this._removeMessage(typingId);
            const msg = (err && err.message && err.message.data && err.message.data.message)
                || (err && err.message)
                || _t("Sunucuya ulaşılamadı.");
            this._pushMessage({
                role: "assistant",
                text: _t("Hata: ") + msg,
                status: "error",
            });
            this.notification.add(_t("İstek başarısız oldu."), { type: "danger" });
        } finally {
            this.state.isSending = false;
            this._scrollToBottom();
            if (this.inputRef.el) this.inputRef.el.focus();
        }
    }

    // =========================================================
    // MESAJ LİSTESİ YARDIMCILARI
    // =========================================================
    _pushMessage(msg) {
        const id = `m_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
        const full = Object.assign(
            {
                id,
                role: "assistant",
                text: "",
                highlights: [],
                chart: null,
                table: null,
                typing: false,
                status: "success",
                at: new Date(),
            },
            msg
        );
        this.state.messages.push(full);
        this._scrollToBottom();
        return id;
    }

    _removeMessage(id) {
        const idx = this.state.messages.findIndex((m) => m.id === id);
        if (idx !== -1) {
            this.state.messages.splice(idx, 1);
        }
    }

    _scrollToBottom() {
        setTimeout(() => {
            const el = this.listRef.el;
            if (el) {
                el.scrollTop = el.scrollHeight;
            }
        }, 0);
    }

    _greet() {
        this._pushMessage({
            role: "assistant",
            text: _t(
                "Merhaba Patron! Size satış, satın alma, stok, muhasebe ve üretim verileriniz hakkında yardımcı olabilirim. Sorularınızı Türkçe yazabilirsiniz."
            ),
            status: "success",
        });
    }

    // =========================================================
    // CHART.JS YÜKLEME / RENDER
    // =========================================================
    async _ensureChartJs() {
        if (window.Chart) {
            return;
        }
        // Asset tanımında yüklü olmalı, emniyet için bekleme
        for (let i = 0; i < 20 && !window.Chart; i++) {
            await new Promise((r) => setTimeout(r, 50));
        }
    }

    _renderChart(messageId, chartSpec) {
        if (!window.Chart || !chartSpec) return;
        const canvas = document.getElementById(`patron_chart_${messageId}`);
        if (!canvas) return;

        // Aynı mesaj için eski grafik varsa temizle
        if (this.charts.has(messageId)) {
            try { this.charts.get(messageId).destroy(); } catch (e) {}
            this.charts.delete(messageId);
        }

        const ctx = canvas.getContext("2d");
        const config = {
            type: chartSpec.type || "bar",
            data: {
                labels: chartSpec.labels || [],
                datasets: chartSpec.datasets || [],
            },
            options: chartSpec.options || {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { position: "bottom" } },
            },
        };
        try {
            const chart = new window.Chart(ctx, config);
            this.charts.set(messageId, chart);
        } catch (err) {
            console.error("PATRON! grafik render hatası:", err);
        }
    }

    _destroyAllCharts() {
        for (const chart of this.charts.values()) {
            try { chart.destroy(); } catch (e) {}
        }
        this.charts.clear();
    }

    // =========================================================
    // OLLAMA SAĞLIK KONTROLÜ
    // =========================================================
    async _healthcheck() {
        try {
            const result = await this.rpc("/patron/healthcheck", {});
            if (result) {
                this.state.ollama = {
                    ok: !!result.ok,
                    model: result.model || null,
                    url: result.url || null,
                };
                if (result.ok === false) {
                    this.notification.add(
                        _t("Ollama modelinin indirildiğinden emin olun: ") + (result.model || ""),
                        { type: "warning" }
                    );
                }
            } else {
                this.state.ollama = { ok: false, model: null, url: null };
            }
        } catch (e) {
            this.state.ollama = { ok: false, model: null, url: null };
        }
    }

    async onRetryOllama() {
        this.state.ollama = { ok: null, model: null, url: null };
        await this._healthcheck();
        if (this.state.ollama.ok) {
            this.notification.add(_t("Ollama bağlantısı kuruldu."), { type: "success" });
        }
    }

    // =========================================================
    // UYARI BANNER — patron.alert.event kaynaklı
    // =========================================================
    async _loadAlerts() {
        try {
            const res = await this.rpc("/patron/alerts", {
                only_unacknowledged: true,
                limit: 10,
            });
            if (res && res.ok && Array.isArray(res.items)) {
                this.state.alerts.items = res.items;
                this.state.alerts.dismissed = false;
            }
        } catch (e) {
            // Alert endpoint'i sohbeti bloke etmez
        }
    }

    async onAcknowledgeAlert(eventId) {
        if (!eventId) return;
        try {
            await this.rpc("/patron/alerts/acknowledge", {
                event_ids: [eventId],
            });
        } catch (e) {
            this.notification.add(_t("Onay gönderilemedi."), { type: "warning" });
            return;
        }
        this.state.alerts.items = this.state.alerts.items.filter(
            (a) => a.id !== eventId
        );
    }

    async onAcknowledgeAllAlerts() {
        const ids = this.state.alerts.items.map((a) => a.id);
        if (!ids.length) return;
        try {
            await this.rpc("/patron/alerts/acknowledge", { event_ids: ids });
        } catch (e) {
            this.notification.add(_t("Toplu onay başarısız."), { type: "warning" });
            return;
        }
        this.state.alerts.items = [];
        this.state.alerts.dismissed = true;
    }

    onDismissAlerts() {
        this.state.alerts.dismissed = true;
    }

    // =========================================================
    // DEBUG DRAWER — sağ tarafta tool çağrılarını gösteren panel
    // =========================================================
    async onToggleDebug() {
        this.state.debug.open = !this.state.debug.open;
        if (this.state.debug.open) {
            await this._refreshTrace();
        }
    }

    async _refreshTrace() {
        if (!this.state.conversationId) {
            this.state.debug.messages = [];
            return;
        }
        this.state.debug.loading = true;
        try {
            const res = await this.rpc("/patron/trace", {
                conversation_id: this.state.conversationId,
                session_token: this.state.sessionToken,
                limit: 40,
            });
            if (res && res.ok && Array.isArray(res.messages)) {
                this.state.debug.messages = res.messages;
            } else {
                this.state.debug.messages = [];
            }
        } catch (e) {
            this.state.debug.messages = [];
            this.notification.add(_t("Debug trace alınamadı."), { type: "warning" });
        } finally {
            this.state.debug.loading = false;
        }
    }

    onToggleTraceItem(msgId) {
        const cur = this.state.debug.expandedIds[msgId];
        this.state.debug.expandedIds = Object.assign(
            {}, this.state.debug.expandedIds, { [msgId]: !cur }
        );
    }

    formatJson(obj) {
        if (obj === null || obj === undefined) return "";
        try {
            return JSON.stringify(obj, null, 2);
        } catch (e) {
            return String(obj);
        }
    }

    formatRole(role) {
        const map = {
            user: "👤 Kullanıcı",
            assistant: "🤖 Asistan",
            tool: "🔧 Tool",
            system: "⚙️ Sistem",
        };
        return map[role] || role;
    }

    traceItemBadge(m) {
        if (m.role === "tool") return m.tool_name || "tool";
        if (m.role === "assistant" && m.tool_calls && m.tool_calls.length) {
            const names = m.tool_calls
                .map(tc => (tc.function && tc.function.name) || tc.name || "?")
                .filter(Boolean);
            return "→ " + names.join(", ");
        }
        if (m.role === "assistant") return "yanıt";
        return "";
    }

    // =========================================================
    // ŞABLON YARDIMCILARI
    // =========================================================
    _newSessionToken() {
        return "s_" + Date.now() + "_" + Math.random().toString(36).slice(2, 10);
    }

    formatTime(d) {
        if (!d) return "";
        const dt = d instanceof Date ? d : new Date(d);
        try {
            return dt.toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
        } catch (e) {
            return "";
        }
    }

    formatDuration(ms) {
        if (!ms) return "";
        if (ms < 1000) return `${ms} ms`;
        return `${(ms / 1000).toFixed(1)} sn`;
    }

    hasTable(msg) {
        return msg && msg.table && msg.table.columns && msg.table.columns.length > 0
            && msg.table.rows && msg.table.rows.length > 0;
    }

    formatSize(bytes) {
        if (!bytes) return "";
        if (bytes < 1024) return `${bytes} B`;
        if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
        return `${(bytes / 1024 / 1024).toFixed(2)} MB`;
    }

    formatCell(value) {
        if (value === null || value === undefined) return "";
        if (typeof value === "number") {
            try {
                return value.toLocaleString("tr-TR", { maximumFractionDigits: 2 });
            } catch (e) {
                return String(value);
            }
        }
        return String(value);
    }
}

// Odoo 19 client action kaydı
registry.category("actions").add("patron.chat_action", PatronChat);
