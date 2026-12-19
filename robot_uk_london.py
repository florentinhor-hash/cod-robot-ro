import os, re, json, time, random, urllib.request, urllib.parse

SB_HOST = ".".join(["rjendrxurakluchkkyci", "supabase", "co"])
SB_URL = f"https://{SB_HOST}/rest/v1/rpc/ingest_robot_data"
SB_SEEN_URL = f"https://{SB_HOST}/rest/v1/rpc/get_robot_seen_urls"
SB_KEY = "sb_publishable_HmanUxarB2KyqGgv44yz0w_La1luB3G"
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GROQ_KEY = os.environ.get("GROQ_API_KEY", "").strip()

G_HOST = ".".join(["generativelanguage", "googleapis", "com"])
GQ_HOST = ".".join(["api", "groq", "com"])
RD_HOST = ".".join(["www", "reddit", "com"])

REDDIT_SEARCHES_UK = [
    ("REDDIT_LONDON", "london", "plumber OR boiler OR leak"),
    ("REDDIT_LONDON", "london", "blocked drain OR blocked sink OR blocked toilet"),
    ("REDDIT_LONDON", "london", "handyman OR builder OR decorator OR plasterer"),
    ("REDDIT_DIYUK", "DIYUK", "London plumber OR boiler OR leak"),
    ("REDDIT_DIYUK", "DIYUK", "London blocked drain OR drainage"),
    ("REDDIT_DIYUK", "DIYUK", "London builder OR handyman OR plasterer OR tiler"),
    ("REDDIT_HOUSING", "HousingUK", "London plumber OR leak OR blocked drain"),
    ("REDDIT_HOUSING", "HousingUK", "London builder OR handyman OR renovation"),
    ("REDDIT_ASKUK", "AskUK", "London recommend plumber OR builder OR handyman"),
]

BLACKLIST_UK = [
    "hiring", "vacancy", "vacancies", "job alert", "apply now", "salary", "full time", "part time",
    "cscs", "cv ", "recruitment", "apprentice", "subcontractor", "labourer", "multiskilled",
    "caut echipa", "muncitori", "angajam", "permis", "rigips", "zugraveli",
    "bbc news", "guardian", "telegraph", "daily mail", "evening standard", "metro.co.uk"
]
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

def search_reddit_uk(src_tag, sub, query):
    out = []
    enc = urllib.parse.quote(query)
    url = f"https://{RD_HOST}/r/{sub}/search.json?q={enc}&restrict_sr=1&sort=new&t=week&limit=20"
    headers = {
        "User-Agent": "python:cod-london-leads:v1.0 (by /u/cod_platform_uk)",
        "Accept": "application/json"
    }
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.loads(r.read().decode("utf-8", errors="ignore"))
    for child in data.get("data", {}).get("children", []):
        p = child.get("data", {})
        permalink = p.get("permalink", "")
        title = (p.get("title") or "").strip()
        body = (p.get("selftext") or "").strip()
        if not permalink or not title:
            continue
        link = f"https://{RD_HOST}{permalink}"
        full_txt = f"{title} — {body[:280]}" if body else title
        out.append((src_tag, link, full_txt))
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
            for pref in ["openai/gpt-oss-20b", "llama-3.3-70b-versatile", "qwen/qwen3.8-27b", "openai/gpt-oss-120b"]:
                if pref in models:
                    _GROQ_MODEL_CACHE = pref
                    return pref
            for m in models:
                if m and "whisper" not in m and "guard" not in m and "tts" not in m:
                    _GROQ_MODEL_CACHE = m
                    return m
    except Exception as e:
        print("Groq models list err:", e)
    _GROQ_MODEL_CACHE = "openai/gpt-oss-20b"
    return _GROQ_MODEL_CACHE

def ask_ai_uk(chunk):
    if not chunk:
        return []
    lines = "\n".join([f"[{i}] ({x['src']} | tel:{x['phone']}) {x['text'][:320]}" for i, x in enumerate(chunk)])
    prompt = (
        "Filter for C.O.D. London UK (domain: Servicii). "
        "Keep English posts where a resident/homeowner/tenant in London UK needs advice, a quote, or a tradesperson in: "
        "'Plumbing & Heating' (plumber, boiler, leak, radiator, tap, heating), "
        "'Drainage & Jetting' (blocked drain, blocked sink, blocked toilet, drain unblocking, jetting), "
        "'Building & Renovation' (builder, handyman, painter, decorator, plasterer, tiler, carpenter, renovation, refurbishment). "
        "Reject Romanian posts, company ads offering services, job vacancies/hiring workers, and news.\n"
        'Return ONLY a JSON array: [{"idx":0,"domain":"Servicii","cat":"Plumbing & Heating|Drainage & Jetting|Building & Renovation","city":"London","name":"Client","phone":"07xxxxxxxxx","desc":"UK English summary max 160 chars","budget":0}]\n\n'
        + lines
    )
    if GROQ_KEY:
        g_model = get_active_groq_model()
        g_payload = json.dumps({
            "model": g_model,
            "messages": [{"role": "user", "content": prompt}],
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
                raw = re.sub(r"<think>.*?</think>", "", raw, flags=re.S).strip()
                for cand in re.findall(r"\[[\s\S]*?\]", raw):
                    try:
                        arr = json.loads(cand)
                        if isinstance(arr, list):
                            return arr
                    except Exception:
                        pass
                arr = json.loads(raw)
                if isinstance(arr, list):
                    return arr
                if isinstance(arr, dict):
                    for v in arr.values():
                        if isinstance(v, list):
                            return v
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
                arr = json.loads(raw)
                return arr if isinstance(arr, list) else []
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

    for src_tag, sub, q in REDDIT_SEARCHES_UK:
        try:
            for src, link, txt in search_reddit_uk(src_tag, sub, q):
                clean_u = link.split("?")[0].strip()
                if not clean_u or clean_u in seen: continue
                if any(b in txt.lower() for b in BLACKLIST_UK): continue
                seen.add(clean_u)
                raw_clients.append({"src": src, "url": clean_u, "text": txt, "phone": clean_uk_phone(txt)})
        except Exception as e:
            print(f"Reddit ({sub}) err:", e)
        time.sleep(2.2)

    uniq_c = raw_clients[:60]
    print(f"[UK LONDON] Postari NOI Reddit UK pentru AI: {len(uniq_c)}")
    for st in range(0, len(uniq_c), 30):
        chunk = uniq_c[st:st + 30]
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
        time.sleep(10.0)

if __name__ == "__main__":
    run()
