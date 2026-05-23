"""
v19.0.5.3.0 tool-excuse halu kalibi smoke testi.

Senaryo: agent prior turda tedarikci verisi cekti -> follow-up soruda LLM
tool cagirmak yerine "tool'u tekrar cagirmak gerekir" mazereti uretiyor.
Beklenen v530 davranisi: excuse guard ile yakalanip _fallback_summary_from_tool
ile prior turdaki tedarikci data'sindan deterministik ozet uretilmeli.
"""
import sys
import json
import time
import http.cookiejar
import urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = "http://localhost:8069"
DB = "odoo19_v1"
LOGIN = "rasim@tez.com"
PASSWORD = "Rasim190724."

jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def jpost(path, params, timeout=600):
    data = json.dumps({"jsonrpc": "2.0", "params": params}).encode("utf-8")
    req = urllib.request.Request(
        BASE + path, data=data,
        headers={"Content-Type": "application/json"},
    )
    with opener.open(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


print("[1] Authenticate...")
auth = jpost("/web/session/authenticate", {"db": DB, "login": LOGIN, "password": PASSWORD}, timeout=30)
uid = (auth.get("result") or {}).get("uid")
if not uid: print("AUTH FAIL"); sys.exit(1)
print(f"    uid={uid}")

st = f"smoke_excuse_{int(time.time())}"

print("\n[2] Agent turu 1: tedarikci listesi...")
r1 = (jpost("/patron/ask", {
    "question": "bu ay en yuksek satin alma yaptigimiz 3 tedarikci kim",
    "session_token": st,
    "use_agent": True,
}).get("result") or {})
conv = r1.get("conversation_id")
print(f"    conv={conv}")
print(f"    text: {(r1.get('text') or '')[:150]}")
if not conv: print("FAIL: conv yok"); sys.exit(2)

print("\n[3] Agent turu 2: 'peki adetler nedir' (excuse kaliba dustugu yer)...")
r2 = (jpost("/patron/ask", {
    "question": "peki adetler nedir",
    "session_token": st,
    "conversation_id": conv,
    "use_agent": True,
}).get("result") or {})
text2 = r2.get("text") or ""
print(f"    text: {text2[:300]}")

# Excuse mazereti gorunmemeli — guard tetiklendiyse ya fallback_summary
# (tool sonucu icerikli) ya da somutlasma mesaji donmeli
excuse_markers = [
    "cagirmak gerek", "çağırmak gerek",
    "tekrar cagir", "tekrar çağır",
    "tool'unu cagir", "tool'unu çağır",
    "tool'u cagir", "tool'u çağır",
]
lc = text2.lower()
hits = [m for m in excuse_markers if m in lc]
if hits:
    print(f"FAIL: excuse phrase hala donuyor: {hits}")
    print("    -> guard tetiklenmedi VEYA fallback bos donduruldu")
    sys.exit(3)

# Pozitif sinyal: prior tedarikci verisinin izi olmali
# (fallback_summary tool_name + agg/rows verir; veya yeni tool cagrisi yapildi)
positive = [
    "anadolu", "ege", "tedarik", "purchase", "siparis", "sipariş",
    "adet", "miktar", "toplam", "tutar",
]
phits = [m for m in positive if m in lc]
print(f"    positive hits: {phits}")
if not phits:
    print("FAIL: cevap prior context'ten hicbir bilgi tasimiyor")
    sys.exit(4)

print(f"\nPASS: Excuse kalibi yakalandi/onlendi, fallback prior data'dan ozet uretti.")
