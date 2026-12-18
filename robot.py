import os, re, json, time, random, urllib.request, urllib.parse
import xml.etree.ElementTree as ET

SB_HOST = ".".join(["rjendrxurakluchkkyci", "supabase", "co"])
SB_URL = f"https://{SB_HOST}/rest/v1/rpc/ingest_robot_data"
SB_KEY = "sb_publishable_HmanUxarB2KyqGgv44yz0w_La1luB3G"
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

G_HOST = ".".join(["generativelanguage", "googleapis", "com"])
GN_HOST = ".".join(["news", "google", "com"])
RD_HOST = ".".join(["www", "reddit", "com"])

REDDIT_SUBS = ["Romania", "iasi", "bucuresti", "cluj", "timisoara", "brasov"]

REDDIT_TERMS = [
    "recomandare instalator",
    "recomandare electrician",
    "recomandare mecanic",
    "recomandare mester",
    "caut instalator",
    "caut electrician",
    "caut chirie apartament",
    "recomandare zugrav",
    "recomandare service auto",
    "recomandare frizer"
]

GNEWS_QUERIES = [
    "caut instalator Iasi OR Bucuresti OR Cluj",
    "caut electrician Iasi OR Bucuresti OR Timisoara",
    "recomandati instalator OR electrician",
    "caut mester renovari OR zugrav",
    "caut apartament inchiriat particular",
    "caut garsoniera inchiriat Iasi OR Bucuresti",
    "caut mecanic auto OR tractari",
    "caut manichiura OR frizer",
    "cumpar urgent apartament OR masina",
    "inchiriez apartament particular Iasi OR Bucuresti"
]

PRO_GNEWS = [
    "instalator sanitar termic autorizat 07",
    "electrician autorizat interventii 07",
    "zugrav amenajari interioare 07",
    "tractari auto non stop 07",
    "service auto mobil diagnoza 07"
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
        "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
        "Accept-Language": "ro-RO,ro;q=0.9"
    }
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="ignore")

def clean_phone(text):
    m = re.findall(r"(?:\+4|004)?(07\d{2}[\s.\-/]?\d{3}[\s.\-/]?\d{3})", text or "")
    for raw in m:
        d = re.sub(r"\D", "", raw)
        if len(d) == 10 and d.startswith("07") and d != "0700000000":
            return d
    return ""

def strip_tags(html_txt):
    return re.sub(r"<[^>]+>", " ", html_txt or "").strip()

def search_reddit_rss(sub, term):
    out = []
    q = urllib.parse.quote(term)
    url = f"https://{RD_HOST}/r/{sub}/search.rss?q={q}&restrict_sr=1&sort=new&t=month"
    root = ET.fromstring(fetch_text(url))
    atom_uri = "http://" + ".".join(["www", "w3", "org"]) + "/2005/Atom"
    ns = {"a": atom_uri}
    for entry in root.findall(".//a:entry", ns)[:12]:
        t = (entry.findtext("a:title", "", ns) or "").strip()
        c = strip_tags(entry.findtext("a:content", "", ns))[:300]
        lk = entry.find("a:link", ns)
        href = lk.attrib.get("href", "") if lk is not None else ""
        if t and href:
            out.append(("REDDIT", href, f"[{sub}] {t} - {c}".strip(" -")))
    return out

def search_gnews(q):
    out = []
    enc = urllib.parse.quote(q)
    url = f"https://{GN_HOST}/rss/search?q={enc}&hl=ro&gl=RO&ceid=RO:ro"
    root = ET.fromstring(fetch_text(url))
    for item in root.findall(".//item")[:20]:
        t = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        if t and link:
            out.append(("WEB", link, t))
    return out

def ask_gemini(chunk, kind):
    if not GEMINI_KEY:
        print("Lipseste GEMINI_API_KEY")
        return []
    lines = "\n".join([f"[{i}] ({x['src']} | tel:{x['phone']}) {x['text'][:380]}" for i, x in enumerate(chunk)])
    role = (
        "Păstrează STRICT postările unde o PERSOANĂ / CLIENT caută un meșter, serviciu, chirie sau produs (elimină 100% articolele de presă, știrile politice, reclamele firmelor și anunțurile de angajare)."
        if kind == "CLIENT" else
        "Păstrează STRICT anunțurile unde un MEȘTER / FIRMĂ își oferă serviciile (elimină știrile și cererile clienților)."
    )
    prompt = (
        f"Filtru C.O.D. România (domenii: Servicii, Beauty, Auto, Shop, Chirii). {role}\n"
        'Returnează STRICT JSON array valid (sau [] dacă niciuna nu e validă): [{"idx":0,"domain":"Servicii|Beauty|Auto|Shop|Chirii","cat":"subcategorie","city":"Oraș RO","name":"Nume sau Client","phone":"07xxxxxxxx","desc":"rezumat max 180 car","budget":0}]\n\n'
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

def run():
    raw_clients = []
    for sub in random.sample(REDDIT_SUBS, 3):
        for term in random.sample(REDDIT_TERMS, 3):
            try:
                rows = search_reddit_rss(sub, term)
                for src, link, txt in rows:
                    if not any(b in txt.lower() for b in BLACKLIST):
                        raw_clients.append({"src": src, "url": link, "text": txt, "phone": clean_phone(txt)})
            except Exception as e:
                print(f"Reddit ({sub}) err:", e)
            time.sleep(1.5)

    for q in random.sample(GNEWS_QUERIES, 5):
        try:
            rows = search_gnews(q)
            for src, link, txt in rows:
                if not any(b in txt.lower() for b in BLACKLIST):
                    raw_clients.append({"src": src, "url": link, "text": txt, "phone": clean_phone(txt)})
        except Exception as e:
            print("GNews err:", e)
        time.sleep(1.0)

    seen = set()
    uniq_c = [x for x in raw_clients if x["url"] and not (x["url"] in seen or seen.add(x["url"]))][:75]
    print(f"[CLIENT] Pre-filtrate: {len(uniq_c)}")
    for st in range(0, len(uniq_c), 25):
        chunk = uniq_c[st:st + 25]
        for res in ask_gemini(chunk, "CLIENT"):
            i = res.get("idx")
            if i is not None and i < len(chunk):
                orig = chunk[i]
                if not res.get("phone") and orig["phone"]: res["phone"] = orig["phone"]
                send_to_supabase(res, orig["url"], orig["src"], "CLIENT")
        time.sleep(1.5)

    raw_pros = []
    for q in random.sample(PRO_GNEWS, 3):
        try:
            for src, link, txt in search_gnews(q):
                if not any(b in txt.lower() for b in BLACKLIST):
                    raw_pros.append({"src": src, "url": link, "text": txt, "phone": clean_phone(txt)})
        except Exception as e:
            print("GNews PRO err:", e)
        time.sleep(1.0)

    uniq_p = [x for x in raw_pros if x["url"] and not (x["url"] in seen or seen.add(x["url"]))][:50]
    print(f"[PRO] Pre-filtrate: {len(uniq_p)}")
    for st in range(0, len(uniq_p), 25):
        chunk = uniq_p[st:st + 25]
        for res in ask_gemini(chunk, "PRO"):
            i = res.get("idx")
            if i is not None and i < len(chunk):
                orig = chunk[i]
                if not res.get("phone") and orig["phone"]: res["phone"] = orig["phone"]
                send_to_supabase(res, orig["url"], orig["src"], "PRO")
        time.sleep(1.5)

if __name__ == "__main__":
    run()
