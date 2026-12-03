"""Sækir óundirbúnar fyrirspurnir úr eldri þingum: python -m src.oundir_backfill 157 156

Þingflokkar eru sóttir aðeins fyrir þá sem koma fyrir í fyrirspurnalotum og
vistaðir í data/parties-<þing>.json svo að endurkeyrsla sæki þá ekki aftur.
"""
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from . import fetch, extract, oundir

ROOT = Path(__file__).resolve().parent.parent


class Lazy(dict):
    def __init__(self, session, lthing, base):
        super().__init__(base)
        self.session, self.lthing = session, lthing

    def get(self, k, default=None):
        if k and k not in self:
            fetch.polite_sleep(1.5)
            try:
                self[k] = extract.canon_party(fetch.party_of_mp(self.session, k, self.lthing))
            except ET.ParseError:  # t.d. forseti Íslands hefur enga þingsetu
                self[k] = ""
        return super().get(k, default)


def main(lthings: list[int]) -> None:
    session = fetch.make_session()
    for t in lthings:
        pf = ROOT / "data" / f"parties-{t}.json"
        if t == 158:
            pf = ROOT / "data" / "parties.json"
        base = json.loads(pf.read_text(encoding="utf-8")) if pf.exists() else {}
        speeches = fetch.parse_speech_list(
            Path(f"/tmp/rl{t}.xml").read_text(encoding="utf-8"), days=3000)
        parties = Lazy(session, t, base)
        oundir.refresh(ROOT, speeches, parties, t)
        if t != 158:
            pf.write_text(json.dumps(dict(parties), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"{t}. þing: {len(speeches)} ræður")


if __name__ == "__main__":
    main([int(a) for a in sys.argv[1:]])
