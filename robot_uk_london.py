import os, re, json, time, random, urllib.request, urllib.parse
import xml.etree.ElementTree as ET

SB_HOST = ".".join(["rjendrxurakluchkkyci", "supabase", "co"])
SB_URL = f"https://{SB_HOST}/rest/v1/rpc/ingest_robot_data"
SB_SEEN_URL = f"https://{SB_HOST}/rest/v1/rpc/get_robot_seen_urls"
SB_KEY = "sb_publishable_HmanUxarB2KyqGgv44yz0w_La1luB3G"
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GROQ_KEY = os.environ.get("GROQ_API_KEY", "").strip()

G_HOST = ".".join(["generativelanguage", "googleapis", "com"])
GQ_HOST = ".".join(["api", "groq", "com"])
GN_HOST = ".".join(["news", "google", "com"])
BN_HOST = ".".join(["www", "bing", "com"])

S_FB = ".".join(["facebook", "com"])
S_RD = ".".join(["reddit", "com"])
S_MN = ".".join(["mumsnet", "com"])
S_ND = ".".join(["nextdoor", "co", "uk"])

SEARCH_QUERIES_UK = [
    ("FB_UK", f"site:{S_FB} London looking for a plumber"),
    ("FB_UK", f"site:{S_FB} London recommend a good plumber"),
    ("FB_UK", f"site:{S_FB} London blocked drain OR blocked sink OR blocked toilet"),
    ("FB_UK", f"site:{S_FB} London looking for a builder"),
    ("FB_UK", f"site:{S_FB} London looking for a handyman"),
    ("FB_UK", f"site:{S_FB} London looking for painter decorator"),
    ("FB_UK", f"site:{S_FB} London looking for plasterer OR tiler"),
    ("FB_UK", f"site:{S_FB} London boiler repair OR emergency plumber"),
    ("NEXTDOOR_UK", f"site:{S_ND} London plumber OR handyman OR builder"),
    ("NEXTDOOR_UK", f"site:{S_ND} London blocked drain OR decorator"),
    ("FORUM_UK", f"site:{S_MN} London recommend plumber OR builder OR handyman"),
    ("REDDIT_UK", f"site:{S_RD}/r/london plumber OR handyman OR builder"),
]

BLACKLIST_UK = [
    "hiring", "vacancy", "vacancies", "job alert", "apply now", "salary", "full time", "part time",
    "cscs", "cv ", "recruitment", "apprentice", "subcontractor", "labourer", "multiskilled",
    "caut echipa", "muncitori", "angajam", "permis", "rigips", "zugraveli",
    "bbc news", "guardian", "telegraph", "daily mail", "evening standard", "metro.co.uk"
]
def fetch_text(url, timeout=15):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/128.0.0.0 Safari/537.36",
        "Accept-Language": "en-GB,en;q=0.9"
    }
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="ignore")

def get_seen_urls():
    payload = json.dumps({"p_secret": "COD_ROBOT_2026_SECRET"}).encode("utf-8")
    req = urllib.request.Request(SB_SEEN_URL, data=payload, headers={
        "Content-Type": "application/json", "apikey": SB_KEY, "Authorization": "Bearer " + SB_KEY
    })
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return set(json.loads(r.read().decode("utf-8")) or [])
    except Exception as e:
        print("Seen URLs err:", e)
        return set()

def clean_uk_phone(text):
    m = re.findall(r"(?:\+44\s?0?|0044\s?0?|0)(7\d{3}[\s.\-/]?\d{3}[\s.\-/]?\d{3})", text or "")
    for raw in m:
        d = "0" + re.sub(r"\D", "", raw)
        if len(d) == 11 and d.startswith("07"):
            return d
    return ""

def search_gnews_uk(q, src_tag):
    out = []
    enc = urllib.parse.quote(q)
    url = f"https://{GN_HOST}/rss/search?q={enc}&hl=en-GB&gl=GB&ceid=GB:en"
    root = ET.fromstring(fetch_text(url))
    for item in root.findall(".//item")[:20]:
        t = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        if t and link:
            out.append((src_tag, link, t))
    return out

