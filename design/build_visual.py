"""Myndrænni útgáfa af Morgunblaðs-útlitinu: tölur, súlur og skýr skil milli fullyrðingar og staðreyndar.
Notkun: python3 design/build_visual.py  (skrifar design/moggi-myndraent.html)"""
import json, html, re
from pathlib import Path
E = html.escape
ROOT = Path(__file__).resolve().parent.parent
f = json.loads((ROOT / "data/findings.json").read_text(encoding="utf-8"))
ag = json.loads((ROOT / "data/agenda.json").read_text(encoding="utf-8"))
by = {x["key"]: x for x in f}
wrong = sorted((x for x in f if x["status"] == "wrong"), key=lambda x: (not x.get("confirmed"), x["date"][::-1]))
conf = [x for x in wrong if x.get("confirmed")]
MONTHS = ["janúar","febrúar","mars","apríl","maí","júní","júlí","ágúst","september","október","nóvember","desember"]
def pretty(d):
    dd, mm, _ = d.split("."); return f"{int(dd)}. {MONTHS[int(mm)-1]}"
def srcs(x): return " · ".join(f'<a href="{E(s["url"])}">{E(s["title"])}</a>' for s in x["sources"][:2])
def party_color(p): return {"Viðreisn":"#ff9a3c","Flokkur fólksins":"#ffd43b","Samfylkingin":"#ff4d5d","Sjálfstæðisflokkurinn":"#29b6f6","Framsókn":"#5fbf7a","Miðflokkurinn":"#7aa7ff"}.get(p,"#ccc")
LET = {"Viðreisn":"C","Flokkur fólksins":"F","Samfylkingin":"S","Sjálfstæðisflokkurinn":"D","Framsókn":"B","Miðflokkurinn":"M"}
def chip(p): return f'<span class="chip" style="color:{party_color(p)}">x{LET.get(p,"?")}</span> {E(p)}'

def bars(title, rows, unit, maxv):
    """rows: (label, value, kind) kind: claim|fact|base"""
    h = 34 + 46 * len(rows)
    out = [f'<svg viewBox="0 0 470 {h}" class="chart" role="img" aria-label="{E(title)}"><text x="0" y="16" class="ct">{E(title)}</text>']
    for i, (lab, v, kind) in enumerate(rows):
        y = 30 + i * 46; w = 215 * v / maxv
        out.append(f'<text x="0" y="{y+13}" class="cl">{E(lab)}</text>')
        out.append(f'<rect x="190" y="{y}" width="{w:.1f}" height="24" class="b-{kind}"/>')
        out.append(f'<text x="{190+w+8:.1f}" y="{y+18}" class="cv">{v:g} {unit}</text>')
    out.append('</svg>')
    return "".join(out)

CH = {
 "seed-1": bars("Munur á vöxtum (prósentustig)", [("Fullyrðing: „1% lægri“", 1.0, "claim"), ("Staðreynd: 8,5% → 8,0%", 0.5, "fact")], "pp", 1.2),
 "seed-2": bars("Halli ríkissjóðs 2026 (ma.kr.)", [("Fjárlög 2026", 28, "base"), ("Opinbert mat nú", 67, "fact"), ("Fullyrðing (Stefán Vagn)", 90, "claim")], "ma.", 100),
}
def card(x, mini=False):
    tag = "STAÐFEST RANGT" if x.get("confirmed") else "LÍKLEGA RANGT"
    chart = CH.get(x["key"]) or (CH["seed-2"] if x["key"] == "5718e227cc13" else "")
    facts = x["facts"] if not mini else (x["facts"][:210].rsplit(" ", 1)[0] + "…" if len(x["facts"]) > 220 else x["facts"])
    return f'''<article class="card{' conf' if x.get('confirmed') else ''}">
<div class="tag"><span class="stamp">{tag}</span> <span class="who">{chip(x['party'])}</span></div>
<h3>{E(x['title'])}</h3>
<div class="duo"><div class="said"><span class="lab"><svg viewBox="0 0 24 24"><path d="M3 4h18v12H9l-6 5z"/></svg>ÞINGMAÐURINN SAGÐI · {E(pretty(x['date']))}</span><blockquote>„{E(x['claim'])}“</blockquote></div>
<div class="fact"><span class="lab"><svg viewBox="0 0 24 24"><path d="M4 3h12l4 4v14H4zM7 11h10M7 15h10"/></svg>STAÐREYNDIN</span><p>{E(facts)}</p></div></div>
{chart and f'<div class="chartwrap">{chart}</div>'}
<p class="src">Heimildir: {srcs(x)}</p></article>'''

