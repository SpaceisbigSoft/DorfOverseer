"""(0.107.4) The outside review of the army's code: a training ground nobody got, bars claimed by other
orders, one squad's clash read as every squad's, maces counted for axes-only squads, weapons made again
and again for a place nobody can reach, the walk test's first soldier, a refused barracks picked again,
an iron crossbow mandate; and the woodcutters' last axe back from the soldiers after an alarm.

    python tests/test_1074_review_army.py
"""

from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, have_lua, skip  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

from digest import normalize  # noqa: E402
from order_check import order_feasible  # noqa: E402
from planner import Memory, PLANNER_CONFIG as CFG  # noqa: E402
from planner_core import TICKS_PER_DAY, _traits, abs_tick, player_rules  # noqa: E402
from planner_military import _military_rules  # noqa: E402
import planner_gear_arms as GA  # noqa: E402
import planner_years as Y  # noqa: E402
from features.f_gear import FEATURE as GEAR  # noqa: E402
from features.f_wood import FEATURE as WOOD  # noqa: E402

REAL = json.loads(gzip.decompress((ROOT / "tests/fixtures/f1062/b11_spring251.json.gz").read_bytes()))
AXES = "Melee, metal armor |weapon:ITEM_WEAPON_AXE_BATTLE"
ANY = "Melee, metal armor"


def squad(sid, n, held, ai=ANY, routine="Constant training", **k):
    return dict({"id": sid, "name": f"Squad {sid}", "members": n, "size": 10, "leader": True, "routine": routine,
                 "orders": 0, "ai_orders": 0, "uniform": True, "ai_uniform": ai, "power": {"armed": held}}, **k)


def fort(squads, adults=11, **gear):
    s = copy.deepcopy(REAL)
    s["others_on_map"].update(threats=[], threats_that_can_reach_dwarves=0)
    s["dwarves"].update(adults=adults, total=adults)
    s["settings"].setdefault("traits", {})["militarism"] = 0
    s["threats"]["were"]["list"], s["civ_alert"] = [], False
    n = sum(q["members"] for q in squads)
    s["military"]["gear"].update(dict(soldiers=n, on_duty=n, squads=len(squads), bars={"IRON": 16},
                                      melee_given=sum(q["power"]["armed"] for q in squads)), **gear)
    s["military"].update(squads=squads, soldiers=n)
    return normalize(s)


def truth(s, m=None):
    return GA.arms_truth(s, m or Memory(), CFG, player_rules(s), _traits(s), s["dwarves"]["total"],
                         s["military"]["squads"], False)


def feature(feat, s, m=None):
    p, notes = [], []
    ctx = SimpleNamespace(memory=m or Memory(), cfg=CFG, traits=_traits(s), citizens=20, rules=player_rules(s), now=None)
    for _stage, fn in feat["rules"]:
        fn(s, ctx, p, notes)
    return [x.action for x in p], notes


@test("a training ground no squad got is asked for again; one in use, or a real barracks, is not")
def _():
    s = fort([squad(300, 3, 3)])

    def drill(zones):
        s["military"]["barracks"] = zones
        return [a for a in feature(GEAR, s)[0] if a["type"] == "gear_drill_zone"]
    assert drill([{"id": 9, "squads": [], "drill": True}]) == [{"type": "gear_drill_zone", "squad_id": 300}]
    assert drill([{"id": 9, "squads": [300], "drill": True}]) == [] == drill([{"id": 9, "squads": []}])


@test("from the training ground to a barracks the bridge did not refuse lately")
def _():
    s, m = fort([squad(300, 3, 3)]), Memory()
    s["military"]["barracks"] = [{"id": 9, "squads": [300], "drill": True}, {"id": 12, "squads": []}, {"id": 13, "squads": [4]}]

    def to():
        return [a["to"] for a in feature(GEAR, s, m)[0] if a["type"] == "gear_barracks_move"]
    assert to() == [12]
    GEAR["record"]({"type": "gear_barracks_move", "to": 12}, {"ok": False, "rejected": True}, m, abs_tick(s))
    assert to() == [13]
    GEAR["record"]({"type": "gear_barracks_move", "to": 13}, {"ok": False, "rejected": True}, m, abs_tick(s))
    assert to() == []
    s["date"]["year"] += 1
    assert to() == [12]


