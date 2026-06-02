# -*- coding: utf-8 -*-
"""#06 Excel export butonu — export_to_excel tetikleyen ifade + indirme butonu bekle."""
import io, sys, time, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
from playwright.sync_api import sync_playwright
BASE="http://localhost:8069"; USER="rasim@tez.com"; PWD="Rasim190724."
OUT=r"C:\Users\Rasim Okutan\OneDrive\Desktop\odoo-19.0\custom_addons\patron\project_docs\scenarios\screenshots"
HIDE=".o_patron_alert_banner{display:none !important;}"
def log(*a): print(*a, flush=True)
QS=["Bu yilin en cok satis yapan musterilerini Excel dosyasi olarak indirir misin?",
    "En cok satis yapan 5 musteriyi excel olarak disa aktar ve indirme linkini ver",
    "Top musteri listesini Excel dosyasina aktar"]
with sync_playwright() as p:
    b=p.chromium.launch(headless=True)
    page=b.new_page(viewport={"width":1500,"height":1150}, device_scale_factor=2)
    page.goto(BASE+"/web/login", wait_until="domcontentloaded", timeout=60000); time.sleep(1)
    page.fill("input[name='login']", USER); page.fill("input[name='password']", PWD)
    page.click("button[type='submit']")
    try: page.wait_for_selector(".o_main_navbar", timeout=60000)
    except Exception: pass
    time.sleep(3); log("login")
    ms=".o_patron_messages"
    for qi,q in enumerate(QS):
        page.goto(BASE+"/odoo/action-patron.action_patron_chat", wait_until="domcontentloaded", timeout=60000); time.sleep(5)
        page.wait_for_selector(".o_patron_input", timeout=40000); page.add_style_tag(content=HIDE)
        try: page.click("button:has-text('Yeni Sohbet')", timeout=5000); time.sleep(1.5); page.add_style_tag(content=HIDE)
        except Exception: pass
        try: page.click("text=Agent", timeout=4000); time.sleep(1)
        except Exception: pass
        base=len(page.query_selector(ms).inner_text())
        page.fill(".o_patron_input", q); time.sleep(0.4); page.click(".o_patron_send")
        log("Q%d:"%qi,q)
        start=time.time(); dl=False
        while time.time()-start<230:
            time.sleep(3)
            if page.query_selector(".o_patron_download"): dl=True; break
            cur=len(page.query_selector(ms).inner_text())
            typing=bool(page.query_selector(".o_patron_typing"))
            # cevap bitti ama indirme yoksa sonraki ifadeye gec
            if (time.time()-start)>=25 and cur>base+60 and not typing:
                time.sleep(4)
                if page.query_selector(".o_patron_download"): dl=True
                break
        log("  download=",dl,"t",round(time.time()-start))
        if dl:
            page.eval_on_selector(ms,"el=>{el.scrollTop=el.scrollHeight;}"); time.sleep(1.5); page.add_style_tag(content=HIDE)
            (page.query_selector(".o_action_manager") or page.query_selector("body")).screenshot(path=os.path.join(OUT,"06_patron_excel_buton.png"))
            log("  saved 06 (q%d)"%qi); break
        if qi==len(QS)-1:
            page.eval_on_selector(ms,"el=>{el.scrollTop=el.scrollHeight;}"); time.sleep(1.5); page.add_style_tag(content=HIDE)
            (page.query_selector(".o_action_manager") or page.query_selector("body")).screenshot(path=os.path.join(OUT,"06_patron_excel_buton.png"))
            log("  saved 06 (fallback, indirme yok)")
    b.close()
log("REDO06 DONE")
