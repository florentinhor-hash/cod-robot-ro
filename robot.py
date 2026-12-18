import os, re, json, time, random, base64, urllib.request, urllib.parse
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup

SB_HOST = ".".join(["rjendrxurakluchkkyci", "supabase", "co"])
SB_URL = f"https://{SB_HOST}/rest/v1/rpc/ingest_robot_data"
SB_KEY = "sb_publishable_HmanUxarB2KyqGgv44yz0w_La1luB3G"
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

G_HOST = ".".join(["generativelanguage", "googleapis", "com"])
BING_HOST = ".".join(["www", "bing", "com"])
DDG_HOST = ".".join(["html", "duckduckgo", "com"])

S_FB = ".".join(["facebook", "com"])
S_RD = ".".join(["reddit", "com"])
S_SP = ".".join(["forum", "softpedia", "com"])
S_OLX = ".".join(["olx", "ro"])
S_P24 = ".".join(["publi24", "ro"])
S_LAJ = ".".join(["lajumate", "ro"])
S_ANU = ".".join(["anuntul", "ro"])

CLIENT_QUERIES = [
    ("DDG", f"site:{S_FB} caut instalator"),
    ("DDG", f"site:{S_FB} caut electrician"),
    ("DDG", f"site:{S_FB} recomandati instalator OR electrician"),
    ("DDG", f"site:{S_FB} caut echipa renovari OR zugrav"),
    ("DDG", f"site:{S_FB} caut apartament de inchiriat particular"),
    ("DDG", f"site:{S_FB} caut garsoniera de inchiriat"),
    ("DDG", f"site:{S_FB} caut mecanic auto OR service"),
    ("DDG", f"site:{S_FB} caut manichiura OR frizer"),
    ("DDG", f"site:{S_RD} recomandare instalator OR electrician OR mecanic"),
    ("DDG", f"site:{S_RD} caut chirie OR apartament"),
    ("BING", f"site:{S_FB} caut instalator Iasi OR Bucuresti OR Cluj"),
    ("BING", f"site:{S_FB} caut electrician Bucuresti OR Cluj OR Timisoara"),
    ("BING", f"site:{S_FB} caut apartament inchiriat particular"),
    ("BING", f"site:{S_OLX} cumpar urgent"),
    ("BING", f"site:{S_OLX} caut sa inchiriez"),
    ("BING", f"site:{S_P24} cumpar"),
    ("BING", f"site:{S_LAJ} cumpar"),
    ("BING", f"site:{S_ANU} cumpar"),
    ("BING", f"site:{S_SP} recomandare instalator OR electrician OR centrala"),
]

PRO_QUERIES = [
    ("DDG", f"site:{S_OLX} instalator sanitar termic"),
    ("DDG", f"site:{S_OLX} electrician autorizat"),
    ("DDG", f"site:{S_OLX} zugrav amenajari interioare"),
    ("DDG", f"site:{S_OLX} tractari auto non stop"),
    ("DDG", f"site:{S_P24} instalator electrician"),
    ("DDG", f"site:{S_ANU} instalator electrician"),
    ("BING", f"site:{S_OLX} instalator sanitar"),
    ("BING", f"site:{S_OLX} electrician autorizat"),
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

BUY_INTENT = [
    "caut", "căut", "recomand", "nevoie", "cumpar", "cumpăr", "inchiriez", "închiriez",
    "gasesc", "găsesc", "stie cineva", "știe cineva", "chirie", "inchiriat", "închiriat"
]
def fetch_html(url, data=None, timeout=15):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/128.0.0.0 Safari/537.36",
        "Accept-Language": "ro-RO,ro;q=0.9",
        "Referer": f"https://{DDG_HOST}/"
    }
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="ignore")

def decode_bing_url(link):
    if "bing.com" in link and "u=a1" in link:
        try:
            part = link.split("u=a1")[1].split("&")[0]
            pad = "=" * ((4 - len(part) % 4) % 4)
            return base64.urlsafe_b64decode(part + pad).decode("utf-8", errors="ignore")
        except Exception:
            pass
    return link

def detect_source(url):
    u = url.lower()
    if S_FB in u: return "FB"
    if S_RD in u: return "REDDIT"
    if "softpedia" in u: return "FORUM"
    if S_OLX in u: return "OLX"
    if S_P24 in u: return "PUBLI24"
    if S_LAJ in u: return "LAJUMATE"
    if S_ANU in u: return "ANUNTUL"
    return "WEB"

def clean_phone(text):
    m = re.findall(r"(?:\+4|004)?(07\d{2}[\s.\-/]?\d{3}[\s.\-/]?\d{3})", text or "")
    for raw in m:
        d = re.sub(r"\D", "", raw)
        if len(d) == 10 and d.startswith("07") and d != "0700000000":
            return d
    return ""

