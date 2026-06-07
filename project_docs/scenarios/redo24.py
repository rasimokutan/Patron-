# -*- coding: utf-8 -*-
"""#24 RAG senaryo-2 yeniden cekimi (v130 modern UI selektorleri).
Eski capture_llm.py .o_odoo_help_assistant__messages kullaniyordu -> v130'da
.o_oha__ oldu; cevap beklenemeyip #23 ile ayni cikti. Bu script taze sohbet acar,
FARKLI bir soru sorar, gercek cevabi bekler, oyle screenshot alir."""
import io, sys, time, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
from playwright.sync_api import sync_playwright

BASE = "http://localhost:8069"; USER = "rasim@tez.com"; PWD = "Rasim190724."
OUT = r"C:\Users\Rasim Okutan\OneDrive\Desktop\odoo-19.0\custom_addons\patron\project_docs\scenarios\screenshots"
RCHAT = "/odoo/action-odoo_help_assistant.action_odoo_help_assistant"
MS = ".o_oha__messages"; INP = ".o_oha__composer_input"; SEND = ".o_oha__send"
TYP = ".o_oha__typing"
QUESTION = "Yeni bir ürün nasıl tanımlarım?"
OUTFILE = "24_rag_senaryo2.png"

def log(*a): print(*a, flush=True)

def login(page):
    page.goto(BASE + "/web/login", wait_until="domcontentloaded", timeout=60000); time.sleep(1)
    page.fill("input[name='login']", USER); page.fill("input[name='password']", PWD)
    page.click("button[type='submit']")
    try: page.wait_for_selector(".o_main_navbar,.o_home_menu", timeout=60000)
    except Exception: pass
    time.sleep(3); log("login", page.url)

def wait_answer(page, msg_sel, base, typing_sel, min_wait=20, max_wait=200, need=5):
    start=time.time(); last=base; stable=0
    while time.time()-start < max_wait:
        time.sleep(3)
        el=page.query_selector(msg_sel); cur=len(el.inner_text()) if el else 0
        typing=bool(page.query_selector(typing_sel)) if typing_sel else False
        if (time.time()-start)>=min_wait and cur>base+80 and not typing:
            stable = stable+1 if cur==last else 0
            if stable>=need: break
        last=cur
    log("    ansLen base->cur", base, "->", last, "t", round(time.time()-start))
    return last

with sync_playwright() as p:
    b=p.chromium.launch(headless=True)
    page=b.new_page(viewport={"width":1500,"height":1150}, device_scale_factor=2)
    login(page)
    page.goto(BASE+RCHAT, wait_until="domcontentloaded", timeout=60000); time.sleep(5)
    page.wait_for_selector(INP, timeout=40000)
    # taze sohbet ac (stale icerik bug'ini engelle)
    try:
        page.click("text=Yeni Sohbet", timeout=6000); time.sleep(2)
        log("  yeni sohbet acildi")
    except Exception as e:
        log("  yeni sohbet miss", e)
    page.wait_for_selector(INP, timeout=20000)
    base = len(page.query_selector(MS).inner_text()) if page.query_selector(MS) else 0
    page.fill(INP, QUESTION); time.sleep(0.4)
    try: page.click(SEND, timeout=5000)
    except Exception: page.press(INP, "Enter")
    log("  RAG:", QUESTION)
    ans = wait_answer(page, MS, base, TYP)
    if ans <= base + 80:
        log("  !! UYARI: cevap gelmedi gibi (len artmadi) - yine de kaydediliyor")
    try: page.eval_on_selector(MS, "el=>{el.scrollTop=0;}")  # ust: soru gorunsun
    except Exception: pass
    time.sleep(1.5)
    (page.query_selector(".o_action_manager") or page.query_selector("body")).screenshot(
        path=os.path.join(OUT, OUTFILE))
    log("  saved", OUTFILE)
    b.close()
log("REDO24 DONE")
