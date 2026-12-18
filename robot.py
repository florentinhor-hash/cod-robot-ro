import os, re, json, time, urllib.request, urllib.parse
from bs4 import BeautifulSoup

SB_HOST = ".".join(["rjendrxurakluchkkyci", "supabase", "co"])
SB_URL = f"https://{SB_HOST}/rest/v1/rpc/ingest_robot_data"
SB_KEY = "sb_publishable_HmanUxarB2KyqGgv44yz0w_La1luB3G"
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")

OLX_HOST = ".".join(["www", "olx", "ro"])
P24_HOST = ".".join(["www", "publi24", "ro"])

SOURCES = [
    ("OLX", "Servicii", f"https://{OLX_HOST}/servicii-afaceri-colaborari/meseriasi-constructori/"),
    ("OLX", "Auto", f"https://{OLX_HOST}/servicii-afaceri-colaborari/servicii-auto-transporturi/"),
    ("OLX", "Beauty", f"https://{OLX_HOST}/servicii-afaceri-colaborari/cosmetica-frizerie/"),
    ("OLX", "Chirii", f"https://{OLX_HOST}/imobiliare/apartamente-garsoniere-de-inchiriat/"),
    ("PUBLI24", "Servicii", f"https://{P24_HOST}/anunturi/servicii/meseriasi-constructori/"),
    ("PUBLI24", "Auto", f"https://{P24_HOST}/anunturi/servicii/service-auto-tractari/"),
]

SEARCH_QUERIES = [
    'site:facebook.com "caut instalator" OR "caut electrician" Romania',
    'site:facebook.com "caut mecanic" OR "recomandati instalator" Romania',
    'site:facebook.com "caut apartament de inchiriat" Iasi OR Bucuresti OR Cluj',
    'site:facebook.com "caut manichiura" OR "caut frizer" Iasi OR Bucuresti',
]

def fetch_html(url):
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36",
        "Accept-Language": "ro-RO,ro;q=0.9"
    })
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", errors="ignore")

def ask_gemini(text_batch):
    if not GEMINI_KEY:
        print("Lipseste GEMINI_API_KEY")
        return []
    g_host = ".".join(["generativelanguage", "googleapis", "com"])
    url = f"https://{g_host}/v1beta/models/gemini-2.0-flash:generateContent?key={GEMINI_KEY}"
    prompt = (
        "Analizează această listă de anunțuri/postări din România. Pentru fiecare element returnează un obiect JSON într-un array:\n"
        '{"idx":0,"kind":"CLIENT" sau "PRO" sau "SKIP","domain":"Servicii|Beauty|Auto|Shop|Chirii","cat":"subcategorie scurta","city":"Orașul din RO (default Iași)","name":"nume firma/persoana","phone":"07xxxxxxxx daca apare in text altfel gol","desc":"rezumat max 180 caractere","budget":0}\n'
        "Reguli: kind='CLIENT' DOAR dacă autorul CAUTĂ să angajeze/cumpere/închirieze ceva. kind='PRO' dacă autorul OFERĂ servicii/lucrări. Returnează STRICT JSON array valid, fără markdown.\n\n"
        + text_batch
    )
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            res = json.loads(r.read().decode("utf-8"))
            raw = res["candidates"][0]["content"]["parts"][0]["text"]
            raw = re.sub(r"^```json|```$", "", raw.strip(), flags=re.M).strip()
            return json.loads(raw)
    except Exception as e:
        print("Gemini err:", e)
        return []

def send_to_supabase(item, link, source):
    payload = json.dumps({
        "p_secret": "COD_ROBOT_2026_SECRET",
        "p_kind": item.get("kind", "CLIENT"),
        "p_domain": item.get("domain", "Servicii"),
        "p_cat": item.get("cat", "General"),
        "p_city": item.get("city", "Iași"),
        "p_name": item.get("name", ""),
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

def scrape_listings():
    items = []
    for src, dom, url in SOURCES:
        try:
            html = fetch_html(url)
            soup = BeautifulSoup(html, "html.parser")
            for a in soup.find_all("a", href=True):
                href = a["href"]
                txt = " ".join(a.get_text(" ", strip=True).split())
                if len(txt) < 25 or len(txt) > 350:
                    continue
                if "/d/oferta/" in href or "/anunt/" in href:
                    full_url = href if href.startswith("http") else (f"https://{OLX_HOST}{href}" if src == "OLX" else f"https://{P24_HOST}{href}")
                    phones = re.findall(r"07\d{2}[\s.-]?\d{3}[\s.-]?\d{3}", txt)
                    items.append({"src": src, "dom": dom, "url": full_url.split("#")[0], "text": txt, "phone": phones[0] if phones else ""})
        except Exception as e:
            print("Scrape err:", src, e)
        time.sleep(1)

    d_host = ".".join(["html", "duckduckgo", "com"])
    for q in SEARCH_QUERIES:
        try:
            g_url = f"https://{d_host}/html/?q=" + urllib.parse.quote(q)
            html = fetch_html(g_url)
            soup = BeautifulSoup(html, "html.parser")
            for res in soup.select(".result")[:8]:
                a = res.select_one(".result__a")
                snip = res.select_one(".result__snippet")
                if a and snip:
                    txt = a.get_text(" ", strip=True) + " - " + snip.get_text(" ", strip=True)
                    phones = re.findall(r"07\d{2}[\s.-]?\d{3}[\s.-]?\d{3}", txt)
                    items.append({"src": "FB", "dom": "Servicii", "url": a["href"], "text": txt, "phone": phones[0] if phones else ""})
        except Exception as e:
            print("Search err:", e)
        time.sleep(1)

    seen = set()
    unique = [x for x in items if not (x["url"] in seen or seen.add(x["url"]))][:45]
    print("Total gasite:", len(unique))
    if not unique:
        return

    batch_txt = "\n".join([f"[{i}] ({x['src']} | {x['dom']}) {x['text']}" for i, x in enumerate(unique)])
    analyzed = ask_gemini(batch_txt)
    for res in analyzed:
        idx = res.get("idx")
        if idx is None or idx >= len(unique) or res.get("kind") == "SKIP":
            continue
        orig = unique[idx]
        if not res.get("phone") and orig["phone"]:
            res["phone"] = orig["phone"]
        send_to_supabase(res, orig["url"], orig["src"])

if __name__ == "__main__":
    scrape_listings()
