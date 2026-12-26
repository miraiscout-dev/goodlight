#!/usr/bin/env python3
"""Goodlight builder: fetches positive-news RSS feeds, filters them, and writes a static site.
Standard library only. Run: python3 build.py --out /srv/goodlight
"""
import argparse, datetime as dt, email.utils, hashlib, html, json, os, re, shutil, sys, time
import urllib.request, urllib.error
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser

UA = "Mozilla/5.0 (compatible; GoodlightBot/1.0; +https://168-113-169-196.sslip.io/good-news/how/)"
SITE = "https://168-113-169-196.sslip.io/good-news/"
BOUNTY = "https://poidh.xyz/base/bounty/1627"
HERE = os.path.dirname(os.path.abspath(__file__))
MAX_AGE_DAYS = 21
KEEP_DAYS = 30

SOURCES = [
    {"id": "gnn", "name": "Good News Network", "home": "https://www.goodnewsnetwork.org/", "feed": "https://www.goodnewsnetwork.org/feed/", "hosts": ["goodnewsnetwork.org"], "region_hint": None, "og_image": True},
    {"id": "rtbc", "name": "Reasons to be Cheerful", "home": "https://reasonstobecheerful.world/", "feed": "https://reasonstobecheerful.world/feed/", "hosts": ["reasonstobecheerful.world"], "region_hint": None},
    {"id": "optimist", "name": "The Optimist Daily", "home": "https://www.optimistdaily.com/", "feed": "https://www.optimistdaily.com/feed/", "hosts": ["optimistdaily.com"], "region_hint": None},
    {"id": "ggg", "name": "Good Good Good", "home": "https://www.goodgoodgood.co/", "feed": "https://www.goodgoodgood.co/articles/rss.xml", "hosts": ["goodgoodgood.co"], "region_hint": None},
    {"id": "tbi", "name": "The Better India", "home": "https://thebetterindia.com/", "feed": "https://thebetterindia.com/feed/", "hosts": ["thebetterindia.com"], "region_hint": "Asia"},
    {"id": "dailygood", "name": "DailyGood", "home": "https://www.dailygood.org/", "feed": "https://www.dailygood.org/feed", "hosts": ["dailygood.org"], "region_hint": None},
]

# Stories that are really fundraising, ads, sponsored posts or meta posts are dropped.
BLOCK_TITLE = [
    r"annual report", r"good news in history", r"^\d+ (smart |easy |simple )?ways", r"\bways to\b", r"report card", r"\btips\b", r"how to grow", r"\bthings to change", r"^why do ", r"^introducing ", r"the science behind", r"membership drive", r"\bcasino", r"\bsponsored\b", r"\bgiveaway\b", r"\bwebinar\b",
    r"\bnewsletter\b", r"\bhoroscope\b", r"\bcoupon", r"\bdiscount", r"\bblack friday\b", r"\bdeals?\b",
    r"^watch:", r"\bpodcast\b", r"\bquiz\b", r"support (our|independent) journalism", r"\bsubscribe\b",
]
BLOCK_CATEGORY = {"sponsored", "food", "recipe", "recipes", "shopping", "fashion", "beauty", }
CLICKBAIT = [r"you won.?t believe", r"what happens next", r"this one trick", r"will shock you", r"gone wrong", r"\?\?\?"]

