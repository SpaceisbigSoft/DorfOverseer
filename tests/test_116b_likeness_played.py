"""(0.116b likeness) What five first years really played say about a type's own first level, and the tool that reads them.

    python tests/test_116b_likeness_played.py
"""
from __future__ import annotations

import copy
import gzip
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, test  # noqa: E402
import planner  # noqa: E402,F401
import features  # noqa: E402

features.load()
import first_years as FY  # noqa: E402
import planner_type_first as F  # noqa: E402
import type_played as TP  # noqa: E402
from planner import Memory, plan  # noqa: E402
from planner_core import PLANNER_CONFIG as C  # noqa: E402
from planner_growth import first_basics  # noqa: E402

F116 = ROOT / "tests" / "fixtures" / "f116"


def report(name: str) -> dict:
    s = json.loads(gzip.decompress((F116 / f"found-{name}-y250-autumn.json.gz").read_bytes()))
    s.setdefault("_errors", {})
    return s


def warhold() -> dict:
    """The played War-hold on day 183, when the builder had a place free and dug spare tombs: its first autumn's report (day 169) with what its
    journal and its daily looks say came since: the hall dug (170), the second bedrooms dug (178: 13 rooms for 14), eight beds, the industry level still being dug."""
    s = report("warhold")
    s["date"].update(day=15, tick=183 * 1200 - 600)
    b = s["buildings"]
    b["zones"].update(Bedroom=13, DiningHall=1)
    b["other"]["Bed"] = 8
    for q in s["projects"]["open"]:
        if q["kind"] in ("dining", "bedrooms"):
            q.update(phase="furnish", furnish={"days": 5, "done": 1, "placed": 9, "sig": "", "waiting": {}})
            q.pop("dig", None)
    s["projects"].update(max_open=4)                      # (a place was free: the game took the tombs)
    s["labor"]["dig"] = 60
    return s


def begun(s: dict) -> list:
    return [p.action["kind"] for p in plan(copy.deepcopy(s), Memory())[0] if p.rule == "build" and p.action.get("type") == "start_project" and not p.action.get("urgent")]


@test("the played War-hold on day 183: its barracks come now, not spare tombs; with a bed for each asked for they did not")
def _():
    s = warhold()
    assert not first_basics(s, C, Memory()) and first_basics(s, C, Memory(), C["type_first_rooms"])
    got = begun(s)
    assert "barracks" in got and "tombs" not in got, got
    was = C["type_first_rooms"]
    try:
        C["type_first_rooms"] = None                      # (the line as it was: 8 beds for 14)
        assert "barracks" not in begun(s), begun(s)
    finally:
        C["type_first_rooms"] = was


@test("the played Deep mine at its first autumn: ten rooms dug for eleven will do, eight will not, nor ten without the hall")
def _():
    s, t = report("mine"), report("mine")["settings"]["traits"]
    s["projects"]["open"] = []
    assert F.level(s, t, C, Memory(), {}, [])[0] == {"type": "start_project", "kind": "workshops", "shops": ["Masons", "Smelter"]}
    for k, n in (("Bedroom", 8), ("DiningHall", 0)):
        u = copy.deepcopy(s)
        u["buildings"]["zones"][k] = n
        assert F.level(u, t, C, Memory(), {}, []) is None, k


@test("a level on the model is as large as the played ones: the basic benches 254 to 338 tiles, twelve bedrooms 135 to 342, a hall 113 to 203")
def _():
    assert 254 <= FY.tiles({"kind": "workshops", "shops": ["x"] * 6}) <= 338 and 135 <= FY.tiles({"kind": "bedrooms", "rooms": 12}) <= 342
    assert 113 <= FY.tiles({"kind": "dining", "tables": 4}) <= 203 and FY.tiles({"kind": "temple", "size": "grand"}) == 336


@test("a run's folder is read: its type, each level's days, what stands at a season's end, and the day the fort had what it needs")
def _():
    s = report("mine")
    with tempfile.TemporaryDirectory() as tmp:
        fort = Path(tmp) / "forts" / "run-1"
        (fort / "states").mkdir(parents=True)
        (fort / "states" / "250-autumn.json").write_text(json.dumps(s), encoding="utf-8")
        at = lambda d: {"year": 250, "tick": (d - 1) * 1200}      # noqa: E731
        rows = [{"kind": "preset", "preset": "Deep mine"}]
        rows += [{"kind": "decision", "date": at(d), "action": {"type": "start_project", "kind": k, **more}, "result": {"ok": ok, "tiles": 100}}
                 for d, k, ok, more in ((18, "bedrooms", True, {"rooms": 12}), (40, "dining", False, {}), (43, "dining", True, {"style": {"hall": "octagonal"}}))]
        (fort / "journal.jsonl").write_text("\n".join(map(json.dumps, rows)) + "\n{\"kind\": \"cut o", encoding="utf-8")
        look = lambda d, beds, *lv: {"tick": 250 * 336 * 1200 + (d - 1) * 1200, "pop": 7, "f": {"shops": True, "bed_n": beds, "drink": 9.0, "food": 9.0,      # noqa: E731
                                                                                                    "goods_n": 0, "soldiers": 0, "levels": [list(x) for x in lv]}}
        (Path(tmp) / "firsts-watch.jsonl").write_text("\n".join(map(json.dumps, [
            look(20, 0, ("bedrooms", "dig")), look(52, 0, ("bedrooms", "furnish"), ("dining", "dig")), look(134, 6, ("bedrooms", "furnish"), ("dining", "furnish")),
            look(140, 7, ("dining", "furnish")), look(148, 7)])), encoding="utf-8")
        run = TP.read(tmp)
        lv = TP.levels(run)
        assert run["type"] == "Deep mine" and [(q["kind"], q["asked"], q["dug"], q["stands"]) for q in lv] == [("bedrooms", 18, 52, 140), ("dining", 43, 134, 148)], lv
        assert TP.ready(run) == 140 and TP.ready(run, True) == 134
        got = TP.season(run, "summer")
        assert "octagonal hall" in got["stands"] and "a smelter" in got["stands"] and got["counts"]["soldiers"] == 2, got
        assert "## End of summer, played" in TP.show({"Deep mine": run})


if __name__ == "__main__":
    raise SystemExit(finish())
