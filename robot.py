import os, re, json, time, random, base64, urllib.request, urllib.parse
import xml.etree.ElementTree as ET

SB_HOST = ".".join(["rjendrxurakluchkkyci", "supabase", "co"])
SB_URL = f"https://{SB_HOST}/rest/v1/rpc/ingest_robot_data"
SB_KEY = "sb_publishable_HmanUxarB2KyqGgv44yz0w_La1luB3G"
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

G_HOST = ".".join(["generativelanguage", "googleapis", "com"])
GNEWS_HOST = ".".join(["news", "google", "com"])
BING_HOST = ".".join(["www", "bing", "com"])

ALL_QUERIES = [
    ("GNEWS", '"caut instalator" Iasi OR Bucuresti OR Cluj'),
    ("GNEWS", '"caut instalator" Timisoara OR Brasov OR Constanta'),
    ("GNEWS", '"caut instalator" Suceava OR Bacau OR Galati OR Oradea'),
    ("GNEWS", '"caut electrician" Iasi OR Bucuresti OR Cluj'),
    ("GNEWS", '"caut electrician" Timisoara OR Brasov OR Constanta'),
    ("GNEWS", '"caut desfundare" OR "caut centrala termica" Romania'),
    ("GNEWS", '"caut echipa renovari" OR "caut zugrav" OR "caut mester" Romania'),
    ("GNEWS", '"caut tamplar" OR "caut mobila la comanda" Romania'),
    ("GNEWS", '"caut firma curatenie" OR "spalatorie canapele" Romania'),
    ("GNEWS", '"caut deblocari usi" OR "lacatus" Romania'),
    ("BING", 'site:facebook.com "caut instalator"'),
    ("BING", 'site:facebook.com "caut electrician"'),
    ("BING", 'site:facebook.com "recomandati un instalator"'),
    ("BING", 'site:facebook.com "caut echipa renovari"'),
    ("GNEWS", '"caut apartament de inchiriat" Iasi OR Suceava OR Bacau'),
    ("GNEWS", '"caut apartament de inchiriat" Bucuresti OR Brasov OR Constanta'),
    ("GNEWS", '"caut apartament de inchiriat" Cluj OR Timisoara OR Oradea'),
    ("GNEWS", '"caut garsoniera de inchiriat" proprietar Romania'),
    ("GNEWS", '"caut chirie" camera OR garsoniera Romania'),
    ("BING", 'site:facebook.com "caut apartament de inchiriat"'),
    ("BING", 'site:facebook.com "caut garsoniera de inchiriat"'),
    ("GNEWS", '"caut mecanic" Iasi OR Bucuresti OR Cluj'),
    ("GNEWS", '"recomandati service auto" OR "caut tinichigiu" Romania'),
    ("GNEWS", '"caut tractari auto" OR "caut vulcanizare" Romania'),
    ("GNEWS", '"caut piesa auto" OR "caut dezmembrari" Romania'),
    ("BING", 'site:facebook.com "caut mecanic"'),
    ("BING", 'site:facebook.com "recomandati service auto"'),
    ("GNEWS", '"caut manichiura" OR "caut unghii" Iasi OR Bucuresti OR Cluj'),
    ("GNEWS", '"caut frizer" OR "recomandati coafor" Iasi OR Bucuresti'),
    ("GNEWS", '"recomandati salon" cosmetica OR epilare Romania'),
    ("BING", 'site:facebook.com "caut manichiura"'),
    ("BING", 'site:facebook.com "caut frizer"'),
    ("GNEWS", '"cumpar urgent" telefon OR laptop Romania'),
    ("GNEWS", '"cumpar urgent" masina OR auto Romania'),
    ("GNEWS", '"caut sa cumpar" mobila OR electrocasnice Romania'),
    ("BING", 'site:olx.ro "cumpar urgent"'),
    ("BING", 'site:olx.ro "caut sa inchiriez"'),
    ("BING", 'site:publi24.ro "cumpar"'),
    ("BING", 'site:anuntul.ro "cumpar"'),
    ("BING", 'site:lajumate.ro "cumpar"'),
]

    BLACKLIST = [
    "guvern", "parlament", "rectificare", "alegeri", "partid", "psd", "pnl", "usr", "aur",
    "caut oameni", "sa ies", "să ies", "prieteni", "voucher", "cadou", "gratuit", "donatie",
    "angajam", "angajăm", "loc de munca", "loc de muncă", "cv ", "salariu",
    "oferim servicii", "executam", "executăm", "vindem", "inchiriez apartament", "închiriez apartament",
    "horoscop", "meteo", "fotbal", "liga 1", "accident", "politia", "poliția",
    "pressone", "digi24", "hotnews", "libertatea", "adevarul", "adevărul", "stirile", "știrile",
    "protv", "antena", "g4media", "spotmedia", "ziare.com", "observator", "cancan", "click.ro",
    "favoruri", "sexuale", "escorte", "masaj erotic", "reportaj", "ancheta", "anchetă"
]

]

