import os, re, json, time, random, urllib.request, urllib.parse
import xml.etree.ElementTree as ET

SB_HOST = ".".join(["rjendrxurakluchkkyci", "supabase", "co"])
SB_URL = f"https://{SB_HOST}/rest/v1/rpc/ingest_robot_data"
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

GNEWS_QUERIES = [
    ("FB", f"site:{S_FB} caut instalator"),
    ("FB", f"site:{S_FB} caut electrician"),
    ("FB", f"site:{S_FB} recomandati instalator OR electrician"),
    ("FB", f"site:{S_FB} caut echipa renovari OR zugrav"),
    ("FB", f"site:{S_FB} caut apartament inchiriat particular"),
    ("FB", f"site:{S_FB} caut garsoniera inchiriat particular"),
    ("FB", f"site:{S_FB} caut mecanic auto OR service"),
    ("FB", f"site:{S_FB} caut manichiura OR frizer OR coafor"),
    ("FB", f"site:{S_FB} caut mester acoperis OR rigips OR gresie"),
    ("FB", f"site:{S_FB} caut curatenie apartament OR casa"),
    ("REDDIT", f"site:{S_RD} recomandare instalator OR electrician OR mecanic"),
    ("REDDIT", f"site:{S_RD} caut chirie OR apartament"),
    ("REDDIT", f"site:{S_RD} recomandare mester OR renovare"),
    ("OLX", f"site:{S_OLX} cumpar urgent"),
    ("OLX", f"site:{S_OLX} caut sa inchiriez"),
    ("PUBLI24", f"site:{S_P24} cumpar"),
    ("LAJUMATE", f"site:{S_LAJ} cumpar"),
    ("ANUNTUL", f"site:{S_ANU} cumpar"),
    ("WEB", "caut instalator Iasi OR Bucuresti OR Cluj"),
    ("WEB", "caut electrician Iasi OR Bucuresti OR Timisoara"),
    ("WEB", "caut apartament inchiriat particular Iasi OR Bucuresti"),
    ("WEB", "caut mecanic auto OR tractari Iasi OR Bucuresti")
]

PRO_GNEWS = [
    ("OLX", f"site:{S_OLX} instalator sanitar termic"),
    ("OLX", f"site:{S_OLX} electrician autorizat"),
    ("PUBLI24", f"site:{S_P24} instalator electrician")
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

def clean_phone(text):
    m = re.findall(r"(?:\+4|004)?(07\d{2}[\s.\-/]?\d{3}[\s.\-/]?\d{3})", text or "")
    for raw in m:
        d = re.sub(r"\D", "", raw)
        if len(d) == 10 and d.startswith("07") and d != "0700000000":
            return d
    return ""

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

def get_gemini_models():
    candidates = []
    if GEMINI_KEY:
        try:
            data = json.loads(fetch_text(f"https://{G_HOST}/v1beta/models?key={GEMINI_KEY}"))
            for m in data.get("models", []):
                name = m.get("name", "")
                if (
                    "generateContent" in m.get("supportedGenerationMethods", [])
                    and "flash" in name
                    and not any(bad in name for bad in ["tts", "audio", "image", "robotics", "lite-preview"])
                ):
                    candidates.append(name)
        except Exception as e:
            print("Lista modele err:", e)
    for fallback in ["models/gemini-flash-latest", "models/gemini-2.5-flash"]:
        if fallback not in candidates:
            candidates.append(fallback)
    print("Modele Gemini disponibile:", candidates[:3])
    return candidates[:3]

def ask_gemini(chunk, kind, models):
    if not GEMINI_KEY or not models:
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
    for model_name in models:
        ep = f"https://{G_HOST}/v1beta/{model_name}:generateContent?key={GEMINI_KEY}"
        req = urllib.request.Request(ep, data=payload, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                res = json.loads(r.read().decode("utf-8"))
                raw = res["candidates"][0]["content"]["parts"][0]["text"].strip()
                raw = re.sub(r"^```json|```$", "", raw, flags=re.M).strip()
                return json.loads(raw)
        except Exception as e:
            print(f"Gemini ({model_name}) err:", e)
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
            print(f"[{kind} | {src}] Saved:", r.read().decode())
    except Exception as e:
        print("SB err:", e)

def run():
    models = get_gemini_models()
    raw_clients = []
    for src_tag, q in random.sample(GNEWS_QUERIES, 12):
        try:
            for src, link, txt in search_gnews(q, src_tag):
                if not any(b in txt.lower() for b in BLACKLIST):
                    raw_clients.append({"src": src, "url": link, "text": txt, "phone": clean_phone(txt)})
        except Exception as e:
            print(f"GNews ({src_tag}) err:", e)
        time.sleep(0.8)

    seen = set()
    uniq_c = [x for x in raw_clients if x["url"] and not (x["url"] in seen or seen.add(x["url"]))][:150]
    print(f"[CLIENT] Pre-filtrate: {len(uniq_c)}")
    for st in range(0, len(uniq_c), 25):
        chunk = uniq_c[st:st + 25]
        for res in ask_gemini(chunk, "CLIENT", models):
            i = res.get("idx")
            if i is not None and i < len(chunk):
                orig = chunk[i]
                if not res.get("phone") and orig["phone"]: res["phone"] = orig["phone"]
                send_to_supabase(res, orig["url"], orig["src"], "CLIENT")
        time.sleep(1.5)

    raw_pros = []
    for src_tag, q in random.sample(PRO_GNEWS, 2):
        try:
            for src, link, txt in search_gnews(q, src_tag):
                if not any(b in txt.lower() for b in BLACKLIST):
                    raw_pros.append({"src": src, "url": link, "text": txt, "phone": clean_phone(txt)})
        except Exception as e:
            print(f"GNews PRO ({src_tag}) err:", e)
        time.sleep(0.8)

    uniq_p = [x for x in raw_pros if x["url"] and not (x["url"] in seen or seen.add(x["url"]))][:15]
    print(f"[PRO] Pre-filtrate: {len(uniq_p)}")
    for st in range(0, len(uniq_p), 25):
        chunk = uniq_p[st:st + 25]
        for res in ask_gemini(chunk, "PRO", models):
            i = res.get("idx")
            if i is not None and i < len(chunk):
                orig = chunk[i]
                if not res.get("phone") and orig["phone"]: res["phone"] = orig["phone"]
                send_to_supabase(res, orig["url"], orig["src"], "PRO")
        time.sleep(1.5)

if __name__ == "__main__":
    run()