def search_bing_uk(q, src_tag):
    out = []
    enc = urllib.parse.quote(q)
    url = f"https://{BN_HOST}/news/search?q={enc}&format=rss&mkt=en-GB"
    root = ET.fromstring(fetch_text(url))
    for item in root.findall(".//item")[:20]:
        t = (item.findtext("title") or "").strip()
        desc = (item.findtext("description") or "").strip()
        link = (item.findtext("link") or "").strip()
        full = f"{t} — {desc[:180]}" if desc else t
        if t and link:
            out.append((src_tag, link, full))
    return out

_GROQ_MODEL_CACHE = None
def get_active_groq_model():
    global _GROQ_MODEL_CACHE
    if _GROQ_MODEL_CACHE:
        return _GROQ_MODEL_CACHE
    req = urllib.request.Request(f"https://{GQ_HOST}/openai/v1/models", headers={
        "Authorization": "Bearer " + GROQ_KEY, "User-Agent": "Mozilla/5.0"
    })
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            models = [m.get("id", "") for m in json.loads(r.read().decode("utf-8")).get("data", [])]
            for pref in ["openai/gpt-oss-20b", "qwen/qwen3.8-27b", "openai/gpt-oss-120b"]:
                if pref in models:
                    _GROQ_MODEL_CACHE = pref
                    return pref
            for m in models:
                if m and "whisper" not in m and "guard" not in m and "tts" not in m:
                    _GROQ_MODEL_CACHE = m
                    return m
    except Exception as e:
        print("Groq models err:", e)
    return ""

