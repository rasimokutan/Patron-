# -*- coding: utf-8 -*-
"""Canli cashflow dogrulama + #09 nakit akisi screenshot (routing fix sonrasi)."""
import io, sys, time, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
from playwright.sync_api import sync_playwright
BASE="http://localhost:8069"; USER="rasim@tez.com"; PWD="Rasim190724."
OUT=r"C:\Users\Rasim Okutan\OneDrive\Desktop\odoo-19.0\custom_addons\patron\project_docs\scenarios\screenshots"
HIDE=".o_patron_alert_banner{display:none !important;}"
def log(*a): print(*a, flush=True)
Q="Bu yilin gelen-giden para ozeti nedir?"
with sync_playwright() as p:
    b=p.chromium.launch(headless=True)
    page=b.new_page(viewport={"width":1500,"height":1150}, device_scale_factor=2)
    page.goto(BASE+"/web/login", wait_until="domcontentloaded", timeout=60000); time.sleep(1)
    page.fill("input[name='login']", USER); page.fill("input[name='password']", PWD)
    page.click("button[type='submit']")
    try: page.wait_for_selector(".o_main_navbar", timeout=60000)
    except Exception: pass
    time.sleep(3); log("login")
    page.goto(BASE+"/odoo/action-patron.action_patron_chat", wait_until="domcontentloaded", timeout=60000); time.sleep(5)
    page.wait_for_selector(".o_patron_input", timeout=40000); page.add_style_tag(content=HIDE)
    try: page.click("button:has-text('Yeni Sohbet')", timeout=5000); time.sleep(1.5); page.add_style_tag(content=HIDE)
    except Exception: pass
    try: page.click("text=Agent", timeout=4000); time.sleep(1)
    except Exception: pass
    ms=".o_patron_messages"; base=len(page.query_selector(ms).inner_text())
    page.fill(".o_patron_input", Q); time.sleep(0.4); page.click(".o_patron_send")
    log("Q:",Q)
    start=time.time(); last=base; stable=0
    while time.time()-start<190:
        time.sleep(3); el=page.query_selector(ms); cur=len(el.inner_text()) if el else 0
        typing=bool(page.query_selector(".o_patron_typing"))
        if (time.time()-start)>=22 and cur>base+60 and not typing:
            stable=stable+1 if cur==last else 0
            if stable>=5: break
        last=cur
    txt=page.query_selector(ms).inner_text()
    chart=bool(page.query_selector(".o_patron_messages canvas"))
    bad=any(w in txt.lower() for w in ["sorabilirsin","bakmaniz gerek","bakmanız gerek","bakmam gerek","ogrenmek icin","öğrenmek için","verilerine bak"])
    log("len",len(txt),"chart",chart,"deflection",bad)
    log("ANSWER:", " ".join(txt.split())[-400:])
    # debug drawer ile hangi tool cagrildi
    try:
        page.click("button .fa-bug", timeout=4000); time.sleep(2)
        dbg=page.query_selector(".o_patron_debug_drawer")
        if dbg:
            dt=dbg.inner_text()
            import re
            tools=re.findall(r"get_[a-z_]+", dt)
            log("TOOLS CALLED:", sorted(set(tools)))
        # drawer'i kapat ki temiz screenshot olsun
        page.click("button .fa-bug", timeout=4000); time.sleep(1)
    except Exception as e: log("debug err", e)
    page.eval_on_selector(ms,"el=>{el.scrollTop=el.scrollHeight;}"); time.sleep(1.5); page.add_style_tag(content=HIDE)
    if chart and not bad:
        (page.query_selector(".o_action_manager") or page.query_selector("body")).screenshot(path=os.path.join(OUT,"09_patron_nakit_akisi.png"))
        log("SAVED 09 nakit akisi - FIX DOGRULANDI")
    else:
        log("HALA SORUNLU - screenshot alinmadi")
    b.close()
log("DONE")
