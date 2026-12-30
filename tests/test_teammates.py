import json
from app import teammates as t

def rec(pid, name, team, mins=20):
    return {"PLAYER_ID": pid, "PLAYER_NAME": name, "TEAM_ABBREVIATION": team, "MIN": mins}

def test_build_and_load(tmp_path, monkeypatch):
    monkeypatch.setattr(t, "DB_PATH", str(tmp_path / "x.db"))
    data = {
        "2020-21": [rec(1, "A One", "BOS"), rec(2, "B Two", "BOS"), rec(1, "A One", "BOS"), rec(3, "C Three", "MIA", 0)],
        "2021-22": [rec(2, "B Two", "MIA"), rec(3, "C Three", "MIA")],
    }
    out = t.build(seasons=list(data), fetch=lambda s: data[s], pause=0)
    assert out["seasons"] == 2 and out["players"] == 3 - 0 and out["failed"] == []
    g = t.load()
    assert g["players"]["1"][0] == "A One" and g["players"]["1"][1] == 40
    assert ["2", "MIA", "2021-22"] in g["stints"] and ["2", "BOS", "2020-21"] in g["stints"]
    assert ["3", "MIA", "2020-21"] not in g["stints"]          # played 0 minutes: not a teammate that season
    assert t.status()["ready"] is True

def test_failed_season_is_skipped(tmp_path, monkeypatch):
    monkeypatch.setattr(t, "DB_PATH", str(tmp_path / "x.db"))
    def fetch(s):
        if s == "2020-21":
            raise RuntimeError("throttled")
        return [rec(1, "A", "BOS")]
    out = t.build(seasons=["2020-21", "2021-22"], fetch=fetch, pause=0)
    assert out["failed"] == ["2020-21"] and out["seasons"] == 1

def test_season_list():
    assert t.season_list(now=1798000000)[-1] == "2026-27"   # Dec 2026
    assert t.season_label(1999) == "1999-00"
