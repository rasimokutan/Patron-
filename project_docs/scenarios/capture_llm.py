# -*- coding: utf-8 -*-
"""LLM tabanli sohbet ekran goruntuleri (PATRON senaryolari + RAG)."""
import io, sys, time, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
from playwright.sync_api import sync_playwright

BASE = "http://localhost:8069"; USER = "rasim@tez.com"; PWD = "Rasim190724."
OUT = r"C:\Users\Rasim Okutan\OneDrive\Desktop\odoo-19.0\custom_addons\patron\project_docs\scenarios\screenshots"
HIDE = ".o_patron_alert_banner{display:none !important;}"
PCHAT = "/odoo/action-patron.action_patron_chat"
RCHAT = "/odoo/action-odoo_help_assistant.action_odoo_help_assistant"
def log(*a): print(*a, flush=True)
def sp(f): return os.path.join(OUT, f)

def login(page):
    page.goto(BASE + "/web/login", wait_until="domcontentloaded", timeout=60000); time.sleep(1)
    page.fill("input[name='login']", USER); page.fill("input[name='password']", PWD)
    page.click("button[type='submit']")
    try: page.wait_for_selector(".o_main_navbar,.o_home_menu", timeout=60000)
    except Exception: pass
    time.sleep(3); log("login", page.url)

def wait_answer(page, msg_sel, base, typing_sel=None, min_wait=22, max_wait=190, need=5):
    start=time.time(); last=base; stable=0
    while time.time()-start < max_wait:
        time.sleep(3)
        el=page.query_selector(msg_sel); cur=len(el.inner_text()) if el else 0
        typing=bool(page.query_selector(typing_sel)) if typing_sel else False
        if (time.time()-start)>=min_wait and cur>base+60 and not typing:
            stable = stable+1 if cur==last else 0
            if stable>=need: break
        last=cur
    log("    ansLen", last, "t", round(time.time()-start))

def scroll(page, msg_sel):
    try: page.eval_on_selector(msg_sel, "el=>{el.scrollTop=el.scrollHeight;}")
    except Exception: pass
    time.sleep(1.5)

def patron(page, q, out, q2=None, debug_out=None, max_wait=190):
    page.goto(BASE+PCHAT, wait_until="domcontentloaded", timeout=60000); time.sleep(5)
    page.wait_for_selector(".o_patron_input", timeout=40000)
    page.add_style_tag(content=HIDE)
    try: page.click("button:has-text('Yeni Sohbet')", timeout=5000); time.sleep(1.5); page.add_style_tag(content=HIDE)
    except Exception: pass
    try: page.click("text=Agent", timeout=4000); time.sleep(1)
    except Exception as e: log("    agent miss", e)
    ms=".o_patron_messages"
    base=len(page.query_selector(ms).inner_text())
    page.fill(".o_patron_input", q); time.sleep(0.4); page.click(".o_patron_send")
    log("  PATRON:", q)
    wait_answer(page, ms, base, typing_sel=".o_patron_typing", max_wait=max_wait)
    if q2:
        base2=len(page.query_selector(ms).inner_text())
        page.fill(".o_patron_input", q2); time.sleep(0.4); page.click(".o_patron_send")
        log("    follow:", q2)
        wait_answer(page, ms, base2, typing_sel=".o_patron_typing", max_wait=max_wait)
    scroll(page, ms); page.add_style_tag(content=HIDE); time.sleep(1)
    (page.query_selector(".o_action_manager") or page.query_selector("body")).screenshot(path=sp(out)); log("  saved", out)
    if debug_out:
        try:
            page.click("button .fa-bug", timeout=5000); time.sleep(2)
            page.wait_for_selector(".o_patron_debug_drawer", timeout=8000); time.sleep(1)
            (page.query_selector(".o_action_manager") or page.query_selector("body")).screenshot(path=sp(debug_out)); log("  saved", debug_out)
        except Exception as e: log("  debug err", e)

def rag(page, q, out, max_wait=170):
    page.goto(BASE+RCHAT, wait_until="domcontentloaded", timeout=60000); time.sleep(5)
    page.wait_for_selector("textarea", timeout=40000)
    ms=".o_odoo_help_assistant__messages"
    base=len(page.query_selector(ms).inner_text()) if page.query_selector(ms) else 0
    page.fill("textarea", q); time.sleep(0.4); page.press("textarea", "Enter")
    log("  RAG:", q)
    wait_answer(page, ms, base, typing_sel=None, max_wait=max_wait)
    scroll(page, ms)
    (page.query_selector(".o_action_manager") or page.query_selector("body")).screenshot(path=sp(out)); log("  saved", out)

with sync_playwright() as p:
    b=p.chromium.launch(headless=True)
    page=b.new_page(viewport={"width":1500,"height":1150}, device_scale_factor=2)
    login(page)
    # #4 satis ozeti + #3 debug drawer (tek soru, iki kare)
    patron(page, "Bu ayki toplam satis cirosu ne kadar?", "04_patron_satis_ozeti.png", debug_out="03_patron_debug_drawer.png")
    # #8 kasa bakiye
    patron(page, "Kasamizda ne kadar nakit var?", "08_patron_kasa_bakiye.png")
    # #9 nakit akisi
    patron(page, "Bu yilin gelen-giden para ozeti nedir?", "09_patron_nakit_akisi.png")
    # #10 cok-turlu takip
    patron(page, "Gecen ay Ankara Bayi'ye ne sattik?", "10_patron_takip_sorusu.png",
           q2="Detayini goster")
    # #6 excel export
    patron(page, "Bu yilin en cok satis yapan musterilerini Excel'e aktar", "06_patron_excel_buton.png", max_wait=210)
    # #24 RAG senaryo 2
    rag(page, "Stok transferinde Dogrula butonu neden gorunmuyor?", "24_rag_senaryo2.png")
    b.close()
log("LLM DONE")