def search_ddg(q):
    out = []
    body = urllib.parse.urlencode({"q": q, "kl": "ro-ro"}).encode("utf-8")
    html = fetch_html(f"https://{DDG_HOST}/html/", data=body)
    soup = BeautifulSoup(html, "html.parser")
    for res in soup.select(".result")[:15]:
        a = res.select_one(".result__a")
        snip = res.select_one(".result__snippet")
        if not a: continue
        href = a.get("href", "")
        if "uddg=" in href:
            href = urllib.parse.unquote(href.split("uddg=")[1].split("&")[0])
        txt = f"{a.get_text(' ', strip=True)} - {snip.get_text(' ', strip=True) if snip else ''}".strip(" -")
        out.append((href, txt))
    return out

def search_bing(q):
    out = []
    xml_data = fetch_html(f"https://{BING_HOST}/search?format=rss&q={urllib.parse.quote(q)}")
    root = ET.fromstring(xml_data)
    for item in root.findall(".//item")[:15]:
        t = (item.findtext("title") or "").strip()
        d = (item.findtext("description") or "").strip()
        link = decode_bing_url((item.findtext("link") or "").strip())
        out.append((link, f"{t} - {d}".strip(" -")))
    return out

def ask_gemini(chunk, kind):
    if not GEMINI_KEY:
        return []
    lines = "\n".join([f"[{i}] ({x['src']} | tel:{x['phone']}) {x['text'][:350]}" for i, x in enumerate(chunk)])
    role = (
        "Păstrează STRICT postările unde un CLIENT caută să cumpere/închirieze/angajeze un meșter (elimină știri, reclame ale firmelor, joburi)."
        if kind == "CLIENT" else
        "Păstrează STRICT anunțurile unde un MEȘTER / FIRMĂ își oferă serviciile (elimină clienții și știrile)."
    )
    prompt = (
        f"Filtru C.O.D. România (domenii: Servicii, Beauty, Auto, Shop, Chirii). {role}\n"
        'Returnează STRICT JSON array valid: [{"idx":0,"domain":"Servicii|Beauty|Auto|Shop|Chirii","cat":"subcategorie","city":"Oraș RO","name":"Nume sau Client","phone":"07xxxxxxxx","desc":"rezumat max 180 car","budget":0}]\n\n'
        + lines
    )
    payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    for model in ["gemini-2.5-flash", "gemini-2.0-flash"]:
        ep = f"https://{G_HOST}/v1beta/models/{model}:generateContent?key={GEMINI_KEY}"
        req = urllib.request.Request(ep, data=payload, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                res = json.loads(r.read().decode("utf-8"))
                raw = res["candidates"][0]["content"]["parts"][0]["text"].strip()
                raw = re.sub(r"^```json|```$", "", raw, flags=re.M).strip()
                return json.loads(raw)
        except Exception as e:
            print(f"Gemini ({model}) err:", e)
    return []

def send_to_supabase(item, link, src, kind):
    payload = json.dumps({
        "p_secret": "COD_ROBOT_2026_SECRET",
        "p_kind": kind,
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
            print(kind, "Saved:", r.read().decode())
    except Exception as e:
        print("SB err:", e)

def process_batch(queries, kind):
    raw_items = []
    for eng, q in queries:
        try:
            rows = search_ddg(q) if eng == "DDG" else search_bing(q)
            for link, txt in rows:
                low = txt.lower()
                if any(b in low for b in BLACKLIST): continue
                ph = clean_phone(txt)
                if kind == "CLIENT" and not any(g in low for g in BUY_INTENT): continue
                if kind == "PRO" and any(g in low for g in ["caut ", "cumpar ", "cumpăr "]): continue
                raw_items.append({"src": detect_source(link), "url": link, "text": txt, "phone": ph})
        except Exception as e:
            print(eng, "err:", e)
        time.sleep(2.0)
    seen = set()
    uniq = [x for x in raw_items if x["url"] and not (x["url"] in seen or seen.add(x["url"]))][:75]
    print(f"[{kind}] Pre-filtrate: {len(uniq)}")
    for st in range(0, len(uniq), 25):
        chunk = uniq[st:st + 25]
        for res in ask_gemini(chunk, kind):
            i = res.get("idx")
            if i is not None and i < len(chunk):
                orig = chunk[i]
                if not res.get("phone") and orig["phone"]: res["phone"] = orig["phone"]
                send_to_supabase(res, orig["url"], orig["src"], kind)
        time.sleep(1.5)

def run():
    c_sample = random.sample(CLIENT_QUERIES, min(10, len(CLIENT_QUERIES)))
    p_sample = random.sample(PRO_QUERIES, min(4, len(PRO_QUERIES)))
    process_batch(c_sample, "CLIENT")
    process_batch(p_sample, "PRO")

if __name__ == "__main__":
    run()
