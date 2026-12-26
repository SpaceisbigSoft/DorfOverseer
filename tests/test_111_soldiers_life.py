"""(0.111, packages 1.7, 6.2, 1.8) What a soldier's days are made of (brain/planner_squad_life.py, lua/ai-soldiers.lua).
Fort B, 257: its squads as the first game of 0.110 had them.

    python tests/test_111_soldiers_life.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tools"))
from harness import finish, need_lua, test  # noqa: E402

import planner_care as PC  # noqa: E402
import planner_leisure as PL  # noqa: E402
import planner_off_duty as OD  # noqa: E402
import planner_squad_life as L  # noqa: E402
import planner_squads_train as ST  # noqa: E402
from planner import PLANNER_CONFIG, Memory  # noqa: E402
from planner_core import Proposal, TICKS_PER_DAY, abs_tick  # noqa: E402
from planner_military_squads import civilian_cap, soldiers_wanted  # noqa: E402

AXE = "Melee, metal armor |weapon:ITEM_WEAPON_AXE_BATTLE"
MEN = {192: 10, 200: 10, 203: 10, 206: 10, 214: 8, 215: 7, 201: 1, 216: 1}
SHORT = {192: 0, 200: 10, 201: 1, 203: 10, 206: 10, 214: 7, 215: 0, 216: 1}
NOW = 257 * 336 * TICKS_PER_DAY


def fort(day=0, men=None, routines=None, **sec):
    men, routines = men or MEN, routines or {}
    squads = [{"id": i, "members": n, "size": 10, "leader": n > 0, "orders": 0, "ai_orders": 0, "uniform": True,
               "ai_uniform": "Crossbows, metal armor" if i == 200 else AXE, "routine": routines.get(i, "Constant training"),
               "power": {"armed": n, "skill": 20.0}} for i, n in men.items()]
    t = 100000 + day * TICKS_PER_DAY
    s = {"date": {"year": 257, "tick": t, "season": "summer"},
         "dwarves": {"total": 99, "adults": 95, "in_squads": sum(men.values()), "away": 0},
         "settings": {"traits": {"militarism": 124}},
         "military": {"squads": squads, "routines": ["Off duty", "Staggered training", "Constant training", "Ready"],
                      "soldiers": sum(men.values()), "barracks": [{"id": 440, "squads": list(men)}], "ranges": [{"id": 505, "squads": [200]}]},
         "army": {"squads": [{"id": i, "here": n, "office": "MILITIA_COMMANDER" if i == 192 else "MILITIA_CAPTAIN", "no_walk": []}
                             for i, n in men.items()]},
         "society": {"recreation": {"squads": {str(i): {"n": men[i], "short": SHORT.get(i, 0), "short_np": SHORT.get(i, 0)} for i in men}}},
         "needs": {"needs": {"DrinkAlcohol": {"badly_soldiers": 30}}}, "threats": {}, "others_on_map": {},
         "soldiers": {"squads": [{"id": i, "ai": True, "water": 1, "train": 10} for i in men]}}
    s.update(sec)
    return s


def ctx(m, **cfg):
    return SimpleNamespace(cfg=dict(PLANNER_CONFIG, **cfg), memory=m, traits={"militarism": 124}, citizens=99, now=0)


def run(rule, s, m=None, **cfg):
    props, notes = [], []
    rule(s, ctx(m or mem(), **cfg), props, notes)
    return props, notes


def mem():
    m = Memory()
    m.squads_made = list(MEN)
    return m


@test("squads that carry water alone get any drink; with the switch off those changed get water back")
def _():
    p, _n = run(L.drink_rule, fort())
    assert [x.action for x in p] == [{"type": "squad_drink", "drink": True}]
    s = fort()
    for r in s["soldiers"]["squads"]:
        r.update(water=2, drink=True)
    assert not run(L.drink_rule, s)[0]
    assert run(L.drink_rule, s, gear_life_drink_on=False)[0][0].action["drink"] is False
    assert run(L.drink_rule, s, gear_on=False)[0][0].action["drink"] is False
    for r in s["soldiers"]["squads"]:                             # the player's own water after it: his
        r["water"] = 1
    assert not run(L.drink_rule, s)[0]
    assert not run(L.drink_rule, fort(soldiers={"error": "x"}))[0]


@test("a squad of one joins the others after five days: never the commander's, on orders, in a danger or without room")
def _():
    m = mem()
    assert not run(L.merge_rule, fort(0), m)[0]
    p = run(L.merge_rule, fort(6), m)[0]
    assert len(p) == 1 and p[0].action["disband"] == 201 and p[0].action["join"] is True, p
    assert set(p[0].action["into"]) == {214, 215}
    for change in ({"civ_alert": True},):
        assert not run(L.merge_rule, fort(6, **change), m)[0]
    s = fort(6)
    for q in s["military"]["squads"]:
        if q["id"] in (201, 216):
            q["orders"] = 1
    assert not run(L.merge_rule, s, m)[0]
    full = {**MEN, 214: 10, 215: 10}
    p = run(L.merge_rule, fort(6, full), m)[0]                       # (0.115) no room but in the other squad of one: two can spar
    assert [(x.action["disband"], x.action["into"]) for x in p] == [(216, [201])], p
    few = {192: 2, 203: 8}                                          # the commander's own squad stays
    m2 = mem()
    run(L.merge_rule, fort(0, few), m2)
    assert not run(L.merge_rule, fort(9, few), m2)[0]
    assert not run(L.merge_rule, fort(6), m, gear_life_merge_on=False)[0]


@test("a squad sent home whole gets no captain, with the others full neither: the draft that fills it brings one")
def _():
    s, cap = fort(), {"vacant_squad": 1, "vacant_empty": 1}
    assert L.captain_due(s, PLANNER_CONFIG, cap) == 0
    assert L.captain_due(s, PLANNER_CONFIG, {"vacant_squad": 2, "vacant_empty": 1}) == 1
    assert L.captain_due(s, PLANNER_CONFIG, {"vacant_squad": 1}) == 1
    assert L.captain_due(s, dict(PLANNER_CONFIG, gear_life_captain_on=False), cap) == 1
    assert L.captain_due(fort(0, {i: 10 for i in MEN}), PLANNER_CONFIG, cap) == 0
    assert "captain_due" in Path(PC.__file__).read_text(encoding="utf-8")


def leisure(s, m=None, **cfg):
    p = []
    PL.war_leisure_rule(s, dict(PLANNER_CONFIG, **cfg), p, m or mem())
    return [x.action["squad_id"] for x in p]


@test("the squads of one take no turn from the others")
def _():
    s = fort(routines={201: "Ready", 216: "Ready", 206: "Ready"})
    on, off = leisure(s), leisure(s, gear_life_rest_on=False)
    assert on and on[0] in (200, 203, 214), (on, off)
    s = fort(routines={201: "Ready", 216: "Ready", 206: "Ready", 200: "Ready", 203: "Ready"})
    assert leisure(s) == []                                          # half of the six
    s = fort()
    assert leisure(s)[0] in (200, 203, 206)                          # not first a squad of one


@test("a rest is over before four weeks are")
def _():
    from planner_gear_state import MONTH
    assert L.rest_ticks(PLANNER_CONFIG, MONTH) == 24 * TICKS_PER_DAY
    assert L.rest_ticks(dict(PLANNER_CONFIG, gear_life_rest_on=False), MONTH) == MONTH


@test("the men a real threat asks for stay on duty")
def _():
    def settle(floor):
        s = fort(routines={206: "Ready"})
        p = [Proposal("war_leisure", {"type": "squad_routine", "squad_id": i, "routine": "Ready"}, "", 4) for i in (200, 203)]
        notes = []
        OD.settle(s, PLANNER_CONFIG, p, notes, False, False, floor)
        return [x.action["squad_id"] for x in p], notes
    assert settle(0)[0] == [200, 203]
    left, notes = settle(40)                                          # 57 less 10 rest: 47 train, 27 after both
    assert len(left) == 0 or 47 - 10 * len(left) >= 40, (left, notes)
    assert "stay on duty" in notes[0]


@test("the wanted number doesn't fall with the squads that are out, whatever the cached missions say")
def _():
    home = fort()
    out = fort(dwarves={"total": 82, "adults": 78, "in_squads": 33, "away": 17}, missions={"squads": [{"id": 203, "away": 0}]})
    flat = dict(PLANNER_CONFIG, gear_floor_by_type_on=False)
    assert civilian_cap(home, flat) == civilian_cap(out, flat) == 52
    assert civilian_cap(home, PLANNER_CONFIG) == civilian_cap(out, PLANNER_CONFIG)
    assert soldiers_wanted(home, 99, PLANNER_CONFIG) == soldiers_wanted(out, 82, PLANNER_CONFIG)


@test("a squad off the map: its skill of 0 is not written down, and why it does not train is told")
def _():
    m, cfg = mem(), dict(PLANNER_CONFIG)
    ST.note_skill(fort(0), m, cfg)
    s = fort(30)
    q = next(q for q in s["military"]["squads"] if q["id"] == 203)
    q["power"], q["orders"] = {"skill": 0}, 0
    r = next(r for r in s["army"]["squads"] if r["id"] == 203)
    r.update(here=0, away=10, mission=True)
    ST.note_skill(s, m, cfg)
    assert [x[1] for x in m.ext["gear"]["skill"]["203"]] == [20.0]
    line = ST.skill_line(s, m, cfg)
    row = next(x for x in line["squads"] if x["id"] == 203)
    assert row["skill"] is None and row["untrained"] == 30 and row["why"] == "away on a mission", row
    assert "not trained for 30 days (away on a mission)" in line["text"]
    notes = run(L.slow_rule, s, m)[1]
    assert "203" in notes[0] and "201" in notes[0] and "too few to spar" in notes[0] and "206" not in notes[0], notes


@test("a part of each squad trains: off by default, never under three, put back with the switch")
def _():
    assert PLANNER_CONFIG["gear_life_share_on"] is False and PLANNER_CONFIG["gear_life_clothes_on"] is True
    assert not run(L.share_rule, fort())[0]
    a = run(L.share_rule, fort(), gear_life_share_on=True)[0][0].action
    assert a == {"type": "squad_share", "squad_id": 192, "train": 6}
    s = fort(men={192: 4, 200: 3})
    assert run(L.share_rule, s, gear_life_share_on=True)[0][0].action["train"] == 3
    s["soldiers"]["squads"][0].update(share=3, train=3)
    assert not run(L.share_rule, s, gear_life_share_on=True)[0]            # three men: all of them, nothing to change
    assert run(L.share_rule, s)[0][0].action == {"type": "squad_share", "squad_id": 192, "full": True}


@test("clothes for the men sent home lately, once somebody goes bare")
def _():
    m = mem()
    s = fort(6)
    m.trimmed = {"17": abs_tick(s) - 3 * TICKS_PER_DAY, "18": abs_tick(s) - 90 * TICKS_PER_DAY}
    s["needs"]["clothing"] = {"without": {"shoes": 3}}
    assert run(L.clothes_rule, s, m, gear_life_clothes_on=True)[0][0].action == {"type": "clothes_home", "units": [17]}
    assert not run(L.clothes_rule, s, m, gear_life_clothes_on=False)[0]


# --- the game's side -----------------------------------------------------------------------------

LUA = r"""
local src = ...
local function zl(...) local t = {n = select('#', ...)}; for i = 1, t.n do t[i - 1] = (select(i, ...)) end
    return setmetatable(t, {__len = function(s) return s.n end}) end
