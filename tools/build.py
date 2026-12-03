"""Builds the Gridiron Zone static site from Markdown articles.

Usage:  python tools/build.py
Reads content/articles/*.md and config.json, then writes:
  index.html, news/index.html, articles/<slug>.html, legal pages,
  sitemap.xml, news-sitemap.xml, rss.xml, robots.txt, ads.txt
"""
import datetime as dt
import html
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
SITE = CFG["site_url"].rstrip("/")
NAME = CFG["site_name"]
FB = CFG.get("facebook_url") or "https://www.facebook.com/"
ADS = (CFG.get("adsense_client") or "").strip()          # e.g. ca-pub-1234567890123456
SLOT = (CFG.get("adsense_slot") or "").strip()            # optional display ad unit id
BOOKS = [b for b in CFG.get("sportsbooks", []) if b.get("url")]
SB_URL = (CFG.get("supabase_url") or "").strip()
SB_KEY = (CFG.get("supabase_anon_key") or "").strip()   # public "anon" key, safe in the page

TEAMS = {
    "ARI": ("Arizona Cardinals", "#97233f"), "ATL": ("Atlanta Falcons", "#a71930"), "BAL": ("Baltimore Ravens", "#241773"),
    "BUF": ("Buffalo Bills", "#00338d"), "CAR": ("Carolina Panthers", "#0085ca"), "CHI": ("Chicago Bears", "#0b162a"),
    "CIN": ("Cincinnati Bengals", "#fb4f14"), "CLE": ("Cleveland Browns", "#311d00"), "DAL": ("Dallas Cowboys", "#041e42"),
    "DEN": ("Denver Broncos", "#fb4f14"), "DET": ("Detroit Lions", "#0076b6"), "GB": ("Green Bay Packers", "#203731"),
    "HOU": ("Houston Texans", "#03202f"), "IND": ("Indianapolis Colts", "#002c5f"), "JAX": ("Jacksonville Jaguars", "#006778"),
    "KC": ("Kansas City Chiefs", "#c8102e"), "LAC": ("Los Angeles Chargers", "#0080c6"), "LAR": ("Los Angeles Rams", "#003594"),
    "LV": ("Las Vegas Raiders", "#000000"), "MIA": ("Miami Dolphins", "#008e97"), "MIN": ("Minnesota Vikings", "#4f2683"),
    "NE": ("New England Patriots", "#002244"), "NO": ("New Orleans Saints", "#9f8958"), "NYG": ("New York Giants", "#0b2265"),
    "NYJ": ("New York Jets", "#125740"), "PHI": ("Philadelphia Eagles", "#004c54"), "PIT": ("Pittsburgh Steelers", "#101820"),
    "SEA": ("Seattle Seahawks", "#002244"), "SF": ("San Francisco 49ers", "#aa0000"), "TB": ("Tampa Bay Buccaneers", "#d50a0a"),
    "TEN": ("Tennessee Titans", "#0c2340"), "WAS": ("Washington Commanders", "#5a1414"), "NFL": ("NFL", "#013369"),
    "NCAA": ("College Football", "#3b3b3b"),
}


def us_date(d):
    return d.strftime("%A, %B ") + str(d.day) + d.strftime(", %Y")


def e(s):
    return html.escape(str(s), quote=True)


def inline(t):
    t = e(t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"\[(.+?)\]\((https?://[^)\s]+)\)", r'<a href="\2" rel="noopener">\1</a>', t)
    return t


def md(text):
    out, para, lst = [], [], []

    def flush():
        if para:
            out.append("<p>" + inline(" ".join(para)) + "</p>")
            para.clear()
        if lst:
            out.append("<ul>" + "".join(f"<li>{inline(x)}</li>" for x in lst) + "</ul>")
            lst.clear()

    for line in text.splitlines():
        s = line.strip()
        if not s:
            flush()
        elif s.startswith("## "):
            flush()
            out.append(f"<h2>{inline(s[3:])}</h2>")
        elif s.startswith("- "):
            if para:
                flush()
            lst.append(s[2:])
        else:
            if lst:
                flush()
            para.append(s)
    flush()
    return out


