# -*- coding: utf-8 -*-
"""#09 nakit akisi yeniden (deflection olmayan net soru)."""
import io, sys, time, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
from playwright.sync_api import sync_playwright
BASE="http://localhost:8069"; USER="rasim@tez.com"; PWD="Rasim190724."
OUT=r"C:\Users\Rasim Okutan\OneDrive\Desktop\odoo-19.0\custom_addons\patron\project_docs\scenarios\screenshots"
HIDE=".o_patron_alert_banner{display:none !important;}"
def log(*a): print(*a, flush=True)
# birden fazla aday soru; ilk grafik/tablo donduren kazanir
QS=["Bu yil ne kadar tahsilat yaptik ve ne kadar odeme yaptik?",
    "Bu yilin gelen ve giden para akisini ozetle"]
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
        log("Q:",q)
        start=time.time(); last=base; stable=0
        while time.time()-start<190:
            time.sleep(3); el=page.query_selector(ms); cur=len(el.inner_text()) if el else 0
            typing=bool(page.query_selector(".o_patron_typing"))
            if (time.time()-start)>=22 and cur>base+60 and not typing:
                stable=stable+1 if cur==last else 0
                if stable>=5: break
            last=cur
        txt=page.query_selector(ms).inner_text()
        has_chart=bool(page.query_selector(".o_patron_messages canvas"))
        # deflection sezgisi: "sorabilirsiniz"/"bakmaniz gerek" varsa kotu
        bad=any(w in txt.lower() for w in ["sorabilirsiniz","bakmaniz gerek","bakmanız gerek","ornegin","örneğin"])
        log("  len",len(txt),"chart",has_chart,"bad",bad)
        page.eval_on_selector(ms,"el=>{el.scrollTop=el.scrollHeight;}"); time.sleep(1.5); page.add_style_tag(content=HIDE)
        if has_chart or not bad or qi==len(QS)-1:
            (page.query_selector(".o_action_manager") or page.query_selector("body")).screenshot(path=os.path.join(OUT,"09_patron_nakit_akisi.png"))
            log("  saved 09 (q%d)"%qi); break
    b.close()
log("REDO09 DONE")
