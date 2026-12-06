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
    """Þingmenn eftir þingflokki: {flokkur: {rows: [nafn], with, total}} (aðeins þeir með tölu)."""
    p = root / "data" / "thingmenn.json"
    if not p.exists():
        return {}
    out: dict = {}
    for mp in json.loads(p.read_text("utf-8")).get("mps", []):
        o = out.setdefault(mp["party"], {"rows": [], "with": 0, "total": 0})
        o["total"] += 1
        if latest.get((mp["name"], "instagram")):
            o["rows"].append(mp["name"])
            o["with"] += 1
    return {k: v for k, v in out.items() if v["with"]}


def _cols(f, a):
    """Gildi dálka fyrir einn aðila: [(sýnitexti, númer til röðunar | None)]."""
    posts = a["posts"] if a else None
    per_week = posts * 7 / a["days"] if a else None
    likes, coms = (a.get("likes"), a.get("comments")) if a else (None, None)
    eng = (likes + (coms or 0)) / f * 100 if (a and f and likes is not None) else None
    reels = (a.get("reels", a.get("videos", 0)) if a else None)
    rv = a.get("reel_views") if a else None

    def one(x, dec=1, suf=""):
        return ("—", None) if x is None else (f"{x:.{dec}f}".replace(".", ",") + suf, x)

    def whole(x):
        return ("—", None) if x is None else (thousands(x), x)
    return [whole(f), whole(posts), one(per_week), one(likes), one(coms), one(eng, 1, " %"), whole(reels), whole(rv)]


COLS = ("Fylgjendur", "Færslur", "Á viku", "Líkar við (meðaltal)", "Athugasemdir (meðaltal)", "Þátttaka",
        "Reels", "Áhorf á Reels (meðaltal)")

SORT_JS = """<script>(function(){var T=document.getElementById("fy-tbl");if(!T)return;var B=T.tBodies[0],H=T.tHead.rows[0].cells;
function val(r,i){var c=r.cells[i];return i===0?c.dataset.v:(c.dataset.v===""?null:parseFloat(c.dataset.v))}
function cmp(i,d){return function(a,b){var x=val(a,i),y=val(b,i);if(x===null&&y===null)return 0;if(x===null)return 1;if(y===null)return -1;
var r=i===0?x.localeCompare(y,"is"):x-y;return d*r}}
function sort(i,d){var P=[].slice.call(B.querySelectorAll("tr.fy-prow")).sort(cmp(i,d));
P.forEach(function(p){B.appendChild(p);var g=[].slice.call(B.querySelectorAll('tr.fy-mp[data-of="'+p.dataset.p.replace(/"/g,'\\"')+'"]'));
var n=g.filter(function(x){return x.classList.contains("fy-mpnote")});g.filter(function(x){return!x.classList.contains("fy-mpnote")}).sort(cmp(i,d)).concat(n).forEach(function(x){B.appendChild(x)})});
for(var k=0;k<H.length;k++){H[k].setAttribute("aria-sort",k===i?(d>0?"ascending":"descending"):"none");var m=H[k].querySelector(".fy-dir");if(m)m.textContent=k===i?(d>0?"▲":"▼"):""}}
var cur=1,dir=-1;for(var k=0;k<H.length;k++)(function(k){var b=H[k].querySelector("button");if(!b)return;
b.addEventListener("click",function(){if(cur===k)dir=-dir;else{cur=k;dir=k===0?1:-1}sort(cur,dir)})})(k);
document.querySelectorAll("tr.fy-party").forEach(function(r){function t(){var o=r.getAttribute("aria-expanded")!=="true";
r.setAttribute("aria-expanded",o);r.querySelector(".fy-arrow").textContent=o?"▾":"▸";
document.querySelectorAll("tr.fy-mp").forEach(function(x){if(x.dataset.of===r.dataset.p)x.hidden=!o})}
r.addEventListener("click",t);r.addEventListener("keydown",function(e){if(e.key==="Enter"||e.key===" "){e.preventDefault();t()}})});
sort(1,-1)})();</script>"""


