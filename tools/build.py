"""Construit le site Gridiron Zone à partir des articles Markdown.

Usage :  python tools/build.py
Lit content/articles/*.md et génère :
  index.html, actualite/index.html, articles/<slug>.html,
  sitemap.xml, news-sitemap.xml, rss.xml, robots.txt
"""
import datetime as dt
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
SITE = CFG["site_url"].rstrip("/")
NAME = CFG["site_name"]

TEAMS = {
    "ARI": ("Cardinals", "#97233f"), "ATL": ("Falcons", "#a71930"), "BAL": ("Ravens", "#241773"),
    "BUF": ("Bills", "#00338d"), "CAR": ("Panthers", "#0085ca"), "CHI": ("Bears", "#0b162a"),
    "CIN": ("Bengals", "#fb4f14"), "CLE": ("Browns", "#311d00"), "DAL": ("Cowboys", "#041e42"),
    "DEN": ("Broncos", "#fb4f14"), "DET": ("Lions", "#0076b6"), "GB": ("Packers", "#203731"),
    "HOU": ("Texans", "#03202f"), "IND": ("Colts", "#002c5f"), "JAX": ("Jaguars", "#006778"),
    "KC": ("Chiefs", "#c8102e"), "LAC": ("Chargers", "#0080c6"), "LAR": ("Rams", "#003594"),
    "LV": ("Raiders", "#000000"), "MIA": ("Dolphins", "#008e97"), "MIN": ("Vikings", "#4f2683"),
    "NE": ("Patriots", "#002244"), "NO": ("Saints", "#9f8958"), "NYG": ("Giants", "#0b2265"),
    "NYJ": ("Jets", "#125740"), "PHI": ("Eagles", "#004c54"), "PIT": ("Steelers", "#101820"),
    "SEA": ("Seahawks", "#002244"), "SF": ("49ers", "#aa0000"), "TB": ("Buccaneers", "#d50a0a"),
    "TEN": ("Titans", "#0c2340"), "WAS": ("Commanders", "#5a1414"), "NFL": ("NFL", "#013369"),
}
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def fr_date(d):
    return f"{JOURS[d.weekday()]} {d.day} {MOIS[d.month - 1]} {d.year}"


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
    return "\n".join(out)


def load():
    arts = []
    for f in sorted((ROOT / "content" / "articles").glob("*.md")):
        raw = f.read_text(encoding="utf-8").replace("\r\n", "\n")
        m = re.match(r"---\n(.*?)\n---\n(.*)", raw, re.S)
        if not m:
            raise SystemExit(f"En-tête manquant dans {f.name}")
        meta = {}
        for ln in m.group(1).splitlines():
            if ":" in ln:
                k, v = ln.split(":", 1)
                meta[k.strip()] = v.strip()
        for k in ("title", "description", "date", "category", "teams", "source"):
            if k not in meta:
                raise SystemExit(f"Champ '{k}' manquant dans {f.name}")
        meta["slug"] = f.stem
        meta["dt"] = dt.datetime.fromisoformat(meta["date"])
        meta["teams"] = [t.strip().upper() for t in meta["teams"].split(",") if t.strip()]
        for t in meta["teams"]:
            if t not in TEAMS:
                raise SystemExit(f"Équipe inconnue '{t}' dans {f.name}")
        src = [x.strip() for x in meta["source"].split("|")]
        meta["src_name"], meta["src_url"] = src[0], (src[1] if len(src) > 1 else "")
        meta["body"] = md(m.group(2))
        meta["words"] = len(re.sub(r"<[^>]+>", " ", meta["body"]).split())
        arts.append(meta)
    arts.sort(key=lambda a: a["dt"], reverse=True)
    return arts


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


def ago(a):
    return fr_date(a["dt"]).capitalize()


def card(a, prefix):
    return (f'<a class="card" href="{prefix}articles/{a["slug"]}.html" style="text-decoration:none">{thumb(a["teams"])}'
            f'<div class="pad"><span class="chip">{e(a["category"])}</span><h3 style="margin:8px 0 6px">{e(a["title"])}</h3>'
            f'<p style="margin:0">{e(a["description"])}</p><p class="meta" style="margin:8px 0 0">{ago(a)}</p></div></a>')


def style_block():
    t = (ROOT / "template-home.html").read_text(encoding="utf-8")
    return t[t.index("<style>"): t.index("</style>") + 8]


ARTICLE_CSS = """<style>
.art{max-width:760px;margin:0 auto}
.art h1{font-size:clamp(32px,5vw,48px);margin:10px 0 12px;text-wrap:balance}
.art .dek{font-size:19px;color:var(--mut);margin:0 0 16px}
.art .hero{border-radius:12px;overflow:hidden;margin:18px 0}
.art .hero svg{display:block;width:100%;height:auto}
.art .body h2{font-size:28px;margin:28px 0 8px}
.art .body p,.art .body li{font-size:17px}
.art .body a{color:light-dark(var(--turf),#7fd59d)}
.src{margin-top:28px;padding:14px 16px;border-left:4px solid var(--turf);background:var(--card);border-radius:0 8px 8px 0;font-size:15px}
.crumb{font-size:14px;color:var(--mut)}
.crumb a{color:inherit}
.plain{position:sticky;top:0;z-index:5;background:var(--board);color:#fff}
</style>"""


