"""Finds a freely licensed photo for an article.

Usage:
  python tools/find_image.py "Kenneth Walker III"        -> player / coach / stadium photos from Wikimedia Commons
  python tools/find_image.py "football stadium" --generic -> generic football photo (Unsplash if a key is set, else Commons)

Prints up to 5 candidates as ready-to-paste front matter lines:
  image, image_alt, image_credit, image_credit_url, image_license
Only licenses that allow commercial use with credit are returned (CC0, public domain, CC BY, CC BY-SA).
Unsplash needs an access key in the UNSPLASH_ACCESS_KEY environment variable or "unsplash_access_key" in config.json.
"""
import html
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
UA = {"User-Agent": "GridironZoneBot/1.0 (+https://fotso1992.github.io/gridiron-zone/about.html)"}
OK_LICENSE = re.compile(r"^(cc0|public domain|pd|cc by(-sa)? ?[\d.]*)", re.I)


def get(url, headers=None):
    """GET JSON, retrying on rate limits (HTTP 429) and temporary server errors."""
    import time
    import urllib.error
    for wait in (5, 15, 30, 60, None):
        try:
            req = urllib.request.Request(url, headers={**UA, **(headers or {})})
            return json.loads(urllib.request.urlopen(req, timeout=30).read())
        except urllib.error.HTTPError as err:
            if wait is None or err.code not in (429, 500, 502, 503, 504):
                raise
            retry = err.headers.get("Retry-After", "")
            time.sleep(int(retry) if retry.isdigit() and int(retry) <= 120 else wait)


def strip(t):
    return html.unescape(re.sub(r"<[^>]+>", "", t or "")).strip()


def commons(query, limit=5):
    params = {
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": "6",
        "gsrsearch": f"{query} filetype:bitmap", "gsrlimit": "20", "prop": "imageinfo",
        "iiprop": "url|extmetadata|size", "iiurlwidth": "1200",
    }
    data = get("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params))
    pages = sorted(data.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    out = []
    for p in pages:
        info = (p.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        lic = strip(meta.get("LicenseShortName", {}).get("value"))
        if not OK_LICENSE.match(lic) or "nc" in lic.lower() or "nd" in lic.lower():
            continue
        if info.get("width", 0) < 800:
            continue
        artist = strip(meta.get("Artist", {}).get("value")) or "Unknown author"
        desc = strip(meta.get("ImageDescription", {}).get("value"))[:120] or p["title"][5:].rsplit(".", 1)[0]
        out.append({
            "image": (info.get("thumburl") or info["url"]).split("?")[0],
            "image_alt": desc.replace("\n", " "),
            "image_credit": f"{artist[:80]} / Wikimedia Commons",
            "image_credit_url": info.get("descriptionurl", ""),
            "image_license": lic,
        })
        if len(out) >= limit:
            break
    return out


def unsplash(query, key, limit=5):
    data = get("https://api.unsplash.com/search/photos?" + urllib.parse.urlencode(
        {"query": query, "per_page": limit, "orientation": "landscape"}), {"Authorization": f"Client-ID {key}"})
    out = []
    for r in data.get("results", []):
        u = r["user"]
        ref = "?utm_source=gridiron_zone&utm_medium=referral"
        out.append({
            "image": r["urls"]["regular"],
            "image_alt": (r.get("alt_description") or query)[:120],
            "image_credit": f"{u['name']} / Unsplash",
            "image_credit_url": u["links"]["html"] + ref,
            "image_license": "Unsplash License",
            "download_location": r["links"]["download_location"],
        })
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    query = sys.argv[1]
    generic = "--generic" in sys.argv
    key = os.environ.get("UNSPLASH_ACCESS_KEY") or CFG.get("unsplash_access_key", "")
    if generic and key:
        res = unsplash(query, key)
    else:
        res = commons(query)
    if not res:
        print("NO_IMAGE_FOUND: try a shorter query (full player name, team name + stadium) or --generic.")
        return
    for i, r in enumerate(res, 1):
        print(f"--- candidate {i}")
        for k in ("image", "image_alt", "image_credit", "image_credit_url", "image_license"):
            print(f"{k}: {r[k]}")
        if r.get("download_location"):
            # Unsplash API guideline: register a download when a photo is used.
            print(f"# after choosing it, run: python tools/find_image.py --track \"{r['download_location']}\"")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--track":
        key = os.environ.get("UNSPLASH_ACCESS_KEY") or CFG.get("unsplash_access_key", "")
        get(sys.argv[2], {"Authorization": f"Client-ID {key}"})
        print("Download registered.")
    else:
        main()