@test("a batch is made of bars no order claims: 12 steel with 11 claimed is steel for one, so iron for three")
def _():
    s = fort([squad(300, 3, 0)], bars={"STEEL": 12, "IRON": 3}, spare_weapons={})
    s["orders"] = [{"id": 1, "recipe": "metal_helm", "material": "INORGANIC:STEEL", "by_ai": True, "amount_left": 11}]
    row = {"given": 0, "need": 3, "held": 0, "spare": 0, "target": 3}
    t = {"soldiers": 3, "ahead": 0, "rows": {"weapons": row, "helms": row}}

    def orders(*short):
        p = []
        GA.arms_orders(s, Memory(), CFG, t, list(short), p, [])
        return [(x.action["recipe"], x.action["amount"], x.action["material"]) for x in p]
    axe, helm = ("weapons", "metal_battle_axe", "axes", 3), ("helms", "metal_helm", "helms", 3)
    assert orders(axe) == [("metal_battle_axe", 3, "INORGANIC:IRON")], orders(axe)
    # two batches in one cycle: the first one's bars are gone for the second
    s["orders"], s["military"]["gear"]["bars"] = s["orders"], {"STEEL": 14, "IRON": 3}
    assert orders(axe, helm) == [("metal_battle_axe", 3, "INORGANIC:STEEL"), ("metal_helm", 3, "INORGANIC:IRON")], orders(axe, helm)


@test("a soldier among the last woodcutters keeps his own squad off duty, not every other")
def _():
    def eased(**row):
        s = fort([squad(300, 3, 3, routine="Off duty"), squad(301, 3, 3, routine="Off duty")])
        s["labor"]["jobs"] = {"woodcutting": {"doing": 0, "soldiers": 1, **row}}      # (0.118: one other cutter is enough in a small fort)
        m, p = Memory(), []
        m.squads_made = [300, 301]
        _military_rules(s, m, CFG, _traits(s), 11, p, [], gate_rules=False)
        return sorted(x.action["squad_id"] for x in p if x.action.get("routine") == "Ready")
    assert eased(soldier_squads=[300]) == [301], eased(soldier_squads=[300])
    assert eased() == [], "an older bridge does not say whose: every squad"


@test("maces fill the places that take any weapon, never an axes-only squad's; nor do they draft for it")
def _():
    mixed = [squad(300, 3, 3), squad(301, 4, 2, AXES)]
    r = truth(fort(mixed, spare_weapons={"ITEM_WEAPON_MACE": 5}))["rows"]["weapons"]
    assert r["empty"] == 2 and r["spare"] == 0 and r["missing"] >= 2, r
    # the axe to the axes-only squad, the maces to the others
    both = [squad(300, 3, 2), squad(301, 4, 3, AXES)]
    r = truth(fort(both, spare_weapons={"ITEM_WEAPON_MACE": 1, "ITEM_WEAPON_AXE_BATTLE": 1}))["rows"]["weapons"]
    assert r["empty"] == 2 and r["spare"] == 2, r

    def room(sq, due=0, **spare):
        s = fort(sq, spare_weapons=spare)
        s["orders"] = [{"id": 1, "recipe": "metal_battle_axe", "by_ai": True, "amount_left": due}] if due else []
        return GA.draft_pace(s, Memory(), CFG, player_rules(s), 11, sq)[2]
    x = room(mixed, ITEM_WEAPON_MACE=5)
    assert x["axes"] == 0 and x[False] == 5, x
    x = room([squad(300, 10, 10), squad(301, 4, 4, AXES)], ITEM_WEAPON_MACE=5)
    assert x[False] == 0, "the only squad with a place left takes axes"
    x = room([squad(300, 3, 2), squad(301, 4, 3, AXES)], due=3, ITEM_WEAPON_MACE=1)
    assert x["axes"] == 2 and x[False] == 2, x


@test("a weapon made for a place nobody reaches is not made again while as many are without, for a year")
def _():
    m, axe = Memory(), {"type": "work_order", "recipe": "metal_battle_axe"}

    def missing(day, far=2, year=0):
        s = fort([squad(300, 4, 4 - max(far, 1))], spare_weapons={"ITEM_WEAPON_AXE_BATTLE": 6},
                 weapon_gaps_why={"unreachable": far}, forges=0)
        s["date"]["tick"], s["date"]["year"] = 208 + day * TICKS_PER_DAY, s["date"]["year"] + year
        return truth(s, m)["rows"]["weapons"]["missing"], abs_tick(s)
    assert missing(0)[0] == 0 and missing(8)[0] == 2
    GA.book_release(axe, {"ok": False}, m, missing(8)[1])
    assert missing(9)[0] == 2, "refused: nothing used up"
    GA.book_release(axe, {"ok": True}, m, missing(9)[1])
    assert missing(40)[0] == 0 and missing(200)[0] == 0
    assert missing(210, far=1)[0] == 1, "one of them got his: the other once more"
    assert missing(20, year=1)[0] == 0 and missing(30, year=1)[0] == 2, "a year later, tried afresh"


