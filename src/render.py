"""Býr til docs/index.html úr data/*.json og src/template.html."""
import html
import json
import re
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

from . import fylgjendur

MONTHS = ["janúar", "febrúar", "mars", "apríl", "maí", "júní", "júlí", "ágúst",
          "september", "október", "nóvember", "desember"]

SECTIONS = [
    ("wrong", "Líklega rangt eða ónákvæmt",
     "Þessar fullyrðingar standast ekki þau gögn sem fundust. Það er ekki sama og að þær séu vísvitandi rangar.",
     "Líklega rangt"),
    ("open", "Óstaðfest", "Hvorki fannst stuðningur né andstaða í opinberum gögnum.", "Óstaðfest"),
    ("ok", "Staðfest rétt", "Þessar fullyrðingar stemma við opinberar heimildir.", "Rétt"),
]
E = html.escape
NEW_VISIBLE = 20  # óyfirfarnar fullyrðingar sem sjást áður en ýtt er á „Sýna fleiri“


def _parse(d: str) -> datetime:
    try:
        return datetime.strptime(d, "%d.%m.%Y")
    except ValueError:
        return datetime(2000, 1, 1)


def _pretty(d: str) -> str:
    try:
        x = datetime.strptime(d, "%d.%m.%Y")
        return f"{x.day}. {MONTHS[x.month - 1]}"
    except ValueError:
        return d


def _speech_link(url: str, claim: str) -> str:
    """Slóð á ræðuna; nútímavafrar auðkenna upphaf tilvitnunarinnar á síðunni."""
    words = claim.replace("…", " ").split()[:6]
    frag = urllib.parse.quote(" ".join(words), safe="") if len(words) >= 3 else ""
    return url + (f"#:~:text={frag}" if frag else "")


def _speech_link_html(f: dict) -> str:
    if f.get("speech"):
        return f'<a href="{E(_speech_link(f["speech"], f["claim"]), quote=True)}">Ræðan →</a>'
    if f.get("speech_guess"):
        return "Ræður þann dag: " + ", ".join(
            f'<a href="{E(u, quote=True)}">{i}</a>' for i, u in enumerate(f["speech_guess"], 1)
        )
    return ""


def _speech_block(f: dict, extra_class: str = "") -> str:
    """Stutt tilvitnun og hlekkir (ræðan og heimildir) í einni línu."""
    links = [x for x in [_speech_link_html(f)] if x]
    links += [f'<a href="{E(s["url"], quote=True)}">{E(s["title"])}</a>' for s in f.get("sources", [])]
    line = f'  <p class="links">{" · ".join(links)}</p>\n' if links else ""
    return f'  <blockquote class="q">„{E(f["claim"])}“</blockquote>\n{line}'.rstrip("\n")


def _short_facts(text: str) -> str:
    """Fyrsta setning (hámark ~170 stafir) sýnileg, restin undir „Nánar“."""
    m = re.match(r"(.{40,170}?[.!?])(\s+)(.+)", text, re.S)
    if not m or len(text) <= 190:
        return E(text)
    return f'{E(m.group(1))} <details><summary>Nánar</summary>{E(m.group(3))}</details>'


def _attrs(f: dict) -> str:
    """data-* fyrir leit og flokkasíu á spjaldi (JS í template.html)."""
    hay = " ".join(str(f.get(k, "")) for k in ("speaker", "party", "title", "claim", "facts")).lower()
    return f'data-party="{E(f["party"], quote=True)}" data-search="{E(hay, quote=True)}"'


WEEKDAYS = ["mánudagur", "þriðjudagur", "miðvikudagur", "fimmtudagur", "föstudagur",
            "laugardagur", "sunnudagur"]