local function zp(t) if getmetatable(t) == nil then return ipairs(t) end
    local i = -1; return function() i = i + 1; if i < #t then return i, t[i] end end end
local SITE, units, squads, items, owner = {}, {}, {}, {}, {}
local TRAIN = {getType = function() return 7 end}
local function year(n)
    local r = {month = {}}
    for m = 0, 11 do
        r.month[m] = {orders = n and zl({order = TRAIN, min_count = n}) or zl(), order_assignments = zl({assigned_order_idx = 0}, {assigned_order_idx = -1})}
    end
    return r
end
local function squad(id, water, men)
    local sq = {id = id, orders = zl(), cur_routine_idx = 1, supplies = {carry_water = water, carry_food = 2},
        schedule = {routine = {[0] = year(), [1] = year(10), [2] = year()}}, positions = zl()}
    for i = 1, 10 do sq.positions[i - 1] = {occupant = men[i] or -1}; sq.positions.n = i end
    squads[id] = sq
end
local function man(id, job, soc)
    units[id] = {id = id, race = 5, job = {current_job = job and {job_type = job}}, social_activities = zl(table.unpack(soc or {})),
        inventory = zl(), owned_items = zl(), military = {squad_id = -1}}
end
man(1, 11); man(2, 12); man(3); man(4, nil, {30}); man(5, nil, {31}); man(6)
squad(100, 1, {1, 2, 3, 4, 5}); squad(101, 0, {}); squad(102, 1, {6}); squad(103, 1, {})
local fort = {squads = zl(100, 101, 102, 103)}
local env = setmetatable({}, {__index = _G})
env.ipairs = zp
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
local jt = {attrs = {[11] = {type = 3}, [12] = {type = 4}}}
env.df = {global = {cur_year_tick = 40000, plotinfo = {alerts = {routines = zl({name = 'Off duty'}, {name = 'Constant training'}, {name = 'Ready'})}},
        world = {items = {other = {SHOES = items}}}},
    squad = {find = function(i) return squads[i] end}, unit = {find = function(i) return units[i] end}, item = {find = function(i) for _, it in ipairs(items) do if it.id == i then return it end end end},
    historical_figure = {find = function(i) return {unit_id = i} end}, squad_order_type = {TRAIN = 7},
    job_type = jt, job_type_class = {[3] = 'Hauling', [4] = 'LifeSupport'}, inv_item_role_type = {Worn = 2}, item_type = {[9] = 'SHOES'}}
