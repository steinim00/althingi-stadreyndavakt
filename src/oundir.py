"""Óundirbúnir fyrirspurnatímar: hver spurði hvern, úr ræðulista Alþingis.

Eftir færslu forseta „óundirbúinn fyrirspurnatími“ koma lotur með sama málsheiti:
fyrsti ræðumaður lotunnar spyr, sá næsti (annar) svarar.
"""
import json
import re
from pathlib import Path

MARK = "óundirbúinn fyrirspurnatími"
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
    for i, m in enumerate(ordered):
        if m["mheiti"].strip().lower() != MARK:
            continue
        t0, chair = _ts(m["xml"]), m["id"]
        groups: list[list[dict]] = []
        for s in ordered[i + 1:]:
            if s["dagur"] != m["dagur"] or not (0 <= _ts(s["xml"]) - t0 <= MAX_MIN):
                break
            if s["teg"] != "ræða":
                break
            if groups and groups[-1][0]["mheiti"] == s["mheiti"]:
                groups[-1].append(s)
            else:
                groups.append([s])
        for g in groups:
            if len(g) > MAX_GROUP:
                break
            people = [s for s in g if s["id"] != chair]
            if len(people) < 2:
                continue
            asker = people[0]
            ans = next((s for s in people if s["id"] != asker["id"]), None)
            if not ans:
                continue
            if parties.get(ans["id"], "") not in GOVERNMENT:
                continue
            out.append({
                "lthing": lthing,
                "date": m["dagur"],
                "topic": asker["mheiti"],
                "asker": asker["nafn"], "asker_party": parties.get(asker["id"], ""),
                "asked": ans["nafn"], "asked_title": ans.get("titill", "") or next((x.get("titill", "") for x in g if x["id"] == ans["id"] and x.get("titill")), ""), "asked_party": parties.get(ans["id"], ""),
                "speeches": [_html(s["xml"]) for s in g if s["id"] != chair],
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