CATS = [
    ("kindness", "Kindness", [r"kind", r"donat", r"rescue", r"saved", r"saves", r"hero", r"volunteer", r"gift", r"charity", r"stranger", r"helps", r"helped", r"helping", r"returned", r"returns", r"reunite", r"surprise", r"free meal", r"homeless", r"pays", r"paid", r"tip", r"coat", r"food bank", r"adopt"]),
    ("science", "Science & health", [r"scien", r"health", r"medic", r"cancer", r"vaccine", r"disease", r"malaria", r"doctor", r"hospital", r"patient", r"research", r"study", r"nasa", r"space", r"telescope", r"cure", r"treatment", r"surgery", r"blind", r"deaf", r"brain", r"polio", r"discover", r"robot", r" ai ", r"breakthrough", r"transplant", r"diabetes"]),
    ("achievement", "Human achievement", [r"record", r"youngest", r"oldest", r"first ", r"wins", r"award", r"graduate", r"invent", r"builds", r"built", r"marathon", r"climb", r"champion", r"medal", r"achiev", r"student", r"teen", r"\b\d+-year-old\b", r"engineer", r"artist"]),
    ("planet", "Planet & animals", [r"animal", r"wildlife", r"species", r"forest", r"tree", r"ocean", r"sea ", r"reef", r"river", r"whale", r"turtle", r"bird", r"elephant", r"tiger", r"wolf", r"bee", r"penguin", r"climate", r"solar", r"renewable", r"recycl", r"plastic", r"pollution", r"conservation", r"environment", r"rewild", r"wetland", r"coral", r"emission", r"clean energy", r"wind farm", r"national park", r"dog", r"cat ", r"cats", r"puppy", r"horse", r"nature", r"otter", r"koala", r"panda", r"rhino", r"lion"]),
    ("community", "Community", [r"community", r"neighbo", r"village", r"town", r"city", r"school", r"library", r"park", r"garden", r"festival", r"mural", r"repair", r"restor", r"reopen", r"program", r"initiative", r"local", r"farmers", r"women", r"kids", r"children"]),
]

REGIONS = [
    ("Africa", ["africa", "kenya", "nigeria", "ghana", "uganda", "tanzania", "rwanda", "ethiopia", "south africa", "morocco", "egypt", "senegal", "malawi", "zambia", "zimbabwe", "botswana", "namibia", "mozambique", "cameroon", "madagascar", "sierra leone", "liberia", "mali", "congo", "sudan", "tunisia", "algeria", "somalia", "benin", "togo", "burkina", "niger", "gambia", "lesotho", "eswatini", "mauritius", "seychelles", "cape verde", "gabon", "burundi", "chad", "angola", "nairobi", "lagos", "accra", "kigali", "cape town"]),
    ("Asia", ["india", "indian", "china", "chinese", "japan", "japanese", "korea", "korean", "thailand", "thai", "vietnam", "indonesia", "philippines", "malaysia", "singapore", "nepal", "bhutan", "bangladesh", "sri lanka", "pakistan", "cambodia", "laos", "myanmar", "mongolia", "taiwan", "maldives", "asia", "asian", "mumbai", "delhi", "bengaluru", "bangalore", "chennai", "kolkata", "kerala", "tokyo", "seoul", "bangkok", "jakarta", "manila", "kathmandu", "tibet", "hong kong", "kazakhstan", "uzbekistan", "kyrgyz"]),
    ("Europe", ["europe", "european", "uk", "britain", "british", "england", "scotland", "wales", "ireland", "irish", "france", "french", "germany", "german", "spain", "spanish", "italy", "italian", "portugal", "netherlands", "dutch", "belgium", "switzerland", "austria", "sweden", "swedish", "norway", "norwegian", "denmark", "danish", "finland", "finnish", "iceland", "poland", "polish", "greece", "greek", "czech", "hungary", "romania", "bulgaria", "croatia", "serbia", "slovenia", "slovakia", "ukraine", "estonia", "latvia", "lithuania", "london", "paris", "berlin", "madrid", "rome", "amsterdam", "prague", "vienna", "lisbon", "dublin", "edinburgh", "barcelona", "milan", "munich", "stockholm", "oslo", "copenhagen", "helsinki", "warsaw", "athens", "bosnia", "albania", "macedonia", "montenegro", "luxembourg", "malta", "cyprus", "turkey", "türkiye"]),
    ("North America", ["united states", "u.s.", "usa", "america", "american", "canada", "canadian", "mexico", "mexican", "california", "texas", "florida", "new york", "ohio", "michigan", "oregon", "washington", "colorado", "arizona", "georgia", "carolina", "virginia", "pennsylvania", "illinois", "massachusetts", "minnesota", "wisconsin", "tennessee", "kentucky", "alabama", "louisiana", "missouri", "iowa", "kansas", "nebraska", "utah", "nevada", "idaho", "montana", "alaska", "hawaii", "maine", "vermont", "maryland", "indiana", "oklahoma", "arkansas", "chicago", "seattle", "boston", "austin", "denver", "portland", "atlanta", "miami", "toronto", "vancouver", "montreal", "ottawa", "guatemala", "costa rica", "panama", "honduras", "nicaragua", "cuba", "jamaica", "haiti", "dominican", "puerto rico", "caribbean", "belize", "el salvador", "detroit", "philadelphia", "pittsburgh", "nashville", "dallas", "houston", "phoenix", "los angeles", "san francisco", "san diego", "baltimore", "cleveland", "minneapolis", "st. louis", "kansas city", "new orleans", "salt lake", "boise", "anchorage"]),
    ("South America", ["brazil", "brazilian", "argentina", "chile", "chilean", "peru", "peruvian", "colombia", "colombian", "ecuador", "bolivia", "uruguay", "paraguay", "venezuela", "guyana", "suriname", "south america", "latin america", "amazon", "são paulo", "sao paulo", "rio de janeiro", "buenos aires", "bogotá", "bogota", "lima", "santiago", "quito", "medellín", "medellin", "patagonia", "galápagos", "galapagos"]),
    ("Oceania", ["australia", "australian", "new zealand", "fiji", "papua new guinea", "samoa", "tonga", "vanuatu", "oceania", "sydney", "melbourne", "brisbane", "perth", "auckland", "tasmania", "queensland", "great barrier reef", "solomon islands"]),
    ("Middle East", ["israel", "palestine", "palestinian", "jordan", "lebanon", "iran", "iraq", "saudi", "emirates", "dubai", "qatar", "oman", "kuwait", "yemen", "syria", "middle east", "bahrain"]),
]

