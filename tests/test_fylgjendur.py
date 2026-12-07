import json, pathlib, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from src import fylgjendur, social

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_page_renders_without_numbers():
    tmp = pathlib.Path(tempfile.mkdtemp())
    (tmp / "data").mkdir()
    (tmp / "data" / "social.json").write_text(json.dumps({"parties": [{"name": "Samfylkingin"}], "history": [], "tiktok": {}}))
    html = fylgjendur.page(tmp)
    assert "Engar tölur hafa verið skráðar" in html and "Fylgjendur á Instagram" in html


def test_social_update_once_per_day(monkeypatch=None):
    tmp = pathlib.Path(tempfile.mkdtemp())
    (tmp / "data").mkdir()
    (tmp / "data" / "social.json").write_text(json.dumps(
        {"parties": [{"name": "Miðflokkurinn", "instagram": "x", "facebook": "y"}], "tiktok":
         {"Miðflokkurinn": {"count": 2700, "as_of": "2026-12-01"}}, "history": [], "last_attempt": None}), "utf-8")
    social._get = lambda path, params: ({"business_discovery": {"followers_count": 500}} if "business_discovery" in params.get("fields", "") else {"followers_count": 12876})
    env = {"IG_USER_ID": "1", "IG_TOKEN": "t", "FB_TOKEN": "t"}
    assert social.update(tmp, env, "2026-12-06") is True
    assert social.update(tmp, env, "2026-12-06") is False  # aðeins einu sinni á dag
    assert social.update(tmp, {}, "2026-12-07") is False   # án lykla gerist ekkert
    d = json.loads((tmp / "data" / "social.json").read_text("utf-8"))
    assert {(h["platform"], h["count"]) for h in d["history"]} == {("instagram", 500), ("facebook", 12876)}
    html = fylgjendur._social(tmp)
    assert ">500<" in html and "12.876" not in html and "TikTok" not in html and "Samtals" not in html


if __name__ == "__main__":
    test_page_renders_without_numbers()
    test_social_update_once_per_day()
    print("ok")


def test_logo_shown_when_file_exists():
    tmp = pathlib.Path(tempfile.mkdtemp())
    (tmp / "data").mkdir()
    (tmp / "docs" / "flokkar").mkdir(parents=True)
    (tmp / "docs" / "flokkar" / "samfylkingin.png").write_bytes(b"x")
    (tmp / "data" / "social.json").write_text(json.dumps({
        "parties": [{"name": "Samfylkingin"}, {"name": "Píratar"}],
        "history": [{"date": "2026-12-06", "party": "Samfylkingin", "platform": "instagram", "count": 5},
                    {"date": "2026-12-06", "party": "Píratar", "platform": "instagram", "count": 3}], "tiktok": {}}))
    html = fylgjendur.page(tmp)
    assert html.count('class="fy-logo"') == 1 and 'flokkar/samfylkingin.png' in html


def test_activity_collected_and_rendered(monkeypatch):
    tmp = pathlib.Path(tempfile.mkdtemp())
    (tmp / "data").mkdir()
    (tmp / "data" / "social.json").write_text(json.dumps({
        "parties": [{"name": "Samfylkingin", "instagram": "samfylkingin"}], "tiktok": {}, "history": []}))

    def fake(path, params):
        f = params["fields"]
        if "media" in f:
            if ".after(" in f:
                return {"business_discovery": {"media": {"data": [
                    {"timestamp": "2026-10-01T10:00:00+0000", "like_count": 99, "comments_count": 9, "media_type": "IMAGE"}]}}}
            return {"business_discovery": {"media": {"data": [
                {"timestamp": "2026-12-05T10:00:00+0000", "like_count": 10, "comments_count": 2, "media_type": "IMAGE"},
                {"timestamp": "2026-11-20T10:00:00+0000", "like_count": 20, "comments_count": 4, "media_type": "VIDEO"}],
                "paging": {"cursors": {"after": "AAA"}}}}}
        return {"business_discovery": {"followers_count": 100}}
    monkeypatch.setattr(social, "_get", fake)
    assert social.update(tmp, env={"IG_USER_ID": "1", "IG_TOKEN": "t"}, today="2026-12-06")
    a = json.loads((tmp / "data" / "social.json").read_text())["activity"]["Samfylkingin"]
    assert (a["posts"], a["likes"], a["comments"], a["videos"]) == (2, 15.0, 3.0, 1)
    html = fylgjendur.page(tmp)
    assert "Áhorf á Reels" in html and "18,0 %" in html


def test_mps_expand_under_party():
    tmp = pathlib.Path(tempfile.mkdtemp())
    (tmp / "data").mkdir()
    (tmp / "data" / "social.json").write_text(json.dumps({
        "parties": [{"name": "Samfylkingin"}], "tiktok": {},
        "history": [{"date": "2026-12-06", "party": "Samfylkingin", "platform": "instagram", "count": 5000},
                    {"date": "2026-12-06", "party": "Dagbjört Hákonardóttir", "platform": "instagram", "count": 1200}]}))
    (tmp / "data" / "thingmenn.json").write_text(json.dumps({"mps": [
        {"name": "Dagbjört Hákonardóttir", "party": "Samfylkingin", "instagram": "x"},
        {"name": "Alma D. Möller", "party": "Samfylkingin", "instagram": ""}]}))
    html = fylgjendur.page(tmp)
    assert 'fy-prow fy-party' in html and "Dagbjört Hákonardóttir" in html
    assert "Alma D. Möller" not in html and "Dagbjört Hákonardóttir" in html and "Smelltu á" not in html


def test_rate_limit_keeps_old_numbers_and_retries():
    import io, urllib.error
    tmp = pathlib.Path(tempfile.mkdtemp())
    (tmp / "data").mkdir()
    old = {"date": "2026-12-06", "party": "Samfylkingin", "platform": "instagram", "count": 5000}
    mp = {"date": "2026-12-06", "party": "Anna", "platform": "instagram", "count": 900}
    (tmp / "data" / "social.json").write_text(json.dumps({
        "parties": [{"name": "Samfylkingin", "instagram": "x"}], "history": [old, mp], "last_attempt": None}))
    (tmp / "data" / "thingmenn.json").write_text(json.dumps({"mps": [{"name": "Anna", "party": "Samfylkingin", "instagram": "a"}]}))
    social._get = social.__dict__["_get"]  # upprunalega fallið
    import importlib; importlib.reload(social)
    def boom(url, timeout=30):
        raise urllib.error.HTTPError(url, 403, "x", {}, io.BytesIO(b'{"error":{"message":"limit","code":4,"type":"OAuthException"}}'))
    orig = social.urllib.request.urlopen
    social.urllib.request.urlopen = boom
    try:
        assert social.update(tmp, {"IG_USER_ID": "1", "IG_TOKEN": "t"}, "2026-12-06")
    finally:
        social.urllib.request.urlopen = orig
    d = json.loads((tmp / "data" / "social.json").read_text())
    assert {h["party"] for h in d["history"]} == {"Samfylkingin", "Anna"}   # ekkert þurrkað
    assert d["last_attempt"] is None                                          # reynt aftur næst
