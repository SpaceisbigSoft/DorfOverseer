"""(0.116c, swimin) An ordinary cistern's floodgate against what swims in the water it is filled from. Drawn maps.

    python tests/test_116c_swimin_cistern.py
"""
from __future__ import annotations

import ast
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from lua_modules_util import whole_src  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
import planner_wells as PW  # noqa: E402

LUA = Path(os.environ.get("LUA_FROM") or ROOT / "lua")
CFG = dict(PLANNER_CONFIG)


def drawn(name):
    """MAP of test_116_swim_ways: a level a string, a tile a letter (importing that file would run it)."""
    for n in ast.parse((ROOT / "tests" / "test_116_swim_ways.py").read_text(encoding="utf-8")).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == name:
            return ast.literal_eval(n.value)


# the lake at x1-20; its shore (,) south; rock; plug x21, tunnel x22-23, floodgate x24, the room with its stair x25-26
LAKE = ["", "#" + "~" * 20 + "wwww.S", "#" + "," * 20 + "######", "#" * 27, "#~~~~~~~~~#######"]

SETUP = r"""
local W = ...
local e = W.e
local d = {stage = 'filling', lever_id = 5, plan = {v = 2, floodgate = {x = 24, y = 1}, plug = {x = 21, y = 1}, water = {x = 20, y = 1}, well = {x = 25, y = 1, z = 3},
    cistern = {x1 = 25, y1 = 1, x2 = 26, y2 = 1, z = 2}, intake_z = 2, tunnel_path = {{x = 24, y = 1}, {x = 23, y = 1}, {x = 22, y = 1}, {x = 21, y = 1}}}}
W.d, W.closed, W.depth, W.ours, W.wet, W.sealed, W.units, W.pulls, W.said = d, false, 2, 0, 0, true, {}, 0, {}
W.store = {}
W.m['ai-util'] = {site_get = function(k) return W.store[k] end, site_put = function(k, v) W.store[k] = v return true end}
W.m['ai-shaft-reach'] = {fastest = function() return 900, true end, SHUT_MORE = 25, tiles_for = function(s, beat, looks) return math.ceil(looks * beat * 100 / s) - (W.near or 26) end}
W.m['ai-builder'] = {CISTERN_KEY = 'c', CISTERN_FULL = 6, cistern_data = function() return W.d end, hostile_wild = function(u) return u.wild == true end,
    tile_info = function() return {liquid = true, depth = W.depth} end, cistern_leak_at = function() return nil end,
    citizens_in_deep_water = function() return W.wet end, cistern_sealed = function() return W.sealed end, cistern_way = function(p) return p.tunnel_path end,
    units_on_tiles = function() return W.ours end, cistern_lever_link = function() return {linked = true} end,
    pull = function(id, now) assert(id == 5 and now == true) W.pulls = W.pulls + 1; W.closed = not W.closed return true end}
e.df.building_type = {Floodgate = 9}
e.print = function(x) W.said[#W.said + 1] = x end
e.dfhack.buildings.findAtTile = function(p)
    if p.x == 24 and p.y == 1 and p.z == 2 then
        return {id = 3, getType = function() return 9 end, getBuildStage = function() return 1 end, getMaxBuildStage = function() return 1 end,
                gate_flags = {closed = W.closed, closing = false, opening = false}}
    end
end
e.dfhack.units = {isActive = function() return true end, isDead = function(u) return u.dead == true end, isCitizen = function(u) return u.ours == true end,
    isFortControlled = function() return false end, isTame = function(u) return u.tame == true end, isDanger = function(u) return u.danger == true end,
    isGreatDanger = function(u) return u.great == true end, getReadableName = function() return 'Ngokang' end}
e.df.global.world.units.active = W.units
e.dfhack.timeout = function(n, unit, f) assert(n == 100 and unit == 'ticks') W.cb = f return 1 end
e.dfhack.timeout_active = function() return W.cb end
function W.put_unit(t) t.id, t.flags1, t.enemy, t.race, t.caste = 7, {}, {caste_flags = {CAN_SWIM_INNATE = t.swims ~= false}}, 0, 0; W.units[1] = t end
function W.beat(n)
    for _ = 1, n or 1 do
        e.df.global.cur_year_tick = e.df.global.cur_year_tick + 100
        local f = W.cb
        W.cb = nil
        if f then f() end
    end
end
return W
"""