def ask_ai_uk(chunk):
    if not chunk:
        return []
    lines = "\n".join([f"[{i}] ({x['src']} | tel:{x['phone']}) {x['text'][:300]}" for i, x in enumerate(chunk)])
    prompt = (
        "Filter for C.O.D. London UK (domain: Servicii). "
        "Keep English posts where someone in London UK is asking for a recommendation, quote, or tradesperson in: "
        "'Plumbing & Heating' (plumber, boiler, leak, radiator, tap, heating), "
        "'Drainage & Jetting' (blocked drain, blocked sink, blocked toilet, drain unblocking, jetting), "
        "'Building & Renovation' (builder, handyman, painter, decorator, plasterer, tiler, carpenter, renovation, refurbishment). "
        "Reject Romanian posts, company ads offering services, job vacancies/hiring workers, and news.\n"
        'Return a JSON object with key "leads": {"leads":[{"idx":0,"domain":"Servicii","cat":"Plumbing & Heating|Drainage & Jetting|Building & Renovation","city":"London","name":"Client","phone":"07xxxxxxxxx","desc":"UK English summary max 160 chars","budget":0}]}\n\n'
        + lines
    )
    if GROQ_KEY:
        g_model = get_active_groq_model()
        if g_model:
            g_payload = json.dumps({
                "model": g_model,
                "messages": [{"role": "user", "content": prompt}],
                "response_format": {"type": "json_object"},
                "temperature": 0.1
            }).encode("utf-8")
            g_req = urllib.request.Request(f"https://{GQ_HOST}/openai/v1/chat/completions", data=g_payload, headers={
                "Content-Type": "application/json", "Authorization": "Bearer " + GROQ_KEY,
                "User-Agent": "Mozilla/5.0"
            })
            try:
                with urllib.request.urlopen(g_req, timeout=45) as r:
                    res = json.loads(r.read().decode("utf-8"))
                    raw = res["choices"][0]["message"]["content"].strip()
                    obj = json.loads(raw)
                    if isinstance(obj, dict) and isinstance(obj.get("leads"), list):
                        return obj["leads"]
            except urllib.error.HTTPError as e:
                print(f"Groq ({g_model}) HTTP {e.code}:", e.read().decode("utf-8", errors="ignore"))
            except Exception as e:
                print(f"Groq ({g_model}) err:", e)

    if GEMINI_KEY:
        payload = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1}
        }).encode("utf-8")
        ep = f"https://{G_HOST}/v1beta/models/gemini-flash-lite-latest:generateContent?key={GEMINI_KEY}"
        req = urllib.request.Request(ep, data=payload, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                res = json.loads(r.read().decode("utf-8"))
                raw = res["candidates"][0]["content"]["parts"][0]["text"].strip()
                obj = json.loads(raw)
                if isinstance(obj, dict) and isinstance(obj.get("leads"), list):
                    return obj["leads"]
                return obj if isinstance(obj, list) else []
        except Exception as e:
            print("Gemini err:", e)
    return []

def send_to_supabase_uk(item, link, src):
    if not isinstance(item, dict):
        return
    cat = item.get("cat", "Plumbing & Heating")
    if cat not in ("Plumbing & Heating", "Drainage & Jetting", "Building & Renovation"):
        cat = "Building & Renovation"
    b_digits = re.sub(r"\D", "", str(item.get("budget") or "0"))
    budget_val = int(b_digits) if b_digits else 0
    payload = json.dumps({
        "p_secret": "COD_ROBOT_2026_SECRET",
        "p_kind": "CLIENT",
        "p_domain": "Servicii",
        "p_cat": cat,
        "p_city": "London",
        "p_name": item.get("name", "Client"),
        "p_desc": item.get("desc", ""),
        "p_phone": item.get("phone", ""),
        "p_url": link,
        "p_source": src,
        "p_budget": budget_val
    }).encode("utf-8")
    req = urllib.request.Request(SB_URL, data=payload, headers={
        "Content-Type": "application/json", "apikey": SB_KEY, "Authorization": "Bearer " + SB_KEY
    })
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            print(f"[UK LONDON | {src}] Saved:", r.read().decode())
    except urllib.error.HTTPError as e:
        print(f"SB HTTP {e.code}:", e.read().decode("utf-8", errors="ignore"))
    except Exception as e:
        print("SB err:", e)

def run():
    seen = get_seen_urls()
    print(f"[UK] URL-uri deja in baza: {len(seen)}")
    raw_clients = []

    for src_tag, q in random.sample(SEARCH_QUERIES_UK, min(6, len(SEARCH_QUERIES_UK))):
        for fn_name, fn in [("GNews", search_gnews_uk), ("Bing", search_bing_uk)]:
            try:
                for src, link, txt in fn(q, src_tag):
                    clean_u = link.split("?")[0].strip()
                    if not clean_u or clean_u in seen: continue
                    if any(b in txt.lower() for b in BLACKLIST_UK): continue
                    seen.add(clean_u)
                    raw_clients.append({"src": src, "url": clean_u, "text": txt, "phone": clean_uk_phone(txt)})
            except Exception as e:
                print(f"{fn_name} ({src_tag}) err:", e)
            time.sleep(3.5)

    for sample in raw_clients[:3]:
        print("Sample title:", sample["text"][:140])

    uniq_c = raw_clients[:48]
    print(f"[UK LONDON] Postari NOI pentru AI: {len(uniq_c)}")
    for st in range(0, len(uniq_c), 12):
        chunk = uniq_c[st:st + 12]
        matches = ask_ai_uk(chunk)
        print(f"[UK LONDON] AI matches: {len(matches)}")
        for res in matches:
            try:
                i = int(res.get("idx")) if isinstance(res, dict) and res.get("idx") is not None else None
            except Exception:
                i = None
            if i is not None and 0 <= i < len(chunk):
                orig = chunk[i]
                if not res.get("phone") and orig["phone"]:
                    res["phone"] = orig["phone"]
                send_to_supabase_uk(res, orig["url"], orig["src"])
        time.sleep(4.0)

if __name__ == "__main__":
    run()
