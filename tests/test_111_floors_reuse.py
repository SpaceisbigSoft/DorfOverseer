"""(0.111 6.4) Rooms that stand empty are used before new rock is dug: lua/ai-feat-reuse.lua, features/f_reuse.py,
on test_builder's fake fort, with the real builder, layouts and start_project.

    python tests/test_111_floors_reuse.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, have_lua, make_test, skip  # noqa: E402

LUA = B = W = TB = R = None
DAY = 1200
if have_lua():
    import test_builder as TB  # noqa: E402  (its fake fort; its tests run only when it is run itself)
    LUA, B, W = TB.LUA, TB.B, TB.W
    LUA.execute("""local src, B, W = ...
      X = {tick = 1000 * 1200, graves = {}, quarries = {}, works = {}, kept = {}, halted = false}
      local old = reqscript
      local util = {abs_tick = function() return X.tick end,
        site_get = function(k, d) return W.persist[k] or d end,
        site_put = function(k, v) if X.full then return false end W.persist[k] = v return true end}
      local env = setmetatable({}, {__index = _G})
      env.reqscript = function(n)
        if n == 'ai-util' then return util elseif n == 'ai-builder' then return B elseif n == 'ai-status' then return {is_halted = function() return X.halted end} end
        return old(n)
      end
      assert(load(src, 'reuse', 't', env))()
      R = env
      R.GAME.door = function(x, y, z) return W.peek(x, y, z).door end
      R.GAME.graves = function() return X.graves end
      R.GAME.quarries = function() return X.quarries end
      R.GAME.works = function() return X.works end
      R.GAME.kept = function() local o = {} for _, b in ipairs(X.kept) do table.insert(o, b) end return o end
      reqscript = function(n) if n == 'ai-feat-reuse' then return R end return old(n) end
    """, (ROOT / "lua" / "ai-feat-reuse.lua").read_text(encoding="utf-8"), B, W)
    R = LUA.globals().R
X = LUA.globals().X if LUA else None


def _reset():
    if TB is None:
        skip("needs the lupa package (pip install lupa)")
    TB._reset(False)
    LUA.execute("X.tick, X.graves, X.quarries, X.works, X.kept, X.halted, X.full = 1000 * 1200, {}, {}, {}, {}, false, nil; R.FEATURE.on_load()")


test = make_test(before=_reset)
plain = make_test()


def carve(x1, y1, x2, y2, z=70, **f):
    for x in range(x1, x2 + 1):
        for y in range(y1, y2 + 1):
            W.set(x, y, z, LUA.table_from({"shape": "FLOOR", **f}))


def fort(phase="cancelled", kind="storage", **more):
    """Two rooms of 5x5 north of the hall at z 70 (its floor ends at y 55), each with a way of one tile; a level given up."""
    carve(42, 49, 46, 53)
    carve(44, 54, 44, 54)
    carve(50, 49, 54, 53)
    carve(52, 54, 52, 54)
    p = {"id": 1, "kind": kind, "phase": phase, "z": 70, "anchor": {"x": 42, "y": 49}, "area": {"x1": 41, "y1": 48, "x2": 60, "y2": 54, "z": 70},
         "cells": {"dig": {1: {"x": 0, "y": 0, "text": "d(5x5)"}}, "place": {}, "build": {}, "zone": {}}, "params": {}, "summary": {}, "furniture": {}, **more}
    W.persist["ai-overseer/projects"] = lt({"next_id": 2, "list": {1: p}})
    assert R.mode(lt({"on": True})).ok


def lt(v):
    return LUA.table_from({k: lt(x) for k, x in v.items()}) if isinstance(v, dict) else v


def look(days=0):
    X.tick += days * DAY
    for _ in range(9):
        R.ensure()


def rooms():
    return sorted((r.x, r.y, r.w, r.h, r["from"]) for r in R.record().rooms.values())


BOTH = [(42, 49, 5, 5, "storage"), (50, 49, 5, 5, "storage")]


@test("both rooms are found, not the hall before them; four weeks empty, a store goes there: nothing is dug, it is furnished at once")
def _():
    fort()
    look()
    assert rooms() == BOTH, rooms()
    dug = TB.designated_count()
    assert R.section().ready == 0 and TB.start(kind="storage", piles=["wood", "food"], room_size=5).reused is None, "just seen: not yet"
    TB.W.reset()
    R.FEATURE.on_load()
    fort()
    look()
    look(28)
    assert R.section().ready == 2 and R.section().tiles == 50
    dry = B.start_project(TB.params(kind="storage", piles=["wood", "food"], room_size=5), lt({"year": 1, "tick": 1}), True)
    assert dry.ok and dry.reused == 2 and R.section().ready == 2, "a dry run takes nothing"
    r = TB.start(kind="storage", piles=["wood", "food"], room_size=5)
    assert r.ok and r.reused == 2 and r.project_id == 2 and TB.designated_count() == dug, dict(r)
    p = W.persist["ai-overseer/projects"].list[2]
    d = B.dig_progress(p)
    assert d.dug == d.total == 50 and p.phase == "dig", dict(d)
    f = B.furnish_project(2, True)
    assert f.ok, dict(f)
    assert sorted((c.x, c.y, c.z, c.text) for c in W.placed.values() if c.mode == "place") == [(42, 49, 70, "w(5x5)"), (50, 49, 70, "f(5x5)")]
    assert R.section().ready == 0 and R.section().used == 2
    look(7)
    assert rooms() == [], "not offered twice"
    assert TB.start(kind="storage", piles=["wood"], room_size=5).reused is None, "then rock, as before"


@test("too few tiles for what is asked: dug as before; two kinds share one room when it is large enough; workshops need a room each")
def _():
    fort()
    look()
    look(28)
    assert R.take(TB.params(kind="storage", piles=["wood", "food", "cloth", "stone"], room_size=7), B.load_projects(), None, True) is None
    assert R.take(TB.params(kind="bedrooms", rooms=8), B.load_projects(), None, True) is None      # (0.112: two rooms for eight)
    for kw in ({"ruler": True}, {"join": False}, {"join": "band"}, {"max_elev": -60}):
        assert R.take(TB.params(kind="storage", piles=["wood"], **kw), B.load_projects(), None, True) is None, kw
    assert R.take(TB.params(kind="workshops", shops=["Masons", "Still", "Loom"]), B.load_projects(), None, True) is None
    r = TB.start(kind="workshops", shops=["Masons", "Siege"])
    assert r.ok and r.reused == 2, dict(r)
    B.furnish_project(r.project_id, True)
    got = sorted((c.x, c.y, c.text) for c in W.placed.values() if c.mode == "build")
    assert got == [(44, 51, "wm"), (52, 51, "ws")], got


@test("never: water beside, above or below, an aquifer, a coffin on the level, a locked door, a zone, the ground of a work, out of reach, full of boulders")
def _():
    def left():
        look()
        return [r[0] for r in rooms()]
    def world(**kw):
        TB._reset(False)
        LUA.execute("X.graves, X.kept, X.tick = {}, {}, X.tick + 9 * 1200; R.FEATURE.on_load()")
        fort(**kw)
    for at in ((40, 50, 70), (44, 51, 71), (44, 51, 69), (48, 47, 70)):
        world()
        W.set(*at, lt({"liquid": True}))
        assert 42 not in left(), at
    world()
    W.set(41, 50, 69, lt({"aquifer": True}))
    assert left() == [50]
    world()
    X.graves = lt({1: {"x": 58, "y": 50, "z": 70}})
    assert left() == []
    LUA.execute("X.graves = {}")
    world()
    W.set(44, 54, 70, lt({"building": True, "door": "shut"}))
    assert left() == [50]
    world()
    W.set(44, 54, 70, lt({"building": True, "door": "open"}))
    assert left() == [42, 50]
    world()
    W.set(44, 51, 70, lt({"zones": {1: "Bedroom"}}))
    assert left() == [50]
    world()
    X.kept = lt({1: {"x1": 46, "y1": 53, "x2": 47, "y2": 54, "z": 70}})
    assert left() == [50]
    world()
    carve(42, 49, 46, 51, items=True)
    assert left() == [50]
    world()
    kept, B.walk_group = B.walk_group, LUA.eval("function() return 0 end")
    try:
        assert left() == []
    finally:
        B.walk_group = kept


@test("a level still open, a tomb level, a workshops level with rooms kept for the next shop: theirs; halted or switched off: nothing is looked for")
def _():
    for kw in ({"phase": "furnish"}, {"kind": "tombs", "phase": "done"}, {"kind": "were_cells"}, {"kind": "workshops", "phase": "done", "free_left": 2}):
        TB._reset(False)
        R.FEATURE.on_load()
        fort(**kw)
        look()
        assert rooms() == [], kw
    X.halted = True
    fort()
    look(9)
    assert rooms() == []
    X.halted = False
    look()
    assert rooms() == BOTH
    R.mode(lt({"on": False}))
    look(40)
    assert dict(R.section()) == {"mode": False} and TB.start(kind="storage", piles=["wood"], room_size=5).reused is None


@test("a room used for a while and empty again begins its four weeks anew; a hall wide open is no room")
def _():
    fort()
    look()
    W.set(44, 51, 70, lt({"taken": True, "building": True}))
    look(20)
    assert [r[0] for r in rooms()] == [50]
    W.set(44, 51, 70, lt({"taken": False, "building": False}))
    look(9)
    assert R.section().ready == 1 and len(rooms()) == 2
    for x in range(42, 47):
        W.set(x, 54, 70, lt({"shape": "FLOOR"}))
    look(9)
    assert [r[0] for r in rooms()] == [50], "five ways out"


@test("a quarry's chamber and a farm hall retired before its water; with the plug gone the hall is left")
def _():
    R.mode(lt({"on": True}))
    carve(42, 50, 47, 54, 72)
    X.quarries = lt({1: {"x": 42, "y": 50, "z": 72, "tiles": {i + 1: {1: 42 + i % 6, 2: 50 + i // 6} for i in range(30)}}})
    carve(50, 49, 54, 52, 74)
    carve(52, 53, 52, 54, 74)
    tiles = {i + 1: {"x": 50 + i % 5, "y": 49 + i // 5, "z": 74} for i in range(20)}
    X.works = lt({"irrigation": {"kind": "irrigation", "stage": "retired", "plan": {"tiles": tiles, "plug": {"x": 30, "y": 30, "z": 74}}}})
    look()
    assert rooms() == [(42, 50, 6, 5, "quarry"), (50, 49, 5, 4, "farm hall")], rooms()
    X.quarries = lt({})
    W.set(30, 30, 74, lt({"shape": "FLOOR"}))
    look(8)
    assert rooms() == [(42, 50, 6, 5, "quarry")], "the quarry's tiles are remembered"


@test("second look: a door locked, a coffin put near or the level closed with rooms of its own since the survey: not taken; two rooms with another's ground between them make no level")
def _():
    def world():
        TB._reset(False)
        LUA.execute("X.graves, X.kept = {}, {}; R.FEATURE.on_load()")
        fort()
        look()
        look(28)
        assert R.section().ready == 2

    def taken(**kw):
        r = R.take(TB.params(**(kw or {"kind": "workshops", "shops": ["Masons", "Loom"]})), B.load_projects(), None, True)
        return r and r.reused
    world()
    assert taken() == 2
    W.set(44, 54, 70, lt({"building": True, "door": "shut"}))
    assert taken() is None and taken(kind="workshops", shops=["Loom"]) == 1
    world()
    X.graves = lt({1: {"x": 48, "y": 51, "z": 70}})
    assert taken(kind="workshops", shops=["Loom"]) is None
    world()
    W.persist["ai-overseer/projects"].list[1].need = "well"
    assert taken(kind="workshops", shops=["Loom"]) is None
    world()
    X.kept = lt({1: {"x1": 48, "y1": 51, "x2": 48, "y2": 51, "z": 70}})
    assert taken() is None and taken(kind="workshops", shops=["Loom"]) == 1


@test("second look: a quarry a corridor goes through is no room; a throw after the project is saved digs no second level")
def _():
    R.mode(lt({"on": True}))
    carve(42, 50, 47, 54, 72)
    carve(44, 47, 44, 49, 72)
    X.quarries = lt({1: {"x": 42, "y": 50, "z": 72, "tiles": {i + 1: {1: 42 + i % 6, 2: 50 + i // 6} for i in range(30)}}})
    look()
    assert rooms() == []
    TB._reset(False)
    R.FEATURE.on_load()
    fort()
    look()
    look(28)
    LUA.execute("PUT = PUT or R.reqscript('ai-util').site_put; R.reqscript('ai-util').site_put = function() error('disk') end")
    try:
        r = TB.start(kind="storage", piles=["wood"], room_size=5)
    finally:
        LUA.execute("R.reqscript('ai-util').site_put = PUT")
    assert r.ok and r.reused == 1 and len(list(W.persist["ai-overseer/projects"].list.values())) == 2 and TB.designated_count() == 0


@test("the record not saved: told, and no project stands")
def _():
    fort()
    look()
    look(28)
    was, B.save_projects = B.save_projects, LUA.eval("function() return false end")
    try:
        r = TB.start(kind="storage", piles=["wood"], room_size=5)
    finally:
        B.save_projects = was
    assert not r.ok and "save" in r.error and R.section().ready == 2


@plain("brain: the switch is told once, the rooms are noted, a level put into them is written down once; the effect")
def _():
    import planner  # noqa: F401
    import features
    from effects import floors_reuse as E
    from features import f_reuse as F
    from planner import Memory
    features.load()
    assert "reuse" in features.FEATURES, features.ERRORS

    def ask(x):
        ps, notes = [], []
        F.rule({"reuse": x}, NS(cfg={}, memory=None), ps, notes)
        return [p.action for p in ps], notes
    assert ask({"mode": False})[0] == [{"type": "reuse_mode", "on": True}] and ask({}) == ([], []) == ask({"error": "x"})
    room = {"x": 42, "y": 49, "e": 30, "w": 5, "h": 5, "from": "storage", "days": 30}
    acts, notes = ask({"mode": True, "ready": 2, "tiles": 50, "rooms": [room]})
    assert acts == [] and "2 room(s) of 50 tiles" in notes[0]
    m, s = Memory(), {"reuse": {"mode": True, "last": {"project_id": 7, "kind": "storage", "rooms": 2, "tiles": 50, "from": "quarry"}}}
    assert "50 tiles not dug" in F.journal(s, m)[0]["text"] and F.journal(s, m) == []
    now = {"projects": {"open": [{"id": 7, "phase": "furnish"}]}}
    assert E.furnished({}, now, {}, {"reused": 2, "project_id": 7}) is True and E.furnished({}, now, {}, {"project_id": 7}) is None


if __name__ == "__main__":
    sys.exit(finish())