def _agenda(ag: dict | None) -> str:
    """Dagskrá næsta þingfundar. Fyrirsögnin ("í dag" / "næsti") er stillt í vafranum
    út frá data-date, svo hún úreldist ekki milli keyrslna."""
    if not ag or not ag.get("items"):
        return ""
    try:
        d = datetime.strptime(ag["date"], "%d.%m.%Y")
    except ValueError:
        return ""
    short_month = ["jan.", "feb.", "mars", "apr.", "maí", "jún.", "júl.", "ágú.", "sep.", "okt.", "nóv.", "des."][d.month - 1]
    lis = []
    for n, it in enumerate(ag["items"], 1):
        t = it["title"]
        title = E(t[:1].upper() + t[1:])  # Alþingi skráir heiti oft með lágstaf
        if it.get("topic"):
            title += f' <span class="ag-topic">({E(it["topic"])})</span>'
        if it.get("url"):
            title = f'<a href="{E(it["url"], quote=True)}">{title}</a>'
        kind = "" if it.get("kind", "").lower() == it["title"].lower() else it.get("kind", "")
        bits = [b for b in (kind, it.get("stage")) if b]
        if it.get("who"):
            bits.append(f"málshefjandi {it['who']}")
        meta = f'<span class="ag-m">{" · ".join(E(b) for b in bits)}</span>' if bits else ""
        lis.append(f'<li><span class="ag-n">{n}</span><div>{title}{meta}</div></li>')
    iso = d.strftime("%Y-%m-%d")
    return (
        f'<section class="agenda" id="dagskra" data-date="{iso}" aria-labelledby="ag-h">\n'
        f'<div class="ag-head"><div class="ag-date" aria-hidden="true"><b>{d.day}</b><span>{short_month}</span></div>\n'
        '<div><h2 id="ag-h"><span id="ag-label">Næsti þingfundur</span></h2>\n'
        f'<p class="ag-sub">{WEEKDAYS[d.weekday()]} kl. {E(ag.get("time", ""))} · {E(ag.get("name", ""))}</p></div></div>\n'
        f'<ol class="ag-list">\n{chr(10).join(lis)}\n</ol>\n'
        '<p class="more"><a href="https://www.althingi.is/thingstorf/thingfundir-og-raedur/thingfundir/" rel="noopener">Öll dagskráin →</a></p>\n'
        "</section>"
    )


# Ríkisstjórn frá desember 2024. Uppfæra ef stjórnarsamstarf breytist.
GOVERNMENT = ("Samfylkingin", "Viðreisn", "Flokkur fólksins")
OPPOSITION_FOCUS = "Sjálfstæðisflokkurinn"
# Listabókstafir flokkanna.
LIST_LETTER = {"Viðreisn": "C", "Flokkur fólksins": "F", "Samfylkingin": "S", "Sjálfstæðisflokkurinn": "D"}
GOV_ORDER = ("Viðreisn", "Flokkur fólksins", "Samfylkingin")


# Mynstrið (ART) er nú í template.html og nær yfir alla síðuna.


def _hero_stats(pid: str, subset: list) -> str:
    """Aðeins fréttnæmt á forsíðunni: óstaðfest og rétt sjást á niðurstöðusíðunni."""
    wrong = [f for f in subset if f["status"] == "wrong"]
    c = sum(1 for f in wrong if f.get("confirmed"))

    def stat(cls: str, n: int, label: str) -> str:
        inner = f"<b>{n}</b><span>{label}</span>"
        if not n:  # ekkert að sýna: ekki hnappur
            return f'<div class="{cls}">{inner}</div>'
        return (f'<button type="button" class="{cls}" data-g="{pid}" data-k="{cls}" '
                f'aria-pressed="false" aria-controls="rangt">{inner}</button>')

    return (f'<div class="hero-stats">{stat("c", c, "staðfest rangt")}'
            f'{stat("w", len(wrong) - c, "líklega rangt")}</div>')


