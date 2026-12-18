import os, re, json, time, random, urllib.request, urllib.parse
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup

SB_HOST = ".".join(["rjendrxurakluchkkyci", "supabase", "co"])
SB_URL = f"https://{SB_HOST}/rest/v1/rpc/ingest_robot_data"
SB_SEEN_URL = f"https://{SB_HOST}/rest/v1/rpc/get_robot_seen_urls"
SB_KEY = "sb_publishable_HmanUxarB2KyqGgv44yz0w_La1luB3G"
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

G_HOST = ".".join(["generativelanguage", "googleapis", "com"])
GN_HOST = ".".join(["news", "google", "com"])

S_FB = ".".join(["facebook", "com"])
S_RD = ".".join(["reddit", "com"])
S_OLX = ".".join(["olx", "ro"])
S_P24 = ".".join(["publi24", "ro"])
S_LAJ = ".".join(["lajumate", "ro"])
S_ANU = ".".join(["anuntul", "ro"])
S_SP = ".".join(["forum", "softpedia", "com"])

DIRECT_PAGES = [
    ("PUBLI24", f"https://www.{S_P24}/anunturi/?q=cumpar"),
    ("PUBLI24", f"https://www.{S_P24}/anunturi/?q=caut+sa+inchiriez"),
    ("PUBLI24", f"https://www.{S_P24}/anunturi/?q=caut+instalator"),
    ("PUBLI24", f"https://www.{S_P24}/anunturi/?q=caut+electrician"),
    ("PUBLI24", f"https://www.{S_P24}/anunturi/?q=caut+mester"),
    ("ANUNTUL", f"https://www.{S_ANU}/anunturi-cumparari/"),
    ("ANUNTUL", f"https://www.{S_ANU}/anunturi-imobiliare/cumparari/"),
    ("ANUNTUL", f"https://www.{S_ANU}/anunturi-auto-moto/cumparari/"),
    ("LAJUMATE", f"https://{S_LAJ}/anunturi_cumpar.html"),
]

CITIES = ["Iasi", "Bucuresti", "Cluj", "Timisoara", "Brasov", "Constanta", "Bacau", "Suceava", "Craiova", "Oradea", "Galati", "Ploiesti"]

GNEWS_QUERIES = [
    ("FB", f"site:{S_FB} caut instalator"),
    ("FB", f"site:{S_FB} caut electrician"),
    ("FB", f"site:{S_FB} recomandati instalator"),
    ("FB", f"site:{S_FB} recomandati electrician"),
    ("FB", f"site:{S_FB} caut zugrav OR rigips"),
    ("FB", f"site:{S_FB} caut echipa renovari"),
    ("FB", f"site:{S_FB} caut mester acoperis OR gresie"),
    ("FB", f"site:{S_FB} caut apartament de inchiriat particular"),
    ("FB", f"site:{S_FB} caut garsoniera de inchiriat particular"),
    ("FB", f"site:{S_FB} caut mecanic auto"),
    ("FB", f"site:{S_FB} recomandati service auto"),
    ("FB", f"site:{S_FB} caut tractari auto"),
    ("FB", f"site:{S_FB} caut manichiura OR unghii"),
    ("FB", f"site:{S_FB} caut frizer OR coafor OR cosmeticiana"),
    ("FB", f"site:{S_FB} caut curatenie apartament"),
    ("FB", f"site:{S_FB} caut transport marfa OR mutari"),
    ("FB", f"site:{S_FB} caut reparatii centrale termice"),
    ("FB", f"site:{S_FB} caut aer conditionat montaj"),
    ("REDDIT", f"site:{S_RD} recomandare instalator"),
    ("REDDIT", f"site:{S_RD} recomandare electrician"),
    ("REDDIT", f"site:{S_RD} recomandare mecanic OR service"),
    ("REDDIT", f"site:{S_RD} caut chirie apartament OR garsoniera"),
    ("REDDIT", f"site:{S_RD} recomandare mester OR renovare"),
    ("OLX", f"site:{S_OLX} cumpar urgent"),
    ("OLX", f"site:{S_OLX} caut sa inchiriez"),
    ("FORUM", f"site:{S_SP} recomandare instalator OR electrician OR centrala"),
]

BLACKLIST = [
    "guvern", "parlament", "rectificare", "alegeri", "partid", "psd", "pnl", "usr", "aur",
    "caut oameni", "sa ies", "să ies", "prieteni", "voucher", "cadou", "gratuit", "donatie",
    "angajam", "angajăm", "loc de munca", "loc de muncă", "cv ", "salariu",
    "horoscop", "meteo", "fotbal", "liga 1", "accident", "politia", "poliția",
    "pressone", "digi24", "hotnews", "libertatea", "adevarul", "adevărul", "stirile", "știrile",
    "protv", "antena", "g4media", "spotmedia", "ziare.com", "observator", "cancan", "click.ro",
    "favoruri", "sexuale", "escorte", "masaj erotic", "reportaj", "ancheta", "anchetă"
]
def fetch_text(url, timeout=15):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/128.0.0.0 Safari/537.36",
        "Accept-Language": "ro-RO,ro;q=0.9"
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

def clean_phone(text):
    m = re.findall(r"(?:\+4|004)?(07\d{2}[\s.\-/]?\d{3}[\s.\-/]?\d{3})", text or "")
    for raw in m:
        d = re.sub(r"\D", "", raw)
        if len(d) == 10 and d.startswith("07") and d != "0700000000":
            return d
    return ""