def load():
    arts = []
    for f in sorted((ROOT / "content" / "articles").glob("*.md")):
        raw = f.read_text(encoding="utf-8").replace("\r\n", "\n")
        m = re.match(r"---\n(.*?)\n---\n(.*)", raw, re.S)
        if not m:
            raise SystemExit(f"Missing front matter in {f.name}")
        meta = {}
        for ln in m.group(1).splitlines():
            if ":" in ln:
                k, v = ln.split(":", 1)
                meta[k.strip()] = v.strip()
        for k in ("title", "description", "date", "category", "teams", "source"):
            if k not in meta:
                raise SystemExit(f"Field '{k}' missing in {f.name}")
        meta["slug"] = f.stem
        meta["dt"] = dt.datetime.fromisoformat(meta["date"])
        meta["teams"] = [t.strip().upper() for t in meta["teams"].split(",") if t.strip()]
        for t in meta["teams"]:
            if t not in TEAMS:
                raise SystemExit(f"Unknown team '{t}' in {f.name}")
        src = [x.strip() for x in meta["source"].split("|")]
        meta["src_name"], meta["src_url"] = src[0], (src[1] if len(src) > 1 else "")
        if meta.get("image"):
            meta["image"] = meta["image"].split("?")[0]
            if not meta["image"].startswith("https://"):
                raise SystemExit(f"image must be an https URL in {f.name}")
            if not meta.get("image_credit"):
                raise SystemExit(f"image_credit is required with image in {f.name}")
        meta["blocks"] = md(m.group(2))
        meta["words"] = len(re.sub(r"<[^>]+>", " ", " ".join(meta["blocks"])).split())
        arts.append(meta)
    arts.sort(key=lambda a: a["dt"], reverse=True)
    return arts


def pic(a, h=160, cls="thumb"):
    """Real photo when the article has one, otherwise the drawn team graphic."""
    if a.get("image"):
        return (f'<img class="{cls}" src="{e(a["image"])}" alt="{e(a.get("image_alt") or a["title"])}" '
                f'loading="lazy" decoding="async" referrerpolicy="no-referrer">')
    return thumb(a["teams"], h, cls)


def credit(a):
    if not a.get("image"):
        return ""
    who = e(a.get("image_credit", ""))
    if a.get("image_credit_url"):
        who = f'<a href="{e(a["image_credit_url"])}" rel="noopener nofollow">{who}</a>'
    lic = f', {e(a["image_license"])}' if a.get("image_license") else ""
    return f'<figcaption class="meta">Photo: {who}{lic}</figcaption>'


def thumb(teams, h=160, cls="thumb"):
    a = teams[0]
    b = teams[1] if len(teams) > 1 else "NFL"
    ca, cb = TEAMS[a][1], TEAMS[b][1]
    gid = f"g{a}{b}{h}"
    lines = "".join(f'<line x1="{i*40}" y1="0" x2="{i*40}" y2="{h}" stroke="#fff" stroke-opacity=".35" stroke-width="2"/>' for i in range(1, 10))
    return (f'<svg class="{cls}" viewBox="0 0 400 {h}" preserveAspectRatio="xMidYMid slice" aria-hidden="true">'
            f'<defs><linearGradient id="{gid}" x1="0" x2="1"><stop offset="0" stop-color="{ca}"/><stop offset=".5" stop-color="#0f6a34"/><stop offset="1" stop-color="{cb}"/></linearGradient></defs>'
            f'<rect width="400" height="{h}" fill="url(#{gid})"/>{lines}'
            f'<ellipse cx="200" cy="{h/2+6}" rx="58" ry="10" fill="#000" opacity=".25"/>'
            f'<g transform="translate(200 {h/2-8}) rotate(-18)"><ellipse rx="54" ry="30" fill="#8b4a22"/><ellipse rx="54" ry="30" fill="none" stroke="#5e2f13" stroke-width="3"/>'
            f'<path d="M-22 0h44M-14-6v12M-5-6v12M4-6v12M13-6v12" stroke="#fff" stroke-width="3"/></g>'
            f'<text x="22" y="{h-18}" fill="#fff" font-family="Saira Condensed,sans-serif" font-weight="800" font-size="34">{a}</text>'
            f'<text x="378" y="{h-18}" fill="#fff" text-anchor="end" font-family="Saira Condensed,sans-serif" font-weight="800" font-size="34">{b}</text></svg>')