def _hero_panel(pid: str, label: str, subset: list, active: bool) -> str:
    wrong = _wrong_sorted([f for f in subset if f["status"] == "wrong"])
    if wrong:
        f = wrong[0]
        body = (
            '<article class="hero-item">' + _party_logo(f["party"])
            + ('<span class="pill wrong confirmed">Staðfest rangt</span>' if f.get("confirmed") else "") +
            f'<p class="hero-date">{E(_pretty(f["date"]))} · {E(f["speaker"])} · {E(f["party"])}</p>'
            f'<h3>{E(f["title"])}</h3>'
            f'<p class="more"><a href="nidurstodur.html#{E(_anchor(f), quote=True)}">Lesa meira →</a></p></article>'
        )
    else:
        body = '<p class="hero-none">Engin fullyrðing metin líklega röng.</p>'
    return (
        f'<div class="hero-panel{"" if active else " hidden"}" role="tabpanel" id="hp-{pid}" aria-labelledby="ht-{pid}">'
        f'{body}{_hero_stats(pid, subset)}</div>'
    )


# Litir flokkanna (nálgun), valdir til að sjást vel á dökkum flipa.
PARTY_COLOR = {
    "Viðreisn": "#ff9a3c",
    "Flokkur fólksins": "#ffd43b",
    "Samfylkingin": "#ff4d5d",
    "Sjálfstæðisflokkurinn": "#29b6f6",
}


def _logo(root: Path, party: str) -> str:
    """Listabókstafur flokksins (xC o.s.frv.), aðeins stafirnir í lit flokksins."""
    return (f'<span class="pbadge" role="img" aria-label="{E(party)}" title="{E(party)}" '
            f'style="color:{PARTY_COLOR[party]}">x{LIST_LETTER[party]}</span>')


def _hero(findings: list, agenda_html: str, root: Path) -> str:
    gov = [f for f in findings if f["party"] in GOVERNMENT]
    opp = [f for f in findings if f["party"] == OPPOSITION_FOCUS]
    tabs = (("gov", "Stjórnarflokkar", gov), ("d", OPPOSITION_FOCUS, opp))
    marks = {"gov": "".join(_logo(root, p) for p in GOV_ORDER), "d": _logo(root, OPPOSITION_FOCUS)}
    names = {"gov": "Stjórnarflokkar: " + ", ".join(GOV_ORDER), "d": OPPOSITION_FOCUS}
    chips = "".join(
        f'<button type="button" role="tab" class="chip chip-logo" id="ht-{i}" data-tab="{i}" aria-controls="hp-{i}" '
        f'aria-label="{E(names[i], quote=True)}" aria-selected="{"true" if n == 0 else "false"}">{marks[i]}</button>'
        for n, (i, lbl, _) in enumerate(tabs)
    )
    panels = "".join(_hero_panel(i, lbl, sub, n == 0) for n, (i, lbl, sub) in enumerate(tabs))
    return (
        '<div class="hero">\n'
        '<section class="hero-main" aria-label="Líklega rangar fullyrðingar">\n'
        f'<div class="chips" role="tablist" aria-label="Velja hóp">{chips}</div>\n{panels}\n'
        '<p class="more"><a href="nidurstodur.html#f=wrong">Allt líklega rangt →</a></p>\n'
        '</section>\n'
        f'{agenda_html}\n</div>'
    )


def _wrong_sorted(items: list) -> list:
    """Staðfest rangt fyrst, svo nýjustu líklega röngu."""
    return sorted(items, key=lambda f: (bool(f.get("confirmed")), _parse(f["date"])), reverse=True)


# Merki flokka (sótt af Kjóstu rétt, hýst í docs/flokkar/)
PARTY_LOGO = {"Samfylkingin": "samfylkingin", "Viðreisn": "vidreisn", "Flokkur fólksins": "flokkur-folksins",
              "Sjálfstæðisflokkurinn": "sjalfstaedisflokkurinn", "Framsókn": "framsoknarflokkurinn",
              "Miðflokkurinn": "midflokkurinn"}


def _party_logo(party: str) -> str:
    slug = PARTY_LOGO.get(party)
    if not slug:
        return ""
    return f'<img class="plogo" src="flokkar/{slug}.png" alt="{E(party)}" title="{E(party)}" loading="lazy">'


def _anchor(f: dict) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "-", str(f.get("key", "")))


def _permalink(f: dict) -> str:
    return f' <a class="permalink" href="#{E(_anchor(f), quote=True)}" aria-label="Tengill á þessa fullyrðingu">#</a>' if f.get("key") else ""


