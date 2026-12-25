"""(0.112 6.4) A late bedrooms level is lived in where its digging has got to (lua/ai-feat-asdug.lua, f_asdug.py), and
the empty rooms of levels given up become bedrooms (lua/ai-feat-reuse.lua), on test_builder's fake fort.

    python tests/test_112_floors_asdug.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, have_lua, make_test, skip  # noqa: E402

TB = T1 = A = None
if have_lua():
    import test_111_floors_reuse as T1  # noqa: E402  (the reuse module on test_builder's fake fort)
    import test_builder as TB  # noqa: E402
    TB.LUA.execute("""local src, B = ...
      local old = reqscript
      local env = setmetatable({}, {__index = _G})
      env.reqscript = function(n)
        if n == 'ai-util' then return {abs_tick = function() return 5 end} elseif n == 'ai-builder' then return B end
        return old(n)
      end
      assert(load(src, 'asdug', 't', env))()
      ASDUG = env
    """, (ROOT / "lua" / "ai-feat-asdug.lua").read_text(encoding="utf-8"), TB.B)
    A = TB.LUA.globals().ASDUG


def _reset():
    if TB is None:
        skip("needs the lupa package (pip install lupa)")
    T1._reset()


test = make_test(before=_reset)
plain = make_test()
B, W = (TB.B, TB.W) if TB else (None, None)


def level(rooms=8, dug=3, **kw):
    """A bedrooms level whose ways and first `dug` rooms are dug; the rest is marked."""
    r = TB.start(kind="bedrooms", rooms=rooms, room_size=3, **kw)
    assert r.ok, r.error
    p = proj(r.project_id)
    a, zones = p.anchor, list(p.cells.zone.values())
    inside = {(a.x + c.x + i, a.y + c.y + j) for c in zones[dug:] for i in range(3) for j in range(3)}
    marked = 0
    for col_x, col in TB.LUA.globals().LAYOUTS.tiles_from_dig(p.cells.dig).items():
        for y in col.keys():
            at = (a.x + col_x, a.y + y)
            if at in inside:
                marked += 1
            else:
                W.set(*at, p.z, T1.lt({"shape": "FLOOR", "designated": False}))
    return r.project_id, p, marked


def proj(id_):
    return next(p for p in W.persist["ai-overseer/projects"].list.values() if p.id == id_)


def cut(id_, dry=False):
    return A.cut(T1.lt({"project_id": id_, "dry_run": dry}))


@test("three of eight rooms are dug: the level ends there, the marks of the rest are off, it is furnished at once and only those three get beds, doors and zones")
def _():
    id_, p, marked = level()
    sec = A.section().levels[1]
    assert (sec.rooms, sec.ready, sec.left) == (8, 3, marked), dict(sec)
    before = TB.designated_count()
    assert before == marked == 45
    dry = cut(id_, True)
    assert dry.ok and (dry.rooms, dry.dropped, dry.undug) == (3, 5, 45) and TB.designated_count() == before
    assert B.furnish_project(id_, True).ok is False
    r = cut(id_)
    assert r.ok and TB.designated_count() == 0, dict(r)
    d = B.dig_progress(proj(id_))
    assert d.dug == d.total and d.stuck == 0, dict(d)
    p = proj(id_)
    assert dict(p.furniture)["Bed"] == 3 and p.furniture.Door == 3 and p.summary.beds == 3 and p.summary.rooms == 3
    f = B.furnish_project(id_, True)
    assert f.ok, dict(f)
    texts = [c.text for c in W.placed.values()]
    assert texts.count("b") == 3 and texts.count("d") == 3 and texts.count("b(3x3)") == 3, texts
    for c in W.placed.values():
        if c.mode == "build":
            assert W.get(c.x, c.y, c.z).shape == "FLOOR", dict(c)
    assert not cut(id_).ok, "being furnished: nothing to cut"


@test("not cut: no whole room yet, all of them dug, rooms out of reach, the ruler's or a plan's own, a dormitory, no such level; a stair not cut")
def _():
    for kw, n in (({}, 0), ({}, 8)):
        _reset()
        id_, p, _m = level(dug=n)
        assert not cut(id_).ok, n
    for change in ("ruler", "grand", "dormitory", "stairs", "reused"):
        _reset()
        id_, p, _m = level()
        q = proj(id_)
        if change == "dormitory":
            q.params.dormitory = True
        elif change == "stairs":
            q.stairs = T1.lt({1: {"z": 50, "text": "u"}})
        else:
            q[change] = T1.lt({"level": 1})
        n = TB.designated_count()
        r = cut(id_)
        assert not r.ok and r.rejected and TB.designated_count() == n, change
        assert len(A.section().levels) == 0, "nor offered to the brain"
    _reset()
    id_, p, _m = level()
    kept, B.walk_group = B.walk_group, TB.LUA.eval("function() return 0 end")
    try:
        assert not cut(id_).ok
    finally:
        B.walk_group = kept
    assert not cut(99).ok and not cut(None).ok


@test("not saved: told, and every mark stands")
def _():
    id_, p, marked = level()
    was, B.save_projects = B.save_projects, TB.LUA.eval("function() return false end")
    try:
        r = cut(id_)
    finally:
        B.save_projects = was
    assert not r.ok and TB.designated_count() == marked


@test("the tiles of its floor's hall that are still rock stay marked: other levels hang on them")
def _():
    id_, p, marked = level()
    q = proj(id_)
    a = q.anchor
    corridor = next((x, y) for x, col in TB.LUA.globals().LAYOUTS.tiles_from_dig(q.cells.dig).items() for y in col.keys()
                    if not any(z.x <= x < z.x + 3 and z.y <= y < z.y + 3 for z in q.cells.zone.values()) and W.get(a.x + x, a.y + y, q.z).designated is False
                    and not any(b.x == x and b.y == y for b in q.cells.build.values()))
    W.set(a.x + corridor[0], a.y + corridor[1], q.z, T1.lt({"shape": "WALL", "designated": True}))
    q.links = T1.lt({1: {"x": corridor[0], "y": corridor[1]}})
    r = cut(id_)
    assert r.ok and TB.designated_count() == 1, dict(r)
    d = B.dig_progress(proj(id_))
    assert d.total == d.dug and B.furnish_project(id_, True).ok, "it waits for the hall no more"


@test("rooms of a level given up, empty four weeks: bedrooms with a bed, a door in the way and a zone, nothing dug; a room with two ways or too few of them: no")
def _():
    T1.fort(kind="bedrooms")
    T1.carve(58, 50, 60, 52)
    T1.carve(59, 53, 59, 54)
    W.persist["ai-overseer/projects"].list[1].area.x2 = 62
    T1.look()
    T1.look(28)
    assert T1.R.section().ready == 3, T1.rooms()
    dug = TB.designated_count()
    assert T1.R.take(TB.params(kind="bedrooms", rooms=20), B.load_projects(), None, True) is None, "three of twenty: a level is dug"
    r = TB.start(kind="bedrooms", rooms=6, room_size=3)
    assert r.ok and r.reused == 3 and TB.designated_count() == dug, dict(r)
    p = proj(r.project_id)
    assert dict(p.furniture) == {"Bed": 3, "Cabinet": 3, "Box": 3, "Door": 3} and p.summary.beds == 3, dict(p.furniture)
    assert B.furnish_project(r.project_id, True).ok
    got = [(c.x, c.y, c.text) for c in W.placed.values()]
    assert {(44, 54, "d"), (52, 54, "d"), (59, 53, "d")} <= set(got) and sum(t.startswith("b(") for *_c, t in got) == 3, got
    ways = {(44, 53), (52, 53), (59, 52)}
    assert not any((x, y) in ways for x, y, t in got if t in "bfh"), "nothing on the tile before the door"
    _reset()
    T1.fort(kind="bedrooms")
    T1.carve(44, 48, 44, 48)
    T1.look()
    T1.look(28)
    assert T1.R.take(TB.params(kind="bedrooms", rooms=2), B.load_projects(), None, True) is None


@test("the outline of a level never dug is struck off, one with a tile dug or marked, and a well's, stays")
def _():
    T1.fort()
    box = lambda x, **kw: {"x1": x, "y1": 20, "x2": x + 9, "y2": 27, "z": 72, "kind": "tombs", **kw}  # noqa: E731
    data = W.persist["ai-overseer/projects"]
    data.old_areas = T1.lt({1: box(5), 2: box(20), 3: box(35), 4: box(50, well=True), 5: box(65, kind="storage")})
    T1.carve(22, 22, 22, 22, 72)
    W.set(37, 22, 72, T1.lt({"designated": True}))
    T1.look()
    T1.look(1)
    left = [a.x1 for a in W.persist["ai-overseer/projects"].old_areas.values()]
    assert left == [20, 35, 50] and T1.R.section().cleaned == 2, left
    assert W.persist["ai-overseer/projects"].dropped_done == 5, "the count of levels ever built stands"


DAY = 1200


def ask(ready=4, rooms=24, wanted=20, age=30, still=0, alarm=False, cancel=False, phase="dig"):
    from features import f_asdug as F
    from planner_core import Proposal
    now = 254 * 403200 + 200 * DAY
    s = {"date": {"year": 254, "tick": 200 * DAY}, "homes": {"rooms_wanted": wanted}, "civ_alert": alarm,
         "asdug": {"levels": [{"id": 71, "rooms": rooms, "ready": ready, "left": 100}]},
         "projects": {"open": [{"id": 71, "kind": "bedrooms", "phase": phase, "started": {"year": 254, "tick": (200 - age) * DAY}}]}}
    m = NS(ext={"dig_crew": {"levels": {"71": {"since": now - still * DAY}}}})
    ps = [Proposal("slots", {"type": "cancel_project", "project_id": 71}, "x", 5)] * 2 if cancel else []
    F.rule(s, NS(cfg={}, memory=m, now=now), ps, [])
    return [p.action["type"] for p in ps]


@plain("brain: C's level 71 is cut, not cancelled; a level on its way is dug on; late by age, by standing still, or once there is a room for each")
def _():
    import features
    features.load()
    assert "asdug" in features.FEATURES, features.ERRORS
    assert ask(ready=20, cancel=True) == ["level_cut"], "388 of 521 tiles dug, and given up"
    assert ask() == [] and ask(still=13) == [] and ask(age=62) == []
    assert ask(still=14) == ["level_cut"] == ask(age=63)
    assert ask(ready=20, age=28) == ["level_cut"] and ask(ready=20, age=27) == [] and ask(ready=19, age=28) == []
    assert ask(age=90, alarm=True) == [] and ask(age=90, wanted=0) == [] and ask(age=90, ready=3) == []
    assert ask(age=90, ready=2, wanted=2) == ["level_cut"], "two rooms for the two without one"
    assert ask(ready=0, cancel=True) == ["cancel_project"] * 2 and ask(ready=24, age=90) == [] and ask(age=90, phase="furnish") == []


if __name__ == "__main__":
    sys.exit(finish())
