"""(0.107 x3) A small army that is armed, trains and is used (planner_military_few, planner_gear_arms,
planner_gear_train, features/f_gear, lua ai-feat-gear / ai-military-gear*).

Real data: B on the bench, 23 Dec (tests/fixtures/f1062, 11 adults, an embark's mace and sword spare)
and B, 5 Dec, spring 251 (the replay gate's b-y251-spring: a forge, a smelter, 40 iron ore, no fuel). Each case is turned off by its own switch: then the old behaviour, which fails it.

    python tests/test_1072_army.py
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
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import TICKS_PER_DAY, _traits, abs_tick, player_rules  # noqa: E402
from planner_military import _military_rules, soldiers_wanted  # noqa: E402
import planner_gear_arms as GA  # noqa: E402
import planner_military_threats as THR  # noqa: E402
from features.f_gear import FEATURE  # noqa: E402

REAL = json.loads(gzip.decompress((ROOT / "tests/fixtures/f1062/b11_spring251.json.gz").read_bytes()))
CFG = {**FEATURE["config"], **PLANNER_CONFIG}


def off(*names):
    return dict(CFG, **{n: False for n in names})


def goblin(i=0, inside=False, **k):
    return dict({"id": 17055 + i, "name": "Goblin", "invader": True, "hostile": True, "size": 6000, "layer": "upper_levels",
                 "can_reach_dwarves": True, "distance_to_nearest_dwarf": 30, "pos": {"x": 80, "y": 170, "z": 169}}, **k)


def squad(n, held, routine="Ready", **k):
    p = {"armed": held, "power": 1.1 * held, "melee_power": 1.1 * held, "ranged_power": 0.0, "coverage": 0.0}
    if held:
        p["weapons"] = {"iron": held}
    return dict({"id": 300, "name": "Guard", "members": n, "size": 10, "leader": True, "routine": routine, "orders": 0,
                 "ai_orders": 0, "uniform": True, "ai_uniform": "Melee, metal armor", "power": p}, **k)


def fort(threats=(), sq=None, bars=16, adults=11, inside=(), alarm=False, **gear):
    s = copy.deepcopy(REAL)
    s["others_on_map"].update(threats=list(threats), threats_that_can_reach_dwarves=sum(
        1 for t in threats if t.get("can_reach_dwarves")))
    s["dwarves"].update(adults=adults, total=adults)
    s["settings"].setdefault("traits", {})["militarism"] = 0
    s["threats"]["were"]["list"] = []
    s["civ_alert"] = alarm
    s.setdefault("entrances", {})
    if isinstance(s["entrances"], dict):
        s["entrances"]["intruders_inside"] = list(inside)
    g = s["military"]["gear"]
    g["bars"] = {"IRON": bars} if bars else {}
    if sq is not None:
        n = sum(q["members"] for q in sq)
        g.update(soldiers=n, on_duty=n, squads=len(sq), melee_given=sum(q["power"]["armed"] for q in sq))
        s["military"].update(squads=sq, soldiers=n)
    g.update(gear)
    return normalize(s)


def run(s, cfg=CFG, m=None):
    m = m or Memory()
    m.squads_made = m.squads_made or [300]
    p, n = [], []
    _military_rules(s, m, cfg, _traits(s), s["dwarves"]["total"], p, n, gate_rules=False)
    return p, n


def of(p, kind):
    return [x for x in p if x.action.get("type") == kind]


def want(s, cfg=CFG):
    return soldiers_wanted(s, s["dwarves"]["total"], cfg, memory=Memory())


@test("the embark's mace and sword arm the first two at once: no bars, no forge needed, no axe waited for")
def _():
    old = off("gear_any_weapon_on")
    s = fort(bars=0)
    assert want(s) == 2 and want(s, old) == 0
    s = fort([goblin()], sq=[squad(1, 0)])
    rules_ = player_rules(s)
    pace = GA.draft_pace(fort(sq=[squad(1, 0)]), Memory(), CFG, rules_, 11, [squad(1, 0)])
    pace_old = GA.draft_pace(fort(sq=[squad(1, 0)]), Memory(), old, rules_, 11, [squad(1, 0)])
    # (0.118) the two of a small fort's guard stand whatever the arms, so it is the room that tells
    assert pace[0] == 2 and pace[2][False] == 1 and pace_old[2][False] == 0, (pace, pace_old)
    # none is no weapon for a soldier: the picks, a crossbow, a training spear, a great axe
    gear = {"spare_weapons": {"ITEM_WEAPON_PICK": 4, "ITEM_WEAPON_CROSSBOW": 2, "ITEM_WEAPON_SPEAR_TRAINING": 3,
                              "ITEM_WEAPON_AXE_GREAT": 1, "ITEM_WEAPON_AXE_BATTLE": 1, "ITEM_WEAPON_SCOURGE": 1}}
    assert GA._spare_weapons(gear, rules_, []) == 2 and GA._spare_weapons(gear, rules_) == 1
    # a squad whose uniform asks for axes gets no mace
    locked = [squad(3, 0, ai_uniform="Melee, metal armor |weapon:ITEM_WEAPON_AXE_BATTLE")]
    assert GA._spare_weapons(gear, rules_, locked) == 1


@test("armed with old arms and all else there, bars idle: the AI's own weapon for the whole squad, not before")
def _():
    kit = {k: {"entries": 3, "given": 3, "no_entry": 0} for k in ("body", "helms", "pants", "gloves", "boots")}
    g = dict(kit=kit, shields={"entries": 3, "given": 3}, spare_weapons={}, legged=3, melee_given=3)

    def axes(bars, cfg=CFG, **k):
        p = run(fort(sq=[squad(3, 3)], bars=bars, **dict(g, **k)), cfg)[0]
        return [x.action["amount"] for x in p if x.action.get("recipe") == "metal_battle_axe"]
    assert axes(40) == [3] and axes(12) == [] and axes(40, off("gear_any_weapon_on")) == []
    short = dict(kit, body={"entries": 3, "given": 1, "no_entry": 0})
    assert axes(40, kit=short) == [], "shirts first"


@test("weapons nobody can walk to are no spares: after a week made anew, once, not in an alarm")
def _():
    g = dict(spare_weapons={"ITEM_WEAPON_AXE_BATTLE": 2}, weapon_gaps=1, weapon_gaps_why={"unreachable": 1},
             kit={"body": {"entries": 0, "given": 0}, "helms": {"entries": 0, "given": 0}}, melee_given=1)
    m = Memory()

    def missing(day, cfg=CFG, alarm=False):
        s = fort(sq=[squad(2, 1)], alarm=alarm, **g)
        s["date"]["tick"] = 208 + day * TICKS_PER_DAY
        t = GA.arms_truth(s, m, cfg, player_rules(s), _traits(s), 11, s["military"]["squads"], False)
        return t["rows"]["weapons"]["missing"], s
    assert missing(0)[0] == 0
    assert missing(8, alarm=True)[0] == 0 and missing(8)[0] == 1 and missing(8, off("gear_any_weapon_on"))[0] == 0
    GA.book_release({"type": "work_order", "recipe": "metal_battle_axe"}, {"ok": True}, m, abs_tick(missing(8)[1]))
    assert missing(10)[0] == 0 and missing(40)[0] == 0     # (0.107.4: was every 28 days, for as many without)


@test("free weapons and armour beside bare soldiers: at once in a danger, after a day in peace (a week, 3 days before)")
def _():
    g = dict(spare_weapons={"ITEM_WEAPON_MACE": 1}, weapon_gaps=1, weapon_gaps_fillable=1)

    def handed(days, threats=(), cfg=CFG):
        s = fort(threats, sq=[squad(3, 2)], kit={"fillable": 2, "body": {"entries": 3, "given": 1}}, **g)
        m = Memory()
        now = abs_tick(s)
        m.gear_spare_since = {"weapon_gaps": now - days * TICKS_PER_DAY, "kit_gaps": now - days * TICKS_PER_DAY}
        return {x.action["type"]: x.priority for x in run(s, cfg, m)[0] if x.action["type"] in ("assign_weapons", "assign_kit")}
    old = off("gear_fast_on")
    assert handed(0, [goblin()]) == {"assign_weapons": 1, "assign_kit": 3} and handed(0, [goblin()], old) == {}
    assert handed(0) == {} and set(handed(1)) == {"assign_weapons", "assign_kit"} and handed(2, cfg=old) == {}


@test("a small fort's squad works on Ready, never off duty, and trains at once when the fort has grown")
def _():
    s = fort(sq=[squad(3, 3, "Off duty")])
    m = Memory()
    m.squads_made, m.idle_avg, m.idle_hands = [300], 0.0, False
    p = of(run(s, m=m)[0], "squad_routine")
    assert [x.action["routine"] for x in p] == ["Ready"], p
    assert not of(run(s, off("gear_small_ready_on"), copy.deepcopy(m))[0], "squad_routine")
    # the answer lost, the fort grown: the AI's own, not the player's Ready
    big = fort(sq=[squad(3, 3, "Ready")], adults=20)
    assert [x.action["routine"] for x in of(run(big, m=m)[0], "squad_routine")] == ["Constant training"]
    assert not of(run(big, m=Memory())[0], "squad_routine"), "the player's own Ready"
    # one that the player sent off duty stays there; and while a soldier is one of the last miners
    m2 = Memory()
    m2.squads_made, m2.squads_trained = [300], [300]
    assert not of(run(s, m=m2)[0], "squad_routine")
    s["labor"]["jobs"] = {"mining": {"doing": 1, "soldiers": 1}}
    m.ext = {}
    assert not of(run(s, m=m)[0], "squad_routine")


@test("the uniform: metal from the bars for shirts and helms on, whoever is drafted first; before all else in a danger")
def _():
    def kind(n, bars, cfg=CFG, threats=()):
        q = squad(n, 0, uniform=False, ai_uniform=None)
        p = of(run(fort(threats, sq=[q], bars=bars), cfg)[0], "set_uniform")
        return p[0].action["kind"], p[0].priority
    old = off("gear_core_metal_on")
    assert kind(1, 14, old)[0] == "metal" and kind(3, 14, old)[0] == "leather"       # b2 against b4
    assert kind(1, 14)[0] == kind(3, 14)[0] == "metal"
    assert kind(3, 5)[0] == "leather"
    assert kind(3, 14, threats=[goblin()])[1] == 1 and kind(3, 14)[1] == 3


@test("two armed and a lone goblin inside, four more held outside: they go; five, or a beast: the choke; never out")
def _():
    out = [goblin(i, can_reach_dwarves=False) for i in range(1, 5)]
    plan = {"danger": True, "candidates": [{"z": 160, "d_threat": 50, "chokes": [
        {"x": 5, "y": 6, "z": 165, "to_shelter": 20, "width": 1, "from_src": 3}]}]}

    def scene(first, held=2, cfg=CFG, choke=False, sq=None):
        s = fort([first] + out, sq=sq or [squad(3, held)], inside=[17055], alarm=True)
        if choke:
            s["shelter_plan"] = plan
        p, n = run(s, cfg)
        return [x.action for x in p if x.action["type"] in ("squad_orders", "shelter_squads")], n
    near = goblin(distance_to_nearest_dwarf=2)
    act, _n = scene(near)
    assert act == [{"type": "squad_orders", "squad_id": 300, "kill": [17055]}], act
    act, n = scene(near, cfg=off("gear_few_on"))
    assert not act and any("no squad has" in x for x in n)
    # not on a dwarf: 2.2 against 3.2 is no even fight: they hold
    act, n = scene(goblin(), choke=True)
    assert act == [{"type": "shelter_squads", "squads": [300], "station": {"x": 5, "y": 6, "z": 165}}], act
    assert not scene(goblin(), choke=True, sq=[squad(3, 2, stationed={"x": 5, "y": 6, "z": 165}, sheltering=True,
                                                   ai_orders=1, orders=1)])[0], "there already"
    assert not scene(near, held=0)[0] or scene(near, held=0)[0][0]["type"] != "squad_orders"
    act, _n = scene(goblin(distance_to_nearest_dwarf=2, great_danger=True))
    assert all(a["type"] != "squad_orders" for a in act)
    # the goblin outside with them, gates open: nobody walks out
    s = fort([goblin(i) for i in range(5)], sq=[squad(3, 2)], alarm=True)
    s["shelter_plan"] = plan
    p, _n = run(s)
    assert not of(p, "squad_orders") and of(p, "shelter_squads"), p


@test("one of the fort's own changed among the civilians: two of three armed go, the third stays; the insane never")
def _():
    s = fort(sq=[squad(3, 2)], alarm=True)
    s["shelter_plan"] = {"danger": True, "barracks": [{"x": 1, "y": 2, "z": 3, "walkable": True}], "candidates": []}

    def go(changed, cfg=CFG, held=2):
        s["hazards"]["berserk"] = [{"id": 7, "name": "Urist", "changed": changed}]
        s["military"]["squads"] = [squad(3, held)]
        p, n = [], []
        THR._hazard_rules(s, Memory(), cfg, p, n, player_rules(s))
        return [x.action for x in p if x.action["type"] == "squad_orders"]
    a = go(True)
    assert a == [{"type": "squad_orders", "squad_id": 300, "kill": [7], "stay_at": {"x": 1, "y": 2, "z": 3}}], a
    assert go(True, off("gear_few_on")) == [] and go(True, held=1) == []


def feature(s, cfg=CFG, m=None):
    p, m = [], m or Memory()
    ctx = SimpleNamespace(memory=m, cfg=cfg, traits=_traits(s), citizens=20, rules=player_rules(s), now=None)
    for _stage, fn in FEATURE["rules"]:
        fn(s, ctx, p, [])
    return [x.action for x in p if str(x.rule).startswith("gear_")]


@test("on training and no barracks: a training ground in a hall; it is no barracks for the building rules; then they move")
def _():
    s = fort(sq=[squad(3, 3, "Constant training")], adults=20)
    s["military"]["barracks"] = []
    assert feature(s) == [{"type": "gear_drill_zone", "squad_id": 300}] and feature(s, off("gear_drill_on")) == []
    s["military"]["squads"][0]["routine"] = "Ready"
    assert feature(s) == []
    s["military"]["squads"][0]["routine"] = "Constant training"
    s["military"]["barracks"] = [{"id": 9, "squads": [300], "drill": True}]
    s["buildings"]["zones"] = {"Barracks": 1}
    for _i in range(2):
        FEATURE["note_cycle"](s, Memory(), CFG)
    assert s["buildings"]["zones"]["Barracks"] == 0 and feature(s) == []
    s["military"]["barracks"].append({"id": 12, "squads": []})
    assert feature(s) == [{"type": "gear_barracks_move", "squad_id": 300, "from": 9, "to": 12}]
    s["military"]["squads"].append(squad(3, 3, id=301))
    a = [x.action for x in run(s)[0] if x.action["type"] == "squad_barracks"]
    assert a == [{"type": "squad_barracks", "squad_id": 301, "zone_id": 12, "walk": True}], a


@test("iron ore, a forge and no smelter: the furnaces are built; no forge: all three at once")
def _():
    s = fort(sq=[squad(3, 0)], bars=0, adults=20, spare_weapons={})
    s["industry"]["ores"] = {"IRON": {"ore": "HEMATITE", "tiles": 242}}
    s["projects"]["open"], s["supplies"]["fuel"] = [], 0

    def shops(forge, cfg=CFG, smelter=False):
        s["buildings"].update(workshops={"MetalsmithsForge": 1} if forge else {}, furnaces={"Smelter": 1} if smelter else {})
        s["military"]["gear"]["forges"] = 1 if forge else 0
        return [x.action["shops"] for x in run(s, cfg)[0] if x.rule == "arms_forge"]
    old = off("gear_smithy_on")
    assert shops(True) == [["WoodFurnace", "Smelter"]] and shops(True, old) == [] and shops(True, smelter=True) == [["WoodFurnace"]]
    assert shops(False) == [["WoodFurnace", "Smelter", "MetalsmithsForge"]] and shops(False, old) == [["MetalsmithsForge"]]
    # real: B, spring 251: 8 soldiers, a forge, no bar till the next winter
    b = json.loads(gzip.decompress((ROOT / "tests/fixtures/f106/states/b-y251-spring.json.gz").read_bytes()))
    b = normalize(b.get("state", b))
    b["projects"]["open"] = []
    m = Memory()
    m.squads_made = [q["id"] for q in b["military"]["squads"]]
    for cfg, n in ((CFG, 1), (old, 0)):
        p = [x for x in run(b, cfg, m)[0] if x.rule == "arms_forge"]
        assert len(p) == n and all(x.action["shops"] == ["WoodFurnace"] for x in p), p


@test("a shield after the shirts and helms, before boots, gauntlets and greaves")
def _():
    kit = {k: {"entries": 3, "given": 3 if k in ("body", "helms") else 1, "no_entry": 0}
           for k in ("body", "helms", "pants", "gloves", "boots")}
    s = fort(sq=[squad(3, 3)], legged=0, kit=kit, shields={"entries": 3, "given": 2}, spare_weapons={}, melee_given=3)
    t = GA.arms_truth(s, Memory(), CFG, player_rules(s), _traits(s), 11, s["military"]["squads"], False)
    assert [x[0] for x in t["short"]][0] == "shields", t["short"]


# --- the bridge, in a real Lua engine -------------------------------------------------------

DRILL_CASE = r"""
local src = ...
local floor, tables = {}, {}
local zones, made = {}, nil
local function zone(id, t, x1, y1, x2, y2) return {id = id, type = t, x1 = x1, y1 = y1, x2 = x2, y2 = y2, z = 5} end
local env = setmetatable({}, {__index = _G})
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.df = {civzone_type = {'MeetingHall', 'DiningHall', 'Bedroom', Barracks = 9}, tiletype_shape = {'FLOOR', 'WALL'},
    tiletype = {attrs = {[1] = {shape = 1}, [2] = {shape = 2}}},
    historical_figure = {find = function() return {unit_id = 1} end}, unit = {find = function() return {} end},
    global = {world = {buildings = {other = {ACTIVITY_ZONE = zones}}}}}
