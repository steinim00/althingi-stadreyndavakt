"""Fylgi-flipinn: fylgi í könnunum og fylgjendur flokkanna á samfélagsmiðlum."""
import html
import json
from datetime import datetime
from pathlib import Path

E = html.escape
MONTHS = ["janúar", "febrúar", "mars", "apríl", "maí", "júní", "júlí", "ágúst",
          "september", "október", "nóvember", "desember"]
MON_SHORT = ["jan.", "feb.", "mars", "apr.", "maí", "júní", "júlí", "ágú.", "sep.", "okt.", "nóv.", "des."]
COLORS = {
    "Samfylkingin": "#b5342a", "Sjálfstæðisflokkur": "#2f5f9e", "Miðflokkurinn": "#1f6f6b",
    "Viðreisn": "#c9792b", "Framsóknarflokkur": "#7a9a2e", "Vinstri græn": "#2d5a40",
    "Flokkur fólksins": "#c9a227", "Sósíalistaflokkurinn": "#7b1d3a", "Píratar": "#6a4c93",
}
PLATFORMS = (("instagram", "Instagram"), ("facebook", "Facebook"), ("tiktok", "TikTok"))


def num(x: float) -> str:
    return f"{x:.1f}".replace(".", ",")


def signed(x: float) -> str:
    return ("+" if x > 0 else "−" if x < 0 else "") + num(abs(x))


