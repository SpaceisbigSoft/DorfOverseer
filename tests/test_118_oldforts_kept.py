"""(0.118 oldforts, 3.11 and 10.1) What an old fort forgets and what only grows: the list of closed levels (given-up ones
crowded out the finished ones: F had 10 of 73 left in 257), the royal suite and the piles of levels long off it, the saga read
whole twice a cycle, and tools/grow_state.py, which carries the season reports on to year 20.

    python tests/test_118_oldforts_kept.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

KEY = "ai-overseer/projects"


def levels(rows):
    """The builder's list with these rows saved and read again: (projects by id, old areas)."""
    need_lua()
    import test_r32_wayin as R
    R.W.reset()

    def t(v):
        if isinstance(v, dict):
            return R.LUA.table_from({k: t(x) for k, x in v.items()})
        return R.LUA.table_from([t(x) for x in v]) if isinstance(v, list) else v
    rows = [dict({"kind": "bedrooms", "phase": "done", "z": 10, "area": {"x1": i, "y1": 0, "x2": i, "y2": 1, "z": 10}}, id=i, **r)
            for i, r in enumerate(rows, 1)]
    R.B.save_projects(t({"next_id": len(rows) + 1, "list": rows, "old_areas": []}))
    d = R.B.load_projects()
    return {p.id: p for p in d.list.values()}, list(d.old_areas.values()), R


@test("levels: thirty given up after twenty finished: the twenty stay, and the twenty given up last")
def _():
    got, old, _r = levels([{}] * 20 + [{"phase": "cancelled"}] * 30)
    assert set(range(1, 21)) <= set(got) and set(range(31, 51)) <= set(got) and len(got) == 40 and len(old) == 10, sorted(got)
    got, old, _r = levels([{}] * 45)
    assert sorted(got) == list(range(26, 46)) and len(old) == 25


@test("levels: the newest royal suite stays among eighty later levels; an older one, or one given up, goes")
def _():
    royal = {"kind": "suites", "summary": {"royal": True}}
    got, _old, _r = levels([royal, royal, dict(royal, phase="cancelled")] + [{}] * 80 + [{"phase": "cancelled"}] * 20)
    assert 2 in got and 1 not in got and 3 not in got and len(got) == 41, sorted(got)


@test("piles: those of a storage level long off the list are still the AI's own, one of nobody's still is not")
def _():
    place = {"kind": "storage", "anchor": {"x": 5, "y": 7}, "cells": {"place": [{"x": 1, "y": 2, "text": "f"}, {"x": 9, "y": 2, "text": "s"}]}}
    got, old, r = levels([place] + [{}] * 30)
    assert 1 not in got
    kept = [list(a.piles.values()) for a in old if a.piles]
    assert kept == [["6,9,10", "14,9,10"]], kept
    import ast
    from lupa.lua53 import LuaRuntime
    tree = ast.parse((ROOT / "tests/test_r41_food.py").read_text(encoding="utf-8"))       # (its fake map, read: importing runs its tests)
    fake = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "FAKE")
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, w = lua.execute(fake, module_src("ai-food-store.lua"))
    w.projects = lua.eval("{list = {}, old_areas = {{x1 = 1, y1 = 1, x2 = 2, y2 = 2, z = 10}, {piles = {'6,9,10', '14,9,10'}}}}")
    own = env.own_corners()
    assert own["6,9,10"] and own["14,9,10"] and not own["1,1,10"]


def _row(i, t, **more):
    return dict({"id": f"e{i}", "t": t, "y": t // 403200, "season": "spring", "kind": "death", "score": 9, "what": f"Urist {i} died",
                 "people": [{"unit": i, "name": f"Urist {i}", "side": "ours", "part": "killer"}]}, **more)


@test("saga: its rows are read once while the file stands, again when it grew, and the cast is the same")
def _():
    import saga
    from features import f_saga
    folder = Path(tempfile.mkdtemp(prefix="dfai-saga-"))
    f = folder / saga.FILE
    f.write_text("".join(json.dumps(_row(i, 257 * 403200 + i)) + "\n" for i in range(50)), encoding="utf-8")
    n, real = [0], saga.read
    saga.read = lambda x: (n.__setitem__(0, n[0] + 1), real(x))[1]
    try:
        a, cast = f_saga._rows(folder), f_saga._cast(f_saga._rows(folder))
        assert a == real(folder) and n[0] == 1 and f_saga._rows(folder) is a, n
        want = {str(h["unit"]): h["deeds"][-1][:70] for h in saga.heroes(a, 24) if h["alive"]}
        assert cast == dict(list(want.items())[:12]) == f_saga._cast(a)
        with f.open("a", encoding="utf-8") as h:
            h.write(json.dumps(_row(99, 258 * 403200)) + "\n")
        assert len(f_saga._rows(folder)) == 51 and n[0] == 2
        other = Path(tempfile.mkdtemp(prefix="dfai-saga-"))
        assert f_saga._rows(other) == [] and f_saga._cast(f_saga._rows(other)) == {}
        g = os.stat(f)
        text = f.read_text(encoding="utf-8")
        f.write_text(text.replace("Urist 1 ", "Bomrek "), encoding="utf-8")           # written whole, as long as before
        os.utime(f, ns=(g.st_atime_ns, g.st_mtime_ns + 1_000_000))
        assert any(r["what"].startswith("Bomrek") for r in f_saga._rows(folder))
    finally:
        saga.read = real