local outside = false
env.dfhack = {units = {getPosition = function() return 1, 1, 5 end},
    maps = {canWalkBetween = function(a, b) return b.x < 50 end,
        getTileFlags = function(x) return {hidden = false, outside = outside, flow_size = 0} end,
        getTileType = function(x, y) return floor[x .. ',' .. y] and 1 or 2 end},
    buildings = {containsTile = function(z, x, y) return true end,
        findAtTile = function(p) return tables[p.x .. ',' .. p.y] end}}
local ran, asked, barracks = {}, {}, {}
env.reqscript = function(name)
    if name == 'ai-military' then return {fort_squad = function(id) return id == 7 and {positions = {{occupant = 1}}} or nil end,
        barracks_report = function() return barracks end,
        assign_barracks = function(s, z) asked = {s, z} return {ok = true} end} end
    if name == 'quickfort' then return {apply_blueprint = function(o) ran = o; barracks = {{id = 44, squads = {}, drill = true}} return {} end} end
    error('no ' .. name)
end
assert(load(src, 'ai-feat-gear', 't', env))()
local act = env.FEATURE.actions.gear_drill_zone
assert(act({squad_id = 8}).rejected and act({squad_id = 7}).error:find('no meeting', 1, true))
for x = 10, 15 do for y = 20, 23 do floor[x .. ',' .. y] = true end end
zones[1], zones[2] = zone(1, 3, 10, 20, 15, 23), zone(2, 1, 60, 20, 65, 23)
assert(act({squad_id = 7}).rejected, 'a bedroom, and a hall nobody can walk to')
zones[3] = zone(3, 2, 10, 20, 15, 23)
for y = 20, 23 do tables['10,' .. y] = {} end
local r = act({squad_id = 7, dry_run = true})
assert(r.dry_run and r.size == 4 and r.x == 11 and r.y == 20, tostring(r.x))
assert(act({squad_id = 7}).zone_id == 44 and asked[1] == 7 and asked[2] == 44)
assert(ran.data[5][20][11] == 'B{name="AI drill"}(4x4)' and ran.mode == 'zone', ran.data[5][20][11])
barracks = {{id = 45, squads = {}}}
assert(act({squad_id = 7}).rejected, 'a barracks stands')
env.df.building = {find = function(id) return id == 45 and zone(45, 9, 10, 20, 12, 22) or zone(id, 9, 60, 20, 62, 22) end}
assert(act({squad_id = 7}).rejected, 'a barracks it can walk to')
barracks = {{id = 46, squads = {}}}
assert(act({squad_id = 7, dry_run = true}).size == 4, 'the only barracks out of its reach')      -- (0.110)
barracks, outside = {}, true
assert(act({squad_id = 7}).rejected, 'no hall under the sky')
return 'ok'
"""

AXES_CASE = r"""
local src = ...
local env = setmetatable({}, {__index = _G})
local alert = 0
env.df = {global = {plotinfo = {alerts = {civ_alert_idx = 0}}, world = {items = {other = {}}}}, job_skill = {AXE = 9}}
env.dfhack = {}
env.reqscript = function() return {gear_mode = function() return true end} end
assert(load(src, 'ai-military-gear', 't', env))()
local function w(id, sk) return {id = id, subtype = {skill_melee = sk or 9}} end
env.df.global.world.items.other.WEAPON = {w(1), w(2), w(3), w(4, 5)}
local una = {[1] = true, [2] = true, [3] = true, [4] = true}
local k = env.kept_axe_ids({}, una)
assert(not k[1] and k[2] and k[3] and not k[4], 'the same two keep_axes keeps')
env.df.global.plotinfo.alerts.civ_alert_idx = 1        -- the alarm: the soldiers take them
assert(env.axes_owed({}) == 0 and next(env.kept_axe_ids({}, una)) == nil)
return 'ok'
"""


def lua(case, *sources):
    if not have_lua():
        skip("lupa is not installed (pip install lupa)")
    from lupa.lua53 import LuaRuntime
    return LuaRuntime(unpack_returned_tuples=True).execute(case, *sources)


@test("lua: the training ground: the widest open floor of a hall inside, train only, none beside a barracks")
def _():
    assert lua(DRILL_CASE, (ROOT / "lua" / "ai-feat-gear.lua").read_text(encoding="utf-8")) == "ok"


@test("lua: the axes kept for the woodcutters are said as theirs, and go to the soldiers in an alarm")
def _():
    assert lua(AXES_CASE, module_src("ai-military-gear.lua")) == "ok"


if __name__ == "__main__":
    finish()