env.df.global.world.items.other = setmetatable({SHOES = items}, {__index = function() return {} end})
env.dfhack = {units = {isActive = function() return true end, isDead = function() return false end, isCitizen = function() return true end,
        getPosition = function() return 1, 1, 1 end}, maps = {getWalkableGroup = function(p) return p.x end},
    items = {isSquadEquipment = function(it) return it.squad == true end, getPosition = function(it) return it.x, 1, 1 end,
        setOwner = function(it, u) owner[it.id] = u.id; it.flags.owned = true return true end}}
env.reqscript = function(n)
    if n == 'ai-util' then return {site_get = function(k, d) return SITE[k] or d end, site_put = function(k, v) SITE[k] = v return true end,
        fort_entity = function() return fort end} end
    if n == 'ai-military' then return {ai_uniforms = function() return {['100'] = 'M', ['101'] = 'M', ['102'] = 'M'} end,
        fort_squad = function(i) return squads[i] end} end
    if n == 'ai-fights' then return {training_index = function() return {acts = {[30] = 'Sparring'}, units = {}} end} end
    error('no ' .. n)
end
assert(load(src, 'ai-soldiers', 't', env))()
-- drink: the AI's two that carried water; one set to nothing and the player's stay
assert(env.drink({drink = true, dry_run = true}).squads == 2 and squads[100].supplies.carry_water == 1)
assert(env.drink({drink = true}).squads == 2)
assert(squads[100].supplies.carry_water == 2 and squads[101].supplies.carry_water == 0 and squads[103].supplies.carry_water == 1)
assert(env.drink({drink = true}).rejected)
squads[102].supplies.carry_water = 1                                   -- the player's own choice since
assert(env.drink({drink = true}).rejected and env.report().squads[1].drink == true)
assert(env.drink({drink = false}).squads == 1 and squads[100].supplies.carry_water == 1 and next(SITE['ai-overseer/squad-drink']) == nil)
assert(env.carry_some(squads[101]) == 'water' and squads[101].supplies.carry_water == 1)
-- the share: twelve months of the training routine, never under three, the player's number left
local function low(i) return squads[i].schedule.routine[1].month[5].orders[0] end
assert(env.share({squad_id = 100, train = 2}).rejected and env.share({squad_id = 100, train = 11}).rejected and env.share({squad_id = 103, train = 6}).rejected)
assert(env.share({squad_id = 100, train = 6, dry_run = true}).ok and low(100).min_count == 10)
assert(env.share({squad_id = 100, train = 6}).months == 12 and low(100).min_count == 6 and env.report().squads[1].share == 6)
assert(env.share({squad_id = 100, train = 5}).ok and env.share({squad_id = 100, full = true}).ok and low(100).min_count == 10)
assert(env.report().squads[1].share == nil)
-- (0.117) the way back: all of each train again; one gone, or whose number the player has set since, is forgotten
assert(env.share({squad_id = 100, train = 6}).ok and env.share_over(true).ok and low(100).min_count == 6)
SITE['ai-overseer/squad-share']['999'] = 5
assert(env.share_over().ok and low(100).min_count == 10 and next(SITE['ai-overseer/squad-share']) == nil)
low(102).min_count = 4
assert(env.share({squad_id = 102, train = 6}).error:find('player'))
-- what they do
local r = env.report()
local d = r.doing.training
assert(d.n == 6 and d.work == 1 and d.live == 1 and d.idle == 2 and d.drill == 1 and d.company == 1, d.n)
assert(r.squads[1].train == 10 and r.squads[1].on_order == 1)
squads[102].orders = zl({}); squads[100].cur_routine_idx = 2
r = env.report(); assert(r.doing.ready.n == 5 and r.doing.order.n == 1 and not r.doing.training)
-- clothes: his size, whole, free, in reach, no armour; not twice
local function shoe(id, t) t.id = id; t.flags = t.flags or {on_ground = true}; t.wear = t.wear or 0; t.x = t.x or 1
    t.maker_race = t.maker_race or 5; t.subtype = {armorlevel = t.lvl or 0}; t.getType = function() return 9 end; t.getSubtype = function() return 0 end; table.insert(items, t) end
