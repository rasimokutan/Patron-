# -*- coding: utf-8 -*-
"""#12 Ollama offline + 'Tekrar Dene'. /patron/healthcheck yaniti ok:false'a cevrilir
-> uygulamanin GERCEK offline UI'i (Ollama kapaliyken cikan birebir ekran) render olur.
Gercek Ollama'ya/DB'ye dokunulmaz; offline durum guvenilir tetiklenir (auto-respawn
yuzunden Ollama'yi durdurmak guvenilmez)."""
import io, sys, time, os, json
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
from playwright.sync_api import sync_playwright

BASE = "http://localhost:8069"; USER = "rasim@tez.com"; PWD = "Rasim190724."
OUT = r"C:\Users\Rasim Okutan\OneDrive\Desktop\odoo-19.0\custom_addons\patron\project_docs\scenarios\screenshots"
PCHAT = "/odoo/action-patron.action_patron_chat"
HIDE = ".o_patron_alert_banner{display:none !important;}"

def log(*a): print(*a, flush=True)

def offline_health(route):
    body = {"jsonrpc": "2.0", "id": 1, "result": {
        "ok": False, "model": "qwen2.5:7b", "url": "http://localhost:11434",
        "error": "Bağlantı reddedildi (Ollama sunucusuna ulaşılamadı)"}}
    route.fulfill(status=200, content_type="application/json", body=json.dumps(body))

with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    page = b.new_page(viewport={"width":1500,"height":1150}, device_scale_factor=2)
    page.goto(BASE + "/web/login", wait_until="domcontentloaded", timeout=60000); time.sleep(1)
    page.fill("input[name='login']", USER); page.fill("input[name='password']", PWD)
    page.click("button[type='submit']")
    try: page.wait_for_selector(".o_main_navbar,.o_home_menu", timeout=60000)
    except Exception: pass
    time.sleep(2); log("login", page.url)

    page.route("**/patron/healthcheck", offline_health)   # healthcheck -> offline
    page.goto(BASE + PCHAT, wait_until="domcontentloaded", timeout=60000); time.sleep(5)
    page.add_style_tag(content=HIDE)
    try:
        page.wait_for_selector(".o_patron_retry", timeout=20000)
        log("  offline: 'Tekrar Dene' gorundu")
    except Exception as e:
        log("  !! Tekrar Dene cikmadi:", e)
    time.sleep(6)  # uyari toast'i sonsun, temiz header
    page.add_style_tag(content=HIDE)
    (page.query_selector(".o_action_manager") or page.query_selector("body")).screenshot(
        path=os.path.join(OUT, "12_patron_ollama_offline.png"))
    log("  saved 12_patron_ollama_offline.png")
    b.close()
log("OFFLINE12 DONE")