def _head(status: str, title: str, lede: str = "") -> str:
    return f'<div class="sec-head" data-sec="{status}">\n<h2>{E(title)}</h2>\n</div>'


def card(f: dict) -> str:
    pill = {"wrong": "Líklega rangt", "open": "Óstaðfest", "ok": "Rétt"}[f["status"]]
    conf = bool(f.get("confirmed"))  # staðfest handvirkt af umsjónarmanni síðunnar
    if conf:
        pill = "Staðfest rangt"
    return (
        f'<article class="card" id="{_anchor(f)}" data-s="{f["status"]}"{" data-confirmed" if conf else ""} {_attrs(f)}>\n'
        f'  {_party_logo(f["party"])}<span class="pill {f["status"]}{" confirmed" if conf else ""}">{pill}</span>\n'
        f'  <h3>{E(f["speaker"])}</h3>\n'
        f'  <p class="who">{E(f["party"])} · {E(_pretty(f["date"]))}{_permalink(f)}</p>\n'
        f'  <p class="topic">{E(f["title"])}</p>\n'
        f'{_speech_block(f)}\n'
        f'  <p class="facts">{_short_facts(f["facts"])}</p>\n'
        "</article>"
    )


JS_UQ = r"""
(function(){
var P="https://www.althingi.is/altext/raeda/";
var st={side:'all',t:'all',open:null},b=document.querySelectorAll('.filters button');
function esc(x){return String(x).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
function ok(r){return (st.side==='all'||r.s===st.side)&&(st.t==='all'||r.t===st.t)}
function count(rs,nk,pk){var c={};rs.forEach(function(r){var k=r[nk]+'|'+r[pk];c[k]=(c[k]||0)+1});
 return Object.keys(c).sort(function(x,y){return c[y]-c[x]||x.localeCompare(y,'is')}).map(function(k){return[k,c[k]]})}
var C={"Samfylkingin":"#b3202f","Viðreisn":"#d9780f","Flokkur fólksins":"#c29a00","Sjálfstæðisflokkurinn":"#1f7fb3","Miðflokkurinn":"#1b3a6b","Framsókn":"#2f7d4f"};
function detail(rs,role,onk,opk,lbl){
 var cs=count(rs,onk,opk),mx=cs.length?cs[0][1]:1,tot=rs.length,all={};
 D.filter(ok).forEach(function(r){var k=r[onk]+'|'+r[opk];all[k]=(all[k]||0)+1});
 var pc={},pie='',off=0,R=25,CI=2*Math.PI*R,leg='';
 rs.forEach(function(r){var k=r[opk]||'Annað';pc[k]=(pc[k]||0)+1});
 var ps=Object.keys(pc).sort(function(x,y){return pc[y]-pc[x]||x.localeCompare(y,'is')});
 ps.forEach(function(k,i){var col=C[k]||'#777',L=pc[k]/tot*CI;
  pie+='<circle class="uq-sl" data-i="'+i+'" r="'+R+'" cx="50" cy="50" fill="none" stroke="'+col+'" stroke-width="50" data-len="'+Math.max(0,L-0.5)+'" stroke-dasharray="0 '+CI+'" stroke-dashoffset="'+(-off)+'"><title>'+esc(k)+': '+pc[k]+' ('+Math.round(pc[k]/tot*100)+'%)</title></circle>';off+=L;
  leg+='<li data-i="'+i+'" style="--c:'+col+'"><i></i><span>'+esc(k)+'</span><b>'+pc[k]+'</b><em>'+Math.round(pc[k]/tot*100)+'%</em></li>'});
 var h='<div class="uq-d"><div class="uq-in"><p class="uq-l">'+lbl+' · '+tot+'</p><div class="uq-pw"><svg class="uq-pie" viewBox="0 0 100 100" role="img" aria-label="Skipting eftir flokkum"><g transform="rotate(-90 50 50)">'+pie+'</g><circle r="49.5" cx="50" cy="50" fill="none" stroke="rgba(30,25,16,.55)" stroke-width="1"/></svg><ul class="uq-leg">'+leg+'</ul></div><p class="uq-k">Hlutföll: af heildarfjölda '+(role==='a'?'spyrjanda':'ráðherra')+' · af heildarfjölda '+(role==='a'?'ráðherrans':'spyrjandans')+'</p><ul class="uq-c">'+cs.map(function(e,i){var p=e[0].split('|'),col=C[p[1]]||'#777';
  return '<li style="--c:'+col+';--i:'+i+'"><button type="button" class="uq-go" data-go="'+esc((role==='a'?'m':'a')+'|'+e[0])+'"><span class="uq-cn">'+esc(p[0])+' <i>'+esc(p[1])+'</i></span><b data-n="'+e[1]+'">'+e[1]+'</b>'
  +'<span class="uq-track"><span class="uq-fill" data-w="'+Math.round(e[1]/mx*100)+'"></span></span><span class="uq-pct">'+Math.round(e[1]/tot*100)+'% · '+Math.round(e[1]/all[e[0]]*100)+'%</span></button></li>'}).join('')+'</ul><p class="uq-l">Ræður</p><ul class="uq-r">';
 rs.slice().sort(function(x,y){return y.k.localeCompare(x.k)}).forEach(function(r){
  h+='<li><span>'+esc(r.d)+' · '+esc(r.tp)+'</span> '+r.u.map(function(u,i){return '<a href="'+P+u+'" target="_blank" rel="noopener">Ræða '+(i+1)+'</a>'}).join(' · ')+'</li>'});
 return h+'</ul></div></div>'}
function play(){var d=document.querySelector('.uq-d');if(!d)return;
 var rm=matchMedia('(prefers-reduced-motion: reduce)').matches;
 d.querySelectorAll('.uq-fill').forEach(function(f){f.style.width=f.dataset.w+'%'});
 var CI=2*Math.PI*25;d.querySelectorAll('.uq-sl').forEach(function(c,i){c.style.transitionDelay=(i*70+120)+'ms';requestAnimationFrame(function(){c.setAttribute('stroke-dasharray',c.dataset.len+' '+CI)})});
 d.querySelectorAll('[data-i]').forEach(function(x){x.addEventListener('mouseenter',function(){d.dataset.hi=x.dataset.i});x.addEventListener('mouseleave',function(){delete d.dataset.hi})});
 d.querySelectorAll('b[data-n]').forEach(function(b,i){var n=+b.dataset.n;if(rm)return;b.textContent=0;
  var t0=performance.now()+i*60;(function f(t){var k=Math.min(1,Math.max(0,(t-t0)/700));b.textContent=Math.round(n*(1-Math.pow(1-k,3)));if(k<1)requestAnimationFrame(f)})(performance.now())});
 requestAnimationFrame(function(){d.classList.add('in')})}
function list(id,role,nk,pk,onk,opk,lbl){
 var rs=D.filter(ok),g={};rs.forEach(function(r){var k=r[nk]+'|'+r[pk];(g[k]=g[k]||[]).push(r)});
 var ks=Object.keys(g).sort(function(x,y){return g[y].length-g[x].length||x.localeCompare(y,'is')}),m=ks.length?g[ks[0]].length:1;
 document.getElementById(id).innerHTML=ks.map(function(k){var p=k.split('|'),n=g[k].length,o=st.open===role+'|'+k;
  return '<li class="'+(o?'open':'')+'"><button type="button" class="uq-row" data-k="'+esc(role+'|'+k)+'" aria-expanded="'+o+'"><span class="uq-n">'+esc(p[0])+' <i>'+esc(p[1])+'</i></span><b>'+n+'</b><span class="uq-bar" style="width:'+Math.round(n/m*100)+'%"></span></button>'
  +(o?detail(g[k],role,onk,opk,lbl):'')+'</li>'}).join('')}
function ap(){b.forEach(function(x){var k=x.dataset.side!==undefined?'side':'t';x.setAttribute('aria-pressed',x.dataset[k]===st[k])});
 list('uq-a','a','a','ap','m','mp','Spurði ráðherra');list('uq-m','m','m','mp','a','ap','Spyrjendur');play();
 var h=[];if(st.side!=='all')h.push('s='+st.side);if(st.t!=='all')h.push('t='+st.t);
 try{history.replaceState(null,'',location.pathname+(h.length?'#'+h.join('&'):''))}catch(e){}}
function fo(k){var r=[].slice.call(document.querySelectorAll('.uq-row')).filter(function(x){return x.dataset.k===k})[0];if(r)r.focus({preventScroll:true});return r}
b.forEach(function(x){x.onclick=function(){var k=x.dataset.side!==undefined?'side':'t';st[k]=x.dataset[k];ap()}});
document.querySelector('.uq-grid').addEventListener('click',function(e){var g=e.target.closest('.uq-go');if(g){st.open=g.dataset.go;ap();var o=fo(st.open);if(o)o.scrollIntoView({behavior:'smooth',block:'center'});return}var r=e.target.closest('.uq-row');if(!r)return;
 var k=r.dataset.k;st.open=st.open===k?null:k;ap();fo(k)});
location.hash.slice(1).split('&').forEach(function(p){var a=p.split('=');if(a[0]==='s')st.side=a[1];if(a[0]==='t')st.t=a[1]});ap()})();
"""