BUY_INTENT = [
    "caut ", "căut", "recomand", "nevoie", "cumpar", "cumpăr", "inchiriez", "închiriez",
    "gasesc", "găsesc", "stie cineva", "știe cineva", "chirie", "inchiriat", "închiriat"
]
def fetch_text(url, timeout=15):
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36",
        "Accept-Language": "ro-RO,ro;q=0.9"
    })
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
    if "facebook.com" in u: return "FB"
    if "olx.ro" in u: return "OLX"
    if "publi24.ro" in u: return "PUBLI24"
    if "lajumate.ro" in u: return "LAJUMATE"
    if "anuntul.ro" in u: return "ANUNTUL"
    return "WEB"

def clean_phone(text):
    m = re.findall(r"(?:\+4|004)?(07\d{2}[\s.\-/]?\d{3}[\s.\-/]?\d{3})", text or "")
    for raw in m:
        digits = re.sub(r"\D", "", raw)
        if len(digits) == 10 and digits.startswith("07") and digits != "0700000000":
            return digits
    return ""

def is_clean_commercial_intent(text):
    low = text.lower()
    if any(bad in low for bad in BLACKLIST):
        return False
    return any(good in low for good in BUY_INTENT)

def get_gemini_endpoint():
    if not GEMINI_KEY:
        return ""
    try:
        data = json.loads(fetch_text(f"https://{G_HOST}/v1beta/models?key={GEMINI_KEY}", timeout=12))
        for m in data.get("models", list()):
            name = m.get("name", "")
            methods = m.get("supportedGenerationMethods", list())
            low = name.lower()
            if "generateContent" in methods and "flash" in low and not any(b in low for b in ["tts", "audio", "image", "vision"]):
                return f"https://{G_HOST}/v1beta/{name}:generateContent?key={GEMINI_KEY}"
    except Exception:
        pass
    return f"https://{G_HOST}/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_KEY}"

def fallback_classify(chunk, start_idx):
    out = list()
    for i, x in enumerate(chunk):
        low = x["text"].lower()
        city = "Iași"
        for c in ["București", "Bucuresti", "Cluj", "Timișoara", "Timisoara", "Brașov", "Brasov", "Constanța", "Constanta", "Galați", "Suceava", "Bacău", "Oradea", "Sibiu", "Craiova", "Ploiești"]:
            if c.lower() in low:
                city = c
                break
        domain, cat = "Servicii", "Cerere Servicii"
        if any(w in low for w in ["apartament", "garsonier", "chirie", "camera"]):
            domain, cat = "Chirii", "Caut Chirie"
        elif any(w in low for w in ["auto", "mecanic", "masina", "mașină", "piesa", "anvelope", "tractar"]):
            domain, cat = "Auto", "Auto & Piese"
        elif any(w in low for w in ["manichiur", "frizer", "coafor", "cosmetic", "salon"]):
            domain, cat = "Beauty", "Beauty & Îngrijire"
        elif any(w in low for w in ["cumpar", "cumpăr", "telefon", "laptop", "mobila", "mobilă"]):
            domain, cat = "Shop", "Cumpăr Produse"

        out.append({
            "idx": start_idx + i,
            "domain": domain,
            "cat": cat,
            "city": city,
            "phone": x["phone"],
            "desc": x["text"][:220],
            "budget": 0
        })
    return out