@test("an iron crossbow mandate is an iron crossbow, a mandate for any (or wood) as before")
def _():
    def recipe(token):
        m = {"item": "WEAPON", "subtype": "ITEM_WEAPON_CROSSBOW", "remaining": 1, "material_token": token}
        return Y.mandate_recipe(m, fort([]), CFG, [])
    assert recipe("INORGANIC:IRON") == ("metal_crossbow", "INORGANIC:IRON"), recipe("INORGANIC:IRON")
    assert recipe(None) == ("wooden_crossbow", None) == recipe("PLANT_MAT:OAK:WOOD")


# --- the woodcutters' last axe ----------------------------------------------------------------

def wood(s, m=None, **axes):
    s["wood"] = {"open": 3, "taken": 0, "near_open": 3, "near_all": 3, "near_trees": 0, "trees_removed": 5, "focus": 0,
                 "mode": "OnlySelectedDoesThis", "cutters": [{"id": 5}],
                 "axes": dict({"all": 2, "claimed": 2, "held": 0, "free": 0, "far": 0}, **axes)}
    acts, notes = feature(WOOD, s, m)
    return [a["type"] for a in acts if a["type"] == "wood_axe_back" or a.get("recipe") == "metal_battle_axe"], notes


@test("the soldiers took the last axe and the fort can't make one: one goes back once the danger is over")
def _():
    def f(bars=0, forge=False, logs=0, **k):
        s = fort([squad(300, 3, 2)], bars={"IRON": bars} if bars else {})
        s["buildings"].update(workshops={"MetalsmithsForge": 1} if forge else {}, furnaces={})
        s["orders"], s["order_desk"], s["supplies"]["fuel"] = [], {}, 5
        s["labor"].pop("holders", None)
        s["stocks"]["wood"] = s["supplies"]["wood_reach"] = logs
        s.update(k)
        return s
    assert wood(f())[0] == ["wood_axe_back"] and wood(f(logs=900))[0] == ["wood_axe_back"]
    assert wood(f(bars=9))[0] == ["wood_axe_back"], "bars and no forge"
    for up in (True, None):
        acts, _notes = wood(f(civ_alert=up))
        assert acts == [], "the alarm, or not read"
    s = f()
    s["others_on_map"].update(threats=[{"id": 1, "name": "Goblin", "invader": True, "hostile": True, "size": 6000,
                                        "can_reach_dwarves": True, "distance_to_nearest_dwarf": 30}],
                              threats_that_can_reach_dwarves=1)
    acts, notes = wood(s)
    assert acts == [] and any("once the danger is over" in n for n in notes), notes
    for k in ({"held": 1}, {"free": 1}, {"claimed": 1}, {"claimed": 0, "far": 2}, {"unread": True}):
        assert "wood_axe_back" not in wood(f(), **k)[0], k
    # it can make one: forged, also from a single bar
    for bars in (1, 5):
        s = f(bars=bars, forge=True)
        assert order_feasible("metal_battle_axe", s, {"material": "INORGANIC:IRON"}, CFG)["ok"]
        assert wood(s)[0] == ["work_order"], (bars, wood(s))


# --- the bridge, in a real Lua engine -----------------------------------------------------------