def _oundir(items: list) -> str:
    import json as _j
    pre = "https://www.althingi.is/altext/raeda/"
    recs = [{"s": "stjorn" if i["asker_party"] in GOVERNMENT else "stjornarandstada",
             "t": str(i.get("lthing", 158)), "a": i["asker"], "ap": i["asker_party"],
             "m": i["asked"], "mp": i["asked_party"], "d": _pretty(i["date"]),
             "k": _parse(i["date"]).strftime("%Y%m%d"), "tp": i["topic"],
             "u": [u.replace(pre, "") for u in i["speeches"]]} for i in items]
    ts = sorted({r["t"] for r in recs}, reverse=True)
    def btn(attr, val, label, on=False):
        return f'  <button type="button" data-{attr}="{val}" aria-pressed="{str(on).lower()}">{label}</button>\n'
    filt = ('<div class="filters" role="group" aria-label="Sía eftir spyrli">\n'
            + btn("side", "all", "Allir", True) + btn("side", "stjornarandstada", "Frá stjórnarandstöðu")
            + btn("side", "stjorn", "Frá stjórnarliði") + '</div>\n')
    if len(ts) > 1:
        filt += ('<div class="filters" role="group" aria-label="Sía eftir þingi" style="margin-top:8px">\n'
                 + btn("t", "all", "Öll þing", True) + "".join(btn("t", t, f"{t}. þing") for t in ts) + '</div>\n')
    boxes = ('<div class="uq-grid">\n'
             '<section class="card uq-box"><h3>Spyrjendur</h3><ol id="uq-a"></ol></section>\n'
             '<section class="card uq-box"><h3>Ráðherrar sem svöruðu</h3><ol id="uq-m"></ol></section>\n</div>\n')
    data = _j.dumps(recs, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return ('<div class="uq-title"><h1 class="page-h">Óundirbúnar fyrirspurnir</h1></div>\n' + filt + boxes
            + "<script>var D=" + data + ";" + JS_UQ + "</script>")


def render(root: Path) -> None:
    data = root / "data"
    findings = json.loads((data / "findings.json").read_text(encoding="utf-8"))
    tpl = (root / "src" / "template.html").read_text(encoding="utf-8")
    cand_p = data / "candidates.json"
    cands = json.loads(cand_p.read_text(encoding="utf-8")) if cand_p.exists() else []
    _fk = {f["key"] for f in findings}
    cands = [c for c in cands if c["key"] not in _fk]
    ag_p = data / "agenda.json"
    ag = json.loads(ag_p.read_text(encoding="utf-8")) if ag_p.exists() else None

    counts = {k: sum(1 for f in findings if f["status"] == k) for k in ("wrong", "open", "ok")}
    n_conf = sum(1 for f in findings if f["status"] == "wrong" and f.get("confirmed"))

    def tile(cls, label, n, f=None):
        return (f'  <a class="tile {cls}" href="nidurstodur.html#f={f or cls}">'
                f'<span class="tile-l">{label}</span><b>{n}</b></a>\n')

    tiles = (
        '<section class="summary" aria-label="Yfirlit">\n'
        + (tile("confirmed", "Staðfest rangt", n_conf, "wrong") if n_conf else "")
        + tile("wrong", "Líklega rangt", counts["wrong"] - n_conf)
        + "</section>"
    )

    cards = []
    for status, title, lede, _ in SECTIONS:
        items = sorted((f for f in findings if f["status"] == status), key=lambda f: _parse(f["date"]), reverse=True)
        if status == "wrong":
            items = _wrong_sorted(items)
        if not items:
            continue
        cards.append(_head(status, title, lede))
        cards += [card(f).replace("<article", "<article data-more=1", 1) if (status != "wrong" and n >= NEW_VISIBLE) else card(f)
                  for n, f in enumerate(items)]

    if cands:
        cards.append(_head("new", "Óyfirfarið", "Tölur og fullyrðingar sem hafa verið dregnar út úr ræðum en ekki sannreyndar enn. Þær eru hvorki staðfestar né hraktar."))
        for n, c in enumerate(sorted(cands, key=lambda c: _parse(c["date"]), reverse=True)[:5000]):
            cards.append(
                f'<article class="card" id="{_anchor(c)}" data-s="new"{" data-more=1" if n >= NEW_VISIBLE else ""} {_attrs(c)}>\n  {_party_logo(c["party"])}<span class="pill new">Óyfirfarið</span>\n'
                f'  <h3>{E(c["speaker"])}</h3>\n  <p class="who">{E(c["party"])} · {E(_pretty(c["date"]))}</p>\n'
                f'{_speech_block({**c, "speaker": c["speaker"], "party": c["party"]})}\n</article>'
            )

    shown_cands = sorted(cands, key=lambda c: _parse(c["date"]), reverse=True)[:5000]
    parties = sorted({x["party"] for x in [*findings, *shown_cands] if x.get("party")})
    party_opts = "".join(f'<option value="{E(p, quote=True)}">{E(p)}</option>' for p in parties)

    filters = (
        '<div class="filters" id="nidurstodur" role="group" aria-label="Sía eftir niðurstöðu">\n'
        '  <button type="button" data-f="all" aria-pressed="true">Allt</button>\n'
        '  <button type="button" data-f="wrong" aria-pressed="false">Líklega rangt</button>\n'
        '  <button type="button" data-f="open" aria-pressed="false">Óstaðfest</button>\n'
        '  <button type="button" data-f="ok" aria-pressed="false">Rétt</button>\n'
        '  <button type="button" data-f="new" aria-pressed="false">Óyfirfarið</button>\n</div>\n'
        '<div class="tools" role="search">\n'
        '  <label class="sr-only" for="q">Leita</label>\n'
        '  <input type="search" id="q" placeholder="Leita…" autocomplete="off">\n'
        '  <label class="sr-only" for="party">Flokkur</label>\n'
        f'  <select id="party"><option value="">Allir flokkar</option>{party_opts}</select>\n</div>\n'
        '<p class="status" id="status" role="status" aria-live="polite"></p>\n'
        '<div class="empty hidden" id="empty">Ekkert passar. <button type="button" id="reset">Hreinsa síur</button></div>'
    )
    wrong = _wrong_sorted([f for f in findings if f["status"] == "wrong"])
    def front_card(f: dict) -> str:  # data-g: hópurinn sem tölurnar efst á forsíðunni sía eftir
        g = "gov" if f["party"] in GOVERNMENT else "d" if f["party"] == OPPOSITION_FOCUS else ""
        return card(f).replace("<article", f'<article data-g="{g}"', 1)

    wrong_block = (
        _head("wrong", "Líklega rangt")
        + '\n<p class="status hidden" id="hero-status"><span role="status"></span> '
          '<button type="button" class="more-btn" id="hero-reset">Sýna allt</button></p>'
        + '\n<div class="results" id="rangt">\n' + "\n\n".join(front_card(f) for f in wrong) + "\n</div>"
    ) if wrong else ""
    uq_p = data / "oundirbunar.json"
    uq = json.loads(uq_p.read_text(encoding="utf-8")) if uq_p.exists() else []
    hidden_n = sum(max(0, sum(1 for f in findings if f["status"] == st) - NEW_VISIBLE) for st in ("open", "ok")) + max(0, len(cands) - NEW_VISIBLE)
    pages = {
        "index.html": ("", "Staðreyndavakt Alþingis",
                       f'<h1 class="sr-only">Staðreyndavakt Alþingis</h1>\n{_hero(findings, _agenda(ag), root)}\n{tiles}\n{wrong_block}'),
        "nidurstodur.html": ("nidurstodur", "Niðurstöður",
                             '<h1 class="page-h">Niðurstöður</h1>\n' + filters + '\n<div class="results">\n' + "\n\n".join(cards) + "\n</div>"
                             + (f'\n<p class="more-wrap"><button type="button" id="more-new" class="more-btn">Sýna allar niðurstöður ({hidden_n})</button></p>' if hidden_n else "")),
    }
    if uq:
        pages["oundirbunar.html"] = ("oundirbunar", "Óundirbúnar fyrirspurnir", _oundir(uq))
    if (data / "social.json").exists():
        pages["fylgjendur.html"] = ("fylgjendur", "Fylgjendur á samfélagsmiðlum", fylgjendur.page(root))
    nav_items = (("nidurstodur.html", "Niðurstöður", "nidurstodur"),
                 *((("oundirbunar.html", "Óundirbúnar", "oundirbunar"),) if uq else ()),
                 *((("fylgjendur.html", "Fylgjendur", "fylgjendur"),) if (data / "social.json").exists() else ()))
    (root / "docs").mkdir(exist_ok=True)
    for old in ("flokkar.html", "adferd.html", "fylgi.html"):  # síður sem hafa verið fjarlægðar
        (root / "docs" / old).unlink(missing_ok=True)
    today = datetime.now(timezone.utc)
    next_note = ""
    if ag and ag.get("date"):
        try:
            nd = datetime.strptime(ag["date"], "%d.%m.%Y")
            next_note = f"{WEEKDAYS[nd.weekday()]} {nd.day}. {MONTHS[nd.month - 1]} kl. {E(ag.get('time', ''))}"
        except ValueError:
            pass
    strip_left = f"{E(str(ag.get('lthing', '')))}. löggjafarþing · {E(str(ag.get('fundur', '')))}. fundur" if ag else "Alþingi"
    for fname, (cur, title, main) in pages.items():
        links = [
            f'<a href="{h}"' + (' aria-current="page"' if key and key == cur else "") + f">{lbl}</a>"
            for h, lbl, key in nav_items
        ]
        nav = "<i></i>".join(links)
        header = (
            '<header class="np"><div class="np-in">\n'
            f'  <div class="np-strip"><span>{strip_left}</span><span id="np-date">Reykjavík, {today.day}. {MONTHS[today.month - 1]}</span><span>Verð: 2,00 kr.</span></div>\n'
            '  <div class="np-mast">\n'
            f'    <div class="np-note"><b>Næsti þingfundur</b>{next_note or "óákveðinn"}</div>\n'
            '    <a class="np-title" href="index.html">Staðreyndavakt Alþingis</a>\n'
            '    <div class="np-note"><b>Allir flokkar</b>fá sömu mælistiku. Heimildir fylgja.</div>\n'
            '  </div>\n'
            f'  <nav class="np-nav" aria-label="Flýtileiðir">{nav}</nav>\n'
            '</div></header>'
        )
        full_title = title if fname == "index.html" else f"{title} · Staðreyndavakt Alþingis"
        out = tpl.replace("{{HEADER}}", header).replace("{{MAIN}}", main).replace("{{TITLE}}", E(full_title))
        (root / "docs" / fname).write_text(out, encoding="utf-8")


if __name__ == "__main__":
    render(Path(__file__).resolve().parent.parent)
