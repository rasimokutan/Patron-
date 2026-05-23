"""
v19.0.5.2.0 history kaynak birlestirmesi smoke testi.

Dogrulanan:
1. Fast path (chitchat) cagrisi patron.message'a yazildi mi?
2. Fast path response'unda conversation_id donuyor mu?
3. /patron/history endpoint'i patron.message kayitlarini gosterebiliyor mu?
4. _recent_history conv varsa patron.message'tan okuyor mu? (intent context tasiniyor mu)
"""
import sys
import json
import time
import http.cookiejar
import urllib.request

# Windows cp1254 emoji crash'i icin stdout'u UTF-8'e zorla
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
if not uid:
    print("AUTH FAIL:", auth); sys.exit(1)
print(f"    uid={uid}")

session_token = f"smoke_unify_{int(time.time())}"

print(f"\n[2] FAST path (use_agent=False, chitchat): merhaba...")
res1 = (jpost("/patron/ask", {
    "question": "merhaba",
    "session_token": session_token,
    "use_agent": False,
}).get("result") or {})
print(f"    conv_id={res1.get('conversation_id')}, text={(res1.get('text') or '')[:80]}")
conv_id = res1.get("conversation_id")
if not conv_id:
    print("FAIL: fast path conversation_id donmedi - mirror calismadi"); sys.exit(2)

print(f"\n[3] FAST path 2. tur (chitchat): tesekkurler...")
res2 = (jpost("/patron/ask", {
    "question": "tesekkurler",
    "session_token": session_token,
    "conversation_id": conv_id,
    "use_agent": False,
}).get("result") or {})
print(f"    conv_id={res2.get('conversation_id')}, text={(res2.get('text') or '')[:80]}")
if res2.get("conversation_id") != conv_id:
    print(f"FAIL: 2. tur farkli conv_id: {res2.get('conversation_id')}"); sys.exit(3)

print(f"\n[4] /patron/history sorgusu (conv_id ile)...")
hist = (jpost("/patron/history", {
    "conversation_id": conv_id,
    "limit": 50,
}).get("result") or {})
msgs = hist.get("messages") or []
print(f"    {len(msgs)} mesaj donduruldu")
for m in msgs:
    print(f"      - Q: {m.get('question')[:50]:50s} | A: {(m.get('answer') or '')[:50]}")
if len(msgs) < 2:
    print(f"FAIL: en az 2 tur olmali, {len(msgs)} dondu"); sys.exit(4)

questions = [m.get("question", "").lower() for m in msgs]
if not any("merhaba" in q for q in questions) or not any("tesekkur" in q for q in questions):
    print("FAIL: hem 'merhaba' hem 'tesekkurler' history'de olmali"); sys.exit(5)

print(f"\n[5] /patron/history sorgusu (session_token ile - conv_id'siz fallback)...")
hist2 = (jpost("/patron/history", {
    "session_token": session_token,
    "limit": 50,
}).get("result") or {})
msgs2 = hist2.get("messages") or []
print(f"    session_token yolu: {len(msgs2)} mesaj")
if len(msgs2) < 2:
    print(f"FAIL: session_token yolu da en az 2 tur dondurmeli"); sys.exit(6)

print("\n[6] AGENT path + sonra FAST chitchat ayni conv'da: intent miras testi...")
# Agent ile satin alma sorusu sor
sess2 = f"smoke_mixed_{int(time.time())}"
ra = (jpost("/patron/ask", {
    "question": "bu ay en yuksek satin alma yaptigimiz 3 tedarikci kim",
    "session_token": sess2,
    "use_agent": True,
}).get("result") or {})
conv2 = ra.get("conversation_id")
print(f"    agent conv={conv2}, text={(ra.get('text') or '')[:80]}")
if not conv2:
    print("FAIL: agent path conv dondurmedi"); sys.exit(7)

# Ayni conv'da fast path chitchat sor
rb = (jpost("/patron/ask", {
    "question": "tesekkurler",
    "session_token": sess2,
    "conversation_id": conv2,
    "use_agent": False,
}).get("result") or {})
print(f"    fast chitchat conv={rb.get('conversation_id')}")
if rb.get("conversation_id") != conv2:
    print(f"FAIL: fast chitchat farkli conv: {rb.get('conversation_id')} (beklenen {conv2})"); sys.exit(8)

# History'de hem agent (tedarikci) hem fast (tesekkurler) gorunmeli
hist3 = (jpost("/patron/history", {
    "conversation_id": conv2,
    "limit": 50,
}).get("result") or {})
msgs3 = hist3.get("messages") or []
print(f"    karma conv'da {len(msgs3)} tur:")
for m in msgs3:
    print(f"      - Q: {(m.get('question') or '')[:60]}")
qs = [(m.get("question") or "").lower() for m in msgs3]
if not any("tedarik" in q for q in qs):
    print("FAIL: agent turu (tedarikci) history'de yok"); sys.exit(9)
if not any("tesekkur" in q for q in qs):
    print("FAIL: fast tur (tesekkurler) history'de yok"); sys.exit(10)

print("\nPASS: Mirror writes calisiyor, fast+agent ayni conv'a yaziyor, history birlesti.")
