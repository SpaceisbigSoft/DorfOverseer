"""(0.117, lane pf-found) The six first years of the eighth game: judged on who was there when the messenger left and on what was
read, and told by tools/read_game.py and tools/type_played.py with what the handoff wants to see.

    python tests/test_117_pf_found_reader.py
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, test  # noqa: E402
import planner  # noqa: E402,F401
import planner_food as FOOD  # noqa: E402
import read_game as R  # noqa: E402
import scenario_firsts as SF  # noqa: E402
import scenario_found as FO  # noqa: E402
import type_played as TP  # noqa: E402

RUN = "scn-20261226062648-5978"
START = 250 * 336 * 1200


def looks(pops: dict, away: dict, out=()) -> list:
    f = {**dict.fromkeys(("stairs", "shops", "beds", "depot", "goods"), True), "bed_n": 9, "goods_n": 9, "drink": 6.0, "food": 9.0, "well": 0, "soldiers": 0, "levels": []}
    return [{"tick": START + d * 1200, "pop": pops.get(d, 10), "f": {**f, "stairs": d > 14, "depot": d >= 110, "away": away.get(d, []), "out": 2 * (d in out)}}
            for d in range(14, 355, 10)]


@test("one of ten who dies, or two soldiers out, while the messenger is away is no 'one of 9 sent away'; a second messenger of nine still is")
def _():
    trip = {94: ["Pantswordy"], 104: ["Pantswordy"], 114: ["Pantswordy"]}
    got = FO.verdict(looks({94: 9, 104: 8, 114: 8}, trip), True)
    assert got[0] == "pass", got
    assert FO.verdict(looks({94: 7}, {94: ["Pantswordy"]}, out=(94,)), True)[0] == "pass"
    out, words = FO.verdict(looks({94: 9, 104: 8, 114: 8, 124: 9, 134: 8}, {**trip, 134: ["Pantswordy"]}), True)
    assert out == "fail" and "one of 9 dwarves sent away on day 120" in words, words


def report(**stocks) -> dict:
    st = {**dict.fromkeys(FO.EATEN, 5), "drink": 20, **stocks}
    return {"buildings": {"other": {}, "workshops": {}}, "dwarves": {"total": 7, "away": 2}, "stocks": st,
            "projects": {"open": [{"kind": "bedrooms", "phase": "furnish"}] * 8}}


@test("a drink count that was not read is an unread row, not a fort without drink; none is none; every open level is in the row")
def _():
    row = FO.read(report())
    assert row["drink"] == 2.8 and row["out"] == 2 and len(row["levels"]) == 8, row
    assert FO.read(report(drink=0))["drink"] == 0
    for bad in ({"drink": None}, {"eggs": None}):
        try:
            FO.read(report(**bad))
        except ValueError:
            continue
        raise AssertionError(bad)


@test("no pass on an end nobody read, unread or never written; a goal seen to be missed stays a fail")
def _():
    good = looks({}, {})
    end = good[-1]["tick"]

    def judged(rows, now, blind=0):
        tr = SimpleNamespace(more=SimpleNamespace(first={"start": rows[0], "good": rows, "blind": blind}), now=now)
        return SF._first(tr, {"feature": "found"}, True)
    assert judged(good, end + 1200)[0] == "pass"
    assert judged(good, end + 12 * 1200)[0] == "void" and judged(good, end, blind=3 * 1200)[0] == "void"
    thirsty = [{**r, "f": {**r["f"], "drink": 0.2}} if i == 9 else r for i, r in enumerate(good)]
    assert judged(thirsty, end, blind=3 * 1200)[0] == "fail"


def decision(day, action, **result):
    year, day = divmod(day - 1, 336)
    return {"time": "2026-12-26T07:00:00", "kind": "decision", "mode": "autopilot", "rule": "x", "date": {"tick": day * 1200 + 600, "year": 250 + year}, "action": action, "result": result}


def game(top: Path, run=RUN) -> Path:
    out, fort = top / "20261226-062600-eighth", top / run / "forts" / "x"
    out.mkdir(exist_ok=True)
    fort.mkdir(parents=True)
    (out / "found-war-hold.json").write_text(json.dumps({"scenario": "found", "outcome": "pass", "reasons": ["all"], "run_id": run, "game_days": 340}), encoding="utf-8")
    (top / run / "firsts-run.json").write_text('{"feature": "found"}', encoding="utf-8")
    well = {"type": "place_well", "cavern": True}
    rows = [{"kind": "preset", "preset": "War-hold", "time": "2026-12-26T06:27:50"},
            decision(99, {"type": "deep_depot"}, ok=False, searching=True), decision(100, {"type": "deep_depot"}, ok=True),
            decision(105, {"type": "squad_routine", "routine": "Ready"}, ok=True), decision(120, {"type": "gear_drill_zone"}, ok=True),
            decision(121, {"type": "squad_routine", "routine": "Constant training"}, ok=True),
            decision(180, {"type": "start_project", "kind": "barracks"}, ok=False, error="no room"), decision(185, {"type": "start_project", "kind": "barracks"}, ok=True),
            decision(188, {"type": "trade_deal"}, ok=True, traded=True, buy_value=1800, give_value=2700), decision(240, well, ok=False, error="no water"),
            decision(250, well, ok=True, drop=46, project_id=9), decision(300, {"type": "finish_project", "project_id": 9}, ok=True),
            decision(356, {"type": "trade_deal"}, ok=True, traded=True, buy_value=375, give_value=565)]
    (fort / "journal.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    seen = looks({}, {})
    for r in seen:
        day = (r["tick"] - START) // 1200
        r["f"]["levels"] = [["barracks", "dig" if day < 200 else "furnish"]] if 185 <= day < 300 else []
    seen[23].update(f=None, unread="ValueError")                  # (day 244: the level still being furnished)
    (top / run / "firsts-watch.jsonl").write_text("".join(json.dumps(r) + "\n" for r in seen), encoding="utf-8")
    (fort / "perf.jsonl").write_text("".join(json.dumps({"days": 1.0, "ai_ms": 400, "pop": 9, "yard_ms": y, "time": "2026-12-26T06:30:00"}) + "\n" for y in (3.0, 3.1, 7.5)), encoding="utf-8")
    # the overseer's own words of a stack that is gone
    gone = [{"id": i, "n": n, "days": 17, "ago": 1, "was": {"place": "Kitchen", "x": 1, "y": 2, "z": 3, "rot": 90}, "now": None} for i, n in ((1, 26), (2, 15))]
    said = FOOD.stacks_words({"dwarves": {"total": 10}, "food_store": {"stacks_gone": gone}}, {})
    (fort / "notes.log").write_text(f"[14 Sandstone y250] {said}\n[15 Sandstone y250] the fort is well\n", encoding="utf-8")
    (fort / "states").mkdir()
    (fort / "states" / "250-summer.json").write_text(json.dumps({"buildings": {"other": {"TradeDepot": 1}, "deep_depot": {"stage": "digging", "tiles_left": 9}}}), encoding="utf-8")
    return out


@test("the page tells the type, the first training, barracks, depot, each deal's worth, the well's levels, the stacks gone and the yardstick")
def _():
    with tempfile.TemporaryDirectory() as t:
        out = game(Path(t))
        g = R.read(out, [t])
        y, page = g["runs"][0]["first_year"], R.page(g)
        assert y["type"] == "War-hold" and y["training"] == {"day": 121, "people": 10} and y["room"]["day"] == 120 and y["barracks"]["day"] == 185, y
        assert y["depot_asked"]["day"] == 100 and y["depot"] == 115 and y["looked_from"] == 15, y
        assert y["wells"] == [{"day": 250, "levels": 46, "stands": 300}] and [d["bought"] for d in y["deals"]] == [1800, 375], y
        for x in ("found (War-hold) PASS", "stands: day 115 (100 after", "bought in its first year: 1800", "46 levels (DEEPER THAN 30), asked on day 250, finished on day 300",
                  "whole stacks of meals gone: 1 note(s), 41 meals", "3.1 ms in the middle, 3.0 to 7.5, 3 rows"):
            assert x in page, (x, page)


@test("a file for each fort type is no missing found.json, and a run stopped at once is read all the same")
def _():
    with tempfile.TemporaryDirectory() as t:
        out = game(Path(t))
        assert not [x for x in R.read(out, [t])["missing"] if x.startswith("found.json")]
        for p in (*(x for x in (Path(t) / RUN / "forts" / "x").iterdir() if x.is_file()), Path(t) / RUN / "firsts-watch.jsonl"):
            p.write_text('{"kind": "decision", "date": 3, "tick": "x"}\n[1]\n{"cut', encoding="utf-8")
        g = R.read(out, [t])
        assert len(g["runs"]) == 1 and "type not told" not in "".join(g["missing"]) and "not read (" not in "".join(g["missing"]), g["missing"]


@test("type_played: an unread look finishes no level, a road being dug is no depot below, two of a type both stay, a broken folder costs itself alone")
def _():
    with tempfile.TemporaryDirectory() as t:
        top, two = Path(t), RUN[:-1] + "9"
        game(top)
        game(top, two)
        run = TP.read(top / RUN)
        assert [(q["asked"], q["dug"], q["stands"]) for q in TP.levels(run)] == [(185, 205, 305)], TP.levels(run)
        assert "a depot under the ground" not in TP.season(run, "spring")["does"]
        (top / "scn-broken" / "forts").mkdir(parents=True)
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            assert TP.main([str(top / x) for x in ("scn-broken", RUN, two)]) == 0
        said = said.getvalue()
        assert "scn-broken: not read (ValueError: no fort's journal in it)" in said and f"| War-hold {two} |" in said and "| War-hold |" in said, said


if __name__ == "__main__":
    finish()