# ---------- monetization ----------

def ads_head():
    if not ADS:
        return ""
    return (f'<meta name="google-adsense-account" content="{e(ADS)}">'
            f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={e(ADS)}" crossorigin="anonymous"></script>')


def ad_slot():
    if not (ADS and SLOT):
        return ""
    return (f'<div class="ad" aria-label="Advertisement"><ins class="adsbygoogle" data-ad-client="{e(ADS)}" data-ad-slot="{e(SLOT)}" '
            f'data-ad-format="auto" data-full-width-responsive="true"></ins><script>(adsbygoogle=window.adsbygoogle||[]).push({{}});</script></div>')


def bet_box(prefix):
    if not BOOKS:
        return ""
    offers = "".join(
        f'<div class="offer"><b>{e(b["name"])}</b><span>{e(b.get("offer", ""))}</span>'
        f'<a class="go" href="{e(b["url"])}" rel="sponsored nofollow noopener" target="_blank">Claim offer</a></div>' for b in BOOKS)
    return (f'<aside class="bet" aria-label="Sportsbook offers"><div class="bh"><b>Sportsbook offers</b><span class="meta">Advertisement · affiliate links</span></div>'
            f'<div class="offers">{offers}</div>'
            f'<p class="rg">21+ and present in a state where sports betting is legal. Terms apply. Gambling problem? Call 1-800-GAMBLER. '
            f'We may earn a commission if you sign up. <a href="{prefix}responsible-gambling.html">Responsible gambling</a> · '
            f'<a href="{prefix}advertising-disclosure.html">Disclosure</a></p></aside>')


# ---------- shared layout ----------

def style_block():
    t = (ROOT / "template-home.html").read_text(encoding="utf-8")
    return t[t.index("<style>"): t.index("</style>") + 8]


PAGE_CSS = """<style>
.art{max-width:760px;margin:0 auto}
.art h1{font-size:clamp(32px,5vw,48px);margin:10px 0 12px;text-wrap:balance}
.art .dek{font-size:19px;color:var(--mut);margin:0 0 16px}
.art .hero{margin:18px 0}
.art .hero svg,.art .hero img{display:block;width:100%;height:auto;border-radius:12px}
.art .hero img{aspect-ratio:16/9;object-fit:cover;background:#0f6a34}
.art .hero figcaption{margin-top:6px}
.art .hero figcaption a{color:inherit}
.art .body h2{font-size:28px;margin:28px 0 8px}
.art .body p,.art .body li{font-size:17px}
.art .body a{color:light-dark(var(--turf),#7fd59d)}
.src{margin-top:28px;padding:14px 16px;border-left:4px solid var(--turf);background:var(--card);border-radius:0 8px 8px 0;font-size:15px}
.crumb{font-size:14px;color:var(--mut)}
.crumb a{color:inherit}
.plain{position:sticky;top:0;z-index:5;background:var(--board);color:#fff}
</style>"""


def header(prefix, current="news"):
    cur = lambda k: ' aria-current="page"' if k == current else ""
    return f'''<header class="plain"><nav class="nav" aria-label="Main navigation">
<a class="logo" href="{prefix}index.html"><svg viewBox="0 0 34 22" aria-hidden="true"><ellipse cx="17" cy="11" rx="16" ry="10" fill="#8b4a22"/><path d="M8 11h18M12 8v6M15 8v6M18 8v6M21 8v6" stroke="#fff" stroke-width="1.6"/></svg>{NAME}</a>
<div class="tabs"><a href="{prefix}index.html">Home</a><a href="{prefix}news/"{cur("news")}>News</a><a href="{prefix}index.html#games"><span class="dot"></span>Scores &amp; live</a><a href="{prefix}index.html#pickem">Pick'em</a></div>
<a class="fb" href="{e(FB)}">Follow on Facebook</a></nav></header>'''


def footer(prefix):
    return f'''<footer class="band"><div class="wrap">
<div><b style="font:800 22px 'Saira Condensed',sans-serif;color:#fff">{NAME}</b><br>Daily NFL news, scores and picks.<br>Not affiliated with the NFL or any team.</div>
<div class="flinks"><a href="{prefix}about.html">About</a><a href="{prefix}contact.html">Contact</a><a href="{prefix}privacy.html">Privacy policy</a><a href="{prefix}terms.html">Terms</a><a href="{prefix}advertising-disclosure.html">Advertising disclosure</a><a href="{prefix}responsible-gambling.html">Responsible gambling</a><a href="{e(FB)}">Facebook</a></div>
<div>© {dt.date.today().year} {NAME}<br>21+ for sportsbook offers · 1-800-GAMBLER</div>
</div></footer>'''


def head(title, desc, url, extra="", image=""):
    return f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}">