def thousands(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def pretty(iso: str) -> str:
    d = datetime.strptime(iso, "%Y-%m-%d")
    return f"{d.day}. {MONTHS[d.month - 1]} {d.year}"


def _bars(rows: list) -> str:
    top = max(32.0, max(r["percent"] for r in rows))
    out = []
    for r in rows:
        c = COLORS.get(r["party"], "#5e5440")
        out.append(
            f'<div class="fy-row"><span class="fy-n">{E(r["party"])}</span>'
            f'<span class="fy-track" title="Kosningar 2024: {num(r["election2024"])}%">'
            f'<span class="fy-fill" style="width:{r["percent"] / top * 100:.1f}%;background:{c}"></span>'
            f'<span class="fy-tick" style="left:{r["election2024"] / top * 100:.1f}%"></span></span>'
            f'<b>{num(r["percent"])}%</b></div>')
    return "\n".join(out)


def _table(rows: list) -> str:
    body = "".join(
        f'<tr><td>{E(r["party"])}</td><td class="r">{num(r["percent"])}</td>'
        f'<td class="r">{signed(r["change"])}</td><td class="r">{num(r["election2024"])}</td>'
        f'<td class="r">{r["seats"]}</td></tr>' for r in rows)
    return ('<div class="tablewrap"><table><thead><tr><th>Flokkur</th><th class="r">Fylgi, %</th>'
            '<th class="r">Breyting, stig</th><th class="r">Kosn. 2024, %</th><th class="r">Þingsæti*</th></tr></thead>'
            f'<tbody>{body}</tbody></table></div>')


def _trend(polls: list) -> str:
    parties = [k for k in polls[0] if k not in ("institute", "date")]
    ds = [datetime.strptime(p["date"], "%Y-%m-%d") for p in polls]
    W, H, ml, mr, mt, mb = 720, 300, 40, 14, 10, 28
    t0, t1 = ds[0].toordinal(), ds[-1].toordinal()
    X = lambda d: ml + (d.toordinal() - t0) / max(1, t1 - t0) * (W - ml - mr)
    Y = lambda v: H - mb - v / 35 * (H - mt - mb)
    s = [f'<svg class="fy-svg" viewBox="0 0 {W} {H}" role="img" '
         'aria-label="Línurit: þróun á fylgi flokka í könnunum Gallup og Maskínu frá ágúst">']
    for t in (0, 10, 20, 30):
        s.append(f'<line x1="{ml}" x2="{W - mr}" y1="{Y(t):.1f}" y2="{Y(t):.1f}" class="fy-grid"/>'
                 f'<text x="{ml - 6}" y="{Y(t) + 4:.1f}" text-anchor="end">{t}%</text>')
    seen = set()
    for d in ds:
        k = (d.year, d.month)
        if k not in seen:
            seen.add(k)
            m = datetime(d.year, d.month, 1)
            x = max(ml, X(m)) if m >= ds[0] else ml
            s.append(f'<text x="{x:.1f}" y="{H - 8}" text-anchor="{"start" if m < ds[0] else "middle"}">{MON_SHORT[d.month - 1]}</text>')
    for name in parties:
        c = COLORS.get(name, "#5e5440")
        pts = " ".join(f"{X(d):.1f},{Y(p[name]):.1f}" for d, p in zip(ds, polls))
        s.append(f'<polyline points="{pts}" fill="none" stroke="{c}" stroke-width="2"/>')
        for d, p in zip(ds, polls):
            fill = c if p["institute"] == "Gallup" else "var(--surface)"
            s.append(f'<circle cx="{X(d):.1f}" cy="{Y(p[name]):.1f}" r="3.6" fill="{fill}" stroke="{c}" stroke-width="2">'
                     f'<title>{E(name)}: {num(p[name])}% ({E(p["institute"])}, {pretty(p["date"])})</title></circle>')
    s.append("</svg>")
    legend = "".join(f'<li><i style="background:{COLORS.get(n, "#5e5440")}"></i>{E(n)}</li>' for n in parties)
    return "".join(s) + f'<ul class="fy-leg">{legend}</ul>'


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
    def cell(x):
        if not x:
            return '<td class="r">—</td>'
        t = f' title="{pretty(x[1])}"' if x[1] else ""
        return f'<td class="r"{t}>{thousands(x[0])}</td>'
    body = "".join(f'<tr><td>{E(n)}</td>' + "".join(cell(v[pl]) for pl, _ in PLATFORMS)
                   + f'<td class="r"><b>{thousands(t) if t else "—"}</b></td></tr>' for n, v, t in rows)
    head = "".join(f'<th class="r">{lbl}</th>' for _, lbl in PLATFORMS)
    return (f'<div class="tablewrap"><table><thead><tr><th>Flokkur</th>{head}<th class="r">Samtals</th></tr></thead>'
            f'<tbody>{body}</tbody></table></div>'
            '<p class="fy-note">— þýðir að tala vantar. Dagsetning hverrar tölu sést þegar bendill er yfir henni.</p>')


def page(root: Path) -> str:
    d = json.loads((root / "data" / "fylgi.json").read_text("utf-8"))
    lat = d["latest"]
    rows = lat["rows"]
    a, b, c = rows[0], rows[1], rows[2]
    lead = (f'{E(a["party"])} er stærst með {num(a["percent"])}% í nýjasta Þjóðarpúlsi {E(lat["institute"])}, '
            f'{E(b["party"])} fylgir með {num(b["percent"])}% og {E(c["party"])} með {num(c["percent"])}%.')
    return (
        '<div class="uq-title"><h1 class="page-h">Fylgi flokkanna</h1></div>\n'
        f'<section class="card fy-card"><h3>Fylgi í nýjustu könnun</h3>'
        f'<p class="fy-lead">{lead}</p>'
        f'<p class="fy-note">{E(lat["institute"])}, {pretty(lat["date"])}, úrtak {thousands(lat["sample"])}. '
        'Svarta strikið sýnir úrslit kosninganna 30. nóvember 2024.</p>'
        f'<div class="fy-bars">{_bars(rows)}</div></section>\n'
        f'<section class="card fy-card"><h3>Nánar</h3>{_table(rows)}'
        '<p class="fy-note">* Þingsætaspáin er meðaltal þriggja síðustu kannana með vélrænni úthlutun eftir reglu '
        'd’Hondt, ekki opinber spá. Flokkar með minna en 5% fylgi fá ekki sæti.</p></section>\n'
        f'<section class="card fy-card"><h3>Þróun frá ágúst</h3>'
        '<p class="fy-note">Fylltir punktar eru Gallup, holir Maskína. Bendill á punkti sýnir töluna.</p>'
        f'{_trend(d["polls"])}</section>\n'
        f'<section class="card fy-card"><h3>Fylgjendur á samfélagsmiðlum</h3>{_social(root)}</section>\n'
        f'<p class="fy-note fy-src">Heimild um könnunarfylgi: <a href="{E(d["link"])}">{E(d["source"])}</a>. '
        'Gallup og Maskína nota ólíkar aðferðir, svo hluti af mun milli kannana er aðferðamunur.</p>'
    )