def world(rows=LAKE):
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    names = ("ai-swim", "ai-cistern-swim")
    levels = {z: "\n".join(["#" * 32] * 16) for z in range(7)}
    levels[2] = "\n".join((rows[y] if y < len(rows) else "").ljust(32, "#") for y in range(16))
    w = lua.execute(drawn("MAP"), lua.table_from({n: whole_src(f"{n}.lua") for n in names}), None, lua.table_from(levels))
    w.lua = lua
    lua.execute(SETUP, w)
    return w, w.m["ai-cistern-swim"]


def unit(w, x, y, z=2, **kw):
    w.put_unit(w.lua.table_from({"pos": w.lua.table_from({"x": x, "y": y, "z": z}), "great": True, **kw}))


# --- the gap ---------------------------------------------------------------------------------------------------------

@test("the gap: while it fills, a swimmer's way leads from the lake through the open floodgate to the room's stair; shut, it ends there")
def _():
    w, _s = world()
    group = w.lua.execute("return {[1] = true}")
    pos = w.lua.table_from({"x": 3, "y": 1, "z": 2})
    w.put(24, 1, 2, "D")
    w.e.dfhack.buildings.findAtTile = w.lua.execute("local W = ... return function() return {gate_flags = {closed = W.closed}, getType = function() return 9 end} end", w)
    assert w.m["ai-swim"].follow(pos, group).spot.x == 25
    w.closed = True
    r = w.m["ai-swim"].follow(pos, group)
    assert r.spot is None and r.whole is True


# --- the look --------------------------------------------------------------------------------------------------------

@test("a great beast in its water, or on the shore of it: shut; too far, in another water, no swimmer, tame, one of ours: not")
def _():
    for want, x, y, kw in ((True, 16, 1, {}), (True, 16, 2, {}), (True, 16, 1, {"great": False, "danger": True}), (True, 16, 1, {"great": False, "wild": True}),
                           (True, 22, 1, {}), (False, 3, 1, {}), (False, 9, 4, {"near": 20}), (False, 16, 1, {"swims": False}), (False, 16, 1, {"tame": True}),
                           (False, 16, 1, {"ours": True}), (False, 16, 1, {"great": False}), (False, 16, 1, {"dead": True})):
        w, s = world()
        kw = dict(kw)
        w.near = kw.pop("near", None)
        unit(w, x, y, **kw)
        s.ensure()
        w.beat()
        assert w.closed is want and w.pulls == int(want), (x, y, kw)
        assert (s.held(w.d) is not None) is want


@test("not on one of ours in the tunnel; not while the fort is short of water; not with the switch off; not before the plug is dug")
def _():
    for how in ("ours", "dry", "off", "opening"):
        w, s = world()
        unit(w, 16, 1)
        if how == "ours":
            w.ours = 1
        elif how == "opening":
            w.d.stage = "opening"
        else:
            s.set(w.lua.table_from({"on": how != "off", "dry": how == "dry"}))
        s.ensure()
        w.beat(3)
        assert w.closed is False, how


@test("it swims away: opened after half a day clear and a day shut, not sooner; at the edge it stays shut")
def _():
    w, s = world()
    unit(w, 16, 1)
    s.ensure()
    w.beat()
    unit(w, 10, 1)                         # out of the open gate's range, inside the shut one's
    w.beat(20)
    assert w.closed is True
    w.units[1] = None
    w.beat(5)
    assert w.closed is True
    w.beat(2)
    assert w.closed is False and w.d.swim is None and w.d.swim_rest is None and w.pulls == 2
    w.beat(30)
    assert w.pulls == 2


