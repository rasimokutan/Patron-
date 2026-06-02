# -*- coding: utf-8 -*-
"""Hizli (LLM'siz) ekran goruntuleri: yonetim ekranlari + bos arayuz + reuse."""
import io, sys, time, shutil, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
from playwright.sync_api import sync_playwright

BASE = "http://localhost:8069"; USER = "rasim@tez.com"; PWD = "Rasim190724."
OUT = r"C:\Users\Rasim Okutan\OneDrive\Desktop\odoo-19.0\custom_addons\patron\project_docs\scenarios\screenshots"
POSTER = r"C:\Users\Rasim Okutan\OneDrive\Desktop\tez poster"
HIDE = ".o_patron_alert_banner{display:none !important;}"
def log(*a): print(*a, flush=True)

def login(page):
    page.goto(BASE + "/web/login", wait_until="domcontentloaded", timeout=60000); time.sleep(1)
    page.fill("input[name='login']", USER); page.fill("input[name='password']", PWD)
    page.click("button[type='submit']")
    try: page.wait_for_selector(".o_main_navbar,.o_home_menu", timeout=60000)
    except Exception: pass
    time.sleep(3); log("login", page.url)

def shot(page, out, sel=".o_action_manager"):
    el = page.query_selector(sel) or page.query_selector("body")
    el.screenshot(path=os.path.join(OUT, out)); log("  saved", out)

def nav(page, xmlid, out, waitsel=".o_list_view,.o_form_view,.o_kanban_view,.o_cp_top", sleep=3.5):
    try:
        page.goto(BASE + "/odoo/action-" + xmlid, wait_until="domcontentloaded", timeout=60000)
        try: page.wait_for_selector(waitsel, timeout=25000)
        except Exception: pass
        time.sleep(sleep); shot(page, out)
    except Exception as e:
        log("  ERR", out, e)
        try: shot(page, out)
        except Exception: pass

with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    page = b.new_page(viewport={"width": 1500, "height": 1150}, device_scale_factor=2)
    login(page)

    # --- PATRON bos arayuz (#1) + banner (#11) ---
    page.goto(BASE + "/odoo/action-patron.action_patron_chat", wait_until="domcontentloaded", timeout=60000)
    time.sleep(5)
    try: page.click("button:has-text('Yeni Sohbet')", timeout=6000); time.sleep(2)
    except Exception as e: log("  yeni sohbet miss", e)
    # #11 banner gorunur (gizleme yok)
    try: shot(page, "11_patron_alert_banner.png")
    except Exception as e: log("11 err", e)
    # #1 bos arayuz (banner gizli)
    try:
        page.add_style_tag(content=HIDE); time.sleep(1)
        shot(page, "01_patron_bos_arayuz.png")
    except Exception as e: log("01 err", e)

    # --- PATRON yonetim ekranlari ---
    nav(page, "patron.action_patron_conversation", "14_patron_konusmalar.png")
    nav(page, "patron.action_patron_alert", "15_patron_uyari_kurallari.png")
    nav(page, "patron.action_patron_alert_event", "17_patron_uyari_olaylari.png")
    nav(page, "patron.action_patron_query_log", "18_patron_sorgu_logu.png")
    # #16 uyari kurali formu: listeden ilk satira tikla
    try:
        page.goto(BASE + "/odoo/action-patron.action_patron_alert", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector(".o_data_row", timeout=20000); time.sleep(1.5)
        page.click(".o_data_row:first-child .o_data_cell"); time.sleep(3)
        page.wait_for_selector(".o_form_view", timeout=15000)
        shot(page, "16_patron_uyari_form.png")
    except Exception as e: log("16 err", e)

    # --- RAG ekranlari ---
    nav(page, "odoo_help_assistant.action_odoo_chatbot_session_manager", "25_rag_gecmis_sohbetler.png")
    nav(page, "odoo_help_assistant.action_rag_chunks", "27_rag_chunk_listesi.png")
    # #22 RAG bos arayuz
    try:
        page.goto(BASE + "/odoo/action-odoo_help_assistant.action_odoo_help_assistant", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector("textarea", timeout=20000); time.sleep(3)
        shot(page, "22_rag_bos_arayuz.png")
    except Exception as e: log("22 err", e)
    # #26 RAG indeks sihirbazi (dialog/form)
    try:
        page.goto(BASE + "/odoo/action-odoo_help_assistant.action_rag_index_wizard", wait_until="domcontentloaded", timeout=60000)
        time.sleep(4)
        shot(page, "26_rag_indeks_sihirbaz.png", sel=".modal-dialog" if page.query_selector(".modal-dialog") else ".o_action_manager")
    except Exception as e: log("26 err", e)
    # #28 RAG ayarlar
    try:
        page.goto(BASE + "/odoo/action-base_setup.action_general_configuration", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector(".o_form_view", timeout=20000); time.sleep(2)
        try:
            page.click("text=Yardim Asistani", timeout=5000); time.sleep(2)
        except Exception as e2: log("  rag settings tab miss", e2)
        shot(page, "28_rag_ayarlar.png")
    except Exception as e: log("28 err", e)

    b.close()

# --- reuse poster gorselleri ---
for src, dst in [("shot_patron.png", "05_patron_top_musteri.png"), ("shot_rag.png", "23_rag_soru_cevap.png")]:
    s = os.path.join(POSTER, src)
    if os.path.exists(s):
        shutil.copyfile(s, os.path.join(OUT, dst)); log("  reuse", dst)

log("FAST DONE")
