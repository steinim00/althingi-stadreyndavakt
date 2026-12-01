"""Staðreyndapróf á fullyrðingum með Claude og vefleit.

Sami mælikvarði fyrir alla flokka. Niðurstaða er „wrong“ aðeins ef nafngreind
opinber heimild stangast beint á við fullyrðinguna.
"""
import json
import os
import re

import anthropic

MODEL = os.environ.get("CLAUDE_MODEL", "claude-opus-5-5")
EFFORT = os.environ.get("CLAUDE_EFFORT", "medium")
BATCH = 6
MAX_TOKENS = 32000
MAX_CONTINUES = 3  # pause_turn: vefleit getur gert hlé á lotu

SCHEMA = {
    "type": "object",
    "properties": {
        "results": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "i": {"type": "integer"},
                    "status": {"type": "string", "enum": ["wrong", "open", "ok"]},
                    "title": {"type": "string"},
                    "facts": {"type": "string"},
                    "sources": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {"title": {"type": "string"}, "url": {"type": "string"}},
                            "required": ["title", "url"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["i", "status", "title", "facts", "sources"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["results"],
    "additionalProperties": False,
}

SYSTEM = """Þú ert hlutlaus staðreyndaprófari fyrir ræður á Alþingi. Þú færð fullyrðingar
með nafni ræðumanns (fornafn fyrst), flokki og dagsetningu. Notaðu vefleit og helst
opinberar heimildir (Hagstofa, ráðuneyti, Seðlabanki, Alþingi, stofnanir).

Sami mælikvarði gildir fyrir alla flokka, stjórn og stjórnarandstöðu.
Flokkaðu hverja fullyrðingu:
- "wrong": nafngreind opinber heimild stangast beint á við nákvæma fullyrðingu.
- "open": ekki tókst að staðfesta eða afsanna, eða tölur eru á reiki eða ósambærilegar.
- "ok": staðfest með heimild.
- "skip": skoðun, spá, óljóst orðalag eða ekki hægt að prófa. Slepptu þeim alveg.
Settu "wrong" aðeins ef þú hefur sótt heimildina sjálfur og tölurnar eða staðreyndin stangast
skýrlega á; nefndu heimildina og vitnaðu í töluna í "facts". Annars "open".
Dæmdu aldrei rökstuðning, túlkun eða pólitískt mat. „Fann ekki heimild“ er "open", ekki "wrong".
Ræðumaður getur vísað í tölur sem aðrir nefndu; metið þá tölu sem slíka.

Skilaðu einni færslu í "results" fyrir hverja fullyrðingu sem er ekki "skip".
"i" er númer fullyrðingar, "title" stuttur titill á íslensku, "facts" 1-3 setningar á
íslensku með tölum og heimild, "sources" heimildir með vefslóð."""


def _parse(text: str) -> list[dict]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.DOTALL)
        if not m:
            return []
        try:
            data = json.loads(m.group(0))
        except json.JSONDecodeError:
            return []
    items = data.get("results", []) if isinstance(data, dict) else []
    return [d for d in items if isinstance(d, dict)]


def _request(client: anthropic.Anthropic, messages: list[dict]):
    with client.beta.messages.stream(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=SYSTEM,
        thinking={"type": "adaptive"},
        output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": SCHEMA}},
        tools=[{"type": "web_search_20260209", "name": "web_search", "max_uses": 8}],
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        messages=messages,
    ) as stream:
        return stream.get_final_message()


def check_batch(client: anthropic.Anthropic, claims: list[dict]) -> list[dict]:
    lines = []
    for i, c in enumerate(claims):
        lines.append(f'{i}. [{c["party_name"]}] {c["speaker"]} ({c["date"]}): "{c["claim"]}"')
    messages = [{"role": "user", "content": "\n".join(lines)}]
    resp = _request(client, messages)
    for _ in range(MAX_CONTINUES):
        if resp.stop_reason != "pause_turn":
            break
        messages = messages + [{"role": "assistant", "content": resp.content}]
        resp = _request(client, messages)
    if resp.stop_reason == "refusal":
        d = getattr(resp, "stop_details", None)
        print(f"Beiðni hafnað ({getattr(d, 'category', None)}), sleppi lotu.")
        return []
    if resp.stop_reason == "max_tokens":
        print("Svar klippt (max_tokens), sleppi lotu.")
        return []
    text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
    results = []
    for d in _parse(text):
        try:
            idx = int(d["i"])
            base = claims[idx]
        except (KeyError, ValueError, IndexError, TypeError):
            continue
        if d.get("status") not in ("wrong", "open", "ok"):
            continue
        results.append(
            {
                "status": d["status"],
                "title": str(d.get("title", ""))[:140],
                "claim": base["claim"],
                "speaker": base["speaker"],
                "party": base["party_name"],
                "date": base["date"],
                "facts": str(d.get("facts", ""))[:900],
                "sources": [
                    {"title": s.get("title", s.get("url", "")), "url": s["url"]}
                    for s in d.get("sources", [])
                    if isinstance(s, dict) and str(s.get("url", "")).startswith("http")
                ][:4],
            }
        )
    return results


def check_all(claims: list[dict], max_claims: int) -> tuple[list[dict], bool]:
    """Skilar (niðurstöðum, lokið). lokið=False ef lykil vantar eða API brást."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY vantar, sleppi staðreyndaprófi.")
        return [], False
    client = anthropic.Anthropic()
    claims = claims[:max_claims]
    out = []
    for i in range(0, len(claims), BATCH):
        try:
            out += check_batch(client, claims[i : i + BATCH])
        except anthropic.NotFoundError as e:
            print(f"Líkan eða endapunktur fannst ekki ({MODEL}): {e.message}")
            return out, False
        except anthropic.RateLimitError:
            print("Hraðatakmörkun, hætti. Haldið áfram næst.")
            return out, False
        except anthropic.APIStatusError as e:
            print(f"API-villa {e.status_code}, hætti: {e.message}")
            return out, False
        except anthropic.APIConnectionError as e:
            print(f"Tenging brást, hætti: {e}")
            return out, False
    return out, True
