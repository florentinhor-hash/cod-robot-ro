import os, re, json, time, urllib.request, urllib.parse
import xml.etree.ElementTree as ET

SB_HOST = ".".join(["rjendrxurakluchkkyci", "supabase", "co"])
SB_URL = f"https://{SB_HOST}/rest/v1/rpc/ingest_robot_data"
SB_KEY = "sb_publishable_HmanUxarB2KyqGgv44yz0w_La1luB3G"
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

G_HOST = ".".join(["generativelanguage", "googleapis", "com"])
GNEWS_HOST = ".".join(["news", "google", "com"])
PULLPUSH_HOST = ".".join(["api", "pullpush", "io"])
ANUNTUL_HOST = ".".join(["www", "anuntul", "ro"])
LAJUMATE_HOST = ".".join(["lajumate", "ro"])

REDDIT_SUBS = ["Romania", "iasi", "bucuresti", "cluj", "timisoara", "AutoRO"]

GNEWS_QUERIES = [
    '"caut instalator" OR "caut electrician"',
    '"caut mecanic" OR "recomandati service auto"',
    '"caut echipa renovari" OR "caut zugrav" OR "caut mester"',
    '"caut apartament de inchiriat" OR "caut garsoniera"',
    '"caut manichiura" OR "recomandati salon" OR "caut frizer"',
    '"cumpar urgent" OR "caut sa cumpar" Romania',
    'site:facebook.com "caut instalator" OR "caut electrician"',
    'site:facebook.com "caut apartament" OR "caut mecanic"',
]

DIRECT_BUY_PAGES = [
    ("ANUNTUL", f"https://{ANUNTUL_HOST}/anunturi-cumparari/"),
    ("ANUNTUL", f"https://{ANUNTUL_HOST}/anunturi-prestari-servicii/toate/judetul-iasi/iasi"),
    ("LAJUMATE", f"https://{LAJUMATE_HOST}/anunturi/servicii/in/iasi"),
]

def fetch_text(url, timeout=15):
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36",
        "Accept": "*/*"
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="ignore")

def clean_phone(text):
    m = re.findall(r"(?:\+4|004)?(07\d{2}[\s.\-/]?\d{3}[\s.\-/]?\d{3})", text or "")
    for raw in m:
        digits = re.sub(r"\D", "", raw)
        if len(digits) == 10 and digits.startswith("07") and digits != "0700000000":
            return digits
    return ""

def fallback_clients(unique):
    out = list()
    buy_words = ["caut", "recomand", "nevoie", "cumpar", "cumpăr", "gasesc", "găsesc", "stie cineva", "știe cineva", "unde ", "cat costa", "cât costă", "chirie", "inchiriat", "închiriat"]
    for i, x in enumerate(unique):
        low = x["text"].lower()
        if not any(b in low for b in buy_words):
            continue
        city = "Iași"
        for c in ["București", "Bucuresti", "Cluj", "Timișoara", "Timisoara", "Brașov", "Brasov", "Constanța", "Constanta", "Galați", "Suceava", "Bacău", "Oradea", "Sibiu", "Craiova", "Ploiești"]:
            if c.lower() in low:
                city = c
                break
        domain = "Servicii"
        cat = "Cerere Servicii"
        if any(w in low for w in ["apartament", "garsonier", "chirie", "camera", "imobiliar"]):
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
        "Ești un filtru de CERERI DE CUMPĂRARE / SERVICII din România. Extrage postările în care cineva CAUTĂ un meșter, un serviciu, o chirie, o recomandare sau vrea să cumpere ceva.\n"
        "Ignoră știrile politice sau reclamele firmelor!\n"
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

    # 1. PullPush API (Reddit Romania fara blocaj 403)
    for sub in REDDIT_SUBS:
        try:
            api_url = f"https://{PULLPUSH_HOST}/reddit/search/submission/?subreddit={sub}&size=15&sort=desc"
            data = json.loads(fetch_text(api_url, timeout=15))
            for p in data.get("data", list()):
                title = p.get("title", "")
                selftext = (p.get("selftext") or "")[:250]
                link = p.get("full_link") or ("https://reddit.com" + p.get("permalink", ""))
                full_txt = f"[{sub}] {title} - {selftext}".strip()
                items.append({"src": "REDDIT", "url": link, "text": full_txt, "phone": clean_phone(full_txt)})
        except Exception as e:
            print("PullPush err:", sub, e)
        time.sleep(0.3)

    # 2. Google News Romania RSS (nu blocheaza niciodata)
    for q in GNEWS_QUERIES:
        try:
            rss_url = f"https://{GNEWS_HOST}/rss/search?q={urllib.parse.quote(q)}&hl=ro&gl=RO&ceid=RO:ro"
            xml_data = fetch_text(rss_url, timeout=15)
            root = ET.fromstring(xml_data)
            for item in root.findall(".//item")[:6]:
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                src = "FB" if "facebook.com" in link else "WEB"
                items.append({"src": src, "url": link, "text": title, "phone": clean_phone(title)})
        except Exception as e:
            print("GNews err:", e)
        time.sleep(0.3)

    # 3. Pagini directe de cumparari / cereri din Romania
    for src, page_url in DIRECT_BUY_PAGES:
        try:
            html = fetch_text(page_url, timeout=15)
            clean_txt = " ".join(re.sub(r"<[^>]+>", " ", html).split())
            for m in re.finditer(r"(?:\+4|004)?(07\d{2}[\s.\-/]?\d{3}[\s.\-/]?\d{3})", clean_txt):
                ph = clean_phone(m.group(0))
                if not ph:
                    continue
                snippet = clean_txt[max(0, m.start() - 160):min(len(clean_txt), m.end() + 160)]
                items.append({"src": src, "url": f"{page_url}#{ph}", "text": snippet, "phone": ph})
        except Exception as e:
            print("Direct err:", src, e)
        time.sleep(0.3)

    seen = set()
    unique = [x for x in items if x["url"] and not (x["url"] in seen or seen.add(x["url"]))][:65]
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
