import os, re, json, time, random, urllib.request, urllib.parse
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup

SB_HOST = ".".join(["rjendrxurakluchkkyci", "supabase", "co"])
SB_URL = f"https://{SB_HOST}/rest/v1/rpc/ingest_robot_data"
SB_SEEN_URL = f"https://{SB_HOST}/rest/v1/rpc/get_robot_seen_urls"
SB_KEY = "sb_publishable_HmanUxarB2KyqGgv44yz0w_La1luB3G"
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GROQ_KEY = os.environ.get("GROQ_API_KEY", "").strip()

G_HOST = ".".join(["generativelanguage", "googleapis", "com"])
GQ_HOST = ".".join(["api", "groq", "com"])
GN_HOST = ".".join(["news", "google", "com"])

S_FB = ".".join(["facebook", "com"])
S_RD = ".".join(["reddit", "com"])
S_GUM = ".".join(["gumtree", "com"])
S_MN = ".".join(["mumsnet", "com"])
S_DIY = ".".join(["diynot", "com"])
S_ND = ".".join(["nextdoor", "co", "uk"])

DIRECT_PAGES_UK = [
    ("GUMTREE_UK", f"https://www.{S_GUM}/search?search_category=all&search_location=london&q=wanted+plumber"),
    ("GUMTREE_UK", f"https://www.{S_GUM}/search?search_category=all&search_location=london&q=wanted+blocked+drain"),
    ("GUMTREE_UK", f"https://www.{S_GUM}/search?search_category=all&search_location=london&q=wanted+builder"),
    ("GUMTREE_UK", f"https://www.{S_GUM}/search?search_category=all&search_location=london&q=wanted+handyman"),
    ("GUMTREE_UK", f"https://www.{S_GUM}/search?search_category=all&search_location=london&q=wanted+painter+decorator"),
    ("GUMTREE_UK", f"https://www.{S_GUM}/search?search_category=all&search_location=london&q=wanted+plasterer+tiler"),
]

GNEWS_QUERIES_UK = [
    ("FB_UK", f"site:{S_FB} London looking for plumber OR gas engineer when:3d"),
    ("FB_UK", f"site:{S_FB} London recommend plumber OR boiler repair when:3d"),
    ("FB_UK", f"site:{S_FB} London blocked drain OR blocked sink OR blocked toilet when:3d"),
    ("FB_UK", f"site:{S_FB} London looking for handyman OR builder when:3d"),
    ("FB_UK", f"site:{S_FB} London looking for painter OR decorator OR plasterer when:3d"),
    ("FB_UK", f"site:{S_FB} London looking for tiler OR bathroom fitter when:3d"),
    ("REDDIT_UK", f"site:{S_RD} London plumber OR boiler OR leak when:3d"),
    ("REDDIT_UK", f"site:{S_RD} London blocked drain OR drainage when:3d"),
    ("REDDIT_UK", f"site:{S_RD} London handyman OR builder OR decorator OR plasterer when:3d"),
    ("REDDIT_UK", f"site:{S_RD} DIYUK London plumber OR builder OR tiler when:3d"),
    ("FORUM_UK", f"site:{S_MN} London recommend plumber OR builder OR handyman when:3d"),
    ("FORUM_UK", f"site:{S_DIY} London plumber OR blocked drain OR boiler when:3d"),
    ("NEXTDOOR_UK", f"site:{S_ND} London plumber OR handyman OR blocked drain when:3d"),
]

