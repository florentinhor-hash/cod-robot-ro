import os, re, json, time, random, urllib.request, urllib.parse
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup

SB_HOST = ".".join(["rjendrxurakluchkkyci", "supabase", "co"])
SB_URL = f"https://{SB_HOST}/rest/v1/rpc/ingest_robot_data"
SB_SEEN_URL = f"https://{SB_HOST}/rest/v1/rpc/get_robot_seen_urls"
SB_KEY = "sb_publishable_HmanUxarB2KyqGgv44yz0w_La1luB3G"
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GROQ_KEY = os.environ.get("GROQ_API_KEY", "").strip()

G_HOST = ".".join(["generativelanguage", "googleapis", "com"])
GQ_HOST = ".".join(["api", "groq", "com"])
GN_HOST = ".".join(["news", "google", "com"])

S_FB = ".".join(["facebook", "com"])
S_RD = ".".join(["reddit", "com"])
S_GUM = ".".join(["gumtree", "com"])
S_MN = ".".join(["mumsnet", "com"])
S_DIY = ".".join(["diynot", "com"])
S_ND = ".".join(["nextdoor", "co", "uk"])

DIRECT_PAGES_UK = [
    ("GUMTREE_UK", f"https://www.{S_GUM}/search?search_category=all&search_location=london&q=wanted+plumber"),
    ("GUMTREE_UK", f"https://www.{S_GUM}/search?search_category=all&search_location=london&q=wanted+blocked+drain"),
    ("GUMTREE_UK", f"https://www.{S_GUM}/search?search_category=all&search_location=london&q=wanted+builder"),
    ("GUMTREE_UK", f"https://www.{S_GUM}/search?search_category=all&search_location=london&q=wanted+handyman"),
    ("GUMTREE_UK", f"https://www.{S_GUM}/search?search_category=all&search_location=london&q=wanted+painter+decorator"),
    ("GUMTREE_UK", f"https://www.{S_GUM}/search?search_category=all&search_location=london&q=wanted+plasterer+tiler"),
]

GNEWS_QUERIES_UK = [
    ("FB_UK", f"site:{S_FB} London looking for plumber OR gas engineer when:3d"),
    ("FB_UK", f"site:{S_FB} London recommend plumber OR boiler repair when:3d"),
    ("FB_UK", f"site:{S_FB} London blocked drain OR blocked sink OR blocked toilet when:3d"),
    ("FB_UK", f"site:{S_FB} London looking for handyman OR builder when:3d"),
    ("FB_UK", f"site:{S_FB} London looking for painter OR decorator OR plasterer when:3d"),
    ("FB_UK", f"site:{S_FB} London looking for tiler OR bathroom fitter when:3d"),
    ("REDDIT_UK", f"site:{S_RD} London plumber OR boiler OR leak when:3d"),
    ("REDDIT_UK", f"site:{S_RD} London blocked drain OR drainage when:3d"),
    ("REDDIT_UK", f"site:{S_RD} London handyman OR builder OR decorator OR plasterer when:3d"),
    ("REDDIT_UK", f"site:{S_RD} DIYUK London plumber OR builder OR tiler when:3d"),
    ("FORUM_UK", f"site:{S_MN} London recommend plumber OR builder OR handyman when:3d"),
    ("FORUM_UK", f"site:{S_DIY} London plumber OR blocked drain OR boiler when:3d"),
    ("NEXTDOOR_UK", f"site:{S_ND} London plumber OR handyman OR blocked drain when:3d"),
]

BLACKLIST_UK = [
    "hiring", "vacancy", "vacancies", "job alert", "apply now", "salary", "full time", "part time",
    "cscs", "cv ", "recruitment", "apprentice", "subcontractor", "labourer", "multiskilled",
    "caut echipa", "muncitori", "angajam", "permis", "rigips", "zugraveli",
    "bbc news", "guardian", "telegraph", "daily mail", "evening standard", "metro.co.uk",
    "football", "premier league", "horoscope", "weather", "free voucher", "giveaway"
]
import os, re, json, time, random, urllib.request, urllib.parse
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup

SB_HOST = ".".join(["rjendrxurakluchkkyci", "supabase", "co"])
SB_URL = f"https://{SB_HOST}/rest/v1/rpc/ingest_robot_data"
SB_SEEN_URL = f"https://{SB_HOST}/rest/v1/rpc/get_robot_seen_urls"
SB_KEY = "sb_publishable_HmanUxarB2KyqGgv44yz0w_La1luB3G"
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GROQ_KEY = os.environ.get("GROQ_API_KEY", "").strip()

G_HOST = ".".join(["generativelanguage", "googleapis", "com"])
GQ_HOST = ".".join(["api", "groq", "com"])
GN_HOST = ".".join(["news", "google", "com"])

S_FB = ".".join(["facebook", "com"])
S_RD = ".".join(["reddit", "com"])
S_GUM = ".".join(["gumtree", "com"])
S_MN = ".".join(["mumsnet", "com"])
S_DIY = ".".join(["diynot", "com"])
S_ND = ".".join(["nextdoor", "co", "uk"])

DIRECT_PAGES_UK = [
    ("GUMTREE_UK", f"https://www.{S_GUM}/search?search_category=all&search_location=london&q=wanted+plumber"),
    ("GUMTREE_UK", f"https://www.{S_GUM}/search?search_category=all&search_location=london&q=wanted+blocked+drain"),
    ("GUMTREE_UK", f"https://www.{S_GUM}/search?search_category=all&search_location=london&q=wanted+builder"),
    ("GUMTREE_UK", f"https://www.{S_GUM}/search?search_category=all&search_location=london&q=wanted+handyman"),
    ("GUMTREE_UK", f"https://www.{S_GUM}/search?search_category=all&search_location=london&q=wanted+painter+decorator"),
    ("GUMTREE_UK", f"https://www.{S_GUM}/search?search_category=all&search_location=london&q=wanted+plasterer+tiler"),
]

GNEWS_QUERIES_UK = [
    ("FB_UK", f"site:{S_FB} London looking for plumber OR gas engineer when:3d"),
    ("FB_UK", f"site:{S_FB} London recommend plumber OR boiler repair when:3d"),
    ("FB_UK", f"site:{S_FB} London blocked drain OR blocked sink OR blocked toilet when:3d"),
    ("FB_UK", f"site:{S_FB} London looking for handyman OR builder when:3d"),
    ("FB_UK", f"site:{S_FB} London looking for painter OR decorator OR plasterer when:3d"),
    ("FB_UK", f"site:{S_FB} London looking for tiler OR bathroom fitter when:3d"),
    ("REDDIT_UK", f"site:{S_RD} London plumber OR boiler OR leak when:3d"),
    ("REDDIT_UK", f"site:{S_RD} London blocked drain OR drainage when:3d"),
    ("REDDIT_UK", f"site:{S_RD} London handyman OR builder OR decorator OR plasterer when:3d"),
    ("REDDIT_UK", f"site:{S_RD} DIYUK London plumber OR builder OR tiler when:3d"),
    ("FORUM_UK", f"site:{S_MN} London recommend plumber OR builder OR handyman when:3d"),
    ("FORUM_UK", f"site:{S_DIY} London plumber OR blocked drain OR boiler when:3d"),
    ("NEXTDOOR_UK", f"site:{S_ND} London plumber OR handyman OR blocked drain when:3d"),
]

BLACKLIST_UK = [
    "hiring", "vacancy", "vacancies", "job alert", "apply now", "salary", "full time", "part time",
    "cscs", "cv ", "recruitment", "apprentice", "subcontractor", "labourer", "multiskilled",
    "caut echipa", "muncitori", "angajam", "permis", "rigips", "zugraveli",
    "bbc news", "guardian", "telegraph", "daily mail", "evening standard", "metro.co.uk",
    "football", "premier league", "horoscope", "weather", "free voucher", "giveaway"
]