DRILL = r"""
local src = ...
local zones, floor, units = {}, {}, {{x = 90}, {x = 1}}        -- the first soldier is cut off, the second is not
local env = setmetatable({}, {__index = _G})
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
local function inside(z, x, y) return x >= z.x1 and x <= z.x2 and y >= z.y1 and y <= z.y2 and not (z.out and z.out(x, y)) end
env.df = {civzone_type = {'MeetingHall', 'DiningHall', 'Bedroom', Barracks = 9}, tiletype_shape = {'FLOOR'},
    tiletype = {attrs = {{shape = 1}}},
    building = {find = function(id) return zones[id] end},
    historical_figure = {find = function(id) return {unit_id = id} end}, unit = {find = function(id) return units[id] end},
    global = {world = {buildings = {other = {ACTIVITY_ZONE = zones}}}}}
env.dfhack = {units = {getPosition = function(u) return u.x, 1, 5 end},
    -- walkable from x < 80: only the tiles right of x = 20
    maps = {canWalkBetween = function(a, b) return a.x < 80 and b.x >= 20 end,
        getTileFlags = function() return {hidden = false, outside = false, flow_size = 0} end,
        getTileType = function() return 1 end},
    buildings = {containsTile = inside, findAtTile = function() end}}
local barracks, asked, refuse, made = {}, nil, false, 0
env.reqscript = function(name)
    if name == 'ai-military' then return {
        fort_squad = function(id) return {positions = {{occupant = 1}, {occupant = 2}}} end,
        barracks_report = function() return barracks end,
        assign_barracks = function(s, z, dry) asked = z
            if refuse then return {ok = false, error = 'the game refused'} end return {ok = true, dry_run = dry or nil} end} end
    made = made + 1
    return {apply_blueprint = function() zones[44] = {id = 44, x1 = 20, x2 = 22, y1 = 1, y2 = 3, z = 5}
        barracks = {{id = 44, squads = {}, drill = true}} return {} end}
end
assert(load(src, 'ai-feat-gear', 't', env))()
local act = env.FEATURE.actions.gear_drill_zone
-- a hall of two parts: the left can't be walked to, the right can
zones[1] = {id = 1, type = 1, x1 = 10, x2 = 23, y1 = 1, y2 = 5, z = 5, out = function(x) return x >= 16 and x < 20 end}
local r = act({squad_id = 7, dry_run = true})
assert(r.ok, 'the second soldier can walk there: ' .. tostring(r.error))
assert(r.x == 20 and r.size == 4, 'the part they can reach, not the first or widest: ' .. r.x .. '/' .. r.size)
-- the bounding box alone is no zone
zones[1].out = function(x) return x >= 16 end
assert(act({squad_id = 7, dry_run = true}).rejected, 'only a tile outside the hall is in reach')
zones[1].out = nil
-- the assignment fails: not ok; the ground is there: the next try gives it, no second one is made
refuse = true
r = act({squad_id = 7})
assert(r.ok == false and r.zone_id == 44 and r.error:find('refused', 1, true) and made == 1)
refuse, asked = false, nil
assert(act({squad_id = 7, dry_run = true}).dry_run and act({squad_id = 7}).ok and asked == 44 and made == 1)
barracks = {{id = 44, squads = {}, drill = true}, {id = 50, squads = {}}}
assert(act({squad_id = 7}).rejected, 'a real barracks stands')
return 'ok'
"""

