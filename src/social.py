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
from datetime import date, datetime, timedelta, timezone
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


def _ts(v: str):
    try:
        return datetime.strptime(v, "%Y-%m-%dT%H:%M:%S%z")
    except (TypeError, ValueError):
        return None


def instagram_activity(username: str, env, today: str, days: int = 30, max_pages: int = 6) -> dict | None:
    """Færslur síðustu `days` daga og meðaltal likes/comments (Business Discovery, aðeins talningar)."""
    uid, tok = env.get("IG_USER_ID"), env.get("IG_TOKEN")
    if not (uid and tok and username):
        return None
    cutoff = datetime.fromisoformat(today).replace(tzinfo=timezone.utc) - timedelta(days=days)
    posts, after = [], None
    fields = ["timestamp,like_count,comments_count,media_type,media_product_type,view_count",
              "timestamp,like_count,comments_count,media_type,media_product_type",
              "timestamp,like_count,comments_count,media_type"]
    for _ in range(max_pages):
        m = "media.limit(50)" + (f".after({after})" if after else "")
        d = None
        for fl in fields:  # view_count gæti vantað eða verið bannað: reyna einfaldari lista
            d = _get(uid, {"fields": f"business_discovery.username({username}){{{m}{{{fl}}}}}",
                           "access_token": tok})
            if d is not None:
                fields = fields[fields.index(fl):]
                break
        if d is None:
            return None
        media = (((d or {}).get("business_discovery") or {}).get("media") or {})
        page = media.get("data") or []
        posts += page
        stamps = [t for t in (_ts(x.get("timestamp")) for x in page) if t]
        after = ((media.get("paging") or {}).get("cursors") or {}).get("after")
        if not page or not after or (stamps and min(stamps) < cutoff):
            break
    recent = [x for x in posts if (t := _ts(x.get("timestamp"))) and t >= cutoff]
    likes = [x["like_count"] for x in recent if isinstance(x.get("like_count"), int)]
    coms = [x["comments_count"] for x in recent if isinstance(x.get("comments_count"), int)]
    reels = [x for x in recent if x.get("media_product_type") == "REELS"]
    views = [x["view_count"] for x in reels if isinstance(x.get("view_count"), int)]
    return {"date": today, "days": days, "posts": len(recent),
            "reels": len(reels), "reel_views": round(sum(views) / len(views)) if views else None,
            "likes": round(sum(likes) / len(likes), 1) if likes else None,
            "comments": round(sum(coms) / len(coms), 1) if coms else None,
            "videos": sum(1 for x in recent if x.get("media_type") == "VIDEO")}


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
    activity = d.setdefault("activity", {})
    for party in d["parties"]:
        for platform, fn, handle in (("instagram", instagram, party.get("instagram")),
                                     ("facebook", facebook, party.get("facebook"))):
            n = fn(handle, env) if handle else None
            if n is None:
                if handle:
                    print(f"Engin tala: {party['name']}/{platform}", file=sys.stderr)
                continue
            hist.append({"date": today, "party": party["name"], "platform": platform, "count": n})
        a = instagram_activity(party.get("instagram"), env, today) if party.get("instagram") else None
        if a:
            activity[party["name"]] = a
    mp_path = root / "data" / "thingmenn.json"
    if mp_path.exists():  # þingmenn með skráðan Instagram-aðgang (Business/Creator)
        for mp in json.loads(mp_path.read_text("utf-8")).get("mps", []):
            handle = mp.get("instagram")
            if not handle:
                continue
            n = instagram(handle, env)
            if n is None:
                print(f"Engin tala: þingmaður {mp['name']}", file=sys.stderr)
                continue
            hist.append({"date": today, "party": mp["name"], "platform": "instagram", "count": n})
            a = instagram_activity(handle, env, today)
            if a:
                activity[mp["name"]] = a
    d["history"] = sorted(hist, key=lambda h: (h["date"], h["party"], h["platform"]))
    d["last_attempt"] = today
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), "utf-8")
    return True