def _social(root: Path) -> str:
    """Ein tafla: fylgjendur og virkni á Instagram. Smellt á flokk sýnir þingmenn, smellt á haus raðar."""
    p = root / "data" / "social.json"
    d = json.loads(p.read_text("utf-8")) if p.exists() else {"parties": [], "history": []}
    latest: dict = {}
    for h in d.get("history", []):
        if h["platform"] != "instagram":
            continue
        k = (h["party"], "instagram")
        if k not in latest or h["date"] >= latest[k][1]:
            latest[k] = (h["count"], h["date"])
    act = d.get("activity") or {}
    names = [x["name"] for x in d.get("parties", [])]
    if not any(latest.get((n, "instagram")) for n in names):
        return ('<p class="fy-note">Engar tölur hafa verið skráðar enn. Instagram sækist sjálfkrafa '
                'þegar aðgangslykill hefur verið settur upp (sjá README).</p>')
    mps = _mps(root, latest)

    def tds(name, label_html):
        v = latest.get((name, "instagram"))
        cells = _cols(v[0] if v else None, act.get(name))
        out = f'<td data-v="{E(name)}">{label_html}</td>'
        for i, (txt, num) in enumerate(cells):
            tip = f' title="{pretty(v[1])}"' if i == 0 and v else ""
            out += f'<td class="r" data-v="{"" if num is None else num}"{tip}>{txt}</td>'
        return out

    body = ""
    for n in names:
        m = mps.get(n)
        tog = ' fy-party" tabindex="0" role="button" aria-expanded="false' if m else ""
        arrow = f'<span class="fy-arrow" aria-hidden="true">{"▸" if m else ""}</span>'
        body += f'<tr class="fy-prow{tog}" data-p="{E(n)}">{tds(n, arrow + _name(root, n))}</tr>'
        if m:
            for mp in m["rows"]:
                body += f'<tr class="fy-mp" data-of="{E(n)}" hidden>{tds(mp, E(mp))}</tr>'
            body += (f'<tr class="fy-mp fy-mpnote" data-of="{E(n)}" hidden><td colspan="{len(COLS) + 1}">'
                     f'{m["with"]} af {m["total"]} þingmönnum með skráðan Instagram-aðgang</td></tr>')
    head = ('<th aria-sort="none"><button type="button" class="fy-sort">Flokkur <span class="fy-dir"></span></button></th>'
            + "".join(f'<th class="r" aria-sort="none"><button type="button" class="fy-sort">{c} <span class="fy-dir"></span></button></th>'
                      for c in COLS))
    when = max([a["date"] for a in act.values() if a.get("date")] or [""])
    upd = f" Virkni síðustu 30 daga, uppfært {pretty(when)}." if when else ""
    return (f'<div class="tablewrap"><table id="fy-tbl"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'
            '<p class="fy-note">Smelltu á dálkahaus til að raða (aftur til að snúa við) og á flokk til að sjá þingmenn hans. '
            'Þátttaka = meðaltal líkara og athugasemda á færslu sem hlutfall af fylgjendum. '
            'Færslur þar sem fjöldi líkara er falinn eru ekki teknar með í meðaltalið, og Reels eru talin með í færslufjölda. '
            f'— þýðir að tala vantar.{upd}</p>{SORT_JS}')


def page(root: Path) -> str:
    return (
        '<div class="uq-title"><h1 class="page-h">Fylgjendur á Instagram</h1></div>\n'
        f'<section class="card fy-card"><h3>Fylgjendur og virkni á Instagram</h3>{_social(root)}</section>\n'
        '<p class="fy-note fy-src">Tölur koma úr Instagram Graph API (Business Discovery) og uppfærast daglega.</p>'
    )
