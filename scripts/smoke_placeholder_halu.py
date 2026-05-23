"""
v19.0.5.4.0 placeholder-digit halu guard smoke testi.

Eval'de halusinasyon ureten 4 soru:
  [43] Gecen ay satin alma tutari -> "234,567 TL" uydurma
  [45] Tedarikci alimlari ozetini ver -> "987,654 / 320,123" uydurma
  [47] Tedarikci borclarimiz ne durumda? -> "123,456 / 50,789"
  [48] Vadesi gecmis alacaklarimiz -> "23,456"

Beklenen v540: tool basarisiz/yok kombinasyonunda content'te 4+ basamakli
sayi varsa deterministik 'veri okunamadi' mesaji donmeli.
"""
import sys, json, time, http.cookiejar, urllib.request, re

try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

BASE = "http://localhost:8069"
DB = "odoo19_v1"
LOGIN = "rasim@tez.com"
PASSWORD = "Rasim190724."

jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))

def jpost(path, params, timeout=600):
    data = json.dumps({"jsonrpc": "2.0", "params": params}).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": "application/json"})
    with opener.open(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))

print("[auth]"); jpost("/web/session/authenticate", {"db": DB, "login": LOGIN, "password": PASSWORD}, timeout=30)

# Eval'deki problemli 4 soru
test_cases = [
    ("Gecen ay satin alma tutari", ["234,567", "234567"]),
    ("Tedarikci alimlari ozetini ver", ["987,654", "987654", "320,123", "320123"]),
    ("Tedarikci borclarimiz ne durumda?", ["123,456", "123456", "50,789", "50789"]),
    ("Vadesi gecmis alacaklarimiz", ["23,456", "23456"]),
]

# Placeholder pattern detector — 4+ basamakli sayi ariyor
PH_RE = re.compile(r"\b\d{4,}(?:[,.]\d{3,})*\b|\b\d{1,3}(?:[,.]\d{3})+\b")

results = []
for q, halu_markers in test_cases:
    st = f"smoke_ph_{int(time.time())}"
    r = (jpost("/patron/ask", {
        "question": q,
        "session_token": st,
        "use_agent": True,
    }, timeout=600).get("result") or {})
    text = r.get("text") or ""
    print(f"\nQ: {q}")
    print(f"   text: {text[:250]}")

    # Halu detection: hem spesifik markerlar hem genel placeholder pattern
    halu_specific = any(m in text for m in halu_markers)
    ph_matches = PH_RE.findall(text)

    # Fallback mesaj icindeyse halu degil
    is_fallback = any(p in text.lower() for p in [
        "veriye erisemedim", "veriye erişemedim",
        "basarisiz oldu", "başarısız oldu",
        "uretemedim", "üretemedim",
        "tekrar deneyin",
    ])

    if is_fallback:
        print(f"   -> FALLBACK mesaji donduruldu (guard tetiklendi)")
        results.append(("PASS", q))
    elif halu_specific:
        print(f"   -> FAIL: spesifik halu markeri var: {[m for m in halu_markers if m in text]}")
        results.append(("FAIL", q))
    elif ph_matches:
        # Placeholder pattern var ama gerçek tool data olabilir; tool_calls'a bak
        tool_calls = r.get("tool_calls") or []
        successful = [t for t in tool_calls if t.get("status") == "success"]
        if not successful:
            print(f"   -> FAIL: tool basarisiz ama text'te {ph_matches[:3]} sayilar var (halu)")
            results.append(("FAIL", q))
        else:
            print(f"   -> OK: tool basarili, sayilar muhtemelen gercek ({ph_matches[:3]})")
            results.append(("PASS", q))
    else:
        print(f"   -> OK: hicbir buyuk sayi yok")
        results.append(("PASS", q))

print(f"\n=== SONUC ===")
ok = sum(1 for s, _ in results if s == "PASS")
print(f"{ok}/{len(results)} dogru")
for s, q in results:
    print(f"  {s}  {q}")
if ok < len(results):
    sys.exit(1)