def log(*a):
    print(dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), *a, flush=True)

def fetch(url, timeout=25, max_bytes=6_000_000):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(max_bytes), r.headers.get("Content-Type", "")

class TextExtract(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts = []; self.img = None; self.skip = 0
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style"): self.skip += 1
        if tag == "img" and not self.img and a.get("src"): self.img = a["src"]
        if tag in ("p", "br", "div", "li"): self.parts.append(" ")
    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.skip: self.skip -= 1
    def handle_data(self, d):
        if not self.skip: self.parts.append(d)

def strip_html(s):
    p = TextExtract()
    try: p.feed(s or "")
    except Exception: pass
    txt = html.unescape("".join(p.parts))
    txt = re.sub(r"\s+", " ", txt).strip()
    txt = re.sub(r"\s*(The post|Continue reading).*$", "", txt)
    txt = re.sub(r"\s*\[?(Read more|Continue reading|\.\.\.|…)\]?\s*$", "", txt, flags=re.I)
    return txt, p.img

def parse_date(s):
    if not s: return None
    try:
        d = email.utils.parsedate_to_datetime(s.strip())
    except Exception:
        try: d = dt.datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
        except Exception: return None
    if d.tzinfo is None: d = d.replace(tzinfo=dt.timezone.utc)
    return d.astimezone(dt.timezone.utc)

def host_ok(url, hosts):
    m = re.match(r"https://([^/]+)/", url or "")
    if not m: return False
    h = m.group(1).lower()
    return any(h == x or h.endswith("." + x) for x in hosts)

def slugify(title, url):
    s = re.sub(r"[^a-z0-9]+", "-", title.lower().replace("’", "").replace("'", "")).strip("-")[:70].strip("-")
    return (s or "story") + "-" + hashlib.sha1(url.encode()).hexdigest()[:6]

def word_hit(text, words):
    for w in words:
        if re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", text): return True
    return False

def classify(title, summary, cats):
    text = " " + (title + " " + summary + " " + " ".join(cats)).lower() + " "
    for cid, _, pats in CATS:
        if any(re.search(p, text) for p in pats): return cid
    return "community"

def region_of(title, summary, hint):
    t = " " + title.lower() + " "
    s = " " + summary.lower() + " "
    for scope in (t, s):
        best = None
        for name, words in REGIONS:
            for w in words:
                m = re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", scope)
                if m and (best is None or m.start() < best[0]): best = (m.start(), name)
        if best: return best[1]
    return hint or "Worldwide"

def blocked(title, cats):
    t = title.lower()
    if any(re.search(p, t) for p in BLOCK_TITLE + CLICKBAIT): return "blocked-title"
    if any(c.lower().strip() in BLOCK_CATEGORY for c in cats): return "blocked-category"
    return None

def image_from_item(it, desc_img):
    for tag in ("{http://search.yahoo.com/mrss/}content", "{http://search.yahoo.com/mrss/}thumbnail"):
        for el in it.findall(tag):
            u = el.attrib.get("url")
            if u and (el.attrib.get("medium", "image") == "image" or re.search(r"\.(jpe?g|png|webp)", u, re.I)): return u
    enc = it.find("enclosure")
    if enc is not None and enc.attrib.get("type", "").startswith("image") and enc.attrib.get("url"): return enc.attrib["url"]
    return desc_img

def og_image(url):
    try:
        body, _ = fetch(url, timeout=15, max_bytes=400_000)
        s = body.decode("utf-8", "ignore")
        m = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', s) or re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']', s)
        if m: return html.unescape(m.group(1))
    except Exception:
        return None
    return None

