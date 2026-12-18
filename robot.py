import os, re, json, time, urllib.request, urllib.parse, base64
import xml.etree.ElementTree as ET

SB_HOST = ".".join(["rjendrxurakluchkkyci", "supabase", "co"])
SB_URL = f"https://{SB_HOST}/rest/v1/rpc/ingest_robot_data"
SB_KEY = "sb_publishable_HmanUxarB2KyqGgv44yz0w_La1luB3G"
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

BING_HOST = ".".join(["www", "bing", "com"])
G_HOST = ".".join(["generativelanguage", "googleapis", "com"])
REDDIT_HOST = ".".join(["www", "reddit", "com"])

# 1. Comunitati live din Romania (postari reale din ultimele ore)
REDDIT_SUBS = ["Romania", "iasi", "bucuresti", "cluj", "timisoara", "AutoRO", "roFrugal"]

# 2. Cautari pe TOT internetul romanesc STRICT dupa oameni care CAUTA / CUMPARA / AU NEVOIE
CLIENT_QUERIES = [
    '"caut instalator" OR "am nevoie de un instalator" OR "recomandati un instalator" Romania',
    '"caut electrician" OR "am nevoie de un electrician" OR "recomandati un electrician" Romania',
    '"caut mecanic" OR "recomandati un service auto" OR "caut tinichigiu" Romania',
    '"caut echipa renovari" OR "caut zugrav" OR "caut mester" Romania',
    '"caut firma curatenie" OR "caut sa montez" OR "caut centrala termica" Romania',
    '"caut manichiura" OR "recomandati salon" OR "caut frizer" Iasi OR Bucuresti OR Cluj',
    '"caut apartament de inchiriat" OR "caut garsoniera de inchiriat" proprietar Romania',
    '"caut chirie" camera OR garsoniera OR apartament Iasi OR Bucuresti OR Cluj',
    '"cumpar urgent" OR "caut sa cumpar" telefon OR laptop OR masina Romania',
    '"caut piesa auto" OR "caut dezmembrari" OR "caut anvelope" Romania',
    'site:olx.ro "caut" OR "cumpar" OR "am nevoie"',
    'site:publi24.ro "cumpar" OR "caut sa inchiriez" OR "am nevoie"',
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
    if "reddit.com" in u: return "REDDIT"
    return "WEB"

def clean_phone(text):
    m = re.findall(r"(?:\+4|004)?(07\d{2}[\s.\-/]?\d{3}[\s.\-/]?\d{3})", text or "")
    for raw in m:
        digits = re.sub(r"\D", "", raw)
        if len(digits) == 10 and digits.startswith("07") and digits != "0700000000":
            return digits
    return ""

def fallback_clients(unique):
    out = list()
    buy_words = ["caut ", "recomandati", "recomandați", "am nevoie", "cautam", "căutăm", "cumpar", "cumpăr", "unde gasesc", "unde găsesc", "stie cineva", "știe cineva"]
    sell_words = ["ofer servicii", "executam", "executăm", "preturi mici", "prețuri mici", "vindem", "inchiriez apartament", "închiriez apartament"]
    for i, x in enumerate(unique):
        low = x["text"].lower()
        if any(s in low for s in sell_words):
            continue
        if not any(b in low for b in buy_words):
            continue
        city = "Iași"
        for c in ["București", "Bucuresti", "Cluj", "Timișoara", "Timisoara", "Brașov", "Brasov", "Constanța", "Constanta", "Galați", "Suceava", "Bacău", "Oradea", "Sibiu", "Craiova", "Ploiești"]:
            if c.lower() in low:
                city = c
                break
        domain = "Servicii"
        cat = "Cerere Servicii"
        if any(w in low for w in ["apartament", "garsonier", "chirie", "camera"]):
            domain, cat = "Chirii", "Caut Chirie"
        elif any(w in low for w in ["auto", "mecanic", "masina", "mașină", "piesa", "anvelope", "tractar"]):
            domain, cat = "Auto", "Auto & Piese"
        elif any(w in low for w in ["manichiur", "frizer", "coafor", "cosmetic", "salon"]):
            domain, cat = "Beauty", "Beauty & Îngrijire"
        elif any(w in low for w in ["cumpar", "cumpăr", "telefon", "laptop", "mobila", "mobilă"]):
            domain, cat = "Shop", "Cumpăr Produse"

        out.append({
            "idx": i,
            "kind": "CLIENT",
            "domain": domain,
            "cat": cat,
            "city": city,
            "name": "Client",
            "phone": x["phone"],
            "desc": x["text"][:220],
            "budget": 0
        })
    return out

def ask_gemini_clients(text_batch, unique):
    if not GEMINI_KEY:
        return fallback_clients(unique)
    url = f"https://{G_HOST}/v1/models/gemini-2.5-flash:generateContent?key={GEMINI_KEY}"
    prompt = (
        "Ești un filtru strict de CERERI DE CUMPĂRARE din România. Analizează lista de mai jos și extrage DOAR postările în care o persoană CAUTĂ să cumpere un produs, să închirieze ceva sau să angajeze un serviciu/meșter.\n"
        "Ignoră complet reclamele, firmele sau oamenii care vând/oferă ceva!\n"
        "Returnează STRICT un JSON array valid (fără ```json):\n"
        '[{"idx":0,"kind":"CLIENT","domain":"Servicii|Beauty|Auto|Shop|Chirii","cat":"subcategorie","city":"Orașul din RO (default Iași)","name":"Client","phone":"07xxxxxxxx daca apare","desc":"ce cauta clientul (max 200 caractere)","budget":0}]\n\n'
        + text_batch
    )
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            res = json.loads(r.read().decode("utf-8"))
            raw = res.get("candidates").pop(0).get("content").get("parts").pop(0).get("text").strip()
            raw = re.sub(r"^```json|```$", "", raw, flags=re.M).strip()
            return json.loads(raw)
    except Exception as e:
        print("Gemini fallback activat:", e)
        return fallback_clients(unique)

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
            print("Client salvat:", r.read().decode())
    except Exception as e:
        print("SB err:", e)

def run():
    items = list()

    # 1. Reddit Romania Live (postari noi din ultimele ore)
    for sub in REDDIT_SUBS:
        try:
            r_url = f"https://{REDDIT_HOST}/r/{sub}/new.json?limit=15"
            data = json.loads(fetch_text(r_url, timeout=12))
            for post in data.get("data", {}).get("children", list()):
                p = post.get("data", {})
                title = p.get("title", "")
                selftext = p.get("selftext", "")[:250]
                link = f"https://{REDDIT_HOST}" + p.get("permalink", "")
                full_txt = f"[{sub}] {title} - {selftext}".strip()
                items.append({"src": "REDDIT", "url": link, "text": full_txt, "phone": clean_phone(full_txt)})
        except Exception as e:
            print("Reddit err:", sub, e)
        time.sleep(0.5)

    # 2. Cautari globale pe tot web-ul romanesc
    for q in CLIENT_QUERIES:
        try:
            rss_url = f"https://{BING_HOST}/search?format=rss&q=" + urllib.parse.quote(q)
            xml_data = fetch_text(rss_url, timeout=15)
            root = ET.fromstring(xml_data)
            for item in root.findall(".//item")[:7]:
                title = (item.findtext("title") or "").strip()
                desc = (item.findtext("description") or "").strip()
                real_link = decode_bing_url((item.findtext("link") or "").strip())
                full_txt = f"{title} - {desc}"
                items.append({"src": detect_source(real_link), "url": real_link, "text": full_txt, "phone": clean_phone(full_txt)})
        except Exception as e:
            print("RSS err:", e)
        time.sleep(0.4)

    seen = set()
    unique = [x for x in items if x["url"] and not (x["url"] in seen or seen.add(x["url"]))][:60]
    print(f"Total postari analizate: {len(unique)}")
    if not unique:
        return

    batch_txt = "\n".join([f"[{i}] ({x['src']} | tel:{x['phone']}) {x['text']}" for i, x in enumerate(unique)])
    clients = ask_gemini_clients(batch_txt, unique)
    print(f"Cereri reale de clienti gasite: {len(clients)}")

    for res in clients:
        idx = res.get("idx")
        if idx is None or idx >= len(unique):
            continue
        orig = unique[idx]
        if not res.get("phone") and orig["phone"]:
            res["phone"] = orig["phone"]
        send_client_lead(res, orig["url"], orig["src"])

if __name__ == "__main__":
    run()