AXE_BACK = r"""
local gear_src, feat_src = ...
local function vec(t) return setmetatable(t, {__len = function(v) local n = 0
    while rawget(v, n) ~= nil do n = n + 1 end return n end,
    __index = {erase = function(v, i) while v[i] ~= nil do v[i] = v[i + 1]; i = i + 1 end end,
        insert = function(v, i, x) if i == '#' then i = #v end
            for k = #v, i + 1, -1 do rawset(v, k, v[k - 1]) end rawset(v, i, x) end}}) end
local function zl(...) local t = {}; for i, v in ipairs({...}) do t[i - 1] = v end return vec(t) end
local env = setmetatable({}, {__index = _G})
env.ipairs = function(t)
    if getmetatable(t) then return function(v, i) i = i + 1; if rawget(v, i) ~= nil then return i, v[i] end end, t, -1 end
    return ipairs(t)
end
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.qerror = error
local items, units, squads, alarm, dropped = {}, {}, {}, 0, {}
local function axe(id, holder, x) items[id] = {id = id, holder = holder, x = x or 1, flags = {},
    subtype = {skill_melee = 9, id = 'ITEM_WEAPON_AXE_BATTLE'}, getType = function() return 24 end} end
local function place(occ, kind, ...) return {occupant = occ, equipment = {assigned_items = zl(...),
    uniform = {[6] = zl({item_type = 24, item_subtype = kind, assigned = zl(...)})}}} end
for id, skill in pairs({[1] = 8, [2] = 3, [3] = 0}) do units[id] = {id = id, skill = skill} end
axe(11, 1); axe(12, 2); axe(13, 3)
squads[7] = {id = 7, positions = zl(place(1, -1, 11), place(2, -1, 12), place(3, 0, 13))}
local eq = {items_assigned = {WEAPON = zl(11, 12, 13)}, items_unassigned = {WEAPON = zl(5, 20)}, work_weapons = zl(),
            update = {}}
env.df = {item_type = {WEAPON = 24}, uniform_category = {weapon = 6, _last_item = 6}, job_skill = {AXE = 9},
    global = {plotinfo = {equipment = eq, alerts = {}}, world = {items = {other = {}}, squads = {all = zl(squads[7])}}},
    squad = {find = function(id) return squads[id] end}, unit = {find = function(id) return units[id] end},
    historical_figure = {find = function(id) return {unit_id = id} end}, item = {find = function(id) return items[id] end}}
env.dfhack = {items = {getHolderUnit = function(it) return it.holder and units[it.holder] end,
        getPosition = function(it) return it.x, 1, 1 end,
        moveToGround = function(it) if it.stuck then return false end it.holder = nil; dropped[#dropped + 1] = it.id return true end},
    units = {getNominalSkill = function(u) return u.skill end}, maps = {canWalkBetween = function(a, b) return b.x < 50 end}}
local mode = true
env.reqscript = function(name)
    if name == 'ai-util' then return {} end
    return {gear_mode = function() return mode end}
end
assert(load(gear_src, 'ai-military-gear', 't', env))()
local yes, from = function() return true end, {x = 1, y = 1, z = 1}
local function has(v, id) for _, x in env.ipairs(v) do if x == id then return true end end return false end
-- all in hand: the least skilled of those whose uniform takes any weapon (13's asks for an axe)
local r = env.release_axe(true, yes, from)
assert(r.dry_run and r.item == 12 and #dropped == 0 and has(eq.items_assigned.WEAPON, 12))
items[12].stuck = true
assert(env.release_axe(false, yes, from).ok == false and has(eq.items_assigned.WEAPON, 12), 'nothing changed half way')
items[12].stuck = nil
r = env.release_axe(false, yes, from)
local p = squads[7].positions[1].equipment
assert(r.ok and r.item == 12 and dropped[1] == 12 and #p.assigned_items == 0 and #p.uniform[6][0].assigned == 0)
assert(not has(eq.items_assigned.WEAPON, 12) and eq.items_unassigned.WEAPON[1] == 12 and next(eq.update) == nil)
-- one nobody holds goes before one in a hand; one out of reach never; the switch off: none
items[13].holder = nil
assert(env.release_axe(true, yes, from).item == 13)
items[13].x = 99
assert(env.release_axe(true, yes, from).item == 11)
mode = false
assert(env.release_axe(true, yes, from).rejected)
mode = true

-- the action: not in an alarm, nor while the cutters have one
local called = 0
local F = setmetatable({}, {__index = env})
F.reqscript = function(name)
    if name == 'ai-military-gear' then return {release_axe = function(dry) called = called + 1 return {ok = true, dry_run = dry} end} end
    if name == 'ai-forestry' then return {anchor = function() return from end} end
    return {cutting_axe = yes}
end
local alerts = {civ_alert_idx = 0}
F.df = {global = {plotinfo = {alerts = alerts}}}
assert(load(feat_src, 'ai-feat-wood', 't', F))()
local have = {held = 0, free = 0}
F.cutters, F.axes = function() return {} end, function() return have end
local act = F.FEATURE.actions.wood_axe_back
assert(act({dry_run = true}).dry_run and called == 1)
for _, h in ipairs({{held = 1, free = 0}, {held = 0, free = 1}, {held = 0, free = 0, unread = true}}) do
    have = h
    assert(act({}).rejected and called == 1)
end
have = {held = 0, free = 0}
alerts.civ_alert_idx = 2
assert(act({}).rejected and called == 1, 'the alarm')
alerts.civ_alert_idx = nil
F.df.global.plotinfo.alerts = nil
assert(act({}).rejected and called == 1, 'not read')
return 'ok'
"""


def lua(case, *sources):
    if not have_lua():
        skip("lupa is not installed (pip install lupa)")
    from lupa.lua53 import LuaRuntime
    return LuaRuntime(unpack_returned_tuples=True).execute(case, *sources)


def src(name):
    return (ROOT / "lua" / name).read_text(encoding="utf-8")


@test("lua: the training ground: any soldier who can walk, the part of the hall he reaches; a failed assignment said and retried")
def _():
    assert lua(DRILL, src("ai-feat-gear.lua")) == "ok"


@test("lua: an axe off a soldier's place, back on the free list: whose, and nothing half done")
def _():
    assert lua(AXE_BACK, module_src("ai-military-gear.lua"), src("ai-feat-wood.lua")) == "ok"


if __name__ == "__main__":
    finish()
