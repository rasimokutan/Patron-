# -*- coding: utf-8 -*-
import io, sys, time, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
from playwright.sync_api import sync_playwright
BASE="http://localhost:8069"; USER="rasim@tez.com"; PWD="Rasim190724."
OUT=r"C:\Users\Rasim Okutan\OneDrive\Desktop\odoo-19.0\custom_addons\patron\project_docs\scenarios\screenshots"
def log(*a): print(*a, flush=True)
with sync_playwright() as p:
    b=p.chromium.launch(headless=True)
    page=b.new_page(viewport={"width":1500,"height":1150}, device_scale_factor=2)
    page.goto(BASE+"/web/login", wait_until="domcontentloaded", timeout=60000); time.sleep(1)
    page.fill("input[name='login']", USER); page.fill("input[name='password']", PWD)
    page.click("button[type='submit']")
    try: page.wait_for_selector(".o_main_navbar", timeout=60000)
    except Exception: pass
    time.sleep(3); log("login")
    # ilk kuralin id'sini JSON-RPC ile al
    rid=None
    try:
        res=page.evaluate("""async () => {
          const r= await fetch('/web/dataset/call_kw', {method:'POST',headers:{'Content-Type':'application/json'},
            body: JSON.stringify({jsonrpc:'2.0',method:'call',params:{model:'patron.alert',method:'search_read',
            args:[[],['id','name']],kwargs:{limit:1}}})});
          const j= await r.json(); return j.result;
        }""")
        log("rpc", res); rid=res[0]['id'] if res else None
    except Exception as e: log("rpc err", e)
    if rid:
        page.goto(BASE+"/odoo/action-patron.action_patron_alert/%d"%rid, wait_until="domcontentloaded", timeout=60000)
        try: page.wait_for_selector(".o_form_view, .o_form_sheet", timeout=20000)
        except Exception as e: log("form wait", e)
        time.sleep(3)
        (page.query_selector(".o_action_manager") or page.query_selector("body")).screenshot(path=os.path.join(OUT,"16_patron_uyari_form.png"))
        log("saved 16 rid=%d"%rid)
    b.close()
log("FIX2 DONE")
