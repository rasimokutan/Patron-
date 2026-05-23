"""
Frontend conv_id patch smoke testi (urllib).
1. Agent mode'da soru sor -> response.conversation_id al
2. Ayni conv_id ile takip sorusu sor -> context guard tetiklenmeli (prior intent miras)
"""
import sys
import json
import time
import http.cookiejar
import urllib.request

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
    print("AUTH FAIL:", auth)
    sys.exit(1)
print(f"    uid={uid}")

session_token = f"smoke_convid_{int(time.time())}"

def ask(question, conv_id=None):
    res = jpost("/patron/ask", {
        "question": question,
        "session_token": session_token,
        "conversation_id": conv_id,
        "use_agent": True,
    })
    return res.get("result") or {}

print("\n[2] First call (agent, no conv_id)...")
q1 = "bu ay en yuksek satin alma yaptigimiz 3 tedarikci kim"
res1 = ask(q1)
print(f"    status={res1.get('status')}, conv_id={res1.get('conversation_id')}")
print(f"    text snippet: {(res1.get('text') or '')[:150]}")
conv_id = res1.get("conversation_id")
if not conv_id:
    print("FAIL: agent path conversation_id donmedi")
    sys.exit(2)

print("\n[3] Follow-up call WITH conv_id...")
q2 = "peki adetler nedir"
res2 = ask(q2, conv_id=conv_id)
print(f"    status={res2.get('status')}, conv_id={res2.get('conversation_id')}")
print(f"    intent={res2.get('intent')}")
print(f"    text snippet: {(res2.get('text') or '')[:200]}")

if res2.get("conversation_id") != conv_id:
    print(f"FAIL: conv_id degisti! beklenen={conv_id}, gelen={res2.get('conversation_id')}")
    sys.exit(3)

# Asil dogrulama: ikinci cevap tedarikci konusunu surduruyor mu, generic chitchat mi?
text2 = (res2.get("text") or "").lower()
context_keywords = ["tedarik", "siparis", "sipariş", "anadolu", "ege", "adet", "miktar"]
hits = [k for k in context_keywords if k in text2]
print(f"\n[4] Verify: text icerigi prior context'i suruyor mu? hits={hits}")

if not hits:
    print("FAIL: ikinci cevap prior tedarikci context'ini kaybetti")
    sys.exit(4)

print(f"\nPASS: conv_id flow calisiyor (conv={conv_id}), follow-up prior context'i miras aldi")
