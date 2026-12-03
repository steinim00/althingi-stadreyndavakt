"""Óundirbúnir fyrirspurnatímar: hver spurði hvern, úr ræðulista Alþingis.

Eftir færslu forseta „óundirbúinn fyrirspurnatími“ koma lotur með sama málsheiti:
fyrsti ræðumaður lotunnar spyr, sá næsti (annar) svarar.
"""
import json
import re
from pathlib import Path

MARK = "óundirbúinn fyrirspurnatími"
NON_MP = {"Daði Már Kristófersson": "Viðreisn", "Alma D. Möller": "Samfylkingin"}  # ráðherrar utan þings
MAX_MIN = 45  # tímarammi eftir að forseti opnar liðinn
GOVERNMENT = ("Samfylkingin", "Viðreisn", "Flokkur fólksins")  # ráðherrar svara
MAX_GROUP = 6  # lengri lotur eru venjulegar umræður, ekki fyrirspurn


def _ts(xml: str) -> int:
    m = re.search(r"rad(\d{8})T(\d{2})(\d{2})(\d{2})", xml)
    return int(m.group(2)) * 60 + int(m.group(3)) if m else -1


def _html(xml: str) -> str:
    return re.sub(r"/xml/(\d+)/raedur/", r"/altext/raeda/\1/", xml).replace(".xml", ".html")


def build(speeches: list[dict], parties: dict, lthing: int = 158) -> list[dict]:
    ordered = sorted(speeches, key=lambda s: s["xml"])
    out: list[dict] = []
    party = lambda s: parties.get(s["id"], "") or NON_MP.get(s["nafn"], "")
    for i, m in enumerate(ordered):
        if m["mheiti"].strip().lower() != MARK or not m.get("forseti"):
            continue
        t0 = _ts(m["xml"])
        groups: list[list[dict]] = []
        for s in ordered[i + 1:]:
            if s["dagur"] != m["dagur"] or not (0 <= _ts(s["xml"]) - t0 <= MAX_MIN):
                break
            if s["teg"] != "ræða":
                break
            if s.get("forseti"):  # forseti grípur inn í; það er ekki spurning
                continue
            if groups and groups[-1][0]["mheiti"] == s["mheiti"]:
                groups[-1].append(s)
            else:
                groups.append([s])
        for g in groups:
            if len(g) > MAX_GROUP:
                break
            asker = g[0]
            ans = next((s for s in g if s["id"] != asker["id"] and s.get("titill")), None)
            if not ans or asker.get("titill"):
                continue  # aðeins ráðherrar svara
            out.append({
                "lthing": lthing,
                "date": m["dagur"],
                "topic": asker["mheiti"],
                "asker": asker["nafn"], "asker_party": party(asker),
                "asked": ans["nafn"], "asked_title": ans["titill"],
                "asked_party": party(ans),
                "speeches": [_html(s["xml"]) for s in g],
            })
    return out


def refresh(root: Path, speeches: list[dict], parties: dict, lthing: int = 158) -> None:
    items = build(speeches, parties, lthing)
    if not items:
        return
    p = root / "data" / "oundirbunar.json"
    old = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    new_days = {i["date"] for i in items}
    merged = [o for o in old if not (o.get("lthing", 158) == lthing and o["date"] in new_days)] + items
    p.write_text(json.dumps(merged, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
