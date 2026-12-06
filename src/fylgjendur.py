"""Fylgjendur-flipinn: fylgjendur flokkanna á Instagram, Facebook og TikTok."""
import html
import json
from datetime import datetime
from pathlib import Path

E = html.escape
MONTHS = ["janúar", "febrúar", "mars", "apríl", "maí", "júní", "júlí", "ágúst",
          "september", "október", "nóvember", "desember"]
PLATFORMS = (("instagram", "Instagram"), ("facebook", "Facebook"), ("tiktok", "TikTok"))


def thousands(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def pretty(iso: str) -> str:
    d = datetime.strptime(iso, "%Y-%m-%d")
    return f"{d.day}. {MONTHS[d.month - 1]} {d.year}"


# Merki flokka eru þau sömu og á öðrum flipum (docs/flokkar/); vantar merki sést bara nafnið.
LOGO = {"Samfylkingin": "samfylkingin", "Viðreisn": "vidreisn", "Flokkur fólksins": "flokkur-folksins",
        "Sjálfstæðisflokkur": "sjalfstaedisflokkurinn", "Framsóknarflokkur": "framsoknarflokkurinn",
        "Miðflokkurinn": "midflokkurinn"}


def _name(root: Path, n: str) -> str:
    slug = LOGO.get(n)
    img = ""
    if slug and (root / "docs" / "flokkar" / f"{slug}.png").exists():
        img = f'<img class="fy-logo" src="flokkar/{slug}.png" alt="" loading="lazy">'
    return f'<span class="fy-name">{img}<span>{E(n)}</span></span>'


def _mps(root: Path, latest: dict) -> dict:
    """Þingmenn eftir þingflokki: {flokkur: {rows: [(nafn, fylgjendur, dags)], with, total}}."""
    p = root / "data" / "thingmenn.json"
    if not p.exists():
        return {}
    out: dict = {}
    for mp in json.loads(p.read_text("utf-8")).get("mps", []):
        o = out.setdefault(mp["party"], {"rows": [], "with": 0, "total": 0})
        o["total"] += 1
        v = latest.get((mp["name"], "instagram"))
        if v:
            o["rows"].append((mp["name"], v[0], v[1]))
            o["with"] += 1
    for o in out.values():
        o["rows"].sort(key=lambda r: -r[1])
    return {k: v for k, v in out.items() if v["with"]}


def _social(root: Path) -> str:
    """Instagram-fylgjendur eftir flokkum; smellt á flokk sýnir þingmenn hans."""
    p = root / "data" / "social.json"
    d = json.loads(p.read_text("utf-8")) if p.exists() else {"parties": [], "history": []}
    latest: dict = {}
    for h in d.get("history", []):
        if h["platform"] != "instagram":
            continue
        k = (h["party"], "instagram")
        if k not in latest or h["date"] >= latest[k][1]:
            latest[k] = (h["count"], h["date"])
    rows = [(x["name"], latest.get((x["name"], "instagram"))) for x in d.get("parties", [])]
    if not any(v for _, v in rows):
        return ('<p class="fy-note">Engar tölur hafa verið skráðar enn. Instagram sækist sjálfkrafa '
                'þegar aðgangslykill hefur verið settur upp (sjá README).</p>')
    rows.sort(key=lambda r: -(r[1][0] if r[1] else 0))
    mps = _mps(root, latest)

    def party_rows(n, v):
        m = mps.get(n)
        tog = ' class="fy-party" tabindex="0" role="button" aria-expanded="false"' if m else ""
        arrow = '<span class="fy-arrow" aria-hidden="true">▸</span>' if m else ""
        num = (f'<td class="r" title="{pretty(v[1])}"><b>{thousands(v[0])}</b></td>' if v
               else '<td class="r">—</td>')
        out = f'<tr{tog} data-p="{E(n)}"><td>{arrow}{_name(root, n)}</td>{num}</tr>'
        if m:
            for mp, c, when in m["rows"]:
                out += (f'<tr class="fy-mp" data-of="{E(n)}" hidden><td class="fy-mpname">{E(mp)}</td>'
                        f'<td class="r" title="{pretty(when)}">{thousands(c)}</td></tr>')
            out += (f'<tr class="fy-mp fy-mpnote" data-of="{E(n)}" hidden><td colspan="2">'
                    f'{m["with"]} af {m["total"]} þingmönnum með skráðan Instagram-aðgang</td></tr>')
        return out
    body = "".join(party_rows(n, v) for n, v in rows)
    return (f'<div class="tablewrap"><table><thead><tr><th>Flokkur</th><th class="r">Fylgjendur á Instagram</th></tr></thead>'
            f'<tbody>{body}</tbody></table></div>'
            '<p class="fy-note">Smelltu á flokk til að sjá þingmenn hans. — þýðir að tala vantar. '
            'Dagsetning hverrar tölu sést þegar bendill er yfir henni.</p>')


def _activity(root: Path) -> str:
    p = root / "data" / "social.json"
    d = json.loads(p.read_text("utf-8")) if p.exists() else {}
    names = {x["name"] for x in d.get("parties", [])}
    act = {k: v for k, v in (d.get("activity") or {}).items() if k in names}
    if not act:
        return ""
    fol = {}
    for h in d.get("history", []):
        if h["platform"] == "instagram" and h["date"] >= fol.get(h["party"], ("", 0))[0]:
            fol[h["party"]] = (h["date"], h["count"])
    def num(x, dec=1):
        return "—" if x is None else (f"{x:.{dec}f}".replace(".", ",") if dec else str(int(x)))
    rows = []
    for n, a in act.items():
        f = fol.get(n, ("", 0))[1]
        eng = ((a.get("likes") or 0) + (a.get("comments") or 0)) / f * 100 if f and a.get("likes") is not None else None
        rows.append((n, a, eng))
    rows.sort(key=lambda r: -r[1]["posts"])
    body = "".join(
        f'<tr><td>{_name(root, n)}</td><td class="r">{a["posts"]}</td>'
        f'<td class="r">{num(a["posts"] * 7 / a["days"])}</td><td class="r">{num(a.get("likes"))}</td>'
        f'<td class="r">{num(a.get("comments"))}</td><td class="r">{num(eng)}{"" if eng is None else " %"}</td>'
        f'<td class="r">{a.get("reels", a.get("videos", 0))}</td>'
        f'<td class="r">{"—" if a.get("reel_views") is None else thousands(a["reel_views"])}</td></tr>' for n, a, eng in rows)
    when = max(a["date"] for a in act.values())
    return ('<section class="card fy-card"><h3>Virkni á Instagram síðustu 30 daga</h3>'
            '<div class="tablewrap"><table><thead><tr><th>Flokkur</th><th class="r">Færslur</th>'
            '<th class="r">Á viku</th><th class="r">Líkar við (meðaltal)</th><th class="r">Athugasemdir (meðaltal)</th>'
            '<th class="r">Þátttaka</th><th class="r">Reels</th><th class="r">Áhorf á Reels (meðaltal)</th></tr></thead>'
            f'<tbody>{body}</tbody></table></div>'
            '<p class="fy-note">Þátttaka = meðaltal líkara og athugasemda á færslu sem hlutfall af fylgjendum. '
            'Færslur þar sem fjöldi líkara er falinn eru ekki teknar með í meðaltalið. Reels eru talin með í færslufjöldanum. '
            f'Uppfært {pretty(when)}.</p></section>\n')


def page(root: Path) -> str:
    return (
        '<div class="uq-title"><h1 class="page-h">Fylgjendur á Instagram</h1></div>\n'
        f'<section class="card fy-card"><h3>Fylgjendur á Instagram</h3>{_social(root)}</section>\n'
        f'{_activity(root)}'
        '<script>document.querySelectorAll("tr.fy-party").forEach(function(r){function t(){var o=r.getAttribute("aria-expanded")!=="true";'
        'r.setAttribute("aria-expanded",o);r.querySelector(".fy-arrow").textContent=o?"▾":"▸";'
        'document.querySelectorAll("tr.fy-mp").forEach(function(x){if(x.dataset.of===r.dataset.p)x.hidden=!o})}'
        'r.addEventListener("click",t);r.addEventListener("keydown",function(e){if(e.key==="Enter"||e.key===" "){e.preventDefault();t()}})})</script>\n'
        '<p class="fy-note fy-src">Tölur koma úr Instagram Graph API (Business Discovery) og uppfærast daglega.</p>'
    )