BLACKLIST_UK = [
    "hiring", "vacancy", "vacancies", "job alert", "apply now", "salary", "full time", "part time",
    "cscs", "cv ", "recruitment", "apprentice", "subcontractor", "labourer", "multiskilled",
    "caut echipa", "muncitori", "angajam", "permis", "rigips", "zugraveli",
    "bbc news", "guardian", "telegraph", "daily mail", "evening standard", "metro.co.uk",
    "football", "premier league", "horoscope", "weather", "free voucher", "giveaway"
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

def scrape_gumtree(src_tag, page_url):
    out = []
    html = fetch_text(page_url)
    soup = BeautifulSoup(html, "html.parser")
    base_domain = "/".join(page_url.split("/")[:3])
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        txt = a.get_text(" ", strip=True)
        if len(txt) < 20 or len(txt) > 320:
            continue
        if href.startswith("/"):
            href = base_domain + href
        if not href.startswith("http") or "/p/" not in href:
            continue
        parent_txt = a.parent.get_text(" ", strip=True)[:350] if a.parent else txt
        out.append((src_tag, href, parent_txt if len(parent_txt) > len(txt) else txt))
    return out[:25]

def search_gnews_uk(q, src_tag):
    out = []
    enc = urllib.parse.quote(q)
    url = f"https://{GN_HOST}/rss/search?q={enc}&hl=en-GB&gl=GB&ceid=GB:en"
    root = ET.fromstring(fetch_text(url))
    for item in root.findall(".//item")[:18]:
        t = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        if t and link:
            out.append((src_tag, link, t))
    return out

def ask_ai_uk(chunk):
    if not chunk:
        return []
    lines = "\n".join([f"[{i}] ({x['src']} | tel:{x['phone']}) {x['text'][:320]}" for i, x in enumerate(chunk)])
    prompt = (
        "Strict filter for C.O.D. London UK (domain: Servicii). "
        "Keep ONLY English-language posts where a PRIVATE HOMEOWNER / TENANT / CLIENT in London UK is looking to hire a tradesperson in one of these 3 categories ONLY: "
        "'Plumbing & Heating' (plumber, boiler, leak, radiator, tap), "
        "'Drainage & Jetting' (blocked drain, blocked sink/toilet, drain unblocking, sewer), "
        "'Building & Renovation' (builder, handyman, painter, decorator, plasterer, tiler, bathroom/kitchen refurbishment). "
        "REJECT all Romanian posts, company advertisements, contractors recruiting workers/teams, job vacancies, news articles, and posts outside London.\n"
        'Return ONLY a valid JSON array: [{"idx":0,"domain":"Servicii","cat":"Plumbing & Heating|Drainage & Jetting|Building & Renovation","city":"London","name":"Client","phone":"07xxxxxxxxx","desc":"Clear UK English summary max 160 chars","budget":0}]\n\n'
        + lines
    )
    if GROQ_KEY:
        for g_model in ["llama-3.1-8b-instant", "openai/gpt-oss-20b"]:
            g_payload = json.dumps({
                "model": g_model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.1
            }).encode("utf-8")
            g_req = urllib.request.Request(f"https://{GQ_HOST}/openai/v1/chat/completions", data=g_payload, headers={
                "Content-Type": "application/json", "Authorization": "Bearer " + GROQ_KEY
            })
            try:
                with urllib.request.urlopen(g_req, timeout=45) as r:
                    res = json.loads(r.read().decode("utf-8"))
                    raw = res["choices"][0]["message"]["content"].strip()
                    m = re.search(r"\[.*\]", raw, re.S)
                    return json.loads(m.group(0)) if m else []
            except Exception as e:
                print(f"Groq ({g_model}) err:", e)
                time.sleep(1.5)
    if GEMINI_KEY:
        payload = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1}
        }).encode("utf-8")
        ep = f"https://{G_HOST}/v1beta/models/gemini-flash-latest:generateContent?key={GEMINI_KEY}"
        req = urllib.request.Request(ep, data=payload, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=75) as r:
                res = json.loads(r.read().decode("utf-8"))
                raw = res["candidates"][0]["content"]["parts"][0]["text"].strip()
                return json.loads(raw)
        except Exception as e:
            print("Gemini fallback err:", e)
    return []

def send_to_supabase_uk(item, link, src):
    cat = item.get("cat", "Plumbing & Heating")
    if cat not in ("Plumbing & Heating", "Drainage & Jetting", "Building & Renovation"):
        cat = "Building & Renovation"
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
        "p_budget": int(item.get("budget") or 0)
    }).encode("utf-8")
    req = urllib.request.Request(SB_URL, data=payload, headers={
        "Content-Type": "application/json", "apikey": SB_KEY, "Authorization": "Bearer " + SB_KEY
    })
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            print(f"[UK LONDON | {src}] Saved:", r.read().decode())
    except Exception as e:
        print("SB err:", e)

def run():
    seen = get_seen_urls()
    print(f"[UK] URL-uri deja in baza: {len(seen)}")
    raw_clients = []

    for src_tag, p_url in random.sample(DIRECT_PAGES_UK, min(3, len(DIRECT_PAGES_UK))):
        try:
            for src, link, txt in scrape_gumtree(src_tag, p_url):
                clean_u = link.split("?")[0].strip()
                if not clean_u or clean_u in seen: continue
                if any(b in txt.lower() for b in BLACKLIST_UK): continue
                seen.add(clean_u)
                raw_clients.append({"src": src, "url": clean_u, "text": txt, "phone": clean_uk_phone(txt)})
        except Exception as e:
            print(f"Gumtree ({src_tag}) err:", e)
        time.sleep(2.5)

    for src_tag, q in random.sample(GNEWS_QUERIES_UK, min(5, len(GNEWS_QUERIES_UK))):
        try:
            for src, link, txt in search_gnews_uk(q, src_tag):
                clean_u = link.split("?")[0].strip()
                if not clean_u or clean_u in seen: continue
                if any(b in txt.lower() for b in BLACKLIST_UK): continue
                seen.add(clean_u)
                raw_clients.append({"src": src, "url": clean_u, "text": txt, "phone": clean_uk_phone(txt)})
        except Exception as e:
            print(f"GNews UK ({src_tag}) err:", e)
        time.sleep(4.5)

    uniq_c = raw_clients[:60]
    print(f"[UK LONDON] Postari NOI pentru AI: {len(uniq_c)}")
    for st in range(0, len(uniq_c), 15):
        chunk = uniq_c[st:st + 15]
        for res in ask_ai_uk(chunk):
            i = res.get("idx")
            if i is not None and i < len(chunk):
                orig = chunk[i]
                if not res.get("phone") and orig["phone"]:
                    res["phone"] = orig["phone"]
                send_to_supabase_uk(res, orig["url"], orig["src"])
        time.sleep(2.0)

if __name__ == "__main__":
    run()