@test("it stays: opened after 3 days all the same (no fort goes thirsty), once, and shut no more till it has been gone a day; on trial: held")
def _():
    w, s = world()
    unit(w, 16, 1)
    s.ensure()
    w.beat(36)
    assert w.closed is True
    w.beat(2)
    assert w.closed is False and w.d.swim_rest is True
    w.beat(100)
    assert w.pulls == 2, "no flapping"
    w.units[1] = None
    w.beat(13)
    unit(w, 16, 1)
    w.beat()
    assert w.closed is True and w.pulls == 3
    w, s = world()
    s.set(w.lua.table_from({"on": True, "hold": True}))
    unit(w, 16, 1)
    s.ensure()
    w.beat(200)
    assert w.closed is True and w.pulls == 1
    s.set(w.lua.table_from({"on": True, "hold": True, "dry": True}))     # thirst wins there too
    w.beat()
    assert w.closed is False
    s.set(w.lua.table_from({"on": True, "hold": True, "dry": False}))    # and no flapping with it
    w.beat(50)
    assert w.pulls == 2


@test("not opened again where that is another's affair: full, a leak or a gap, a flood; the mark goes, the cistern's own rules take over")
def _():
    for k, v in (("depth", 6), ("sealed", False), ("wet", 1)):
        w, s = world()
        unit(w, 16, 1)
        s.ensure()
        w.beat()
        w[k] = v
        w.units[1] = None
        w.beat(20)
        assert w.closed is True and w.pulls == 1 and w.d.swim is None and w.cb is None, k


@test("a load between: the look starts again from the save and opens what it shut; switched off: opened at once")
def _():
    w, s = world()
    unit(w, 16, 1)
    s.ensure()
    w.beat()
    s.WATCH, s.MODE, w.cb = w.lua.table(), None, None
    w.units[1] = None
    s.ensure()
    w.beat(20)
    assert w.closed is False
    unit(w, 16, 1)
    w.beat()
    assert w.closed is True
    s.set(w.lua.table_from({"on": False}))
    w.beat()
    assert w.closed is False
    w.beat()
    assert w.cb is None, "and the look ends"


@test("on trial the plug waits for one in the water; as shipped, and when short of water, it does not")
def _():
    w, s = world()
    unit(w, 16, 1)
    assert s.plug_waits(w.d.plan) is None
    s.set(w.lua.table_from({"on": True, "hold": True}))
    assert "Ngokang swims 4 tiles off" in s.plug_waits(w.d.plan)
    s.set(w.lua.table_from({"on": True, "hold": True, "dry": True}))
    assert s.plug_waits(w.d.plan) is None


# --- the brain's word ------------------------------------------------------------------------------------------------

def rule(cfg=None, short=False, **st):
    s = {"date": {"year": 300, "tick": 1200}, "orders": [], "dwarves": {"total": 20, "needs_medical_care": 1 if short else 0}, "stocks": {"drink": 500},
         "water": {"cistern_status": dict({"stage": "filling", "v": 2, "depth": 2, "gate": "shut", "lever_linked": True}, **st)}}
    props, notes = [], []
    PW._cistern_rule(s, Memory(), dict(CFG, **(cfg or {})), props, notes, {})
    return props, notes


@test("brain: the word is sent only when it differs; held: no step is asked; an older bridge: as before; hold is on trial")
def _():
    from switches_off import TRIAL
    assert CFG["water_swim_on"] is True and CFG["water_swim_hold_on"] is False and "water_swim_hold_on" in TRIAL
    base = {"on": True, "hold": False, "dry": False}
    p, n = rule(swim=dict(base, held="its floodgate is shut while Ngokang swims in its water"))
    assert p == [] and any("Ngokang" in x for x in n)
    p, _ = rule(swim=base)
    assert [x.action.get("swim") for x in p] == [None]
    p, _ = rule(swim=base, short=True)
    assert p[0].action == {"type": "cistern_step", "swim": dict(base, dry=True)}
    p, _ = rule({"water_swim_hold_on": True}, swim=base)
    assert p[0].action["swim"] == dict(base, hold=True)
    p, _ = rule({"water_swim_on": False}, swim=base)
    assert p[0].action["swim"] == {"on": False, "hold": False, "dry": False}
    p, _ = rule(short=True)
    assert all("swim" not in x.action for x in p)


finish()