<meta name="robots" content="index, follow, max-image-preview:large"><link rel="canonical" href="{url}">
<link rel="alternate" type="application/rss+xml" title="{NAME}" href="{SITE}/rss.xml">
<meta property="og:site_name" content="{NAME}"><meta property="og:locale" content="en_US"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{url}">
{f'<meta property="og:image" content="{e(image)}"><meta name="twitter:card" content="summary_large_image">' if image else '<meta name="twitter:card" content="summary">'}
{ads_head()}
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Saira+Condensed:wght@600;800&family=Inter:wght@400;600;700&display=swap" rel="stylesheet">
{extra}{style_block()}{PAGE_CSS}</head><body>'''


def card(a, prefix):
    return (f'<a class="card" href="{prefix}articles/{a["slug"]}.html" style="text-decoration:none">{pic(a)}'
            f'<div class="pad"><span class="chip">{e(a["category"])}</span><h3 style="margin:8px 0 6px">{e(a["title"])}</h3>'
            f'<p style="margin:0">{e(a["description"])}</p><p class="meta" style="margin:8px 0 0">{us_date(a["dt"])}</p></div></a>')


# ---------- pages ----------

def article_page(a, arts):
    url = f"{SITE}/articles/{a['slug']}.html"
    ld = {
        "@context": "https://schema.org", "@type": "NewsArticle", "headline": a["title"][:110],
        "description": a["description"], "datePublished": a["dt"].isoformat(), "dateModified": a["dt"].isoformat(),
        "inLanguage": "en-US", "mainEntityOfPage": url, "articleSection": a["category"], "wordCount": a["words"],
        "author": {"@type": "Organization", "name": f"{NAME} Staff", "url": SITE + "/about.html"},
        "publisher": {"@type": "Organization", "name": NAME, "url": SITE + "/"},
        **({"image": [a["image"]]} if a.get("image") else {}),
        "keywords": ", ".join(["NFL", "football"] + [TEAMS[t][0] for t in a["teams"] if t not in ("NFL",)]),
    }
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
        {"@type": "ListItem", "position": 2, "name": "News", "item": SITE + "/news/"},
        {"@type": "ListItem", "position": 3, "name": a["title"], "item": url}]}
    extra = (f'<meta property="og:type" content="article"><meta property="article:published_time" content="{a["dt"].isoformat()}">'
             f'<meta property="article:section" content="{e(a["category"])}">'
             f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>'
             f'<script type="application/ld+json">{json.dumps(crumbs, ensure_ascii=False)}</script>')
    blocks = list(a["blocks"])
    if len(blocks) > 4:                       # one in-article ad after the third block
        blocks.insert(3, ad_slot())
    related = [x for x in arts if x is not a][:3]
    src = (f'Source: <a href="{e(a["src_url"])}" rel="noopener nofollow">{e(a["src_name"])}</a>'
           if a["src_url"] else f'Source: {e(a["src_name"])}')
    return (head(f'{a["title"]} | {NAME}', a["description"], url, extra, a.get("image", "")) + header("../") +
            f'''<main class="band"><article class="art">
