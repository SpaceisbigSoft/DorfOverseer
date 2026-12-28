"""(0.119 night, trapread) What a sprung cage trap holds is read by where the full cage lies, not from the trap's own items.

The night of 28 Dec: 81 season states with 0 full traps and 0 prisoners in traps while goblins and Cyclopes were caught. The
bait room at the tick of its catch: 3 traps, 2 with a cage, none with a creature.

    python tests/test_119_ntrapread_catch.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
for d in ("tests", "brain"):
    sys.path.insert(0, str(ROOT / d))
from harness import finish, need_lua, test  # noqa: E402

SIM = r"""
local dir = ...
local W = {traps = {}, cages = {}}
local e = setmetatable({}, {__index = _G})
local mods = {}
local function item(o)
    o.flags = o.flags or {}
    o.getType = function() return 7 end
    return o
end
-- a trap at x (built, state 0), with an empty cage among its items or none
function W.trap(x, empty)
    local b = {id = x, x1 = x, centerx = x, centery = 1, z = 1, trap_type = 1, state = 0, jobs = {}, contained_items = {},
               getType = function() return 3 end, getBuildStage = function() return 1 end, getMaxBuildStage = function() return 1 end}
    if empty then b.contained_items[1] = {item = item{pos = {x = x, y = 1, z = 1}, flags = {in_building = true}}} end
    W.traps[#W.traps + 1] = b
    return b
end
function W.cage(x, unit, flags) local c = item{pos = {x = x, y = 1, z = 1}, unit = unit, flags = flags or {}}; W.cages[#W.cages + 1] = c; return c end
e.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
e.df = {item_type = {CAGE = 7, [7] = 'CAGE'}, general_ref_type = {CONTAINS_UNIT = 5}, building_type = {Trap = 3, [3] = 'Trap', Bridge = 4},
        trap_type = {CageTrap = 1, [1] = 'CageTrap', StoneFallTrap = 2, WeaponTrap = 6, Lever = 8},
        global = {world = {items = {other = {CAGE = W.cages}}, buildings = {other = {TRAP = W.traps, STOCKPILE = {}}}}}}
e.dfhack = {items = {getGeneralRef = function(it) return it.unit and {unit_id = it.unit} or nil end},
            buildings = {findAtTile = function(p) for _, b in ipairs(W.traps) do if b.x1 == p.x then return b end end end}}
e.reqscript = function(n)
    if n == 'ai-util' then return {site_get = function(_, d) return d end, site_put = function() end} end
    if not mods[n] then
        local f = assert(io.open(dir .. '/' .. n .. '.lua')); local s = f:read('a'); f:close()
        mods[n] = setmetatable({}, {__index = e})
        assert(load(s, n, 't', mods[n]))()
    end
    return mods[n]
end
W.C = e.reqscript('ai-cage-catch')
W.M = e.reqscript('ai-trap-moves')
return W
"""


def world():
    need_lua()
    from lupa.lua53 import LuaRuntime
    return LuaRuntime(unpack_returned_tuples=True).execute(SIM, str(ROOT / "lua"))


@test("the night's bait room: three traps, two cages in them, the Cyclops's cage beside the third: one catch")
def _():
    W = world()
    a, b, c = W.trap(1, True), W.trap(2, True), W.trap(3, False)
    W.cage(3, 19704)
    got = [(r.loaded, r.caught) for r in map(W.C.look, (a, b, c))]
    assert got == [(True, None), (True, None), (False, 19704)], got


@test("no catch: an empty cage on the tile, a full one elsewhere, carried or built in; a trap loaded again beside the old cage is ready")
def _():
    W = world()
    t = W.trap(3, False)
    W.cage(3, None)
    W.cage(4, 1)
    W.cage(3, 2)
    assert W.C.look(t).caught == 2
    for flag in ("in_inventory", "in_building"):
        W = world()
        t = W.trap(3, False)
        W.cage(3, 2).flags[flag] = True
        assert W.C.look(t).caught is None, flag
    W = world()
    t = W.trap(3, True)
    W.cage(3, 20261)
    r = W.C.look(t)
    assert (r.loaded, r.caught) == (True, None)


@test("the moves of the traps: one that holds a catch says so, and is free to move once it is loaded again")
def _():
    W = world()
    W.trap(3, False)
    W.cage(3, 20261)
    r = W.M.GAME.at(W.trap(8, True).contained_items[1]["item"]["pos"])
    assert (r.out, r.holds) == (False, None)
    r = W.M.GAME.at(W.cages[1].pos)
    assert (r.out, r.holds) == (True, True)


@test("every reader of a cage trap goes by the one helper; it is loaded with the bridge")
def _():
    for f in ("ai-bridge-report-world", "ai-killzone", "ai-lure", "ai-trap-moves", "ai-threats"):
        src = (ROOT / f"lua/{f}.lua").read_text(encoding="utf-8")
        assert "reqscript('ai-cage-catch')" in src, f
    assert "'ai-cage-catch'" in (ROOT / "lua/ai-bridge.lua").read_text(encoding="utf-8")


def hazards(**sections):
    from planner import PLANNER_CONFIG
    from planner_core import player_rules
    from planner import Memory
    from planner_military_threats import _hazard_rules
    s = {"hazards": {"cage_traps": 5, "cage_traps_full": 2, "free_cages": 1, "animal_piles": 0, "caged": 2}, "orders": [], **sections}
    props = []
    _hazard_rules(s, Memory(), dict(PLANNER_CONFIG), props, [], player_rules(s))
    return [p.action for p in props if p.rule == "cages"]


@test("a right count makes no pile outside and no second order of cages where the prisoners' and the lanes' rules see to it")
def _():
    room = {"threats": {"prisoners": {"caged": 2, "cage_rooms": 0}}}
    lane = {"siege_lane": {"cages": {"empty": 2, "free": 1, "traps": 5}}}
    assert hazards(**room, **lane) == []
    assert [a["type"] for a in hazards()] == ["place_surface", "work_order"], "an older bridge: as before"


@test("the Garden fort's glassmakers stand in the squads: no pick is asked for; one free gets it")
def _():
    import features.f_moods as FM
    from planner import PLANNER_CONFIG
    keep, FM.glass_short = FM.glass_short, lambda s, cfg: True
    try:
        def ask(**g):
            out = []
            s = {"mood_stock": {"glassers": {"n": 2, "digging": 0, "list": [], **g}}, "labor": {"picks": 6, "miners": 5, "dig": 95},
                 "civ_alert": False}
            FM.glass_mine_rule(s, SimpleNamespace(cfg=dict(PLANNER_CONFIG)), out, [])
            return [p.action for p in out]
        assert ask(free=0) == [] and ask(free=1) == [{"type": "glass_mine"}] and ask() == [{"type": "glass_mine"}]
    finally:
        FM.glass_short = keep


if __name__ == "__main__":
    finish()
