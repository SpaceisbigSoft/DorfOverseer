"""(0.109.5) A door of the cavern seal found open is told (lua/ai-seal-doors.lua, brain/planner_seal_doors.py).

A, 24 Dec 2026 (0.109.0), 09:20 to 11:11: door 1267 ten times "found open" under the standing seal, told to nobody.

    python tests/test_1095_seal_doors.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

import features  # noqa: E402
import test_r140_g7 as g7  # noqa: E402
from planner_core import Memory, NEEDS_YOU, PLANNER_CONFIG  # noqa: E402

MOD = r"""
local e, src = ...
local m = setmetatable({}, {__index = e})
m.dfhack = setmetatable({units = setmetatable({getUnitsInBox = function() return e.G.near or {} end}, {__index = e.dfhack.units})},
                        {__index = e.dfhack})
m.df = setmetatable({job_type = {[7] = 'BuildLever'}}, {__index = e.df})
assert(load(src, 'ai-seal-doors', 't', m))()
e.G.mods['ai-seal-doors'] = m
return m
"""


def rig():
    L, E = g7.lua_rig()
    src = (ROOT / "lua" / "ai-seal-doors.lua").read_text(encoding="utf-8")
    M = L.execute(MOD, E, src)
    g7.place(L, E, [g7.HOME, g7.BEAST])
    return L, E, M, E.G.tiles["111,154,134"]


def rows(M):
    return list(M.report().list.values())


@test("lua: opened by nobody of the AI's: written down with the AI's last write, who stands near and that it is shut again")
def _():
    L, E, M, door = rig()
    assert g7.seal(L, E).ok and rows(M) == []
    door.door_flags.forbidden = False
    E.df["global"].cur_year_tick = 621
    E.G.near = g7.T(L, [{"id": 5, "name": "Kogan", "pos": {"x": 111, "y": 153, "z": 134}, "job": {"current_job": {"job_type": 7}}}])
    assert g7.seal(L, E).ok and door.door_flags.forbidden
    r, = rows(M)
    assert (r.id, r.why, r.shut, r.x) == (609, "found open", True, 111), dict(r)
    assert r.last.locked is True and r.last.why == "seal" and r.last.ago == 621, dict(r.last)
    assert r.near[1].id == 5 and r.near[1].job == "BuildLever", dict(r.near[1])


@test("(0.110) a ghost by the door is named: DFHack calls it dead, and it was left out; so is an item in the doorway")
def _():
    from planner_seal_doors import opener
    L, E, M, door = rig()
    g7.seal(L, E)
    door.door_flags.forbidden = False
    E.dfhack.units.isGhost = L.eval("function(u) return u.id == 6 end")
    E.dfhack.units.isDead = L.eval("function(u) return u.id >= 6 end")
    E.G.near = g7.T(L, [{"id": n, "name": f"u{n}", "pos": {"x": 111, "y": 153, "z": 134}, "job": {}} for n in (5, 6, 7)])
    g7.seal(L, E)
    r, = rows(M)
    assert [(u.id, u.ghost) for u in r.near.values()] == [(5, None), (6, True)]
    assert "a ghost" in opener({"near": [{"id": 6, "name": "u6", "ghost": True}]})
    assert "a sock lies in the doorway" in opener({"item": "a sock"})


@test("lua: opened by the AI (a lure's or a drop's unlock is let through): its rule is named; not one held open on purpose")
def _():
    L, E, M, door = rig()
    g7.seal(L, E)
    E.reqscript("ai-util").lock_door(door, False, "lure")
    g7.seal(L, E)
    r, = rows(M)
    assert r.last.locked is False and r.last.why == "lure", dict(r.last)
    L, E, M, door = rig()
    g7.seal(L, E)
    E.G.mods["ai-lure"].held_open = L.eval("function() return {[609] = true} end")
    E.reqscript("ai-util").lock_door(door, False, "lure")
    g7.seal(L, E)
    assert rows(M) == []


@test("lua: one that will not lock reads shut false; found again within a day it is one row, counted; a dry run writes nothing")
def _():
    L, E, M, door = rig()
    E.G.tiles["111,154,134"] = E.G.door(610, True)
    E.seal_cavern("all caverns", g7.T(L, g7.TILES), False, True, 130, 140, False, g7.T(L, {}))
    assert rows(M) == []
    g7.seal(L, E)
    g7.seal(L, E)
    g7.seal(L, E)
    bad = [r for r in rows(M) if r.shut is False]
    assert bad and bad[0].id == 610 and len(rows(M)) <= 2 and max(r.n for r in rows(M)) >= 2, [dict(r) for r in rows(M)]


@test("lua: without the new file the seal locks as before")
def _():
    L, E = g7.lua_rig()
    g7.place(L, E, [g7.HOME, g7.BEAST])
    door = E.G.tiles["111,154,134"]
    g7.seal(L, E)
    door.door_flags.forbidden = False
    assert g7.seal(L, E).ok and door.door_flags.forbidden


ROW = {"id": 1267, "why": "found open", "x": 109, "y": 136, "z": 158, "n": 1, "shut": True, "near": [],
       "last": {"locked": True, "why": "seal", "ago": 621}}


def fort(*rs):
    s = g7.fort()
    from planner_core_base import abs_tick
    now = abs_tick(s)
    s["threats"]["seal_doors"] = {"list": [dict(ROW, tick=now - 100, **r) if "tick" not in r else {**ROW, **r, "tick": now + r["tick"]}
                                           for r in rs]}
    return s


def told(s, m):
    return [e for e in features.journal(s, m, PLANNER_CONFIG) if e.get("what") == "seal_door_open"]


def asks(s, m):
    import planner
    return [n for n in planner.plan(s, m)[1] if n.startswith(NEEDS_YOU) and "cavern seal" in n]


@test("brain: each find is one journal line, told once; shut again it asks nothing of the player")
def _():
    m, s = Memory(), fort({"tick": -900}, {"tick": -100})
    e = told(s, m)
    assert len(e) == 2 and "door 1267 at x109 y136 elevation 58 found open; locked again (not the AI" in e[0]["text"], e
    assert told(s, m) == [] and asks(s, m) == []


@test("brain: one that would not lock is asked about; nothing with the switch off")
def _():
    m, s = Memory(), fort({"tick": -100, "shut": False})
    assert len(asks(s, m)) == 1
    old = PLANNER_CONFIG["caverns_door_told_on"]
    PLANNER_CONFIG["caverns_door_told_on"] = False
    try:
        assert told(s, m) == [] and asks(s, m) == []
    finally:
        PLANNER_CONFIG["caverns_door_told_on"] = old


if __name__ == "__main__":
    finish()