<p class="crumb"><a href="../index.html">Home</a> › <a href="../news/">News</a> › {e(a["category"])}</p>
<span class="chip">{e(a["category"])}</span>
<h1>{e(a["title"])}</h1><p class="dek">{e(a["description"])}</p>
<p class="meta">By {NAME} Staff · <time datetime="{a["dt"].isoformat()}">{us_date(a["dt"])}</time> · {max(1, round(a["words"] / 230))} min read</p>
<figure class="hero">{pic(a, 220, "")}{credit(a)}</figure>
<div class="body">{"".join(blocks)}</div>
<p class="src">{src}. Written by the {NAME} staff based on this reporting.</p>
{bet_box("../")}
</article>
<section class="wrap" style="margin-top:40px"><h2>Read next</h2><div class="grid g3">{"".join(card(x, "../") for x in related)}</div></section>
</main>{footer("../")}</body></html>''')


def list_page(arts):
    url = f"{SITE}/news/"
    return (head(f"NFL News Today | {NAME}", "The latest NFL news: trades, injuries, signings, results and analysis, updated daily.", url) +
            header("../") +
            f'<main class="band"><div class="wrap"><h1 style="font-size:clamp(32px,5vw,48px);margin:0 0 20px">NFL news</h1>'
            f'{ad_slot()}<div class="grid g3">{"".join(card(a, "../") for a in arts)}</div></div></main>{footer("../")}</body></html>')


def home(arts):
    t = (ROOT / "template-home.html").read_text(encoding="utf-8")
    lead, side, rest = arts[:1], arts[1:4], arts[4:10]
    lead_html = ""
    if lead:
        a = lead[0]
        lead_html = (f'<a class="card" href="articles/{a["slug"]}.html" style="text-decoration:none">{pic(a, 260)}'
                     f'<div class="pad"><span class="chip">{e(a["category"])}</span><h3 style="font-size:30px;margin:8px 0">{e(a["title"])}</h3>'
                     f'<p style="margin:0">{e(a["description"])}</p><p class="meta" style="margin:8px 0 0">{us_date(a["dt"])}</p></div></a>')
        lead_html += '<div class="side">' + "".join(
            f'<a class="card" href="articles/{x["slug"]}.html" style="text-decoration:none">{pic(x)}'
            f'<div class="pad" style="padding:10px 12px"><span class="chip">{e(x["category"])}</span>'
            f'<div style="font-weight:700;margin-top:4px">{e(x["title"])}</div><div class="meta">{us_date(x["dt"])}</div></div></a>' for x in side) + "</div>"
    news = "".join(card(a, "") for a in rest) or '<p class="meta">More stories are on the way.</p>'
    upd = us_date(arts[0]["dt"]) if arts else us_date(dt.date.today())
    rep = {"{{SITE}}": SITE, "{{LEAD}}": lead_html, "{{NEWS}}": news, "{{UPDATED}}": upd, "{{ADS_HEAD}}": ads_head(),
           "{{AD_SLOT}}": ad_slot(), "{{BET}}": bet_box(""), "{{FOOTER}}": footer(""), "{{FACEBOOK}}": e(FB),
           "{{GZ_CONFIG}}": json.dumps({"supabaseUrl": SB_URL, "supabaseKey": SB_KEY}).replace("</", "<\\/"),
           "{{SUPABASE_SCRIPT}}": ('<script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.45.4/dist/umd/supabase.min.js"></script>'
                                   if SB_URL and SB_KEY else "")}
    for k, v in rep.items():
        t = t.replace(k, v)
    return t


CONTACT = CFG.get("contact_email", "").strip()
LEGAL = {
    "about": ("About us", "Who we are and how we cover the NFL.", [
        f"{NAME} is an independent football site covering the NFL every day: news, injuries, trades and signings, game previews and results, plus a free weekly pick'em contest.",
        "## How we work",
        "Our staff follows the main league and team news sources throughout the day. Every article is written in our own words, checked against the original reporting, and links to its source at the bottom of the page.",
        "We are not affiliated with the National Football League, its teams or players. Team names are used only to report the news.",
        "## Follow us",
        f"We also post football videos and highlights on our [Facebook page]({FB}).",
    ]),
    "contact": ("Contact", "How to reach the Gridiron Zone team.", [
        (f"Questions, corrections or partnership requests: email us at **{CONTACT}**." if CONTACT else
         f"Questions, corrections or partnership requests: send us a message on our [Facebook page]({FB})."),
        "If you spot an error in an article, tell us which page and what needs fixing. We correct mistakes quickly and note significant corrections in the article.",
    ]),
    "privacy": ("Privacy policy", "How Gridiron Zone handles your data, cookies and advertising.", [
        f"Last updated: {us_date(dt.date.today())}.",
        "## Information we collect",
        "You can read the site without an account. To save pick'em selections and appear on the leaderboard, you can create a free account with your email address and a leaderboard name. Until you sign up, picks are stored only in your own browser (local storage).",
        "## Pick'em accounts",
        "When you sign up we store your email address, your leaderboard name, your picks, and whether you agreed to receive our emails. Your leaderboard name and points are public; your email address is never shown or sold. Accounts are hosted by our database provider, Supabase. Sign-in uses a one-time link sent to your email, so we never store a password.",
        "If you opt in, we send weekly pick reminders and NFL news. Every email has an unsubscribe link. To delete your account and picks, contact us and we will remove them.",
        "## Cookies and advertising",
        "This site uses Google AdSense to show ads. Google and its partners use cookies to serve ads based on your prior visits to this and other websites. Google's use of advertising cookies enables it and its partners to serve ads based on your visits to this site and/or other sites on the Internet.",
        "You can opt out of personalized advertising by visiting [Google Ads Settings](https://adssettings.google.com/). You can also opt out of some third-party vendors' use of cookies for personalized advertising at [aboutads.info](https://www.aboutads.info/choices/).",
        "Learn how Google uses information from sites that use its services at [Google's partner sites page](https://policies.google.com/technologies/partner-sites).",
        "## Affiliate links",
        "Some links on this site are affiliate links to sportsbooks. If you click one, the partner may set a cookie to track the referral. See our advertising disclosure.",
        "## Your choices and rights",
        "You can block or delete cookies in your browser settings. California residents may request information about, or deletion of, personal data under the CCPA by contacting us.",
        "## Children",
        "This site is not directed to children under 13, and sportsbook offers are only for adults 21 and older.",
        "## Contact",
        "Questions about this policy can be sent through our contact page.",
    ]),
    "terms": ("Terms of use", "Rules for using Gridiron Zone and its free pick'em contest.", [
        f"By using {NAME} you agree to these terms.",
        "## Content",
        "Articles are for information and entertainment. We work to be accurate but cannot guarantee that every detail is complete or current.",
        "## Pick'em contest",
        "The pick'em contest is free to play, has no entry fee and no cash prizes. Points are for fun and bragging rights only.",
        "## Third-party links and ads",
        "We are not responsible for the content, offers or practices of third-party websites, advertisers or sportsbooks linked from this site.",
        "## Trademarks",
        "NFL and team names are trademarks of their respective owners and are used here only to identify the teams in news coverage.",
    ]),
    "advertising-disclosure": ("Advertising disclosure", "How Gridiron Zone makes money.", [
        f"{NAME} is free to read. We pay for it with advertising.",
        "- **Display ads** are served by Google AdSense.",
        "- **Sportsbook offers** are affiliate links. If you sign up through one of them, we may earn a commission at no extra cost to you.",
        "Advertisers never decide what we write. Sportsbook offers are always labeled as advertisements and are kept separate from our news coverage.",
        "Sportsbook offers are only for people 21 and older who are located in a state where online sports betting is legal.",
    ]),
    "responsible-gambling": ("Responsible gambling", "Play responsibly: help and resources.", [
        "Sports betting should be entertainment, never a way to make money or solve financial problems.",
        "- You must be 21 or older and located in a state where sports betting is legal.",
        "- Set a budget before you bet and stick to it.",
        "- Never chase losses or bet money you need for bills.",
        "- Take breaks, and use the deposit limits and self-exclusion tools sportsbooks offer.",
        "## Get help",
        "If gambling is causing problems for you or someone you know, free and confidential help is available 24/7:",
        "- **1-800-GAMBLER** (1-800-426-2537)",
        "- National Council on Problem Gambling: [ncpgambling.org](https://www.ncpgambling.org/)",
    ]),
}


def legal_page(slug, title, desc, paras):
    url = f"{SITE}/{slug}.html"
    body = "".join(md("\n\n".join(paras)))
    return (head(f"{title} | {NAME}", desc, url) + header("", current="") +
            f'<main class="band"><article class="art"><h1>{e(title)}</h1><div class="body">{body}</div></article></main>{footer("")}</body></html>')


def feeds(arts):
    now = dt.datetime.now(dt.timezone.utc)
    last = arts[0]["dt"] if arts else now
    urls = [(SITE + "/", last), (SITE + "/news/", last)]
    urls += [(f"{SITE}/articles/{a['slug']}.html", a["dt"]) for a in arts]
    urls += [(f"{SITE}/{k}.html", None) for k in LEGAL]
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(
        f"  <url><loc>{e(u)}</loc>{f'<lastmod>{d.isoformat()}</lastmod>' if d else ''}</url>\n" for u, d in urls) + "</urlset>\n"
    recent = [a for a in arts if (now - a["dt"]).total_seconds() < 2 * 86400] or arts[:5]
    news = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">\n' + "".join(
                f"  <url><loc>{SITE}/articles/{a['slug']}.html</loc><news:news><news:publication><news:name>{NAME}</news:name>"
                f"<news:language>en</news:language></news:publication><news:publication_date>{a['dt'].isoformat()}</news:publication_date>"
                f"<news:title>{e(a['title'])}</news:title></news:news></url>\n" for a in recent) + "</urlset>\n")
    rss = ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel>'
           f"<title>{NAME}</title><link>{SITE}/</link><description>Daily NFL news, scores and picks</description><language>en-us</language>\n" +
           "".join(f"<item><title>{e(a['title'])}</title><link>{SITE}/articles/{a['slug']}.html</link><guid>{SITE}/articles/{a['slug']}.html</guid>"
                   f"<pubDate>{a['dt'].strftime('%a, %d %b %Y %H:%M:%S %z')}</pubDate><description>{e(a['description'])}</description></item>\n" for a in arts[:30]) +
           "</channel></rss>\n")
    robots = f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\nSitemap: {SITE}/news-sitemap.xml\n"
    return sm, news, rss, robots


def write(rel, text):
    p = ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="\n")


def main():
    arts = load()
    shutil.rmtree(ROOT / "articles", ignore_errors=True)
    shutil.rmtree(ROOT / "actualite", ignore_errors=True)
    for a in arts:
        write(f"articles/{a['slug']}.html", article_page(a, arts))
    write("news/index.html", list_page(arts))
    write("index.html", home(arts))
    for slug, (title, desc, paras) in LEGAL.items():
        write(f"{slug}.html", legal_page(slug, title, desc, paras))
    sm, news, rss, robots = feeds(arts)
    write("sitemap.xml", sm)
    write("news-sitemap.xml", news)
    write("rss.xml", rss)
    write("robots.txt", robots)
    write(".nojekyll", "")
    pub = ADS.replace("ca-", "")
    if pub:
        write("ads.txt", f"google.com, {pub}, DIRECT, f08c47fec0942fa0\n")
    elif (ROOT / "ads.txt").exists():
        (ROOT / "ads.txt").unlink()
    print(f"OK: built {len(arts)} article(s).")


if __name__ == "__main__":
    main()
