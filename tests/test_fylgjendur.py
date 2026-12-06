import json, pathlib, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from src import fylgjendur, social

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_page_renders_without_numbers():
    tmp = pathlib.Path(tempfile.mkdtemp())
    (tmp / "data").mkdir()
    (tmp / "data" / "social.json").write_text(json.dumps({"parties": [{"name": "Samfylkingin"}], "history": [], "tiktok": {}}))
    html = fylgjendur.page(tmp)
    assert "Engar tölur hafa verið skráðar" in html and "Fylgjendur á samfélagsmiðlum" in html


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
    assert "12.876" in html and "2.700" in html and "16.076" in html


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
