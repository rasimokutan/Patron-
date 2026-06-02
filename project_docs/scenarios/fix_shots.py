# -*- coding: utf-8 -*-
"""#16 uyari kurali formu + #26 RAG indeks wizard (menuden)."""
import io, sys, time, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
from playwright.sync_api import sync_playwright

BASE="http://localhost:8069"; USER="rasim@tez.com"; PWD="Rasim190724."
OUT=r"C:\Users\Rasim Okutan\OneDrive\Desktop\odoo-19.0\custom_addons\patron\project_docs\scenarios\screenshots"
def log(*a): print(*a, flush=True)
def sp(f): return os.path.join(OUT,f)

with sync_playwright() as p:
    b=p.chromium.launch(headless=True)
    page=b.new_page(viewport={"width":1500,"height":1150}, device_scale_factor=2)
    page.goto(BASE+"/web/login", wait_until="domcontentloaded", timeout=60000); time.sleep(1)
    page.fill("input[name='login']", USER); page.fill("input[name='password']", PWD)
    page.click("button[type='submit']")
    try: page.wait_for_selector(".o_main_navbar", timeout=60000)
    except Exception: pass
    time.sleep(3); log("login", page.url)

    # #16 uyari kurali formu
    try:
        page.goto(BASE+"/odoo/action-patron.action_patron_alert", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector(".o_data_row", timeout=20000); time.sleep(1.5)
        n=len(page.query_selector_all(".o_data_row")); log("  alert rows", n)
        page.locator(".o_data_row").first.locator("td.o_data_cell").first.click(); time.sleep(3)
        page.wait_for_selector(".o_form_view, .o_form_sheet", timeout=15000); time.sleep(1.5)
        (page.query_selector(".o_action_manager") or page.query_selector("body")).screenshot(path=sp("16_patron_uyari_form.png"))
        log("  saved 16")
    except Exception as e:
        log("16 err", e)
        try: (page.query_selector(".o_action_manager") or page.query_selector("body")).screenshot(path=sp("16_patron_uyari_form.png"))
        except Exception: pass

    # #26 RAG indeks wizard (menuden ac)
    try:
        page.goto(BASE+"/odoo/action-odoo_help_assistant.action_odoo_help_assistant", wait_until="domcontentloaded", timeout=60000)
        time.sleep(4)
        opened=False
        # menu acma denemeleri
        for sel in ["button:has-text('Yardim Asistani')", ".o_menu_sections_more", "button.o_navbar_apps_menu"]:
            try:
                page.click(sel, timeout=3000); time.sleep(1); break
            except Exception: pass
        for sel in ["text=Dokümantasyonu İndeksle", "a:has-text('İndeksle')", "span:has-text('Dokümantasyonu')"]:
            try:
                page.click(sel, timeout=4000); opened=True; log("  wizard via", sel); break
            except Exception: pass
        time.sleep(3)
        modal=page.query_selector(".modal-dialog") or page.query_selector(".o_dialog")
        tgt=modal or page.query_selector(".o_action_manager") or page.query_selector("body")
        tgt.screenshot(path=sp("26_rag_indeks_sihirbaz.png")); log("  saved 26 opened=%s"%opened)
    except Exception as e: log("26 err", e)
    b.close()
log("FIX DONE")