shoe(1, {lvl = 1}); shoe(2, {squad = true}); shoe(3, {x = 8}); shoe(4, {maker_race = 6}); shoe(5, {wear = 1}); shoe(6, {flags = {on_ground = true, owned = true}})
assert(env.clothes({units = {1, 2}}).rejected)
shoe(7, {}); units[3].military.squad_id = 100
assert(env.clothes({units = {1}, dry_run = true}).given[1].item_id == 7 and not owner[7])
local g = env.clothes({units = {3, 1, 2}})
assert(#g.given == 1 and owner[7] == 1)
return 'ok'
"""


@test("the game's side: drink, the share, what they do, clothes")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    got = LuaRuntime(unpack_returned_tuples=True).execute(LUA, (ROOT / "lua" / "ai-soldiers.lua").read_text(encoding="utf-8"))
    assert got == "ok"


PROBE = r"""
G.fort_squads, G.routines = {4}, {{name = 'Constant training'}}
local train = ({min_count = 10, order = {getType = function() return df.squad_order_type.TRAIN end}})
local function on(i) return {assigned_order_idx = i} end
local mo = ({orders = vec{train}, uniform_mode = 0, sleep_mode = 0, order_assignments = vec{on(0), on(0), on(-1)}})
local function place(id) return S('squad_position', {occupant = id}) end
G.squads = {[4] = S('squad', {id = 4, orders = vec{}, cur_routine_idx = 0, supplies = {carry_water = 1, carry_food = 2},
    schedule = {routine = {[0] = {month = {[0] = mo}}}}, positions = vec{place(70), place(71), place(72), place(-1)}})}
H.unit{id = 1, hist_figure_id = 70, social_activities = vec{}, _labors = {HAUL_REFUSE = true}}
H.unit{id = 2, hist_figure_id = 71, social_activities = vec{}, _labors = {}}
local dump = H.job{id = 90, job_type = 'DumpItem', pos = {x = 40, y = 40, z = 10}}
H.unit{id = 3, hist_figure_id = 72, social_activities = vec{}, _labors = {}, _job = H.job{id = 91, job_type = 'Eat', pos = {x = 40, y = 40, z = 10}}}
G.activities = {({events = vec{{getType = function() return df.activity_event_type.Sparring end, participants = {units = vec{2}}}}})}
"""


@test("lua: a squad of one joins another with all its men, the leader too; no places enough: nobody moves")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    import test_110_army_size as A
    head = A.LUA[:A.LUA.index("local K = env.kept_trades()")]
    lua = head + r"""
squad(100, {50, 51})
for i = 2, 9 do squads[101].positions[i].occupant = 60 end
squads[101].positions[9].occupant = -1
assert(env.disband({disband = 100, into = {101}, join = true}).error:find('places') and units[50].military.squad_id == 100)
squads[101].positions[8].occupant = -1
local r = env.disband({disband = 100, into = {101}, join = true})
assert(r.ok and r.disbanded == 100 and #r.moved == 2 and #r.removed == 0, 'all moved')
assert(units[50].military.squad_id == 101 and units[51].military.squad_id == 101 and out_of[1] == '100:7')
return 'ok'
"""
    assert LuaRuntime(unpack_returned_tuples=True).execute(lua, (ROOT / "lua" / "ai-army.lua").read_text(encoding="utf-8")) == "ok"


@test("lua: the survey counts the squads nobody is in, and a new captain goes to one with men first")
def _():
    need_lua()
    import test_care as C
    a = C.BASE_A[:2] + [{"id": 203, "pos": 3, "squad": 60}, {"id": 204, "pos": 3, "squad": 61}]
    a[1] = {"id": 202, "pos": 2, "hf": 17, "squad": 50}
    env, _ent, _seated = C.nobles(a)
    env.df.squad.find = env.load(
        "return function(id) return {id = id, positions = {{occupant = id == 61 and 5 or -1}, {occupant = -1}}} end")()
    o = env.survey().offices.MILITIA_CAPTAIN
    assert o.vacant_squad == 2 and o.vacant_empty == 1, dict(o)
    assert env.appoint("MILITIA_CAPTAIN", False).squad_id == 61


@test("the probe: the month's order, who is on it, the flasks, the jobless and what nobody took")
def _():
    need_lua()
    from probe_world import PROBES, World
    d = World(PROBE).run("soldier-work.lua")
    assert not d["errors"], d["errors"]
    q = d["squads"][0]
    assert q["men"] == 3 and q["month_orders"] == [{"type": "TRAIN", "min_count": 10}] and q["water"] == "Water", q
    assert q["does"] == {"nothing": 1, "Sparring": 1, "live": 1} and [(u["unit"], u["ordered"]) for u in q["jobless"]] == [(1, True), (2, True)], q
    assert d["untaken"] == {"DumpItem": 1}, d["untaken"]
    src = (PROBES / "soldier-work.lua").read_text(encoding="utf-8")
    for w in ("min_count = so.min_count", "assigned_order_idx >= 0", "sq.supplies.carry_water"):
        assert w in src
    import probe_copies as PCO
    got = PCO.head_soldiers({"squads": [{"id": 4, "routine": "Constant training", "water": "Water", "men": 3, "does": {"work: DumpItem": 1, "nothing": 2},
                                         "month_orders": [{"type": "TRAIN", "min_count": 10}], "jobless": [{"ordered": True, "burrows": 0}, {"drill": "Sparring", "burrows": 0}]}],
                             "untaken": {"DumpItem": 11}})
    assert "3 men, 1 at work, 2 without a job (1 of them on the order, 1 drilling, 0 in a burrow)" in got[0] and "11 civil jobs" in got[1], got


@test("the shelter's order sets the supplies where they stand")
def _():
    t = (ROOT / "lua" / "ai-military-duty.lua").read_text(encoding="utf-8")
    assert "sq.carry_water ==" not in t and t.count("ai-soldiers').carry_some(sq)") == 2


if __name__ == "__main__":
    raise SystemExit(finish())