def ask_gemini_batch(endpoint, chunk, start_idx):
    if not endpoint:
        return fallback_classify(chunk, start_idx)
    batch_txt = "\n".join([f"[{start_idx + i}] ({x['src']} | tel:{x['phone']}) {x['text']}" for i, x in enumerate(chunk)])
    prompt = (
        "Ești filtrul comercial al platformei C.O.D. România (domenii: Servicii, Beauty, Auto, Shop, Chirii).\n"
        "Păstrează STRICT postările în care un CLIENT real caută să plătească pentru: meșteri/instalații/renovări, închiriere apartament/garsonieră, service/piese auto, salon beauty sau cumpărare produse.\n"
        "ELIMINĂ COMPLET: știri, politică, discuții generale, întâlniri/prietenii, angajări (joburi), vouchere/gratis sau reclame ale firmelor care își vând serviciile!\n"
        "Returnează STRICT un JSON array valid (fără ```json):\n"
        '[{"idx":0,"domain":"Servicii|Beauty|Auto|Shop|Chirii","cat":"subcategorie scurta","city":"Orașul din RO (default Iași)","phone":"07xxxxxxxx daca apare","desc":"rezumat clar max 180 caractere","budget":0}]\n\n'
        + batch_txt
    )
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    req = urllib.request.Request(endpoint, data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            res = json.loads(r.read().decode("utf-8"))
            raw = res.get("candidates").pop(0).get("content").get("parts").pop(0).get("text").strip()
            raw = re.sub(r"^```json|```$", "", raw, flags=re.M).strip()
            return json.loads(raw)
    except Exception as e:
        print("Gemini fallback:", e)
        return fallback_classify(chunk, start_idx)

def send_client_lead(item, link, source):
    payload = json.dumps({
        "p_secret": "COD_ROBOT_2026_SECRET",
        "p_kind": "CLIENT",
        "p_domain": item.get("domain", "Servicii"),
        "p_cat": item.get("cat", "Cerere"),
        "p_city": item.get("city", "Iași"),
        "p_name": "Client",
        "p_desc": item.get("desc", ""),
        "p_phone": item.get("phone", ""),
        "p_url": link,
        "p_source": source,
        "p_budget": int(item.get("budget") or 0)
    }).encode("utf-8")
    req = urllib.request.Request(SB_URL, data=payload, headers={
        "Content-Type": "application/json", "apikey": SB_KEY, "Authorization": "Bearer " + SB_KEY
    })
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            print("Saved:", r.read().decode())
    except Exception as e:
        print("SB err:", e)

def run():
    g_pool = [q for q in ALL_QUERIES if q[0] == "GNEWS"]
    b_pool = [q for q in ALL_QUERIES if q[0] == "BING"]

    chosen = random.sample(g_pool, 5) + random.sample(b_pool, 4)

    items = list()
    for engine, q in chosen:
        try:
            if engine == "GNEWS":
                url = f"https://{GNEWS_HOST}/rss/search?q={urllib.parse.quote(q)}&hl=ro&gl=RO&ceid=RO:ro"
            else:
                url = f"https://{BING_HOST}/search?format=rss&q={urllib.parse.quote(q)}"
            xml_data = fetch_text(url, timeout=15)
            root = ET.fromstring(xml_data)
            for item in root.findall(".//item")[:15]:
                title = (item.findtext("title") or "").strip()
                desc = (item.findtext("description") or "").strip()
                raw_link = (item.findtext("link") or "").strip()
                link = decode_bing_url(raw_link) if engine == "BING" else raw_link
                full_txt = f"{title} - {desc}".strip(" -") if desc and engine == "BING" else title
                if not is_clean_commercial_intent(full_txt):
                    continue
                items.append({"src": detect_source(link), "url": link, "text": full_txt, "phone": clean_phone(full_txt)})
        except Exception as e:
            print(f"{engine} err:", e)
        time.sleep(2.5)

    seen = set()
    unique = [x for x in items if x["url"] and not (x["url"] in seen or seen.add(x["url"]))][:120]
    print(f"Postari comerciale pre-filtrate: {len(unique)}")
    if not unique:
        return

    endpoint = get_gemini_endpoint()
    all_clients = list()
    for start in range(0, len(unique), 25):
        chunk = unique[start:start + 25]
        all_clients.extend(ask_gemini_batch(endpoint, chunk, start))
        time.sleep(1.5)

    print(f"Cereri curate aprobate pentru C.O.D.: {len(all_clients)}")
    for res in all_clients:
        idx = res.get("idx")
        if idx is None or idx >= len(unique):
            continue
        orig = unique[idx]
        if not res.get("phone") and orig["phone"]:
            res["phone"] = orig["phone"]
        send_client_lead(res, orig["url"], orig["src"])

if __name__ == "__main__":
    run()
