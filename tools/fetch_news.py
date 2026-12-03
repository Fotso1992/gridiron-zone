"""Liste les actus NFL récentes de Google News pas encore traitées.

Usage :
  python tools/fetch_news.py            -> affiche les sujets des dernières 24 h non traités
  python tools/fetch_news.py --mark "Titre exact"   -> marque un sujet comme traité
"""
import datetime as dt
import email.utils
import json
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
COV = ROOT / "data" / "covered.json"


def covered():
    return json.loads(COV.read_text(encoding="utf-8"))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    data = covered()
    if len(sys.argv) > 2 and sys.argv[1] == "--mark":
        data["covered"].append({"title": sys.argv[2], "at": dt.datetime.now(dt.timezone.utc).isoformat()})
        data["covered"] = data["covered"][-500:]
        COV.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        print("Marqué :", sys.argv[2])
        return
    req = urllib.request.Request(CFG["google_news_rss"], headers={"User-Agent": "Mozilla/5.0 (news reader)"})
    root = ET.fromstring(urllib.request.urlopen(req, timeout=30).read())
    done = {c["title"] for c in data["covered"]}
    now = dt.datetime.now(dt.timezone.utc)
    today = sum(1 for c in data["covered"] if dt.datetime.fromisoformat(c["at"]) > now - dt.timedelta(hours=24))
    print(f"Articles publiés ces dernières 24 h : {today} / {CFG['max_articles_per_day']}")
    for it in root.iter("item"):
        title = it.findtext("title") or ""
        when = email.utils.parsedate_to_datetime(it.findtext("pubDate"))
        if title in done or now - when > dt.timedelta(hours=24):
            continue
        print(f"- [{when:%Y-%m-%d %H:%M} UTC] {title}\n  {it.findtext('link')}")


if __name__ == "__main__":
    main()
