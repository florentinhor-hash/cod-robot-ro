import os, re, json, time, urllib.request, urllib.parse
from bs4 import BeautifulSoup

SB_HOST = ".".join(["rjendrxurakluchkkyci", "supabase", "co"])
SB_URL = f"https://{SB_HOST}/rest/v1/rpc/ingest_robot_data"
SB_KEY = "sb_publishable_HmanUxarB2KyqGgv44yz0w_La1luB3G"
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")

OLX_API = "https://" + ".".join(["www", "olx", "ro"]) + "/api/v1/offers/"

OLX_CATS = [
    ("Servicii", 619),
    ("Auto", 5),
    ("Chirii", 3),
]

WEB_QUERIES = [
    '"07" "instalator" OR "desfundare" Iasi OR Bucuresti OR Cluj OR Timisoara',
    '"07" "electrician" OR "centrale termice" Iasi OR Bucuresti OR Brasov',
    '"07" "deblocari usi" OR "tractari auto" Iasi OR Bucuresti OR Constanta',
    '"07" "service auto" OR "mecanic" Iasi OR Bucuresti OR Cluj',
    '"07" "manichiura" OR "frizerie" OR "cosmetica" Iasi OR Bucuresti',
    'site:facebook.com "caut instalator" OR "caut electrician" OR "caut mecanic"',
    'site:facebook.com "caut apartament" OR "caut garsoniera" inchiriat Iasi OR Bucuresti',
    'site:publi24.ro/anunturi/servicii "07"',
]

def fetch_url(url, as_json=False):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125.0.0.0 Safari/537.36",
        "Accept": "application/json" if as_json else "text/html,application/xhtml+xml",
        "Accept-Language": "ro-RO,ro;q=0.9"
    }
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as r:
        raw = r.read().decode("utf-8", errors="ignore")
        return json.loads(raw) if as_json else raw

def clean_phone(text):
    m = re.findall(r"(?:\+4|004)?(07\d{2}[\s.\-/]?\d{3}[\s.\-/]?\d{3})", text or "")
    if not m:
        return ""
    digits = re.sub(r"\D", "", m[0])
    return digits if len(digits) == 10 and digits.startswith("07") else ""

def ask_gemini(text_batch):
    if not GEMINI_KEY:
        print("EROARE: Lipseste GEMINI_API_KEY")
        return []
    g_host = ".".join(["generativelanguage", "googleapis", "com"])
    url = f"https://{g_host}/v1beta/models/gemini-2.0-flash:generateContent?key={GEMINI_KEY}"
    prompt = (
        "Analizează această listă de anunțuri/postări din România. Returnează STRICT un JSON array valid (fără ```json):\n"
        '[{"idx":0,"kind":"CLIENT"|"PRO"|"SKIP","domain":"Servicii|Beauty|Auto|Shop|Chirii","cat":"subcategorie","city":"Orașul (default Iași)","name":"nume firma/om","phone":"07xxxxxxxx daca apare","desc":"rezumat scurt","budget":0}]\n'
        "Reguli:\n"
        "- kind='CLIENT' dacă autorul CAUTĂ un serviciu/produs/chirie.\n"
        "- kind='PRO' dacă autorul OFERĂ servicii/lucrări/meserie (instalator, electrician, auto, salon etc.).\n"
        "- Extrage numărul de telefon 07xxxxxxxx din text dacă există!\n\n"
        + text_batch
    )
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=35) as r:
            res = json.loads(r.read().decode("utf-8"))
            raw = res["candidates"][0]["content"]["parts"][0]["text"].strip()
            raw = re.sub(r"^```json|```$", "", raw, flags=re.M).strip()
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

def run():
    items = []

    for dom, cat_id in OLX_CATS:
        try:
            data = fetch_url(f"{OLX_API}?offset=0&limit=25&category_id={cat_id}&sort_by=created_at:desc", as_json=True)
            for off in data.get("data", []):
                title = off.get("title", "")
                desc = BeautifulSoup(off.get("description", ""), "html.parser").get_text(" ", strip=True)
                city = (off.get("location", {}).get("city", {}) or {}).get("name", "Iași")
                user_name = (off.get("user", {}) or {}).get("name", "")
                link = off.get("url", "")
                full_txt = f"{title} | {desc[:250]} | Oraș: {city} | Contact: {user_name}"
                ph = clean_phone(full_txt)
                items.append({"src": "OLX", "dom": dom, "url": link, "text": full_txt, "phone": ph})
        except Exception as e:
            print("OLX API err:", dom, e)
        time.sleep(1)

    d_host = ".".join(["html", "duckduckgo", "com"])
    for q in WEB_QUERIES:
        try:
            g_url = f"https://{d_host}/html/?q=" + urllib.parse.quote(q)
            html = fetch_url(g_url)
            soup = BeautifulSoup(html, "html.parser")
            for res in soup.select(".result")[:10]:
                a = res.select_one(".result__a")
                snip = res.select_one(".result__snippet")
                if a and snip:
                    txt = a.get_text(" ", strip=True) + " - " + snip.get_text(" ", strip=True)
                    ph = clean_phone(txt)
                    items.append({"src": "WEB", "dom": "Servicii", "url": a["href"], "text": txt, "phone": ph})
        except Exception as e:
            print("Web err:", e)
        time.sleep(1)

    seen = set()
    unique = [x for x in items if x["url"] and not (x["url"] in seen or seen.add(x["url"]))][:55]
    print(f"Total colectate: {len(unique)} | Cu telefon direct: {sum(1 for x in unique if x['phone'])}")
    if not unique:
        return

    batch_txt = "\n".join([f"[{i}] ({x['src']} | {x['dom']} | tel:{x['phone']}) {x['text']}" for i, x in enumerate(unique)])
    analyzed = ask_gemini(batch_txt)
    print(f"Gemini a clasificat: {len(analyzed)} elemente")

    for res in analyzed:
        idx = res.get("idx")
        if idx is None or idx >= len(unique) or res.get("kind") == "SKIP":
            continue
        orig = unique[idx]
        if not res.get("phone") and orig["phone"]:
            res["phone"] = orig["phone"]
        send_to_supabase(res, orig["url"], orig["src"])

if __name__ == "__main__":
    run()
