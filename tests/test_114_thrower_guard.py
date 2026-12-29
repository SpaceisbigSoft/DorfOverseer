"""(0.114 thrower) What guards the fort is built first: brain/planner_guard_first.py, the parts it takes, and the bolt
thrower kept loaded (lua/ai-siege.lua engines_use). Rows are fort B's of game 4 (y257).

    python tests/test_114_thrower_guard.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test, need_lua, test  # noqa: E402
from lua_modules_util import hub_src  # noqa: E402

import planner  # noqa: E402,F401
import planner_built as PB  # noqa: E402
import planner_guard_first as GF  # noqa: E402
from effects import thrower_guard_first as EF  # noqa: E402
from features import f_finished as F, f_orders as FO  # noqa: E402
from lua_modules_util import donow  # noqa: E402
from order_check import order_gate  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG, Proposal, TICKS_PER_DAY  # noqa: E402
from planner_core_refusals import _loop_count, refusal_key  # noqa: E402

lua_test = make_test(before=need_lua)
CFG = dict(PLANNER_CONFIG)
NOW = 103_808_496
TRAP = {"days": 2, "e": 34, "id": 1412, "kind": "Trap", "own": True, "planned": True, "reach": True, "suspended": True,
        "trap": "WeaponTrap", "wants": ["1 Mechanism"], "why": "Managed by buildingplan", "x": 140, "y": 127, "z": 163}
READY = {"days": 2, "e": 34, "id": 1411, "kind": "Trap", "own": True, "reach": True, "trap": "WeaponTrap", "x": 142, "y": 127, "z": 163}
ENGINE = {"days": 3, "e": 41, "id": 1382, "kind": "SiegeEngine", "reach": True, "x": 114, "y": 144, "z": 170}
STATUE = {"days": 12, "e": 40, "id": 1385, "kind": "Statue", "reach": True, "x": 111, "y": 169, "z": 169}


def fort(rows, **kw):
    return dict({"date": {"year": 257, "tick": 180_000}, "built_watch": {"n": len(rows), "list": [dict(r) for r in rows], "done": 899},
                 "finished": {"mode": True, "pieces": {}, "closed": 1, "whole": 1, "levels": []},
                 "buildings": {"workshops": {"Mechanics": 1, "Masons": 2, "Siege": 1}}, "stocks": {"mechanisms": 0, "mechanisms_free": 0},
                 "entrances": {"free_mechanisms": 0, "entrances": [{"id": 1, "kind": "surface", "sealed": True, "x": 108, "y": 149, "z": 170}]},
                 "orders": []}, **kw)


def finished(s, m, now=NOW, **cfg):
    m.ext.setdefault("finished", {})
    ps, notes = [], []
    F.finished_rule(s, NS(cfg=dict(CFG, **cfg), memory=m, now=now), ps, notes)
    return [(p.rule, p.action) for p in ps if p.action["type"] == "pieces_first"]


@test("built: a thrower and a trap with their parts there are asked for on the third day, apart from the furniture and before it")
def _():
    m, s = Memory(), fort([STATUE, READY, ENGINE, TRAP])
    got = finished(s, m)
    assert got == [("guard_first", {"type": "pieces_first", "ids": [1382, 1411], "any": True, "guard": True}),
                   ("pieces_first", {"type": "pieces_first", "ids": [1385], "any": True})], got
    F.record(got[0][1], {"ok": True, "ids": [1382, 1411]}, m, NOW)
    assert "first_at" not in m.ext["finished"] and "tries" not in m.ext["finished"], "the furniture's own week is not begun by it"
    assert [r for r, _a in finished(s, m, NOW + TICKS_PER_DAY)] == ["pieces_first"]


@test("built: a piece whose parts come later doesn't wait for the week of the one before it, and keeps that one's place")
def _():
    m = Memory()
    s = fort([ENGINE])
    (_r, a), = finished(s, m)
    F.record(a, {"ok": True, "ids": [1382]}, m, NOW)
    (_r, b), = finished(fort([ENGINE, READY]), m, NOW + 2 * TICKS_PER_DAY)
    assert b["ids"] == [1382, 1411]
    F.record(b, {"ok": True, "ids": [1382, 1411]}, m, NOW + 2 * TICKS_PER_DAY)
    assert m.ext["finished"]["guard"] == {"1382": [1, NOW], "1411": [1, NOW + 2 * TICKS_PER_DAY]}, m.ext["finished"]["guard"]


@test("built: four askings, then it is left; switched off, all as before: ten days, with the furniture")
def _():
    m, s, t = Memory(), fort([ENGINE]), NOW
    for _i in range(4):
        (_r, a), = finished(s, m, t)
        F.record(a, {"ok": True, "ids": [1382]}, m, t)
        t += 7 * TICKS_PER_DAY
    assert finished(s, m, t) == []
    assert finished(fort([ENGINE]), Memory(), finished_guard_on=False) == []
    old = finished(fort([dict(ENGINE, days=17), STATUE]), Memory(), finished_guard_on=False)
    assert old == [("pieces_first", {"type": "pieces_first", "ids": [1382, 1385], "any": True})], old


COFFINS = [{"id": 1606, "recipe": "stone_coffin", "amount_left": 11, "amount_total": 11, "by_ai": True},
           {"id": 1607, "recipe": "stone_statue", "amount_left": 2, "amount_total": 2, "by_ai": True}]


def asked(rule, s, n=2, **cfg):
    p = Proposal(rule, {"type": "work_order", "recipe": "mechanisms", "amount": n}, "", 6, True)
    return order_gate(p, s, Memory(), dict(CFG, **cfg), NOW)


@test("stone: game 4's mechanisms held behind coffins and statues are ordered now; with enough on order, or switched off, held as before")
def _():
    s = fort([TRAP], orders=COFFINS, stone_use={"usable": 6}, stocks={"mechanisms": 0, "mechanisms_free": 0, "boulders": 6, "stone_usable": 6})
    off = asked("mechanisms", s, finished_guard_on=False)
    assert off and "claimed by the AI's open orders" in off, off
    assert asked("mechanisms", s) is None and asked("planned_parts", s) is None
    many = dict(s, orders=COFFINS + [{"id": 9, "recipe": "mechanisms", "amount_left": 4, "amount_total": 4, "by_ai": True}])
    assert GF.order_short(Proposal("mechanisms", {"recipe": "mechanisms"}, "", 6), many, CFG) == 0
    assert "claimed" in (asked("mechanisms", many) or "")


@test("in store: a lever and its link where a gate stands and a mechanic's bench; none without, none while some are on order")
def _():
    def ask(s, had=(), **cfg):
        ps = list(had)
        GF.stock_rule(s, NS(cfg=dict(CFG, **cfg), memory=Memory(), now=NOW, traits={}), ps, [])
        return [(p.rule, p.action["amount"]) for p in ps[len(had):]]
    s = fort([], dwarves={"total": 90}, civ_alert=False, settings={"traits": {}}, others_on_map={"threats": [], "threats_that_can_reach_dwarves": 0},
             stocks={"mechanisms": 0, "mechanisms_free": 0, "drink": 900, "prepared_meals": 900})
    import planner_core
    young, planner_core.young_fort = planner_core.young_fort, lambda *_a: False
    try:
        assert ask(s) == [("defence_parts", 3)], ask(s)
        assert ask(s, finished_guard_on=False) == [] and ask(dict(s, entrances={})) == [] and ask(dict(s, buildings={"workshops": {}})) == []
        assert ask(dict(s, stocks=dict(s["stocks"], mechanisms=2, mechanisms_free=2))) == [("defence_parts", 1)]
        assert ask(dict(s, orders=[{"id": 9, "recipe": "mechanisms", "amount_left": 1, "by_ai": True}])) == []
        assert ask(s, [Proposal("mechanisms", {"type": "work_order", "recipe": "mechanisms", "amount": 5}, "", 6, True)]) == []
        assert ask(dict(s, stocks=dict(s["stocks"], drink=0))) == [], "drink first"
        foe = {"id": 1, "name": "goblin", "invader": True, "can_reach_dwarves": True, "levels_from_nearest_dwarf": 0}
        assert ask(dict(s, others_on_map={"threats": [foe], "threats_that_can_reach_dwarves": 1})) == []
        planner_core.young_fort = lambda *_a: True
        assert ask(s) == []
    finally:
        planner_core.young_fort = young


@test("made: the part's job goes first after a day at the bench, a table's not; switched off after five")
def _():
    def first(days, recipe="bolt_thrower_parts", **cfg):
        s = fort([TRAP], settings={"traits": {}}, others_on_map={}, civ_alert=False, dead={}, orders=[{"id": 5, "recipe": recipe, "amount_left": 1, "by_ai": True,
                                  "jobs": {"n": 1, "at": "Workshop:Siege", "at_id": 77, "holders": 25, "working": 0, "suspended": 0}}])
        from planner_core import abs_tick
        m, ps = Memory(), []
        m.order_watch = {"5": {"left": 1, "since": abs_tick(s) - days * TICKS_PER_DAY, "by_ai": True, "seen": abs_tick(s)}}
        FO.first_rule(s, NS(cfg=dict(CFG, **cfg), memory=m, traits={}), ps, [])
        return [p.action["orders"] for p in ps]
    assert first(1) == [[5]] and first(1, "mechanisms") == [[5]] and first(1, "stone_table") == []
    assert first(1, finished_guard_on=False) == [] and first(5, finished_guard_on=False) == [[5]]


@test("made: hurrying the needed orders once a day is no loop: 85 in a year hold nothing")
def _():
    m, p = Memory(), Proposal("orders_first", {"type": "orders_first", "orders": [1], "left": [1]}, "", 3)
    m.action_log = {refusal_key(p): [NOW - i * 3 * TICKS_PER_DAY for i in range(85)]}
    assert _loop_count(m, p, NOW) is None


@test("thrower: its part is ordered once, not again while it lies in the engine")
def _():
    import planner_defence as D
    def order(rows, **cfg):
        ps, s = [], fort(rows, siege={"scanned": True, "shops": 1, "ammo": {"bolt_parts": 0}, "entrances": [], "engines": []})
        D._thrower_part(s, ps, dict(CFG, **cfg))
        return [p.action["recipe"] for p in ps]
    assert order([]) == ["bolt_thrower_parts"] == order([dict(ENGINE, planned=True, wants=["1 Bolt thrower parts"])])[0:1]
    assert order([ENGINE]) == [] and order([ENGINE], finished_guard_on=False) == ["bolt_thrower_parts"]


@test("measures: the longest wait with parts there and for a part; throwers with no bolt; an older report says nothing")
def _():
    read = {x["name"]: x["read"] for x in EF.MEASURES}
    s = fort([ENGINE, TRAP], siege={"engines": [{"ai": True, "built": True, "kind": "boltthrower", "loaded": 0}]})
    assert [f(s) for f in read.values()] == [3, 2, 1, None]
    s["siege"]["engines"][0].pop("loaded")
    assert read["bolt throwers with no bolt in them"](s) is None and EF.KINDS == GF.KINDS


@lua_test("do now: a trap goes before a mood's job and after a gate's pull, and the furniture's asking takes nothing from it")
def _():
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    G = L.table_from({"t": 1000, "workers": 4, "jobs": L.table()})
    D = donow(L, G)
    js = [L.table_from({"id": i, "flags": L.table_from({"do_now": False, "suspend": False})}) for i in range(1, 4)]
    for j in js:
        G.jobs[len(G.jobs) + 1] = j
    D.want("moods", L.table_from([js[0]]), L.table_from({}))
    D.want("guard", L.table_from([js[1]]), L.table_from({"whole": True}))
    D.want("pieces", L.table_from([js[2]]), L.table_from({"whole": True}))
    assert [j.flags.do_now for j in js] == [False, True, False], [j.flags.do_now for j in js]


ENGINES = r"""
local src = ...
local env = setmetatable({}, {__index = _G})
W = {site = {['ai-overseer/siege-engines'] = {5, 6}}, B = {}}
local names = {[0] = 'NotInUse', [1] = 'KeepLoaded', [2] = 'PrepareToFire', [3] = 'FireAtWill', [4] = 'PracticeFire'}
local act = {}
for k, v in pairs(names) do act[k], act[v] = v, k end
local function b(id, kind, built, action)
    W.B[id] = {id = id, type = kind, action = action, centerx = 1, centery = 1, z = 1, facing = 0, name = 'AI bolt thrower', jobs = {{job_type = 9}},
               contained_items = {{item = {getType = function() return 7 end, getStackSize = function() return 25 end}}, {item = {getType = function() return 8 end}}},
               getType = function() return 'SiegeEngine' end, getBuildStage = function() return built and 1 or 0 end, getMaxBuildStage = function() return 1 end}
