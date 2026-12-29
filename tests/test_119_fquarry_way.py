"""(0.119, evening of 28 Dec, lane quarry) The Garden fort's fourth year (DFBench-3, scn-20261228005804-46ae): 10 quarries refused from
19 Limestone 253 on, 9 levels refused, its main stair (x66 y146) ended at elevation 34 over a suite (x51-75 y140-164, elevation 33).

    python tests/test_119_fquarry_way.py
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import planner_quarry_way as Q  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG as CFG  # noqa: E402
from planner_industry_stone import quarry_wait  # noqa: E402

DAY = 1200
WALL = "no wall of ordinary (non-economic) stone beside the dwarves' ground, away from the levels"
LEVEL = "no safe level found near 4 staircase(s) (z33: not solid rock (already dug or open) at x66 y146 z33)"
# the year's quarries: tick, boulders the masons had, dug or refused (journal of 253/254)
YEAR4 = [(220285, 9, 1), (223251, 8, 0), (227151, 3, 0), (232245, 0, 0), (241115, 0, 0), (255283, 0, 0), (276264, 1, 0), (294022, 0, 0),
         (332191, 8, 0), (349982, 0, 0), (403200 + 19380, 0, 0)]


def fort(tick, usable, **more):
    return {"date": {"year": 253 + tick // 403200, "tick": tick % 403200}, "stone_use": {"usable": usable, "forbidden": 0},
            "labor": {"dig": 0, "miners": 8}, "dwarves": {"total": 100}, "settings": {"traits": {"mining": -60}}, "others_on_map": {}, **more}


def ask(s, m, cfg=CFG):
    out, notes = [], []
    Q.rule(s, NS(memory=m, cfg=cfg), out, notes)
    return out, notes


def refused(m, tick, what="quarry", why=WALL, ok=False):
    Q.record({"type": what}, {"ok": ok, "rejected": not ok, "error": why}, m, 253 * 403200 + tick)


@test("the Garden fort's year four: asked for once two quarries were refused, on 26 Limestone; one way, not one a cycle")
def _():
    m, asked = Memory(), []
    for tick, usable, ok in YEAR4:
        got, _n = ask(fort(tick, usable), m)
        if got:
            asked.append(tick)
            a = got[0].action
            assert a["type"] == "quarry_way" and a["count"] == 26 and "stair" not in a, a
            Q.record(a, {"ok": True, "kind": "stair", "tiles": 20, "x": 1, "y": 2, "z": 3}, m, 253 * 403200 + tick)
        else:
            refused(m, tick, ok=bool(ok))
    assert asked[0] == 232245, asked
    assert all(b - a >= 28 * DAY for a, b in zip(asked, asked[1:])), asked
    rows = Q.journal({}, m)
    assert rows and rows[0]["state"] == "begun" and "a second stair begun, 20 tiles" in rows[0]["text"] and not Q.journal({}, m), rows


@test("hysteresis: short under 10, no longer at 20; between the two as it was")
def _():
    book = {}
    seen = [Q.short_of_stone({"stone_use": {"usable": n}}, book, CFG) for n in (12, 9, 12, 19, 20, 12, 9)]
    assert seen == [False, True, True, True, False, False, True], seen
    assert Q.short_of_stone({}, book, CFG) is True


@test("levels alone refused: the second stair only; stone in plenty and quarries refused: nothing")
def _():
    m = Memory()
    for t in (1000, 5000):
        refused(m, t, "start_project", LEVEL)
    got, _n = ask(fort(6000, 141), m)
    assert got and got[0].action["stair"] is True, got
    m = Memory()
    for t in (1000, 5000):
        refused(m, t)
    assert not ask(fort(6000, 141), m)[0]
    assert ask(fort(6000, 3), m)[0]
    refused(m, 6100, ok=True)                                   # a quarry found its wall: the count begins anew
    assert not ask(fort(6200, 3), m)[0]


@test("never under the alarm, with an enemy in reach, without a miner, with digging waiting, or switched off")
def _():
    m = Memory()
    refused(m, 1000), refused(m, 5000)
    for bad in ({"civ_alert": True}, {"others_on_map": {"threats_that_can_reach_dwarves": 3}}, {"labor": {"dig": 0, "miners": 0}},
                {"labor": {"dig": 60, "miners": 8}}):
        assert not ask(fort(6000, 0, **bad), m)[0], bad
    assert ask(fort(6000, 0), m)[0]


@test("one at a time: no quarry while the way is dug; marks nobody touched for 28 days are taken off, not sooner")
def _():
    m = Memory()
    way = {"kind": "drift", "tiles": 30, "pending": 30, "dug": 0, "dropped": 0}
    s = fort(1000, 0)
    s["stone_use"]["way"] = way
    got, notes = ask(s, m)
    assert not got and "30 of 30" in notes[0] and "way to new rock" in quarry_wait(s, m, CFG)
    s = fort(1000 + 27 * DAY, 0)
    s["stone_use"]["way"] = {**way, "pending": 12, "dug": 18}   # dug meanwhile: the clock begins anew
    assert not ask(s, m)[0]
    s = fort(1000 + 54 * DAY, 0)
    s["stone_use"]["way"] = {**way, "pending": 12, "dug": 18}
    assert not ask(s, m)[0]
    s["date"]["tick"] += DAY
    got, _n = ask(s, m)
    assert got and got[0].action == {"type": "quarry_way", "drop": True}, got
    s["stone_use"]["way"] = {**way, "pending": 0, "dug": 30}
    ask(s, m)
    assert Q.journal(s, m)[-1]["state"] == "dug" and quarry_wait(s, m, CFG) == ""


@test("a search that found nothing waits 56 days, then 112; one cut short is made again in 2")
def _():
    m = Memory()
    act, no = {"type": "quarry_way"}, {"ok": False, "rejected": True, "error": "no way to new rock: ..."}
    now = 253 * 403200
    for cut, days in ((True, 2), (False, 56), (False, 112), (False, 224), (False, 336), (False, 336)):
        Q.record(act, {**no, "timed_out": cut}, m, now)
        assert m.ext["quarryway"]["until"] == now + days * DAY, (cut, days, m.ext)
    m = Memory()
    refused(m, 1000), refused(m, 5000)
    for longer, days in ((None, 2), (2, 2), (4, 56)):           # cut short each time: twice as long, then it counts as nothing found
        a = ask(fort(6000, 0), m)[0][0].action
        assert a.get("longer") == longer, a
        Q.record(a, {**no, "timed_out": True}, m, now + 6000)
        assert m.ext["quarryway"]["until"] == now + 6000 + days * DAY, m.ext
        m.ext["quarryway"]["until"] = None


# --- the builder: a drawn map. Main stair x60 y60, its foot at z 60 (the fort's elevation 34) -----------------------------------

need_lua()
from lupa.lua53 import LuaRuntime  # noqa: E402

_tree = ast.parse((ROOT / "tests" / "test_builder.py").read_text(encoding="utf-8"))
HARNESS = next(n.value.value for n in _tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "HARNESS")
LUA = LuaRuntime(unpack_returned_tuples=True)
LUA.globals().LUA_DIR = str(ROOT / "lua")
B, W = LUA.execute(HARNESS, (ROOT / "lua" / "ai-layouts.lua").read_text(encoding="utf-8"),
                   (ROOT / "lua" / "ai-builder.lua").read_text(encoding="utf-8"))
T = LUA.table_from
B.WAY_SECONDS = 60                              # (the search's own clock is not what is tested)
B.now_tick = LUA.eval("function() return 1000 end")
B.quarry_home = LUA.eval("function() return function() return true end end")      # (no gates here: tests/test_119_gworks_quarry.py)
FOOT = 60


def floor(x1, y1, x2, y2, z, **kw):
    for x in range(x1, x2 + 1):
        for y in range(y1, y2 + 1):
            if (x, y) != (60, 60):
                W.set(x, y, z, T({"shape": "FLOOR", **kw}))


def world(suite=True, boxes=(), rock=None):
    """Two levels at the stair's foot (z 60, 61), each a passage east and west with its rooms' ground outlined; the suite at 59."""
    W.reset()
    B.CACHE = None
    for z in range(62, 81):                     # the harness's own wide halls: rock again, but for the stair
        for x in range(40, 81):
            for y in range(55, 66):
                if (x, y) != (60, 60):
                    W.set(x, y, z, T({"shape": "WALL"}))
    outlines = []
    for z in (60, 61):
        floor(50, 60, 70, 60, z)
        outlines.append({"x1": 46, "y1": 54, "x2": 74, "y2": 66, "z": z})
    if suite:                                   # x51-75 y140-164 round x66 y146
        floor(46, 55, 68, 77, 59, taken=True)
        outlines.append({"x1": 45, "y1": 54, "x2": 69, "y2": 78, "z": 59})
    outlines += list(boxes)
    B.level_areas = LUA.eval("function(l) return function() local o = {} for _, b in ipairs(l) do o[#o + 1] = b end return o end end")(
        T([T(b) for b in outlines]))
    B.quarry_rock = rock or LUA.eval("function() return true end")
    return outlines


def marks():
    out = {}
    for k, t in W.tiles.items():
        if t.designated:
            out[tuple(int(v) for v in k.split(","))] = t.dig_text
    return out


def whole(got):
    """Every tile marked was whole rock with rock all round, but where the way opens onto the passages (z 60, 61, y 60)."""
    for x, y, z in got:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    n = (x + dx, y + dy, z + dz)
                    t = W.get(*n)
                    if t.shape != "WALL":           # the side it opens to (and over or under that), never the tile over or under it
                        assert (dx, dy) != (0, 0) and W.get(x + dx, y + dy, z).shape != "WALL", ((x, y, z), n, t.shape)


@test("Garden fort: the suite under the main stair: a second stair a few tiles off, joined on two levels, past the suite; dry run first")
def _():
    outlines = world()
    r = B.quarry_way(T({"count": 26}), True)
    assert r.ok and r.kind == "stair" and r.dry_run and not marks(), dict(r)
    r = B.quarry_way(T({"count": 26}), False)
    assert r.ok and r.kind == "stair" and r.blocked == 59 and r.elev_bottom == 57, dict(r)
    got = marks()
    assert len(got) == r.tiles
    column = {z: k for (x, y, z), k in got.items() if (x, y) == (r.x, r.y)}
    assert column == {61: "j", 60: "i", 59: "i", 58: "i", 57: "u"}, column
    assert 4 <= max(abs(r.x - 60), abs(r.y - 60)) <= 16
    suite = outlines[2]
    assert not (suite["x1"] - 2 <= r.x <= suite["x2"] + 2 and suite["y1"] - 2 <= r.y <= suite["y2"] + 2), (r.x, r.y)
    for z in (60, 61):                          # each join a chain of tiles from the stair to the passage
        join = {(x, y) for (x, y, zz), k in got.items() if zz == z and k == "d"}
        at, reached = {(r.x, r.y)}, set()
        while at:
            reached |= at
            at = {(x + dx, y + dy) for x, y in at for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))} & join - reached
        assert reached - {(r.x, r.y)} == join and any(abs(y - 60) == 1 or y == 60 for _x, y in join), (z, join)
    whole(got)
    st = B.quarry_way_status()
    assert st.pending == r.tiles and st.dug == 0 and st.kind == "stair", dict(st)
    again = B.quarry_way(T({"count": 26}), False)
    assert not again.ok and "still to dig" in again.error, dict(again)


@test("no block: a drift out of the level's outline to rock clear of every level, and a chamber there")
def _():
    outlines = world(suite=False)
    assert "nothing dug" in B.quarry_way(T({"stair": True}), True).error
    r = B.quarry_way(T({"count": 26}), False)
    assert r.ok and r.kind == "drift" and r.chamber == 26 and 1 <= r.drift <= 20, dict(r)
    got = marks()
    assert len(got) == r.tiles == r.drift + 26 and {z for _x, _y, z in got} == {r.z}, got
    whole(got)
    clear = [(x, y) for x, y, _z in got if not any(b["x1"] - 2 <= x <= b["x2"] + 2 and b["y1"] - 2 <= y <= b["y2"] + 2 for b in outlines)]
    assert len(clear) >= 26, clear
    W.jobs = T({f"{r.x},{r.y},{r.z}": T({"job_type": 1})})
    d = B.quarry_way(T({"drop": True}), False)
    assert d.ok and d.dropped == r.tiles and not marks() and B.quarry_way_status() is None, dict(d)


@test("never beside water, an aquifer, warm stone or a cavern, nor over or under a room: a map ringed with one has no way")
def _():
    for bad in ({"liquid": True}, {"aquifer": True}, {"warm": True}, {"feature": True}):
        for dz in (0, 1, -2):
            world(suite=False)
            for x in range(44, 77):             # a ring round both levels, inside the outline: every drift would pass it
                for y in range(51, 70):
                    if x in (45, 46, 74, 75) or y in (52, 53, 67, 68):
                        for z in (60, 61):
                            W.set(x, y, z + dz, T(bad))
            r = B.quarry_way(T({"count": 26}), False)
            assert not r.ok and r.rejected and not marks(), (bad, dz, dict(r))
    big = {"x1": 5, "y1": 5, "x2": 115, "y2": 115}
    world(suite=False, boxes=[{**big, "z": 59}, {**big, "z": 62}])      # rooms' outlines right under one level and over the other
    r = B.quarry_way(T({"count": 26}), False)
    assert not r.ok and "no ordinary rock within 20 tiles" in r.error and not marks(), dict(r)


@test("water, not a room, under the main stair: no second stair; no stone the masons take: no drift")
def _():
    world(suite=False)
    W.set(60, 60, 59, T({"liquid": True}))
    r = B.quarry_way(T({"stair": True}), False)
    assert not r.ok and "water, warm stone or a cavern" in r.error, dict(r)
    world(suite=False, rock=LUA.eval("function() return false end"))
    r = B.quarry_way(T({"count": 26}), False)
    assert not r.ok and not marks(), dict(r)


@test("the game refuses one level of it: all of it is taken off again")
def _():
    world()
    real = B.quickfort_apply
    LUA.globals().REAL_APPLY = real
    B.quickfort_apply = LUA.eval("""function(mode, cells, z, x, y, command, dry)
        if z == 58 and command == nil then return {dig_designated = {value = 0}} end
        return REAL_APPLY(mode, cells, z, x, y, command, dry) end""")
    try:
        r = B.quarry_way(T({"count": 26}), False)
    finally:
        B.quickfort_apply = real
    assert not r.ok and "undone" in r.error and not marks() and B.quarry_way_status() is None, (dict(r), marks())


if __name__ == "__main__":
    finish()