def _year(y, q):
    t = y + q / 4
    return t, {"date": {"year": y, "tick": q * 84 * 1200, "season": "spring summer autumn winter".split()[q], "month": "Granite", "day": 1},
               "stocks": {"plants": int(400 * (t - 250)), "wood": 200 + (q % 2) * 90}, "herd": {"idle_pct": 40.0 + 8 * (t - 254)},
               "dead": {"list": [{"id": i, "at": (y - 1) * 403200} for i in range(int(4 * (t - 250)))]},
               "boulders": int(500 - 60 * (t - 250)), "gate": {"x": int(3 * t), "z": 41}, "ok": True}


@test("grow_state: a straight line goes on, a swing stays, nothing under nought or over 100%, rows with ids of their own")
def _():
    import grow_state as G
    series = [_year(y, q) for y in (254, 255, 256, 257) for q in range(4)]
    s, changed = G.grow(series, 270)
    assert abs(s["stocks"]["plants"] - 8000) <= 20 and s["stocks"]["wood"] == series[-1][1]["stocks"]["wood"], s["stocks"]
    assert s["herd"]["idle_pct"] == 100 and s["boulders"] == 0 and s["gate"] == series[-1][1]["gate"] and s["ok"] is True
    rows = s["dead"]["list"]
    assert 78 <= len(rows) <= 81 and len({r["id"] for r in rows}) == len(rows), len(rows)
    ago = lambda r: r["date"]["year"] * 403200 + r["date"]["tick"] - r["dead"]["list"][0]["at"]       # noqa: E731
    assert s["date"]["year"] == 270 and ago(s) == ago(series[-1][1])
    assert ("boulders", 35, 0) in changed and G.grow(series[-4:], 270)[1] == []


@test("chronicle: twenty years of beasts, curses and marches never push the founding out: the fort knows its age, and renewal goes on")
def _():
    import chronicle
    import planner_renewal
    from planner import Memory, PLANNER_CONFIG
    from planner_gates import fort_years

    def at(y, d=0):
        return {"date": {"year": y, "tick": d * 1200, "day": d % 28 + 1, "month": "Granite"}}
    for saga_on in (True, False):
        was, PLANNER_CONFIG["saga_on"] = PLANNER_CONFIG["saga_on"], saga_on
        try:
            m = Memory()
            chronicle.add(m, at(250), "founded", "the AI overseer began keeping this fort's memory")
            for y in range(250, 271):                             # (A had 3,700 bytes a year of these kinds in 254-256, B 5,300)
                for i in range(25):
                    chronicle.add(m, at(y, i), ("curse", "beast", "mission", "quirk")[i % 4], f"y{y} {i} " + "a great thing came to pass " * 4)
        finally:
            PLANNER_CONFIG["saga_on"] = was
        es = m.chronicle["entries"]
        assert len(es) <= chronicle.MAX_ENTRIES + 1 and es[0]["k"] == "founded" and es[-1]["y"] == 270 and es[1]["y"] > 252, (len(es), es[:2])
        s = dict(at(270), registry=[{"started": {"year": 268}}])      # the levels still listed: the last twenty
        assert fort_years(s, m) == 20 and planner_renewal.years(s, m) == 20


def _herd(waiting, tame=119, shops=1, nest=True, **cfg):
    """{rule: action} of fort F's late report with so many marked animals waiting."""
    import planner
    import play_forward
    s = play_forward.read(ROOT / "tests/fixtures/f106/states/f-y254-winter.json.gz")
    s["herd"] = dict(s.get("herd") or {}, tame=tame, marked=waiting, marked_waiting=waiting)
    s["others_on_map"]["tame_animals"] = tame
    s["tools"]["nestboxes"] = nest
    s["buildings"]["workshops"]["Butchers"] = shops
    s["projects"]["open"] = []
    s["provisions"] = dict(s.get("provisions") or {}, butchery={"butchers": 30, "tanners": 30, "corpses": 1, "hides": 0, "standing": {}, "ai_set": {}})
    old = {k: planner.PLANNER_CONFIG[k] for k in cfg}
    planner.PLANNER_CONFIG.update(cfg)
    try:
        props = planner.plan(s, planner.Memory())[0]
    finally:
        planner.PLANNER_CONFIG.update(old)
    return [(p.rule, p.action.get("name") or p.action.get("shops"), p.action.get("enabled")) for p in props
            if p.rule in ("herd", "butchery_shop") or p.action.get("name") == "nestboxes"]


OFF, SHOP, ON = ("herd", "nestboxes", False), ("butchery_shop", ["Butchers"], None), ("tools", "nestboxes", True)


@test("herd: 77 marked animals at one butcher's (C, 257): no more eggs hatched and a second shop; nothing for a few, or switched off")
def _():
    assert _herd(77) == [OFF, SHOP] or set(map(str, _herd(77))) == {str(OFF), str(SHOP)}, _herd(77)
    assert _herd(29) == [] and _herd(32) == [SHOP] and _herd(59, shops=2) == [OFF] and _herd(200, shops=3) == [OFF]
    assert _herd(77, health_caps_on=False) == []


@test("herd: the nest boxes go on again once ten or fewer wait and the herd is small, not in between")
def _():
    assert _herd(25, tame=50, nest=False) == [] and _herd(10, tame=50, nest=False) == [ON]
    assert _herd(0, tame=190, nest=False) == [] and _herd(25, tame=50, nest=False, health_caps_on=False) == [ON]


if __name__ == "__main__":
    finish()
