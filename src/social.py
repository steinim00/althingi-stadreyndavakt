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


LIMITED = {"hit": False, "bad": False}  # Meta læsir appinu tímabundið ef of margar fyrirspurnir koma (kóði 4/17/32/613)


def _get(path: str, params: dict):
    url = f"{GRAPH}/{path}?{urllib.parse.urlencode(params)}"
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        print(f"Meta HTTP {e.code} fyrir {path}: {body[:200]}", file=sys.stderr)
        if '"code":110,' in body.replace(" ", ""):  # aðgangur er ekki Business/Creator: ekkert að reyna aftur
            LIMITED["bad"] = True
        if any(f'"code":{c},' in body.replace(" ", "") for c in (4, 17, 32, 613)):
            LIMITED["hit"] = True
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
    posts, after, followers = [], None, None
    fields = ["timestamp,like_count,comments_count,media_type,media_product_type,view_count",
              "timestamp,like_count,comments_count,media_type,media_product_type",
              "timestamp,like_count,comments_count,media_type"]
    for _ in range(max_pages):
        m = "media.limit(50)" + (f".after({after})" if after else "")
        d = None
        for fl in fields:  # view_count gæti vantað eða verið bannað: reyna einfaldari lista
            if LIMITED["hit"] or LIMITED["bad"]:
                return None
            d = _get(uid, {"fields": f"business_discovery.username({username}){{followers_count,{m}{{{fl}}}}}",
                           "access_token": tok})
            if d is not None:
                fields = fields[fields.index(fl):]
                break
        if d is None:
            return None
        bd = (d or {}).get("business_discovery") or {}
        if isinstance(bd.get("followers_count"), int):
            followers = bd["followers_count"]
        media = bd.get("media") or {}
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
    return {"date": today, "days": days, "followers": followers, "posts": len(recent),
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


def _deepdive(root: Path, env) -> None:
    """Einskiptis greining: allar færslur aðganga frá ákveðinni dagsetningu (data/deepdive_request.json)."""
    req = root / "data" / "deepdive_request.json"
    if not req.exists():
        return
    r = json.loads(req.read_text("utf-8"))
    uid, tok = env.get("IG_USER_ID"), env.get("IG_TOKEN")
    cutoff = datetime.fromisoformat(r["since"]).replace(tzinfo=timezone.utc)
    for handle in r.get("instagram") if isinstance(r.get("instagram"), list) else [r["instagram"]]:
        posts, after, followers, ok = [], None, None, True
        for _ in range(30):
            if LIMITED["hit"]:
                ok = False
                break
            m = "media.limit(50)" + (f".after({after})" if after else "")
            d = _get(uid, {"fields": f"business_discovery.username({handle}){{followers_count,{m}"
                                     "{timestamp,like_count,comments_count,media_product_type,media_type,permalink,caption}}",
                           "access_token": tok})
            if d is None:
                print(f"deepdive mistókst: {handle}", file=sys.stderr)
                ok = False
                break
            bd = d.get("business_discovery") or {}
            followers = bd.get("followers_count", followers)
            media = bd.get("media") or {}
            page = media.get("data") or []
            posts += page
            after = ((media.get("paging") or {}).get("cursors") or {}).get("after")
            stamps = [t for t in (_ts(x.get("timestamp")) for x in page) if t]
            if not page or not after or (stamps and min(stamps) < cutoff):
                break
        if not ok:
            continue
        posts = [x for x in posts if (t := _ts(x.get("timestamp"))) and t >= cutoff]
        (root / "data" / f"deepdive_{handle}.json").write_text(json.dumps(
            {"instagram": handle, "since": r["since"], "followers": followers, "posts": posts},
            ensure_ascii=False, indent=1), "utf-8")
    req.unlink()


def update(root: Path, env=os.environ, today: str | None = None) -> bool:
    """Skilar True ef data/social.json breyttist. Gamlar tölur eru aldrei þurrkaðar þótt sókn mistakist."""
    p = root / "data" / "social.json"
    if not p.exists() or not (env.get("IG_TOKEN") or env.get("FB_TOKEN")):
        return False
    d = json.loads(p.read_text("utf-8"))
    today = today or date.today().isoformat()
    _deepdive(root, env)
    if d.get("last_attempt") == today:  # workflow keyrir á 5 mín fresti á þingdögum
        return False
    LIMITED["hit"] = False
    hist = {(h["date"], h["party"], h["platform"]): h for h in d.get("history", [])}
    activity = d.setdefault("activity", {})

    def ig(name: str, handle: str):
        """Ein fyrirspurn á aðgang: fylgjendur + virkni. Skilar fylgjendum eða None."""
        if not handle or LIMITED["hit"]:
            return
        LIMITED["bad"] = False
        a = instagram_activity(handle, env, today)
        n = a.get("followers") if a else None
        if n is None and not LIMITED["hit"] and not LIMITED["bad"]:
            n = instagram(handle, env)
        if a:
            activity[name] = a
        if n is None:
            print(f"Engin tala: {name}", file=sys.stderr)
            return
        hist[(today, name, "instagram")] = {"date": today, "party": name, "platform": "instagram", "count": n}

    for party in d["parties"]:
        ig(party["name"], party.get("instagram"))
        if party.get("facebook") and not LIMITED["hit"]:
            n = facebook(party["facebook"], env)
            if n is not None:
                hist[(today, party["name"], "facebook")] = {"date": today, "party": party["name"],
                                                            "platform": "facebook", "count": n}
    mp_path = root / "data" / "thingmenn.json"
    if mp_path.exists():  # þingmenn með skráðan Instagram-aðgang (Business/Creator)
        for mp in json.loads(mp_path.read_text("utf-8")).get("mps", []):
            ig(mp["name"], mp.get("instagram"))
    for e in d.get("extras", []):  # aðgangar til samanburðar, ekki sýndir í töflunni
        ig(e["name"], e.get("instagram"))
    d["history"] = sorted(hist.values(), key=lambda h: (h["date"], h["party"], h["platform"]))
    if LIMITED["hit"]:
        print("Meta takmarkaði fyrirspurnir; reyni aftur í næstu keyrslu.", file=sys.stderr)
    else:
        d["last_attempt"] = today
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), "utf-8")
    return True