def header(prefix):
    return f'''<header class="plain"><nav class="nav" aria-label="Navigation principale">
<a class="logo" href="{prefix}index.html"><svg viewBox="0 0 34 22" aria-hidden="true"><ellipse cx="17" cy="11" rx="16" ry="10" fill="#8b4a22"/><path d="M8 11h18M12 8v6M15 8v6M18 8v6M21 8v6" stroke="#fff" stroke-width="1.6"/></svg>{NAME}</a>
<div class="tabs"><a href="{prefix}index.html">Accueil</a><a href="{prefix}actualite/" aria-current="page">Actualité</a><a href="{prefix}index.html#matchs"><span class="dot"></span>Matchs &amp; live</a><a href="{prefix}index.html#pronos">Pronostics</a></div>
<a class="fb" href="{CFG["facebook_url"]}">Notre page Facebook</a></nav></header>'''


def footer():
    return f'''<footer class="band"><div class="wrap"><div><b style="font:800 22px 'Saira Condensed',sans-serif;color:#fff">{NAME}</b><br>L'actualité du football américain en français.</div>
<div>Suivez-nous sur <a href="{CFG["facebook_url"]}" style="color:#fff">Facebook</a></div><div>© {dt.date.today().year} {NAME}</div></div></footer>'''


def head(title, desc, url, extra=""):
    return f'''<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}">
<meta name="robots" content="index, follow, max-image-preview:large"><link rel="canonical" href="{url}">
<link rel="alternate" type="application/rss+xml" title="{NAME}" href="{SITE}/rss.xml">
<meta property="og:site_name" content="{NAME}"><meta property="og:locale" content="fr_FR"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{url}">
<meta name="twitter:card" content="summary">
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Saira+Condensed:wght@600;800&family=Inter:wght@400;600;700&display=swap" rel="stylesheet">
{extra}{style_block()}{ARTICLE_CSS}</head><body>'''


def article_page(a, arts):
    url = f"{SITE}/articles/{a['slug']}.html"
    ld = {
        "@context": "https://schema.org", "@type": "NewsArticle", "headline": a["title"][:110],
        "description": a["description"], "datePublished": a["dt"].isoformat(), "dateModified": a["dt"].isoformat(),
        "inLanguage": "fr", "mainEntityOfPage": url, "articleSection": a["category"], "wordCount": a["words"],
        "author": {"@type": "Organization", "name": NAME, "url": SITE + "/"},
        "publisher": {"@type": "Organization", "name": NAME, "url": SITE + "/"},
        "keywords": ", ".join(["NFL", "football américain"] + [TEAMS[t][0] for t in a["teams"] if t != "NFL"]),
    }
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Accueil", "item": SITE + "/"},
        {"@type": "ListItem", "position": 2, "name": "Actualité", "item": SITE + "/actualite/"},
        {"@type": "ListItem", "position": 3, "name": a["title"], "item": url}]}
    extra = (f'<meta property="og:type" content="article"><meta property="article:published_time" content="{a["dt"].isoformat()}">'
             f'<meta property="article:section" content="{e(a["category"])}">'
             f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>'
             f'<script type="application/ld+json">{json.dumps(crumbs, ensure_ascii=False)}</script>')
    related = [x for x in arts if x is not a][:3]
    src = (f'Source : <a href="{e(a["src_url"])}" rel="noopener nofollow">{e(a["src_name"])}</a>'
           if a["src_url"] else f'Source : {e(a["src_name"])}')
    return (head(f'{a["title"]} | {NAME}', a["description"], url, extra) + header("../") +
            f'''<main class="band"><article class="art">
<p class="crumb"><a href="../index.html">Accueil</a> › <a href="../actualite/">Actualité</a> › {e(a["category"])}</p>
<span class="chip">{e(a["category"])}</span>
<h1>{e(a["title"])}</h1><p class="dek">{e(a["description"])}</p>
<p class="meta">Par la rédaction {NAME} · <time datetime="{a["dt"].isoformat()}">{ago(a)}</time> · {max(1, round(a["words"] / 220))} min de lecture</p>
<div class="hero">{thumb(a["teams"], 220, "")}</div>
<div class="body">{a["body"]}</div>
<p class="src">{src}. Article rédigé en français par {NAME} à partir de cette information.</p>
</article>
<section class="wrap" style="margin-top:40px"><h2>À lire aussi</h2><div class="grid g3">{"".join(card(x, "../") for x in related)}</div></section>
</main>{footer()}</body></html>''')


