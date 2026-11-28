"""Býr til hönnunartillögur í anda Morgunblaðsins 1929 úr raunverulegum gögnum síðunnar.
Notkun: python3 design/build_moggi.py   (skrifar design/moggi-1929.html og design/moggi-nutimi.html)"""
import json, html, re
from pathlib import Path
E = html.escape
ROOT = Path(__file__).resolve().parent.parent
f = json.loads((ROOT / "data/findings.json").read_text(encoding="utf-8"))
ag = json.loads((ROOT / "data/agenda.json").read_text(encoding="utf-8"))
wrong = sorted((x for x in f if x["status"] == "wrong"), key=lambda x: (not x.get("confirmed"), x["date"][::-1]))
conf = [x for x in wrong if x.get("confirmed")]
lead, rest = wrong[0], wrong[1:]
MONTHS = ["janúar","febrúar","mars","apríl","maí","júní","júlí","ágúst","september","október","nóvember","desember"]
def pretty(d):
    dd, mm, _ = d.split("."); return f"{int(dd)}. {MONTHS[int(mm)-1]}"
def srcs(x): return "; ".join(f'<a href="{E(s["url"])}">{E(s["title"])}</a>' for s in x["sources"])
def parts(t): return [p.strip() for p in re.split(r"(?<=[a-zþæöáéíóúýð%])\.\s+(?=[A-ZÞÆÖÁÉÍÓÚÝ])", t) if p.strip()]
def label(x): return "Staðfest rangt" if x.get("confirmed") else "Líklega rangt"
def story(x):
    return f'''<article class="st{' conf' if x.get('confirmed') else ''}"><div class="label">{label(x)}.</div><h2>{E(x['title'])}</h2>
<h4>Úr ræðu {E(x['speaker'])} ({E(x['party'])}) {E(pretty(x['date']))}.</h4>
<p><b>Þingmaðurinn sagði:</b> „{E(x['claim'])}“</p><p>{E(x['facts'])}</p><p class="src">Heimildir: {srcs(x)}.</p></article>'''
lp = parts(lead["facts"])
lead_html = f'''<article class="st big lead{' conf' if lead.get('confirmed') else ''}"><div class="label">{label(lead)}.</div><h2>{E(lead['title'])}</h2>
<h3>{E(lp[0])}. {E(lp[1]) + '.' if len(lp) > 1 else ''}</h3><h4>Úr ræðu {E(lead['speaker'])} ({E(lead['party'])}) {E(pretty(lead['date']))}.</h4>
<div class="two"><p><b>Þingmaðurinn sagði:</b> „{E(lead['claim'])}“</p><p>{E(lp[2] if len(lp) > 2 else lead['facts'])}</p></div>
<p class="src">Heimildir: {srcs(lead)}.</p></article>'''
items = "".join(f'<li><b>{i}.</b> {E(it["title"][:1].upper()+it["title"][1:])}{(" <i>("+E(it["stage"])+")</i>") if it["stage"] else ""}</li>' for i, it in enumerate(ag["items"], 1))
FONTS = '''@font-face{font-family:"OldStd";src:url(fonts/OldStandardTT-400.ttf);font-weight:400}
@font-face{font-family:"OldStd";src:url(fonts/OldStandardTT-700.ttf);font-weight:700}
@font-face{font-family:"OldStd";src:url(fonts/OldStandardTT-400i.ttf);font-weight:400;font-style:italic}
@font-face{font-family:"Fraktur";src:url(fonts/UnifrakturMaguntia-400.ttf)}
@font-face{font-family:"Fell";src:url(fonts/IMFellEnglish-400.ttf)}'''
BASE = '''*{box-sizing:border-box;border-radius:0}
body{margin:0;font-family:"OldStd",Georgia,serif;color:var(--ink)}
.head{display:grid;grid-template-columns:185px 1fr 185px;gap:14px;align-items:center;border-bottom:1px solid var(--ink);padding-bottom:6px}
.head .note{font-size:11.5px;line-height:1.3;text-align:center;border:1px solid var(--ink);padding:5px 7px}
h1{font-family:"Fraktur","OldStd",serif;font-weight:400;font-size:84px;line-height:.95;margin:0;text-align:center}
.strip{display:flex;justify-content:space-between;font-size:12.5px;border-bottom:3px double var(--ink);padding:3px 2px;font-variant:small-caps;letter-spacing:.06em}
.cols{display:grid;grid-template-columns:repeat(5,1fr);margin-top:12px}
.cols>*{padding:0 11px;border-left:1px solid var(--ink)}.cols>*:first-child{border-left:0;padding-left:0}.cols>*:last-child{padding-right:0}
.c12{grid-column:span 2}
.label{font-variant:small-caps;letter-spacing:.12em;font-weight:700;font-size:12.5px;border-top:3px solid var(--ink);border-bottom:1px solid var(--ink);padding:2px 0;margin-bottom:6px}
.st h2{font-size:22px;line-height:1.08;margin:0 0 4px;font-weight:700}.st.big h2{font-size:36px;line-height:1.03;margin-bottom:6px}
.st h3{font-size:16.5px;line-height:1.2;margin:0 0 5px;font-weight:700;font-style:italic;border-bottom:1px solid var(--ink);padding-bottom:4px}
.st h4{font-size:12.5px;font-weight:400;font-style:italic;margin:0 0 6px;font-variant:small-caps;letter-spacing:.04em}
.st p{font-size:13.8px;line-height:1.42;margin:0 0 6px;text-align:justify;hyphens:auto}
.st .two{column-count:2;column-gap:20px;column-rule:1px solid var(--ink)}
.st .src{font-size:11.5px;font-style:italic;border-top:1px solid var(--ink);padding-top:3px}.st .src a{color:inherit}.st{margin-bottom:14px}
.dag{border:2px solid var(--ink);padding:8px 10px;outline:1px solid var(--ink);outline-offset:3px;margin-bottom:18px}
.dag h5{margin:0 0 4px;font-family:"Fell",serif;font-weight:400;font-size:17px;letter-spacing:.1em;text-transform:uppercase;text-align:center;border-bottom:1px solid var(--ink);padding-bottom:3px}
.dag .when{font-style:italic;font-size:13px;text-align:center;margin:3px 0 6px}
.dag ol{list-style:none;margin:0;padding:0;font-size:13.3px;line-height:1.3}.dag li{padding:4px 0;border-bottom:1px dotted var(--ink)}.dag li:last-child{border:0}
.tal{display:grid;grid-template-columns:1fr 1fr;border:1px solid var(--ink);text-align:center}.tal div{padding:6px 2px}.tal div+div{border-left:1px solid var(--ink)}
.tal b{display:block;font-size:42px;line-height:1;font-weight:700}.tal span{font-variant:small-caps;letter-spacing:.08em;font-size:12px}
.fram{font-size:12px;font-style:italic;text-align:right;margin-top:8px}
.ad{border:3px double var(--ink);text-align:center;padding:10px 8px;margin-top:14px;font-size:13px}.ad b{display:block;font-family:"Fell",serif;font-weight:400;font-size:23px;line-height:1.05;margin-bottom:3px}'''
FAITHFUL = '''body{background:#b9ae93}:root{--paper:#e8e0c9;--ink:#1a1610;--red:#8c1b11}
.page{max-width:1160px;margin:22px auto;padding:20px 28px 26px;background:var(--paper);box-shadow:0 14px 44px rgba(40,25,5,.4);position:relative}
.page::before{content:"";position:absolute;inset:0;pointer-events:none;opacity:.4;mix-blend-mode:multiply;background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='280' height='280'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='3' stitchTiles='stitch'/%3E%3CfeColorMatrix values='0 0 0 0 .4 0 0 0 0 .32 0 0 0 0 .18 0 0 0 .6 0'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E")}
.page>*{position:relative}.st.conf .label{color:var(--red);border-color:var(--red)}'''
MODERN = '''body{background:#efede6}:root{--paper:#fbfaf6;--ink:#16140f;--red:#a6241a}
.page{max-width:1160px;margin:0 auto;padding:26px 32px 34px;background:var(--paper)}
h1{font-size:68px}.cols{grid-template-columns:repeat(3,1fr);gap:0;margin-top:18px}.c12{grid-column:span 2}
.cols>*{padding:0 20px}.st p{font-size:16.5px;line-height:1.55}.st h2{font-size:26px}.st.big h2{font-size:48px}.st h3{font-size:19px}
.st h4{font-size:14px}.st .src{font-size:13.5px}.dag li{font-size:16px;padding:7px 0}.dag{border-width:1px;outline:0}.dag .when{font-size:14.5px}
.label{color:var(--red);border-color:var(--red);font-size:14px}.st.conf{border-left:6px solid var(--red);padding-left:14px!important}
.tal b{font-size:52px}.tal div:first-child{background:var(--red);color:#fff}.head .note{font-size:12.5px}.strip{font-size:14px}
.side{display:flex;flex-direction:column;gap:16px}.ad{display:none}
.flow{column-count:2;column-gap:36px;column-rule:1px solid var(--ink);margin-top:10px}.flow .st{break-inside:avoid}'''
def build(skin, css, title, out):
    side = f'''<div class="side"><div class="dag"><h5>Dagskrá Alþingis</h5><div class="when">mánudaginn 30. nóvember kl. 13:30</div><ol>{items}</ol></div>
<div class="tal"><div><b>{len(conf)}</b><span>Staðfest rangt</span></div><div><b>{len(wrong)-len(conf)}</b><span>Líklega rangt</span></div></div>
<p class="fram">Óstaðfest, rétt og óyfirfarið: sjá „Niðurstöður“.</p></div>'''
    if skin == "faithful":
        def col(*idx): return "".join(story(rest[i]) for i in idx if i < len(rest))
        main = (f'<div class="c12">{lead_html}{col(0)}</div><div>{col(1, 2)}</div>'
                f'{side.replace("<div class=\"side\">", "<div class=\"side\">", 1)}<div>{col(3, 4)}</div>')
    else:
        main = f'<div class="c12">{lead_html}<div class="flow">{"".join(story(x) for x in rest[:6])}</div></div>{side}'
    doc = f'''<!DOCTYPE html><html lang="is"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{title}</title>
<style>{FONTS}\n{BASE}\n{css}</style></head><body><div class="page">
<div class="head"><div class="note"><b>Útgáfa:</b> daglega<br>sjálfvirk samantekt úr ræðum á althingi.is</div><h1>Staðreyndavakt Alþingis</h1><div class="note"><b>Allir flokkar</b> fá sömu mælistiku. Heimildir fylgja hverri fullyrðingu.</div></div>
<div class="strip"><span>158. löggjafarþing · 44. fundur</span><span>Reykjavík, föstudaginn 28. nóvember</span><span>Verð: ókeypis</span></div>
<div class="cols">{main}</div></div></body></html>'''
    (ROOT / "design" / out).write_text(doc, encoding="utf-8")
build("faithful", FAITHFUL, "Staðreyndavakt Alþingis — í anda Morgunblaðsins 1929 (hönnunartillaga)", "moggi-1929.html")
build("modern", FAITHFUL.split("\n.page>*")[0] and MODERN, "Staðreyndavakt Alþingis — Morgunblaðs-útlit, nútímalegt (hönnunartillaga)", "moggi-nutimi.html")