def scrape_direct_page(src_tag, page_url):
    out = []
    html = fetch_text(page_url)
    soup = BeautifulSoup(html, "html.parser")
    base_domain = "/".join(page_url.split("/")[:3])
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        txt = a.get_text(" ", strip=True)
        if len(txt) < 22 or len(txt) > 320:
            continue
        if href.startswith("/"):
            href = base_domain + href
        if not href.startswith("http"):
            continue
        if src_tag == "PUBLI24" and "/anunt/" not in href:
            continue
        if src_tag == "ANUNTUL" and "-id-" not in href and "/anunt-" not in href:
            continue
        if src_tag == "LAJUMATE" and ".html" not in href:
            continue
        parent_txt = a.parent.get_text(" ", strip=True)[:350] if a.parent else txt
        out.append((src_tag, href, parent_txt if len(parent_txt) > len(txt) else txt))
    return out[:30]

def search_gnews(q, src_tag):
    out = []
    enc = urllib.parse.quote(q)
    url = f"https://{GN_HOST}/rss/search?q={enc}&hl=ro&gl=RO&ceid=RO:ro"
    root = ET.fromstring(fetch_text(url))
    for item in root.findall(".//item")[:20]:
        t = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        if t and link:
            out.append((src_tag, link, t))
    return out

def ask_gemini(chunk):
    if not GEMINI_KEY:
        return []
    lines = "\n".join([f"[{i}] ({x['src']} | tel:{x['phone']}) {x['text'][:320]}" for i, x in enumerate(chunk)])
    prompt = (
        "Filtru C.O.D. România (domenii: Servicii, Beauty, Auto, Shop, Chirii). "
        "Păstrează STRICT postările unde o PERSOANĂ / CLIENT caută să cumpere, să închirieze sau să angajeze un meșter/serviciu (elimină știrile, reclamele firmelor, vânzările și joburile).\n"
        'Returnează JSON array: [{"idx":0,"domain":"Servicii|Beauty|Auto|Shop|Chirii","cat":"subcategorie","city":"Oraș RO","name":"Client","phone":"07xxxxxxxx","desc":"rezumat max 160 car","budget":0}]\n\n'
        + lines
    )
    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1}
    }).encode("utf-8")
    for model_name in ["models/gemini-flash-lite-latest", "models/gemini-flash-latest"]:
        ep = f"https://{G_HOST}/v1beta/{model_name}:generateContent?key={GEMINI_KEY}"
        req = urllib.request.Request(ep, data=payload, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                res = json.loads(r.read().decode("utf-8"))
                raw = res["candidates"][0]["content"]["parts"][0]["text"].strip()
                return json.loads(raw)
        except Exception as e:
            print(f"Gemini ({model_name}) err:", e)
            time.sleep(1.5)
    return []

def send_to_supabase(item, link, src):
    payload = json.dumps({
        "p_secret": "COD_ROBOT_2026_SECRET",
        "p_kind": "CLIENT",
        "p_domain": item.get("domain", "Servicii"),
        "p_cat": item.get("cat", "Cerere"),
        "p_city": item.get("city", "Iași"),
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
            print(f"[CLIENT | {src}] Saved:", r.read().decode())
    except Exception as e:
        print("SB err:", e)

def run():
    seen = get_seen_urls()
    print(f"URL-uri deja in baza: {len(seen)}")
    raw_clients = []

    for src_tag, p_url in random.sample(DIRECT_PAGES, min(4, len(DIRECT_PAGES))):
        try:
            for src, link, txt in scrape_direct_page(src_tag, p_url):
                clean_u = link.split("?")[0].strip()
                if not clean_u or clean_u in seen: continue
                if any(b in txt.lower() for b in BLACKLIST): continue
                seen.add(clean_u)
                raw_clients.append({"src": src, "url": clean_u, "text": txt, "phone": clean_phone(txt)})
        except Exception as e:
            print(f"Direct ({src_tag}) err:", e)
        time.sleep(1.5)

    queries = list(GNEWS_QUERIES)
    for c in random.sample(CITIES, 4):
        queries.append(("WEB", f"caut instalator OR electrician {c}"))
        queries.append(("WEB", f"caut apartament inchiriat particular {c}"))

    for src_tag, q in random.sample(queries, min(10, len(queries))):
        try:
            for src, link, txt in search_gnews(q, src_tag):
                clean_u = link.split("?")[0].strip()
                if not clean_u or clean_u in seen: continue
                if any(b in txt.lower() for b in BLACKLIST): continue
                seen.add(clean_u)
                raw_clients.append({"src": src, "url": clean_u, "text": txt, "phone": clean_phone(txt)})
        except Exception as e:
            print(f"GNews ({src_tag}) err:", e)
        time.sleep(2.0)

    uniq_c = raw_clients[:108]
    print(f"[CLIENT] Postari NOI pentru AI: {len(uniq_c)}")
    for st in range(0, len(uniq_c), 12):
        chunk = uniq_c[st:st + 12]
        for res in ask_gemini(chunk):
            i = res.get("idx")
            if i is not None and i < len(chunk):
                orig = chunk[i]
                if not res.get("phone") and orig["phone"]: res["phone"] = orig["phone"]
                send_to_supabase(res, orig["url"], orig["src"])
        time.sleep(1.0)

if __name__ == "__main__":
    run()