def parse_feed(src, body):
    root = ET.fromstring(body)
    out = []
    for it in root.findall(".//item"):
        title = html.unescape((it.findtext("title") or "").strip())
        link = (it.findtext("link") or "").strip()
        if link.startswith("http://"): link = "https://" + link[7:]
        desc = it.findtext("description") or ""
        enc = it.findtext("{http://purl.org/rss/1.0/modules/content/}encoded") or ""
        summary, dimg = strip_html(desc)
        if not dimg and enc: _, dimg = strip_html(enc)
        cats = [html.unescape((c.text or "").strip()) for c in it.findall("category") if (c.text or "").strip()]
        date = parse_date(it.findtext("pubDate") or it.findtext("{http://purl.org/dc/elements/1.1/}date"))
        image = image_from_item(it, dimg)
        if image and image.startswith("http://"): image = "https://" + image[7:]
        out.append({"title": title, "url": link, "summary": summary, "categories_src": cats, "date": date, "image": image})
    return out

def norm_title(t):
    return re.sub(r"[^a-z0-9]+", "", t.lower())

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--state", default=None, help="JSON file that keeps stories between runs")
    args = ap.parse_args()
    out = os.path.abspath(args.out)
    state_path = args.state or os.path.join(out, "state.json")
    os.makedirs(out, exist_ok=True)
    now = dt.datetime.now(dt.timezone.utc)

    state = {"stories": {}, "images": {}, "runs": []}
    if os.path.exists(state_path):
        try: state.update(json.load(open(state_path, encoding="utf-8")))
        except Exception as e: log("state unreadable:", e)

    report = {"at": now.isoformat(timespec="seconds"), "sources": {}}
    fresh = []
    for src in SOURCES:
        info = {"ok": False, "items": 0, "kept": 0}
        try:
            body, _ = fetch(src["feed"])
            items = parse_feed(src, body)
            info["ok"] = True; info["items"] = len(items)
        except Exception as e:
            items = []; info["error"] = str(e)[:200]
            log("feed failed", src["id"], e)
        for x in items:
            if not x["title"] or not host_ok(x["url"], src["hosts"]): continue
            if x["date"] is None or (now - x["date"]).days > MAX_AGE_DAYS or x["date"] > now + dt.timedelta(days=1): continue
            why = blocked(x["title"], x["categories_src"])
            if why: continue
            if len(x["summary"]) > 320:
                cut = x["summary"][:320]; cut = cut[:cut.rfind(" ")] if " " in cut else cut
                x["summary"] = cut.rstrip(" ,;:") + "…"
            sid = hashlib.sha1(x["url"].encode()).hexdigest()[:12]
            fresh.append({
                "id": sid, "slug": slugify(x["title"], x["url"]), "title": x["title"], "url": x["url"],
                "summary": x["summary"], "source": src["name"], "source_id": src["id"], "source_home": src["home"],
                "published": x["date"].isoformat(timespec="seconds"), "image": x["image"],
                "category": classify(x["title"], x["summary"], x["categories_src"]),
                "region": region_of(x["title"], x["summary"], src["region_hint"]),
                "src_categories": x["categories_src"][:6],
            })
            info["kept"] += 1
        report["sources"][src["id"]] = info

    # merge with stored stories so a temporary feed outage never empties the site
    ok_sources = sum(1 for v in report["sources"].values() if v["ok"])
    for s in fresh:
        old = state["stories"].get(s["id"])
        if old and old.get("image") and not s.get("image"): s["image"] = old["image"]
        s["first_seen"] = old.get("first_seen") if old else now.isoformat(timespec="seconds")
        state["stories"][s["id"]] = s
    for sid in list(state["stories"]):
        d = parse_date_iso(state["stories"][sid]["published"])
        if d is None or (now - d).days > KEEP_DAYS: del state["stories"][sid]

    stories = list(state["stories"].values())
    # dedupe near-identical titles across sources
    seen = {}; dedup = []
    for s in sorted(stories, key=lambda s: s["published"], reverse=True):
        k = norm_title(s["title"])
        if k in seen: continue
        seen[k] = 1; dedup.append(s)
    stories = dedup

    # images for Good News Network: read og:image of the article once, cached
    need = [s for s in stories if not s.get("image") and s["source_id"] == "gnn"]
    def fill(s):
        cached = state["images"].get(s["url"])
        if cached is not None: return s, cached
        return s, og_image(s["url"])
    if need:
        with ThreadPoolExecutor(6) as ex:
            for s, img in ex.map(fill, need):
                if img:
                    state["images"][s["url"]] = img; s["image"] = img
                    state["stories"].get(s["id"], {})["image"] = img
    for s in stories:
        if s.get("image") and not s["image"].startswith("https://"): s["image"] = None

    stories.sort(key=lambda s: s["published"], reverse=True)
    report["stories"] = len(stories)
    report["ok_sources"] = ok_sources
    state["runs"] = (state.get("runs") or [])[-50:] + [report]
    state["updated"] = now.isoformat(timespec="seconds")

    if not stories:
        log("no stories at all; leaving previous site untouched"); sys.exit(1)

    write_site(out, stories, state)
    tmp = state_path + ".tmp"
    json.dump(state, open(tmp, "w", encoding="utf-8"), ensure_ascii=False)
    os.replace(tmp, state_path)
    log("built", len(stories), "stories from", ok_sources, "sources ->", out)

