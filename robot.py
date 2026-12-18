import os, re, json, time, urllib.request, urllib.parse, base64
import xml.etree.ElementTree as ET

SB_HOST = ".".join(["rjendrxurakluchkkyci", "supabase", "co"])
SB_URL = f"https://{SB_HOST}/rest/v1/rpc/ingest_robot_data"
SB_KEY = "sb_publishable_HmanUxarB2KyqGgv44yz0w_La1luB3G"
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

BING_HOST = ".".join(["www", "bing", "com"])
G_HOST = ".".join(["generativelanguage", "googleapis", "com"])

DIRECT_PAGES = [
    ("ANUNTUL", "Servicii", "https://" + ".".join(["www", "anuntul", "ro"]) + "/anunturi-diverse/servicii-diverse/"),
    ("ANUNTUL", "Auto", "https://" + ".".join(["www", "anuntul", "ro"]) + "/anunturi-auto-moto/service-auto/"),
    ("ROMIMO", "Servicii", "https://" + ".".join(["www", "romimo", "ro"]) + "/anunturi/servicii/meseriasi-constructori/"),
    ("ROMIMO", "Beauty", "https://" + ".".join(["www", "romimo", "ro"]) + "/anunturi/servicii/infrumusetare/"),
    ("LAJUMATE", "Servicii", "https://" + ".".join(["lajumate", "ro"]) + "/anunturi_servicii-meseriasi.html"),
]

RSS_FEEDS = [
    f"https://{BING_HOST}/search?format=rss&q=" + urllib.parse.quote('site:facebook.com "caut instalator" OR "caut electrician"'),
    f"https://{BING_HOST}/search?format=rss&q=" + urllib.parse.quote('site:facebook.com "caut mecanic" OR "caut apartament de inchiriat"'),
    f"https://{BING_HOST}/search?format=rss&q=" + urllib.parse.quote('site:facebook.com "recomandati un instalator" OR "caut manichiura"'),
    f"https://{BING_HOST}/search?format=rss&q=" + urllib.parse.quote('"074" OR "075" OR "072" instalator OR electrician OR desfundare Iasi'),
    f"https://{BING_HOST}/search?format=rss&q=" + urllib.parse.quote('"074" OR "075" OR "072" service auto OR deblocari usi Bucuresti OR Cluj'),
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

def get_working_gemini_url():
    list_url = f"https://{G_HOST}/v1beta/models?key={GEMINI_KEY}"
    try:
        data = json.loads(fetch_text(list_url, timeout=15))
        candidates = list()
        for m in data.get("models", list()):
            name = m.get("name", "")
            methods = m.get("supportedGenerationMethods", list())
            low = name.lower()
            if "generateContent" in methods and "flash" in low and not any(bad in low for bad in ["tts", "audio", "image", "vision", "8b"]):
                candidates.append(name)
        candidates.sort(key=lambda x: ("2.5-flash" not in x, "2.0-flash" not in x, len(x)))
        if candidates:
            chosen = candidates.pop(0)
            print("Model Gemini text activ:", chosen)
            return f"https://{G_HOST}/v1beta/{chosen}:generateContent?key={GEMINI_KEY}"
    except Exception as e:
        print("ListModels err:", e)
    return f"https://{G_HOST}/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_KEY}"

def ask_gemini(text_batch):
    if not GEMINI_KEY:
        print("EROARE: Lipseste GEMINI_API_KEY!")
        return list()
    url = get_working_gemini_url()
    prompt = (
        "Analizează această listă de anunțuri/postări din România. Returnează STRICT un JSON array valid (fără ```json):\n"
        '[{"idx":0,"kind":"CLIENT"|"PRO"|"SKIP","domain":"Servicii|Beauty|Auto|Shop|Chirii","cat":"subcategorie","city":"Orașul (default Iași)","name":"nume firma/om","phone":"07xxxxxxxx daca apare","desc":"rezumat scurt","budget":0}]\n'
        "Reguli:\n"
        "- kind='CLIENT' dacă autorul CAUTĂ să angajeze/cumpere/închirieze ceva.\n"
        "- kind='PRO' dacă autorul OFERĂ servicii/lucrări/meserie (instalator, electrician, auto, salon etc.).\n"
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

    # 1. Pagini directe de anunturi cu numere de telefon in text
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

    # 2. Postari clienti de pe Facebook & cautari web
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