end
b(5, 2, true, 0); b(6, 2, false, 0); b(7, 2, true, 0)
env.df = {global = {world = {buildings = {all = {W.B[5], W.B[6], W.B[7]}}}}, building_type = {SiegeEngine = 'SiegeEngine'},
          siegeengine_type = {[1] = 'Ballista', [2] = 'BoltThrower', BoltThrower = 2}, siegeengine_action = act, siegeengine_orientation = {[0] = 'North'},
          item_type = {[7] = 'AMMO', [8] = 'BIN'}, job_type = {[9] = 'LoadBoltThrower'}, building = {find = function(id) return W.B[id] end}}
env.dfhack = {}
env.reqscript = function(n)
    if n == 'ai-util' then return {site_get = function(k, d) return W.site[k] or d end, site_put = function(k, v) W.site[k] = v return true end} end
    return setmetatable({}, {__index = function() return function() end end})
end
env.require = function() return {} end
pcall(function() assert(load(src, 'ai-siege', 't', env))() end)
return env, W
"""


@lua_test("thrower: ours is set to be kept loaded once it stands, the player's word and his own engines are left, off gives it back")
def _():
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    env, W = L.execute(ENGINES, hub_src("ai-siege.lua"))
    use = lambda: [W.B[i].action for i in (5, 6, 7)]  # noqa: E731
    assert env.engines_use(False, False) == 0 and use() == [0, 0, 0]
    assert env.engines_use(True, False) == 1 and use() == [1, 0, 0], use()
    assert env.engines_use(True, False) == 0
    row = env.engines()[1]
    assert (row.use, row.loaded, row.loading) == ("KeepLoaded", 25, True), (row.use, row.loaded, row.loading)
    assert env.engines_use(True, True) == 1 and use()[0] == 3
    W.B[5].action = 2                                  # the player's hand
    assert env.engines_use(True, False) == 0 and use()[0] == 2
    W.B[5].action = 3
    assert env.engines_use(False, False) == 0 and use() == [3, 0, 0]      # (0.119) once his, his for good, whatever he sets it to


if __name__ == "__main__":
    finish()