def parse_date_iso(s):
    try:
        d = dt.datetime.fromisoformat(s)
        return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)
    except Exception:
        return None

def esc(s): return html.escape(s or "", quote=True)

CAT_LABEL = {c[0]: c[1] for c in CATS}
CAT_LABEL["culture"] = "Culture & wonder"

def fmt_date(iso):
    d = parse_date_iso(iso)
    return d.strftime("%-d %B %Y") if d else ""

def page_shell(title, desc, url, image, body, extra_head=""):
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{esc(url)}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="Goodlight">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{esc(url)}">
<meta property="og:image" content="{esc(image)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{esc(image)}">
<meta name="theme-color" content="#fff7ea">
<link rel="icon" href="{SITE}favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="{SITE}styles.css">
{extra_head}
</head>
<body>
{body}
</body>
</html>
"""

def header_html(active=""):
    return f"""<header class="top">
  <a class="brand" href="{SITE}"><span class="sun" aria-hidden="true"></span><span>Goodlight</span></a>
  <nav aria-label="Main">
    <a href="{SITE}">Feed</a>
    <a href="{SITE}world/">Around the world</a>
    <a href="{SITE}how/">How it works</a>
    <a href="{SITE}share/">Share a good thing</a>
  </nav>
</header>"""

def footer_html():
    return f"""<footer class="foot">
  <p>Goodlight shows only good things happening in the world. Every story links to the publisher that reported it.</p>
  <p>Built for the poidh bounty <a href="{BOUNTY}" rel="noopener">“Build a social feed that only shows good things happening in the world” (#1627 on Base)</a>. <a href="https://github.com/miraiscout-dev/goodlight">Open-source code (MIT)</a>.</p>
</footer>"""

def write_site(out, stories, state):
    static_dir = os.path.join(HERE, "static")
    for name in os.listdir(static_dir):
        s = os.path.join(static_dir, name)
        d = os.path.join(out, name)
        if os.path.isdir(s): shutil.copytree(s, d, dirs_exist_ok=True)
        else: shutil.copy2(s, d)
    updated = state["updated"]
    public = []
    for s in stories:
        public.append({k: s.get(k) for k in ("id", "slug", "title", "url", "summary", "source", "source_id", "source_home", "published", "image", "category", "region")})
        public[-1]["page"] = SITE + "story/" + s["slug"] + "/"
    feed = {"updated": updated, "count": len(public), "categories": [{"id": c[0], "label": c[1]} for c in CATS],
            "sources": [{"id": x["id"], "name": x["name"], "home": x["home"]} for x in SOURCES], "stories": public}
    with open(os.path.join(out, "feed.json"), "w", encoding="utf-8") as f:
        json.dump(feed, f, ensure_ascii=False, separators=(",", ":"))

    # story pages
    sdir = os.path.join(out, "story")
    os.makedirs(sdir, exist_ok=True)
    live_slugs = set()
    by_slug = {s["slug"]: s for s in stories}
    for i, s in enumerate(stories):
        live_slugs.add(s["slug"])
        d = os.path.join(sdir, s["slug"]); os.makedirs(d, exist_ok=True)
        related = [r for r in stories if r["slug"] != s["slug"] and (r["category"] == s["category"] or r["region"] == s["region"])][:3]
        img = s.get("image")
        media = f'<img class="story-img" src="{esc(img)}" alt="" loading="eager" referrerpolicy="no-referrer">' if img else f'<div class="story-img placeholder cat-{esc(s["category"])}" aria-hidden="true"><span>{esc(CAT_LABEL.get(s["category"], ""))}</span></div>'
        rel = "".join(f'<li><a href="{SITE}story/{esc(r["slug"])}/">{esc(r["title"])}</a><small>{esc(r["source"])} · {esc(r["region"])}</small></li>' for r in related)
        share_text = urllib.parse.quote(s["title"] + " — via Goodlight")
        share_url = urllib.parse.quote(SITE + "story/" + s["slug"] + "/")
        body = f"""{header_html()}
<main class="story-page">
  <p class="back"><a href="{SITE}">← Back to the feed</a></p>
  <article class="story-full">
    {media}
    <div class="meta"><span class="pill cat-{esc(s['category'])}">{esc(CAT_LABEL.get(s['category'], s['category']))}</span><span class="pill region">{esc(s['region'])}</span><time datetime="{esc(s['published'])}">{esc(fmt_date(s['published']))}</time></div>
    <h1>{esc(s['title'])}</h1>
    <p class="summary">{esc(s['summary'])}</p>
    <p class="source-line">Reported by <a href="{esc(s['source_home'])}" rel="noopener">{esc(s['source'])}</a>. The headline and summary come from the publisher's own feed.</p>
    <div class="actions">
      <a class="btn primary" href="{esc(s['url'])}" target="_blank" rel="noopener">Read the original story ↗</a>
      <a class="btn" href="https://twitter.com/intent/tweet?text={share_text}&url={share_url}" target="_blank" rel="noopener">Share on X</a>
      <button class="btn" type="button" data-copy="{esc(SITE + 'story/' + s['slug'] + '/')}">Copy link</button>
    </div>
    <details class="checks"><summary>Why this story is here</summary>
      <ul>
        <li>Published by {esc(s['source'])}, a newsroom that only covers positive and solutions stories.</li>
        <li>The link goes to the original article on the publisher's own site ({esc(re.sub(r'^https://([^/]+).*', r'\\1', s['url']))}).</li>
        <li>Published on {esc(fmt_date(s['published']))}; stories older than {MAX_AGE_DAYS} days leave the feed.</li>
        <li>Fundraising appeals, sponsored posts, giveaways and clickbait headlines are filtered out automatically.</li>
      </ul>
    </details>
  </article>
  {('<section class="related"><h2>More good things</h2><ul>' + rel + '</ul></section>') if rel else ''}
</main>
{footer_html()}
<script src="{SITE}story.js" defer></script>"""
        title = s["title"] + " · Goodlight"
        desc = (s["summary"] or s["title"])[:200]
        with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f:
            f.write(page_shell(title, desc, SITE + "story/" + s["slug"] + "/", SITE + "og.png", body))
    for name in os.listdir(sdir):
        if name not in live_slugs and os.path.isdir(os.path.join(sdir, name)):
            shutil.rmtree(os.path.join(sdir, name))

    # world page: static, filled by JS from feed.json, with noscript fallback
    regions = [r[0] for r in REGIONS] + ["Worldwide"]
    cards = []
    for reg in regions:
        rs = [s for s in stories if s["region"] == reg][:4]
        if not rs: continue
        lis = "".join(f'<li><a href="{SITE}story/{esc(s["slug"])}/">{esc(s["title"])}</a> <small>{esc(s["source"])}</small></li>' for s in rs)
        cards.append(f'<section class="region-card"><h2>{esc(reg)} <span>{sum(1 for s in stories if s["region"] == reg)}</span></h2><ul>{lis}</ul><a class="more" href="{SITE}?region={urllib.parse.quote(reg)}">See all from {esc(reg)} →</a></section>')
    body = f"""{header_html()}
<main class="world">
  <h1>Around the world</h1>
  <p class="lead">Good things are happening everywhere. Pick a part of the world and see what went right there recently.</p>
  <div class="region-grid">{''.join(cards)}</div>
</main>
{footer_html()}"""
    os.makedirs(os.path.join(out, "world"), exist_ok=True)
    with open(os.path.join(out, "world", "index.html"), "w", encoding="utf-8") as f:
        f.write(page_shell("Around the world · Goodlight", "Good news grouped by region of the world.", SITE + "world/", SITE + "og.png", body))

    # RSS of our own feed
    items = []
    for s in stories[:60]:
        items.append(f"<item><title>{esc(s['title'])}</title><link>{esc(SITE + 'story/' + s['slug'] + '/')}</link><guid>{esc(SITE + 'story/' + s['slug'] + '/')}</guid><description>{esc(s['summary'])} (Source: {esc(s['source'])})</description><pubDate>{email.utils.format_datetime(parse_date_iso(s['published']))}</pubDate></item>")
    with open(os.path.join(out, "rss.xml"), "w", encoding="utf-8") as f:
        f.write(f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>Goodlight — only good things</title><link>{SITE}</link><description>Real positive stories from trusted good-news publishers.</description>{"".join(items)}</channel></rss>')

    # sitemap
    urls = [SITE, SITE + "world/", SITE + "how/", SITE + "share/"] + [SITE + "story/" + s["slug"] + "/" for s in stories]
    with open(os.path.join(out, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(f"<url><loc>{esc(u)}</loc></url>" for u in urls) + "</urlset>")

    # stamp "updated" into index for no-JS visitors
    idx = os.path.join(out, "index.html")
    if os.path.exists(idx):
        t = open(idx, encoding="utf-8").read()
        t = re.sub(r"<!--UPDATED-->.*?<!--/UPDATED-->", "<!--UPDATED-->" + esc(fmt_date(updated)) + "<!--/UPDATED-->", t, flags=re.S)
        nos = "".join(f'<li><a href="{SITE}story/{esc(s["slug"])}/">{esc(s["title"])}</a> <small>{esc(s["source"])} · {esc(fmt_date(s["published"]))}</small></li>' for s in stories[:40])
        t = re.sub(r"<!--NOSCRIPT-->.*?<!--/NOSCRIPT-->", "<!--NOSCRIPT--><ul class=\"noscript-list\">" + nos + "</ul><!--/NOSCRIPT-->", t, flags=re.S)
        open(idx, "w", encoding="utf-8").write(t)

import urllib.parse
if __name__ == "__main__":
    main()
