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
    p = root / "data" / "social.json"
    d = json.loads(p.read_text("utf-8")) if p.exists() else {"parties": [], "history": [], "tiktok": {}}
    latest: dict = {}
    for h in d.get("history", []):
        k = (h["party"], h["platform"])
        if k not in latest or h["date"] >= latest[k][1]:
            latest[k] = (h["count"], h["date"])
    for party, t in (d.get("tiktok") or {}).items():
        if isinstance(t.get("count"), int):
            latest[(party, "tiktok")] = (t["count"], t.get("as_of") or "")
    names = [x["name"] for x in d.get("parties", [])]
    rows = []
    for n in names:
        v = {pl: latest.get((n, pl)) for pl, _ in PLATFORMS}
        rows.append((n, v, sum(x[0] for x in v.values() if x)))
    if not any(r[2] for r in rows):
        return ('<p class="fy-note">Engar tölur hafa verið skráðar enn. Instagram og Facebook sækjast sjálfkrafa '
                'þegar aðgangslyklar hafa verið settir upp (sjá README), TikTok er skráð handvirkt í '
                '<code>data/social.json</code>.</p>')
    rows.sort(key=lambda r: -r[2])
    mps = _mps(root, latest)
    def cell(x):
        if not x:
            return '<td class="r">—</td>'
        t = f' title="{pretty(x[1])}"' if x[1] else ""
        return f'<td class="r"{t}>{thousands(x[0])}</td>'
    def party_rows(n, v, t):
        m = mps.get(n)
        tog = ' class="fy-party" tabindex="0" role="button" aria-expanded="false"' if m else ""
        arrow = '<span class="fy-arrow" aria-hidden="true">▸</span>' if m else ""
        out = (f'<tr{tog} data-p="{E(n)}"><td>{arrow}{_name(root, n)}</td>'
               + "".join(cell(v[pl]) for pl, _ in PLATFORMS)
               + f'<td class="r"><b>{thousands(t) if t else "—"}</b></td></tr>')
        if m:
            for mp, c, when in m["rows"]:
                out += (f'<tr class="fy-mp" data-of="{E(n)}" hidden><td class="fy-mpname">{E(mp)}</td>'
                        f'<td class="r" title="{pretty(when)}">{thousands(c)}</td><td class="r">—</td><td class="r">—</td>'
                        f'<td class="r">{thousands(c)}</td></tr>')
            out += (f'<tr class="fy-mp fy-mpnote" data-of="{E(n)}" hidden><td colspan="5">'
                    f'{m["with"]} af {m["total"]} þingmönnum með skráðan Instagram-aðgang</td></tr>')
        return out
    body = "".join(party_rows(n, v, t) for n, v, t in rows)
    head = "".join(f'<th class="r">{lbl}</th>' for _, lbl in PLATFORMS)
    return (f'<div class="tablewrap"><table><thead><tr><th>Flokkur</th>{head}<th class="r">Samtals</th></tr></thead>'
            f'<tbody>{body}</tbody></table></div>'
            '<p class="fy-note">— þýðir að tala vantar. Dagsetning hverrar tölu sést þegar bendill er yfir henni.</p>')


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
        '<div class="uq-title"><h1 class="page-h">Fylgjendur á samfélagsmiðlum</h1></div>\n'
        f'<section class="card fy-card"><h3>Instagram, Facebook og TikTok</h3>{_social(root)}</section>\n'
        f'{_activity(root)}'
        '<script>document.querySelectorAll("tr.fy-party").forEach(function(r){function t(){var o=r.getAttribute("aria-expanded")!=="true";'
        'r.setAttribute("aria-expanded",o);r.querySelector(".fy-arrow").textContent=o?"▾":"▸";'
        'document.querySelectorAll("tr.fy-mp").forEach(function(x){if(x.dataset.of===r.dataset.p)x.hidden=!o})}'
        'r.addEventListener("click",t);r.addEventListener("keydown",function(e){if(e.key==="Enter"||e.key===" "){e.preventDefault();t()}})})</script>\n'
        '<p class="fy-note fy-src">Tölur um Instagram og Facebook koma úr Meta Graph API, TikTok er skráð handvirkt.</p>'
    )
