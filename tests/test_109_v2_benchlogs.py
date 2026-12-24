"""(0.109, v2) What the bench runs of 23 Dec 20:05 on 0.107.0 did quietly wrong while they passed.

grow (scn-20261223205327-5608): "soldiers armed 0 of 2" for 120 days while both carried a steel axe
strapped on, at work on Ready (probe-squads.json); the recreation burrow asked for eight times, "added" none.
caravan (scn-20261223204249-0c94): 48 free cups, 53 goods to the depot, nine mugs sold, and the next day
"5 citizens drank without a cup lately and 0 cups are free: make 10 stone mugs".
beast_surface (scn-20261223201848-86dd): three soldiers without a weapon, their axes one waiting job at the
forge from day 6, still none "3+ armed" on day 14.

    python tests/test_109_v2_benchlogs.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

harness.finish = lambda *a: None                    # (these files end in a bare finish(): only their helpers here)
import test_1072_army as TA  # noqa: E402
import test_item22_recreation as TR  # noqa: E402
import test_trade as TT  # noqa: E402
harness.finish = finish
from lua_modules_util import donow, module_src  # noqa: E402
from digest import normalize  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import _traits  # noqa: E402
import planner_gear_now as NOW  # noqa: E402
import planner_trade_terms as TERMS  # noqa: E402

CFG = {**TA.FEATURE["config"], **PLANNER_CONFIG}


def rt():
    from lupa.lua53 import LuaRuntime
    return LuaRuntime(unpack_returned_tuples=True)


# --- armed: the weapon on the back ---------------------------------------------------------------

STRAPPED = r"""
local src, gear_on = ...
local T = {WEAPON = 1, ARMOR = 2, HELM = 3, PANTS = 4, GLOVES = 5, SHOES = 6, SHIELD = 7}
local MODES = {[0] = 'Hauled', [1] = 'Weapon', [2] = 'Worn', [10] = 'Strapped'}
local function it(t, id) return {subtype = {id = id}, getType = function() return t end} end
local env = setmetatable({}, {__index = _G})
local soldiers = {
    {inventory = {{mode = 10, item = it(1, 'ITEM_WEAPON_AXE_BATTLE')}, {mode = 10, item = it(7, 'SHIELD')}}},
    {inventory = {{mode = 10, item = it(1, 'ITEM_WEAPON_SWORD_SHORT')}, {mode = 10, item = it(1, 'ITEM_WEAPON_AXE_BATTLE')}}},
    {inventory = {{mode = 10, item = it(1, 'ITEM_WEAPON_PICK')}}},                -- a miner's pick on the back
    {inventory = {{mode = 10, item = it(1, 'ITEM_WEAPON_AXE_TRAINING')}}},
    {inventory = {{mode = 0, item = it(1, 'ITEM_WEAPON_AXE_BATTLE')}}}}           -- one he hauls to a bin
local pos = {}
for i in ipairs(soldiers) do pos[i] = {occupant = i} end
env.df = {inv_item_role_type = MODES, item_type = T,
    squad = {find = function() return {cur_routine_idx = 0, positions = pos} end},
    historical_figure = {find = function(i) return {unit_id = i} end}, unit = {find = function(i) return soldiers[i] end},
    historical_entity = {find = function() return {squads = {192}} end},
    global = {plotinfo = {group_id = 1, alerts = {civ_alert_idx = 0}}, world = {items = {other = {}}}}}
env.dfhack = {}
env.reqscript = function() return {gear_mode = function() return gear_on end, routine_names = function() return {'Ready'} end,
    uniform_set = function() return true end} end
assert(load(src, 'ai-military-gear', 't', env))()
env.metal_token = function() return nil end
-- the counts alone: the claims and spares after them are other tests' business
local held
env.df.global.world.items.other = setmetatable({}, {__index = function() error('stop') end})
local hook = function()
    local n = 1
    while true do
        local k, v = debug.getlocal(2, n)
        if not k then break end
        if k == 'out' and type(v) == 'table' and v.held then held = v end
        n = n + 1
    end
