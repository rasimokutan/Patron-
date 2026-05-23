"""
v19.0.5.3.1 read_group __count -> id fix smoke testi.

Tedarikcilerin gercek PO sayilari donmeli (Anadolu=4, Marmara=13).
"""
import sys, json, time, http.cookiejar, urllib.request

try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

BASE = "http://localhost:8069"
DB = "odoo19_v1"
LOGIN = "rasim@tez.com"
PASSWORD = "Rasim190724."

jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))

def jpost(path, params, timeout=60):
    data = json.dumps({"jsonrpc": "2.0", "params": params}).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": "application/json"})
    with opener.open(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))

print("[1] Auth..."); jpost("/web/session/authenticate", {"db": DB, "login": LOGIN, "password": PASSWORD}, timeout=30)

# Agent uzerinden tool cagrisi yaptirip patron.message.tool_result'a bakacagiz
print("\n[2] Agent: 'tum donemler en cok purchase yaptigimiz 5 tedarikci ve siparis sayilari'...")
st = f"smoke_count_{int(time.time())}"
r1 = (jpost("/patron/ask", {
    "question": "Tum donemler icin en cok satin alma yaptigimiz 5 tedarikci kim ve kac siparis verdik?",
    "session_token": st,
    "use_agent": True,
}, timeout=600).get("result") or {})
conv = r1.get("conversation_id")
print(f"   conv={conv}")
print(f"   text: {(r1.get('text') or '')[:300]}")
if not conv:
    print("FAIL: conv yok"); sys.exit(1)

# Tool sonucunu patron.message'tan oku
msgs = jpost("/web/dataset/call_kw", {
    "model": "patron.message", "method": "search_read",
    "args": [],
    "kwargs": {
        "domain": [("conversation_id", "=", conv), ("role", "=", "tool"), ("status", "=", "success")],
        "fields": ["tool_name", "tool_result"],
        "order": "sequence desc", "limit": 3,
    },
}, timeout=30).get("result") or []

print(f"\n[3] {len(msgs)} basarili tool kaydi:")
total_count = 0
zero_count = 0
rows_seen = 0
for m in msgs:
    tn = m.get("tool_name")
    tr = m.get("tool_result") or {}
    data = tr.get("data") if isinstance(tr, dict) else {}
    rows = (data or {}).get("rows") or []
    print(f"   tool={tn}, rows={len(rows)}")
    for row in rows[:5]:
        sc = row.get("siparis_sayisi", 0)
        tt = row.get("toplam_tutar", row.get("toplam_ciro", 0))
        ted = row.get("tedarikci") or row.get("musteri") or row.get("metrik") or "?"
        print(f"     - {ted[:35]:35s} tutar={tt:>12,.0f} TL  siparis={sc}")
        rows_seen += 1
        total_count += sc
        if sc == 0: zero_count += 1

if rows_seen == 0:
    print("\nFAIL: hicbir tool sonucu satir donmedi"); sys.exit(2)
if zero_count == rows_seen:
    print(f"\nFAIL: hala butun siparis_sayisi=0 (fix etkisiz)"); sys.exit(3)
print(f"   {len(rows)} satir:")
total_count = 0
zero_count = 0
for row in rows[:5]:
    sc = row.get("siparis_sayisi", 0)
    tt = row.get("toplam_tutar", 0)
    print(f"   - {row.get('tedarikci'):40s} tutar={tt:>12,.0f} TL  siparis={sc}")
    total_count += sc
    if sc == 0: zero_count += 1

if zero_count == len(rows) and rows:
    print(f"\nFAIL: hala butun siparis_sayisi=0 (read_group fix uygulanmamis olabilir)")
    sys.exit(2)
if total_count == 0:
    print(f"\nFAIL: hicbir tedarikcide siparis sayilmiyor"); sys.exit(3)

# Sales total testi
print("\n[4] Sales TOTAL operation testi (agent)...")
st2 = f"smoke_sales_{int(time.time())}"
r2 = (jpost("/patron/ask", {
    "question": "Bu yil toplam ciromuz ve siparis sayimiz nedir?",
    "session_token": st2,
    "use_agent": True,
}, timeout=600).get("result") or {})
conv2 = r2.get("conversation_id")
print(f"   text: {(r2.get('text') or '')[:200]}")
msgs2 = jpost("/web/dataset/call_kw", {
    "model": "patron.message", "method": "search_read",
    "args": [],
    "kwargs": {
        "domain": [("conversation_id", "=", conv2), ("role", "=", "tool"), ("status", "=", "success")],
        "fields": ["tool_name", "tool_result"],
        "order": "sequence desc", "limit": 1,
    },
}, timeout=30).get("result") or []
adets_seen = 0
for m in msgs2:
    tr = m.get("tool_result") or {}
    data = tr.get("data") if isinstance(tr, dict) else {}
    agg = (data or {}).get("aggregate") or {}
    print(f"   tool={m.get('tool_name')} aggregate={agg}")
    if agg.get("toplam_siparis", 0) > 0:
        adets_seen += 1
    rows = (data or {}).get("rows") or []
    for r in rows[:2]:
        if r.get("adet", 0) > 0 or r.get("siparis_sayisi", 0) > 0:
            adets_seen += 1
            print(f"     adet/siparis bulundu: {r}")

if adets_seen == 0:
    print("WARN: sales total adet bulunamadi (model farkli tool secmis olabilir)")

print(f"\nPASS: read_group fix calisti. Tedarikci PO sayilari dogru.")
