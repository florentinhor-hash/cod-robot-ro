import os, re, json, time, urllib.request, urllib.parse, base64
import xml.etree.ElementTree as ET

SB_HOST = ".".join(["rjendrxurakluchkkyci", "supabase", "co"])
SB_URL = f"https://{SB_HOST}/rest/v1/rpc/ingest_robot_data"
SB_KEY = "sb_publishable_HmanUxarB2KyqGgv44yz0w_La1luB3G"
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

BING_HOST = ".".join(["www", "bing", "com"])
G_HOST = ".".join(["generativelanguage", "googleapis", "com"])
ANUNTUL_HOST = ".".join(["www", "anuntul", "ro"])
LAJUMATE_HOST = ".".join(["lajumate", "ro"])

DIRECT_PAGES = [
    ("ANUNTUL", "Servicii", f"https://{ANUNTUL_HOST}/anunturi-prestari-servicii/toate/judetul-iasi/iasi"),
    ("ANUNTUL", "Servicii", f"https://{ANUNTUL_HOST}/anunturi-prestari-servicii/"),
    ("LAJUMATE", "Servicii", f"https://{LAJUMATE_HOST}/anunturi/servicii/in/iasi"),
    ("LAJUMATE", "Servicii", f"https://{LAJUMATE_HOST}/anunturi/servicii/servicii-diverse"),
]

RSS_FEEDS = [
    f"https://{BING_HOST}/search?format=rss&q=" + urllib.parse.quote('site:anuntul.ro/anunt- "07"'),
    f"https://{BING_HOST}/search?format=rss&q=" + urllib.parse.quote('site:publi24.ro/anunturi/servicii "07"'),
    f"https://{BING_HOST}/search?format=rss&q=" + urllib.parse.quote('site:facebook.com "caut instalator" OR "caut electrician"'),
    f"https://{BING_HOST}/search?format=rss&q=" + urllib.parse.quote('site:facebook.com "caut mecanic" OR "caut apartament de inchiriat"'),
    f"https://{BING_HOST}/search?format=rss&q=" + urllib.parse.quote('site:facebook.com "recomandati un instalator" OR "caut manichiura"'),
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

def clean_phone(text):
    m = re.findall(r"(?:\+4|004)?(07\d{2}[\s.\-/]?\d{3}[\s.\-/]?\d{3})", text or "")
    for raw in m:
        digits = re.sub(r"\D", "", raw)
        if len(digits) == 10 and digits.startswith("07") and digits != "0700000000":
            return digits
    return ""

def fallback_classify(unique):
    out = list()
    for i, x in enumerate(unique):
        low = x["text"].lower()
        is_client = any(k in low for k in ["caut ", "recomandati", "recomandați", "am nevoie de", "cautam"])
        city = "Iași"
        for c in ["București", "Bucuresti", "Cluj", "Timișoara", "Timisoara", "Brașov", "Brasov", "Constanța", "Constanta", "Galați", "Suceava", "Bacău", "Oradea"]:
            if c.lower() in low:
                city = c
                break
        cat = "Instalații & Reparații"
        if "electric" in low: cat = "Electrician"
        elif "auto" in low or "mecanic" in low or "tractar" in low: cat = "Service & Mecanică"
        elif "apartament" in low or "garsonier" in low or "chirie" in low: cat = "Apartamente de Închiriat"
        elif "manichiur" in low or "frizer" in low or "coafor" in low: cat = "Beauty & Îngrijire"

        kind = "CLIENT" if is_client else ("PRO" if x["phone"] else "SKIP")
        if kind == "SKIP":
            continue
        out.append({
            "idx": i,
            "kind": kind,
            "domain": "Chirii" if "Apartamente" in cat else ("Auto" if "Auto" in cat or "Mecanic" in cat else ("Beauty" if "Beauty" in cat else "Servicii")),
            "cat": cat,
            "city": city,
            "name": f"Specialist {cat}" if kind == "PRO" else "Client",
            "phone": x["phone"],
            "desc": x["text"][:170],
            "budget": 0
        })
    return out

def ask_gemini(text_batch, unique):
    if not GEMINI_KEY:
        return fallback_classify(unique)
    url = f"https://{G_HOST}/v1/models/gemini-2.5-flash:generateContent?key={GEMINI_KEY}"
    prompt = (
        "Analizează această listă de anunțuri/postări din România. Returnează STRICT un JSON array valid (fără ```json):\n"
        '[{"idx":0,"kind":"CLIENT"|"PRO"|"SKIP","domain":"Servicii|Beauty|Auto|Shop|Chirii","cat":"subcategorie","city":"Orașul (default Iași)","name":"nume firma/om","phone":"07xxxxxxxx daca apare","desc":"rezumat scurt","budget":0}]\n'
        "Reguli:\n"
        "- kind='CLIENT' dacă autorul CAUTĂ să angajeze/cumpere/închirieze ceva.\n"
        "- kind='PRO' dacă autorul OFERĂ servicii/lucrări/meserie.\n"
        "- Păstrează numărul de telefon 07xxxxxxxx dacă apare la tel: sau în text!\n\n"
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
        return fallback_classify(unique)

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

    for src, dom, page_url in DIRECT_PAGES:
        try:
            html = fetch_text(page_url, timeout=15)
            clean_txt = re.sub(r"<[^>]+>", " ", html)
            clean_txt = " ".join(clean_txt.split())
            for m in re.finditer(r"(?:\+4|004)?(07\d{2}[\s.\-/]?\d{3}[\s.\-/]?\d{3})", clean_txt):
                ph = clean_phone(m.group(0))
                if not ph:
                    continue
                start = max(0, m.start() - 180)
                end = min(len(clean_txt), m.end() + 180)
                snippet = clean_txt[start:end]
                items.append({"src": src, "url": f"{page_url}#{ph}", "text": f"[{dom}] {snippet}", "phone": ph})
        except Exception as e:
            print("Direct err:", src, e)
        time.sleep(0.5)

    for feed_url in RSS_FEEDS:
        try:
            xml_data = fetch_text(feed_url)
            root = ET.fromstring(xml_data)
            for item in root.findall(".//item")[:8]:
                title = (item.findtext("title") or "").strip()
                desc = (item.findtext("description") or "").strip()
                real_link = decode_bing_url((item.findtext("link") or "").strip())
                full_txt = f"{title} - {desc}"
                ph = clean_phone(full_txt)
                src = "FB" if "facebook.com" in real_link else "WEB"
                items.append({"src": src, "url": real_link, "text": full_txt, "phone": ph})
        except Exception as e:
            print("RSS err:", e)
        time.sleep(0.5)

    seen = set()
    unique = [x for x in items if x["url"] and not (x["url"] in seen or seen.add(x["url"]))][:45]
    print(f"Total gasite: {len(unique)} | Cu telefon direct: {sum(1 for x in unique if x['phone'])}")
    if not unique:
        return

    batch_txt = "\n".join([f"[{i}] ({x['src']} | tel:{x['phone']}) {x['text']}" for i, x in enumerate(unique)])
    analyzed = ask_gemini(batch_txt, unique)
    print(f"Clasificate si trimise: {len(analyzed)} elemente")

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
