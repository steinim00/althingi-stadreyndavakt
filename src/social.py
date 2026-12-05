"""Sækir fylgjendatölur flokkanna á Instagram og Facebook (Meta Graph API) einu sinni á dag.

Án lykla (IG_USER_ID + IG_TOKEN, FB_TOKEN) gerist ekkert. TikTok hefur ekkert opinbert API
fyrir þetta og er skráð handvirkt í data/social.json undir "tiktok".
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

GRAPH = "https://graph.facebook.com/" + os.environ.get("GRAPH_VERSION", "v27.0")


def _get(path: str, params: dict):
    url = f"{GRAPH}/{path}?{urllib.parse.urlencode(params)}"
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        print(f"Meta HTTP {e.code} fyrir {path}: {e.read().decode()[:200]}", file=sys.stderr)
    except Exception as e:  # ein tala sem brotnar má ekki stöðva keyrsluna
        print(f"Meta villa fyrir {path}: {type(e).__name__}", file=sys.stderr)
    return None


def instagram(username: str, env) -> int | None:
    uid, tok = env.get("IG_USER_ID"), env.get("IG_TOKEN")
    if not (uid and tok and username):
        return None
    d = _get(uid, {"fields": f"business_discovery.username({username}){{followers_count}}",
                   "access_token": tok})
    n = ((d or {}).get("business_discovery") or {}).get("followers_count")
    return n if isinstance(n, int) else None


def facebook(page: str, env) -> int | None:
    tok = env.get("FB_TOKEN")
    if not (tok and page):
        return None
    d = _get(page, {"fields": "followers_count,fan_count", "access_token": tok}) or {}
    n = d.get("followers_count", d.get("fan_count"))
    return n if isinstance(n, int) else None


def update(root: Path, env=os.environ, today: str | None = None) -> bool:
    """Skilar True ef data/social.json breyttist."""
    p = root / "data" / "social.json"
    if not p.exists() or not (env.get("IG_TOKEN") or env.get("FB_TOKEN")):
        return False
    d = json.loads(p.read_text("utf-8"))
    today = today or date.today().isoformat()
    if d.get("last_attempt") == today:  # workflow keyrir á 5 mín fresti á þingdögum
        return False
    hist = [h for h in d.get("history", []) if h["date"] != today]
    for party in d["parties"]:
        for platform, fn, handle in (("instagram", instagram, party.get("instagram")),
                                     ("facebook", facebook, party.get("facebook"))):
            n = fn(handle, env) if handle else None
            if n is None:
                if handle:
                    print(f"Engin tala: {party['name']}/{platform}", file=sys.stderr)
                continue
            hist.append({"date": today, "party": party["name"], "platform": platform, "count": n})
    d["history"] = sorted(hist, key=lambda h: (h["date"], h["party"], h["platform"]))
    d["last_attempt"] = today
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), "utf-8")
    return True