end
debug.sethook(hook, 'l')
pcall(env.gear_report)
debug.sethook()
return held.held.armed, held.armed, held.soldiers
"""


@test("grow: an axe strapped on arms the soldier; a pick, a training axe or one hauled away doesn't")
def _():
    need_lua()
    src = module_src("ai-military-gear.lua")
    assert rt().execute(STRAPPED, src, True) == (2, 2, 5)
    assert rt().execute(STRAPPED, src, False) == (0, 0, 5), "gear_on off: as before"


# --- cups ----------------------------------------------------------------------------------------

CARAVAN = """local env, piles, n = ...
    env.df.global.plotinfo.caravans = {{entity = 1, trade_state = 1, time_remaining = 100, flags = {tribute = false}}}
    env.df.historical_entity = {find = function() return nil end}
    env.df.building_type = {Stockpile = 5}
    env.dfhack.buildings = {findAtTile = function(p) return p.x >= 100 and {getType = function() return 5 end} or nil end}
    local pos = {}
    env.dfhack.items.getPosition = function(it) return pos[it.id] or 1, 1, 1 end
    local other = env.df.global.world.items.other
    env.df.item_type.GOBLET, env.df.item_type[9] = 9, 'GOBLET'
    other.GOBLET = {}
    for i = 1, n do
        pos[500 + i] = i > n - piles and 100 or 1
        other.GOBLET[i] = {id = 500 + i, value = 10, flags = {on_ground = true, in_inventory = false},
                           getType = function() return 9 end, getMaterial = function() return 0 end}
    end"""


@test("caravan: the cups asked for stay home, those on a stockpile first; the rest and the crafts go")
def _():
    need_lua()
    lua = rt()
    src = TT.SRC
    env, marked = lua.execute(TT.FAKE.replace("BIN = 3}", "BIN = 3, GOBLET = 9}", 1), src)
    lua.execute(CARAVAN, env, 4, 12)
    r = env.bring(40, False, None, False, True, 10)
    got = sorted(marked[i] for i in range(1, len(marked) + 1))
    assert r.ok and got == [507, 508], got                      # 12 cups: the 4 piled and six more stay
    env, marked = lua.execute(TT.FAKE.replace("BIN = 3}", "BIN = 3, GOBLET = 9}", 1), src)
    lua.execute(CARAVAN, env, 4, 12)
    r = env.bring(40, False, None, False, True)
    assert r.ok and len(marked) == 12, "not asked: all go, as before"


def cups(free, pop, location=0, **cfg):
    s = {"needs": {"clothing": {"free_cups": free, "free_cups_detail": {"why": {"location": location}}}},
         "dwarves": {"total": pop}}
    return TERMS.kept_cups(s, dict(CFG, **cfg))


@test("caravan: how many: one a dwarf to ten, then one for three, no more than there are; a location's not counted")
def _():
    assert cups(48, 11, 10) == 10 and cups(12, 7, 10) == 2 and cups(90, 90) == 30 and cups(0, 11) == 0
    assert cups(None, 11) == 0 and cups(48, 11, trade_cups_home=False) == 0 and cups(48, 11, trade_on=False) == 0


@test("caravan: the rule asks for the crafts beyond the cups, and for nothing when only those are left")
def _():
    import copy
    import json
    from planner_trade import _trade_rules
    base = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))

    def asked(goods, **cfg):
        s = normalize(copy.deepcopy(base))
        s["dwarves"]["total"] = 11
        s.setdefault("needs", {}).setdefault("clothing", {}).update(
            free_cups=48, free_cups_detail={"why": {"location": 10}})
        s["trade"] = {"depot": True, "goods": goods, "at_depot": 0,
                      "caravans": [{"civ": "The Moral Wire", "state": "Approaching"}]}
        p = []
        _trade_rules(s, dict(CFG, **cfg), 11, p, [], _traits(s), Memory())
        return [(x.action["count"], x.action.get("keep_cups")) for x in p if x.action["type"] == "bring_goods"]
    assert asked(30) == [(20, 10)] and asked(10) == []
    assert asked(30, trade_cups_home=False) == [(30, None)] and asked(10, trade_cups_home=False) == [(10, None)]


# --- the forge in a danger -------------------------------------------------------------------------

def order(oid, recipe, **jobs):
    return {"id": oid, "recipe": recipe, "by_ai": True, "amount_left": 3, "amount_total": 3,
            "jobs": dict({"n": 1, "suspended": 0, "working": 0, "labor": "FORGE_WEAPON"}, **jobs)}


def first(threats=(), orders=None, held=None, m=None, **kw):
    s = TA.fort(threats, sq=[TA.squad(3, 0)], held=held or {"armed": 0, "armored": 2, "shielded": 0})
    s["orders"] = orders if orders is not None else [
        order(98, "metal_mail_shirt"), order(102, "metal_shield"), order(110, "metal_battle_axe")]
    p = []
    NOW.forge_first(s, SimpleNamespace(cfg=dict(CFG, **kw), memory=m or Memory(), traits=_traits(s)), p, [])
    return [(x.action["type"], x.action["orders"], x.priority) for x in p]


@test("beast: a danger and unarmed soldiers: the axes' waiting job goes first, one kind at a time, nothing in peace")
def _():
    g = [TA.goblin()]
    assert first(g) == [("gear_now", [110], 1)]
    assert first() == [] and first(g, gear_now_on=False) == []
    assert first(g, held={"armed": 3, "armored": 2, "shielded": 0}) == [("gear_now", [98], 1)]
    assert first(g, held={"armed": 3, "armored": 3, "shielded": 3}) == []
    # at the anvil or first already; none at the forge yet: the armour meanwhile
    assert first(g, [order(110, "metal_battle_axe", working=1), order(98, "metal_mail_shirt")]) == []
    assert first(g, [order(110, "metal_battle_axe", first=1)]) == []
    assert first(g, [order(110, "metal_battle_axe", n=0), order(98, "metal_mail_shirt")]) == [("gear_now", [98], 1)]


GEAR_NOW = r"""
local src, donow = ...
local worked = {}
local function job(o, f) return {order_id = o, flags = f or {}} end
local jobs = {job(110), job(98), job(110, {suspend = true}), job(110), job(7)}
worked[jobs[4]] = {}
local link
for i = #jobs, 1, -1 do link = {item = jobs[i], next = link} end
local env = setmetatable({}, {__index = _G})
env.df = {global = {world = {jobs = {list = {next = link}}}}}
env.dfhack = {job = {getWorker = function(j) return worked[j] end}}
env.reqscript = function(n) if n == 'ai-feat-donow' then return donow end return {ai_orders = function() return {ids = {['110'] = true, ['98'] = true}} end} end
assert(load(src, 'ai-feat-gear', 't', env))()
local act = env.FEATURE.actions.gear_now
assert(act({orders = {7}}).rejected and act({}).rejected, 'never an order of the player')
assert(act({orders = {110}, dry_run = true}).first == 1 and not jobs[1].flags.do_now)
assert(act({orders = {110, 7}}).first == 1 and jobs[1].flags.do_now)
assert(not jobs[2].flags.do_now and not jobs[3].flags.do_now and not jobs[4].flags.do_now and not jobs[5].flags.do_now)
assert(act({orders = {110}}).rejected, 'nothing left to hurry')
return 'ok'
"""


@test("lua: gear_now sets DF's do-now on the waiting jobs of the AI's own orders alone")
def _():
    need_lua()
    lua = rt()
    assert lua.execute(GEAR_NOW, module_src("ai-feat-gear.lua"), donow(lua)) == "ok"


# --- the recreation burrow --------------------------------------------------------------------------

@test("grow: the burrow's weekly refill with nobody in or out is no change (the rule then waits); with members it is one")
def _():
    need_lua()
    lua, env, units, assigned, ntiles, g = TR.world()
    r = env.recreation_tick(8, 28, False)
    assert r.members == 3 and not r.unchanged, dict(r)
    lua, env, units, assigned, ntiles, g = TR.world()
    for i in range(1, len(units) + 1):
        units[i].military.squad_id = 3                            # nobody who may go in
    r = env.recreation_tick(8, 28, False)
    assert r.tiles and r.members == 0 and r.unchanged is True, dict(r)


finish()