lead = conf[0]
others = [x for x in wrong if x is not lead]
stefan = [x for x in others if x["key"] in ("seed-2", "5718e227cc13")]
rest = [x for x in others if x not in stefan][:6]
items = "".join(f'<li><b>{i}</b><span>{E(it["title"][:1].upper()+it["title"][1:])}<i>{E(it["stage"] or "")}</i></span></li>' for i, it in enumerate(ag["items"], 1))
parties = "".join(f'<li>{chip(p)}</li>' for p in ["Viðreisn","Flokkur fólksins","Samfylkingin","Sjálfstæðisflokkurinn"])
doc = f'''<!DOCTYPE html><html lang="is"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Staðreyndavakt Alþingis — myndrænni útgáfa (hönnunartillaga)</title>
<style>
@font-face{{font-family:"OldStd";src:url(fonts/OldStandardTT-400.ttf);font-weight:400}}
@font-face{{font-family:"OldStd";src:url(fonts/OldStandardTT-700.ttf);font-weight:700}}
@font-face{{font-family:"OldStd";src:url(fonts/OldStandardTT-400i.ttf);font-weight:400;font-style:italic}}
@font-face{{font-family:"Fraktur";src:url(fonts/UnifrakturMaguntia-400.ttf)}}
@font-face{{font-family:"League";src:url(fonts/LeagueGothic-400.ttf)}}
@font-face{{font-family:"Oswald";src:url(fonts/Oswald-400.ttf);font-weight:400}}
@font-face{{font-family:"Oswald";src:url(fonts/Oswald-600.ttf);font-weight:600}}
:root{{--paper:#fbf9f3;--ink:#17140f;--red:#b3201f;--green:#1f6b52;--grey:#8a8272}}
*{{box-sizing:border-box;border-radius:0}}
body{{margin:0;background:#ece8dc;font-family:"OldStd",Georgia,serif;color:var(--ink)}}
.page{{max-width:1160px;margin:0 auto;padding:26px 32px 40px;background:var(--paper)}}
.top{{display:flex;justify-content:space-between;align-items:center;border-bottom:4px solid var(--ink);padding-bottom:8px}}
h1{{font-family:"Fraktur",serif;font-weight:400;font-size:58px;line-height:1;margin:0}}
nav{{font-family:"League",sans-serif;letter-spacing:.2em;font-size:21px;display:flex;gap:26px}}
nav span:first-child{{border-bottom:4px solid var(--red)}}
.date{{font-family:"Oswald",sans-serif;font-size:13px;letter-spacing:.12em;text-transform:uppercase;display:flex;justify-content:space-between;padding:5px 0;border-bottom:1px solid var(--ink)}}
.grid{{display:grid;grid-template-columns:1fr 330px;gap:30px;margin-top:20px}}
.card{{border:2px solid var(--ink);padding:18px 20px;margin-bottom:22px;background:#fff}}
.card.conf{{border:4px solid var(--red);box-shadow:8px 8px 0 var(--red)}}
.tag{{display:flex;align-items:center;gap:14px;margin-bottom:6px}}
.stamp{{font-family:"League",sans-serif;font-size:24px;letter-spacing:.14em;background:var(--ink);color:var(--paper);padding:0 12px;line-height:1.35}}
.conf .stamp{{background:var(--red);transform:rotate(-2deg);font-size:30px;padding:0 16px}}
.who{{font-family:"Oswald",sans-serif;font-size:14px;letter-spacing:.06em}}
.chip{{font-family:"League",sans-serif;font-size:24px;background:var(--ink);padding:0 7px;margin-right:4px;vertical-align:middle;line-height:1.3;display:inline-block}}
h3{{font-family:"League",sans-serif;font-weight:400;font-size:44px;line-height:1;margin:4px 0 12px;letter-spacing:.005em}}
.conf h3{{font-size:76px;line-height:.92}}
.duo{{display:grid;grid-template-columns:1fr 1fr;gap:0;border-top:1px solid var(--ink);border-bottom:1px solid var(--ink)}}
.duo>div{{padding:12px 16px 12px 0}}
.duo>div+div{{padding:12px 0 12px 18px;border-left:2px solid var(--ink)}}
.lab{{display:flex;align-items:center;gap:7px;font-family:"Oswald",sans-serif;font-weight:600;font-size:12px;letter-spacing:.14em;margin-bottom:6px}}
.lab svg{{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:2}}
.said .lab{{color:var(--red)}}.fact .lab{{color:var(--green)}}
blockquote{{margin:0;font-style:italic;font-size:21px;line-height:1.3}}
.fact p{{margin:0;font-size:18px;line-height:1.45}}
.chartwrap{{margin-top:14px;padding:10px 14px 4px;background:#f2eee2;border:1px solid var(--ink)}}
.chart{{width:100%;max-width:560px;display:block}}
.ct{{font-family:"Oswald",sans-serif;font-size:13px;letter-spacing:.1em;text-transform:uppercase;fill:var(--ink)}}
.cl{{font-family:"OldStd",serif;font-size:13.5px;fill:var(--ink)}}.cv{{font-family:"League",sans-serif;font-size:22px;fill:var(--ink)}}
.b-claim{{fill:var(--red)}}.b-fact{{fill:var(--green)}}.b-base{{fill:var(--grey)}}
.src{{margin:10px 0 0;font-size:13px;font-style:italic;color:#4a4234}}.src a{{color:inherit}}
.three{{display:grid;grid-template-columns:1fr 1fr;gap:22px}}
.three .card{{margin:0}}.three h3{{font-size:32px}}.three .duo{{grid-template-columns:1fr}}.three .duo>div+div{{border-left:0;border-top:1px solid var(--ink);padding-left:0}}
.three blockquote{{font-size:17px}}.three .fact p{{font-size:15.5px}}
aside .box{{border:2px solid var(--ink);margin-bottom:22px}}
.agenda h4,.parties h4,.tally h4{{margin:0;background:var(--ink);color:var(--paper);font-family:"League",sans-serif;font-weight:400;letter-spacing:.18em;font-size:22px;padding:3px 14px}}
.when{{display:flex;align-items:center;gap:14px;padding:12px 14px;border-bottom:1px solid var(--ink)}}
.when .d{{font-family:"League",sans-serif;font-size:64px;line-height:.9;color:var(--red)}}
.when .m{{font-family:"Oswald",sans-serif;letter-spacing:.14em;font-size:14px;line-height:1.3}}
.agenda ol{{list-style:none;margin:0;padding:6px 14px 10px}}
.agenda li{{display:flex;gap:12px;padding:9px 0;border-bottom:1px dotted var(--ink);align-items:flex-start}}
.agenda li:last-child{{border:0}}
.agenda li b{{flex:none;width:30px;height:30px;background:var(--red);color:#fff;font-family:"League",sans-serif;font-size:22px;text-align:center;line-height:30px;font-weight:400}}
.agenda li span{{font-size:16px;line-height:1.25}}.agenda li i{{display:block;font-size:13px;color:#5a5142}}
.tally .big{{display:grid;grid-template-columns:1fr 1fr}}
.tally .big div{{text-align:center;padding:10px 4px}}.tally .big div+div{{border-left:2px solid var(--ink)}}
.tally b{{display:block;font-family:"League",sans-serif;font-weight:400;font-size:88px;line-height:.9}}
.tally .r{{background:var(--red);color:#fff}}
.tally span{{font-family:"Oswald",sans-serif;font-size:12px;letter-spacing:.14em}}
.parties ul{{list-style:none;margin:0;padding:8px 14px 12px;font-family:"Oswald",sans-serif;font-size:14px}}.parties li{{padding:4px 0}}
</style></head><body><div class="page">
<div class="top"><h1>Staðreyndavakt Alþingis</h1><nav><span>DAGSKRÁ</span><span>NIÐURSTÖÐUR</span></nav></div>
<div class="date"><span>158. löggjafarþing · 44. fundur</span><span>Reykjavík, föstudaginn 28. nóvember</span><span>Allir flokkar · sama mælistika</span></div>
<div class="grid"><main>
{card(lead)}
{"".join(card(x) for x in stefan[:1])}
<div class="three">{"".join(card(x, True) for x in rest[:4])}</div>
</main><aside>
<div class="box agenda"><h4>DAGSKRÁ ALÞINGIS</h4><div class="when"><div class="d">30</div><div class="m">NÓVEMBER<br>MÁNUDAGUR KL. 13:30<br>{E(ag['name'])}</div></div><ol>{items}</ol></div>
<div class="box tally"><h4>TÖLUR DAGSINS</h4><div class="big"><div class="r"><b>{len(conf)}</b><span>STAÐFEST RANGT</span></div><div><b>{len(wrong)-len(conf)}</b><span>LÍKLEGA RANGT</span></div></div></div>
<div class="box parties"><h4>FLOKKAR</h4><ul>{parties}</ul></div>
</aside></div></div></body></html>'''
(ROOT / "design" / "moggi-myndraent.html").write_text(doc, encoding="utf-8")
