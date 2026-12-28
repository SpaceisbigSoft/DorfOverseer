"""0.115, second round: a quick look at the map's edge is no proof that there is no way out; the far rescue digs into the cavern
only behind a door that is shut, and refuses where one of its two barriers could not hold.

    python tests/test_115_round2_rescue.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import features  # noqa: E402
features.load()
import test_106_caverns as C6  # noqa: E402
import test_115_costs_walks as CW  # noqa: E402
import test_115_lostfar_rescue as LF  # noqa: E402

DAY = 1200
LUA = ROOT / "lua"


def edge():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, C = lua.execute(CW.EDGE, (LUA / "ai-way-out.lua").read_text(encoding="utf-8"), 96, 96, 9, 3)
    env.edge_groups(True)
    x, y, z = C.thaw()
    env.gates = None
    env.citizen_spots = lua.eval("function() return {{x = %d, y = %d, z = %d}} end" % (x, y, z))
    return env


@test("way_out: the only way out froze over since: a report whose own look was a quick one says `open`, never shut")
def _():
    env = edge()
    env.WAY.reports = 9                         # (the next report's look is due, and a quick one)
    row = CW.plain(env.report())
    assert row["open"] is True, row


@test("way_out: a quick look in the same tick is not the fresh one a traveller's or a caravan's `can't leave` asks for; a whole one is")
def _():
    env = edge()
    env.WAY.reports = 10
    assert 77 not in CW.plain(env.edge_groups())
    assert 77 in CW.plain(env.edge_groups_fresh())
    env.EDGE.groups[99] = True
    assert 99 in CW.plain(env.edge_groups_fresh())            # (not read a third time)


def digs(f):
    return [(g.x, g.y, g.z) for g in f.w.digs.values()]


@test("(lua) the steps that open the cavern are not ordered while the door is open, nor while it is locked but held open; the hatch waits shut")
def _():
    f = LF.Lock()
    first, h = f.to_break()
    foot = tuple(f.p.rescue_far.foot[a] for a in "xyz")
    assert foot not in digs(f) and not f.door.locked
    f.at(("Fikod", 180, 131, 137), ("Momuz", *first[1][:3]))
    f.door.closed = False                                   # (somebody in the doorway)
    r = f.beat()
    assert f.door.locked and h.locked and foot not in digs(f) and "does not close" in r.wait, dict(r)
    f.door.closed = True
    f.beat()
    assert f.door.locked and not h.locked and foot in digs(f)


@test("(lua) a hatch that stays open though locked: nothing is dug below it; with the cavern open the door is not opened behind it")
def _():
    f = LF.Lock()
    assert f.start().ok
    f.dig_new()
    f.beat()
    h = f.hatch()
    h.closed = False
    n = len(digs(f))
    r = f.beat()
    assert r.stage == "hatch" and "does not shut" in r.wait and len(digs(f)) == n, dict(r)
    f = LF.Lock()
    first, h = f.to_break()
    f.at(("Fikod", 180, 131, 137), ("Momuz", *first[1][:3]))
    f.beat()
    f.dig_new()
    f.beat()
    h.closed = f.low.closed = False                         # (0.118: one that shuts is enough)
    f.at(("Fikod", 134, 131, 143), ("Momuz", 134, 131, 150))
    r = f.beat()
    assert r.stage == "damaged" and f.door.locked, dict(r)
    h.closed = True
    assert f.beat().stage == "over" and h.locked and not f.door.locked


@test("(lua) given up with nothing opened and the miner on the stair: he is not locked under the hatch, the end comes once he is up")
def _():
    f = LF.Lock()
    first, h = f.to_break()
    f.at(("Fikod", 180, 131, 137), ("Momuz", *first[1][:3]))
    f.beat()
    assert f.door.locked
    f.w.stub["ai-waterworks"] = f.L.eval("""{undesignate = function() end, cancel_dig_jobs = function() end, job_on = function() return false end}""")
    f.w.C.set_switches(C6.T(f.L, {}), False)
    r = f.beat()
    assert r.stage == "closing" and not h.locked and not f.door.locked and "still on the stair" in r.wait, dict(r)
    f.at(("Fikod", 180, 131, 137), ("Momuz", 126, 131, 166))
    assert f.beat().stage == "over" and h.locked and not f.door.locked


@test("(lua) refused: the well's door locked already, an earlier stair of the well not shut, ground beside the lock; no dig is ordered")
def _():
    def no(change):
        f = LF.Lock()
        change(f)
        r = f.start()
        assert not r.ok and not digs(f), dict(r)
        return r.error
    assert "locked already" in no(lambda f: setattr(f.door, "locked", True))

    def older(f):
        f.tile(133, 131, 143, "STAIR_UPDOWN", 1)
        f.p.rescue = C6.T(f.L, {"cells": [{"x": 133, "y": 131, "z": 143}], "x": 1, "y": 1, "z": 1})
    assert "earlier way up" in no(older)
    assert "past its door" in no(lambda f: f.tile(130, 132, 166, "FLOOR", 1))
    assert "past its door" in no(lambda f: f.tile(134, 131, 167, "STAIR_DOWN", 1))


@test("(lua) an earlier stair's hatch is still shut by the ordinary rule while a far rescue is only digging")
def _():
    f = LF.Lock()
    f.p.rescue = C6.T(f.L, {"cells": [{"x": 133, "y": 131, "z": 143}], "x": 1, "y": 1, "z": 1, "hatch": {"x": 133, "y": 131, "z": 143}})
    f.w.bld["133,131,143"] = C6.T(f.L, {"type": "Hatch", "id": 9, "built": True, "locked": False})
    f.p.rescue_far = C6.T(f.L, {"stage": "dig"})
    f.at()
    due = f.w.WS.rescue_close_due(f.p)
    assert due and due[0] == "lock", due


@test("(lua) no other rule unlocks the door while the cavern may be open below; ours does at the end")
def _():
    f = LF.Lock()
    first, h = f.to_break()
    assert not f.far.holds(500)
    f.at(("Fikod", 180, 131, 137), ("Momuz", *first[1][:3]))
    f.beat()
    assert f.far.holds(500) and not f.far.holds(777)
    U = f.L.execute("""local src, far = ...
        local env = setmetatable({PARTS = {}, abs_tick = function() return 1 end, reqscript = function(n)
            if n == 'ai-far-rescue' then return far end return {hold_seal_doors = function() end} end}, {__index = _G})
        assert(load(src, 'doors', 't', env))()
        return env""", (LUA / "ai-util-doors.lua").read_text(encoding="utf-8"), f.far)
    b = C6.T(f.L, {"id": 500, "door_flags": {"forbidden": True}})
    U.lock_door(b, False, "thirst")
    assert b.door_flags.forbidden is True
    b.id = 501
    U.lock_door(b, False, "thirst")
    assert b.door_flags.forbidden is False


@test("(lua) somebody still down there on an old tunnel's tile, or on one that can't be read, is not `up`")
def _():
    for group in (5, 0):
        f = LF.Lock()
        first, _h = f.to_break()
        f.at(("Fikod", 180, 131, 137), ("Momuz", *first[1][:3]))
        f.beat()
        f.dig_new()
        f.beat()
        f.tile(170, 140, 137, "FLOOR", group)                # (no cavern's own ground)
        f.at(("Fikod", 170, 140, 137), ("Momuz", 134, 131, 150))
        assert f.beat().stage == "open", group


@test("(lua) somebody on the stair: shut at 12, not open again at 13 but past 20")
def _():
    f = LF.Lock()
    first, h = f.to_break()
    f.at(("Fikod", 180, 131, 137), ("Momuz", *first[1][:3]))
    f.beat()
    f.dig_new()
    f.beat()
    foot = f.p.rescue_far.foot
    for d, shut in ((13, False), (12, True), (13, True), (20, True), (21, False)):
        f.w.dangers = C6.T(f.L, [{"name": "Crundle", "x": foot.x + d, "y": foot.y, "z": 137}])
        f.beat()
        assert h.locked is shut and f.door.locked, d


@test("(lua) a messenger on the same ground is not called back: the planner names him, the rescue leaves him out")
def _():
    f = LF.Lock()
    f.at(("Fikod", 180, 131, 137), ("Kel, messenger", 170, 131, 137))
    assert f.far.start(180, 131, 137, False, C6.T(f.L, [2])).ok
    assert list(f.p.rescue_far.lost.values()) == [1]
    s = LF.stranded()
    s["entrances"]["stranded"].append({**s["entrances"]["stranded"][0], "id": 99, "mission": True})
    p, _n = LF.told(s, caverns_far_rescue_on=True)
    act, = [x.action for x in p if x.action["type"] == "well_rescue"]
    assert act["skip"] == [99], act


if __name__ == "__main__":
    raise SystemExit(finish())
