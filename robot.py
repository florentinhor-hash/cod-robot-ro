import os, re, json, time, urllib.request, urllib.parse
import xml.etree.ElementTree as ET

SB_HOST = ".".join(["rjendrxurakluchkkyci", "supabase", "co"])
SB_URL = f"https://{SB_HOST}/rest/v1/rpc/ingest_robot_data"
SB_KEY = "sb_publishable_HmanUxarB2KyqGgv44yz0w_La1luB3G"
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")

BING_HOST = ".".join(["www", "bing", "com"])

RSS_FEEDS = [
    f"https://{BING_HOST}/search?format=rss&q=" + urllib.parse.quote('site:publi24.ro/anunturi/servicii "074" OR "075" OR "072"'),
    f"https://{BING_HOST}/search?format=rss&q=" + urllib.parse.quote('site:lajumate.ro "074" OR "075" OR "072" instalator OR electrician'),
    f"https://{BING_HOST}/search?format=rss&q=" + urllib.parse.quote('site:anuntul.ro "072" OR "073" OR "074" instalator OR electrician OR auto'),
    f"https://{BING_HOST}/search?format=rss&q=" + urllib.parse.quote('"074" OR "075" instalator desfundare Iasi OR Bucuresti OR Cluj'),
    f"https://{BING_HOST}/search?format=rss&q=" + urllib.parse.quote('"074" OR "072" electrician centrale termice Iasi OR Bucuresti'),
    f"https://{BING_HOST}/search?format=rss&q=" + urllib.parse.quote('"074" OR "075" service auto tractari Iasi OR Bucuresti OR Brasov'),
    f"https://{BING_HOST}/search?format=rss&q=" + urllib.parse.quote('"074" OR "075" manichiura frizerie cosmetica Iasi OR Bucuresti'),
    f"https://{BING_HOST}/search?format=rss&q=" + urllib.parse.quote('site:facebook.com "caut instalator" OR "caut electrician"'),
    f"https://{BING_HOST}/search?format=rss&q=" + urllib.parse.quote('site:facebook.com "caut mecanic" OR "caut apartament de inchiriat"'),
    f"https://{BING_HOST}/search?format=rss&q=" + urllib.parse.quote('site:facebook.com "recomandati un instalator" OR "recomandati un electrician"'),
]

def fetch_text(url):
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36"
    })
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", errors="ignore")

def clean_phone(text):
    m = re.findall(r"(?:\+4|004)?(07\d{2}[\s.\-/]?\d{3}[\s.\-/]?\d{3})", text or "")
    if not m:
        return ""
    digits = re.sub(r"\D", "", m.pop(0))
    return digits if len(digits) == 10 and digits.startswith("07") else ""

def ask_gemini(text_batch):
    if not GEMINI_KEY:
        print("EROARE: Lipseste GEMINI_API_KEY!")
        return list()
    g_host = ".".join(["generativelanguage", "googleapis", "com"])
    url = f"https://{g_host}/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_KEY}"
    prompt = (
        "Analizează această listă de anunțuri/postări din România. Returnează STRICT un JSON array valid (fără ```json):\n"
        '[{"idx":0,"kind":"CLIENT"|"PRO"|"SKIP","domain":"Servicii|Beauty|Auto|Shop|Chirii","cat":"subcategorie","city":"Orașul (default Iași)","name":"nume firma/om","phone":"07xxxxxxxx daca apare","desc":"rezumat scurt","budget":0}]\n'
        "Reguli:\n"
        "- kind='CLIENT' dacă autorul CAUTĂ să angajeze/cumpere/închirieze ceva.\n"
        "- kind='PRO' dacă autorul OFERĂ servicii/lucrări/meserie (instalator, electrician, auto, salon etc.).\n"
        "- Extrage numărul de telefon 07xxxxxxxx din text dacă există!\n\n"
        + text_batch
    )
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=35) as r:
            res = json.loads(r.read().decode("utf-8"))
            raw = res.get("candidates").pop(0).get("content").get("parts").pop(0).get("text").strip()
            raw = re.sub(r"^```json|```$", "", raw, flags=re.M).strip()
            return json.loads(raw)
    except Exception as e:
        print("Gemini err:", e)
        return list()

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
    items = list()
    for feed_url in RSS_FEEDS:
        try:
            xml_data = fetch_text(feed_url)
            root = ET.fromstring(xml_data)
            for item in root.findall(".//item")[:10]:
                title = (item.findtext("title") or "").strip()
                desc = (item.findtext("description") or "").strip()
                link = (item.findtext("link") or "").strip()
                full_txt = f"{title} - {desc}"
                ph = clean_phone(full_txt)
                src = "FB" if "facebook.com" in link else ("OLX" if "olx.ro" in link else "WEB")
                items.append({"src": src, "url": link, "text": full_txt, "phone": ph})
        except Exception as e:
            print("RSS err:", e)
        time.sleep(1)

    seen = set()
    unique = [x for x in items if x["url"] and not (x["url"] in seen or seen.add(x["url"]))][:50]
    print(f"Total gasite din RSS: {len(unique)} | Cu telefon direct: {sum(1 for x in unique if x['phone'])}")
    if not unique:
        return

    batch_txt = "\n".join([f"[{i}] ({x['src']} | tel:{x['phone']}) {x['text']}" for i, x in enumerate(unique)])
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