def list_page(arts):
    url = f"{SITE}/actualite/"
    return (head(f"Actualité NFL et football américain | {NAME}",
                 "Toutes les actualités NFL en français : transferts, blessures, résultats et analyses.", url) +
            header("../") +
            f'<main class="band"><div class="wrap"><h1 style="font-size:clamp(32px,5vw,48px);margin:0 0 20px">Actualité du football américain</h1>'
            f'<div class="grid g3">{"".join(card(a, "../") for a in arts)}</div></div></main>{footer()}</body></html>')


def home(arts):
    t = (ROOT / "template-home.html").read_text(encoding="utf-8")
    lead, side, rest = arts[:1], arts[1:4], arts[4:10]
    lead_html = ""
    if lead:
        a = lead[0]
        lead_html = (f'<a class="card" href="articles/{a["slug"]}.html" style="text-decoration:none">{thumb(a["teams"], 260)}'
                     f'<div class="pad"><span class="chip">{e(a["category"])}</span><h3 style="font-size:30px;margin:8px 0">{e(a["title"])}</h3>'
                     f'<p style="margin:0">{e(a["description"])}</p><p class="meta" style="margin:8px 0 0">{ago(a)}</p></div></a>')
        lead_html += '<div class="side">' + "".join(
            f'<a class="card" href="articles/{x["slug"]}.html" style="text-decoration:none">{thumb(x["teams"])}'
            f'<div class="pad" style="padding:10px 12px"><span class="chip">{e(x["category"])}</span>'
            f'<div style="font-weight:700;margin-top:4px">{e(x["title"])}</div><div class="meta">{ago(x)}</div></div></a>' for x in side) + "</div>"
    news = "".join(card(a, "") for a in rest) or '<p class="meta">Les prochains articles arrivent bientôt.</p>'
    upd = fr_date(arts[0]["dt"]) if arts else fr_date(dt.date.today())
    return (t.replace("{{SITE}}", SITE).replace("{{LEAD}}", lead_html).replace("{{NEWS}}", news)
             .replace("{{UPDATED}}", upd).replace('href="https://www.facebook.com/"', f'href="{CFG["facebook_url"]}"'))


def sitemaps(arts):
    now = dt.datetime.now(dt.timezone.utc)
    urls = [(SITE + "/", arts[0]["dt"] if arts else now), (SITE + "/actualite/", arts[0]["dt"] if arts else now)]
    urls += [(f"{SITE}/articles/{a['slug']}.html", a["dt"]) for a in arts]
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(
        f"  <url><loc>{e(u)}</loc><lastmod>{d.isoformat()}</lastmod></url>\n" for u, d in urls) + "</urlset>\n"
    recent = [a for a in arts if (now - a["dt"]).total_seconds() < 2 * 86400] or arts[:5]
    news = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">\n' + "".join(
                f"  <url><loc>{SITE}/articles/{a['slug']}.html</loc><news:news><news:publication><news:name>{NAME}</news:name>"
                f"<news:language>fr</news:language></news:publication><news:publication_date>{a['dt'].isoformat()}</news:publication_date>"
                f"<news:title>{e(a['title'])}</news:title></news:news></url>\n" for a in recent) + "</urlset>\n")
    rss = ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel>'
           f"<title>{NAME}</title><link>{SITE}/</link><description>Actualité du football américain en français</description><language>fr</language>\n" +
           "".join(f"<item><title>{e(a['title'])}</title><link>{SITE}/articles/{a['slug']}.html</link><guid>{SITE}/articles/{a['slug']}.html</guid>"
                   f"<pubDate>{a['dt'].strftime('%a, %d %b %Y %H:%M:%S %z')}</pubDate><description>{e(a['description'])}</description></item>\n" for a in arts[:30]) +
           "</channel></rss>\n")
    robots = f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\nSitemap: {SITE}/news-sitemap.xml\n"
    return sm, news, rss, robots


def main():
    arts = load()
    (ROOT / "articles").mkdir(exist_ok=True)
    (ROOT / "actualite").mkdir(exist_ok=True)
    for old in (ROOT / "articles").glob("*.html"):
        old.unlink()
    for a in arts:
        (ROOT / "articles" / f"{a['slug']}.html").write_text(article_page(a, arts), encoding="utf-8")
    (ROOT / "actualite" / "index.html").write_text(list_page(arts), encoding="utf-8")
    (ROOT / "index.html").write_text(home(arts), encoding="utf-8")
    sm, news, rss, robots = sitemaps(arts)
    (ROOT / "sitemap.xml").write_text(sm, encoding="utf-8")
    (ROOT / "news-sitemap.xml").write_text(news, encoding="utf-8")
    (ROOT / "rss.xml").write_text(rss, encoding="utf-8")
    (ROOT / "robots.txt").write_text(robots, encoding="utf-8")
    (ROOT / ".nojekyll").write_text("", encoding="utf-8")
    print(f"OK : {len(arts)} article(s) générés.")


if __name__ == "__main__":
    main()
