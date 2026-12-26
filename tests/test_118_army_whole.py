"""(0.118, lane army) The army traced whole: what a change of uniform took from the soldiers, who is made an archer, who leads.

Real data: games 7 and 8 (26 Dec): 062648 War-hold, 073639 Garden fort, 084710 Merchant city, 095746 Deep mine, 033830 and 152938.

    python tests/test_118_army_whole.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

harness.finish = lambda *a: None
import test_1072_army as TA  # noqa: E402
import test_1091_birds as TB  # noqa: E402
import test_item4_draft_keep as TD  # noqa: E402
import test_military as TM  # noqa: E402
harness.finish = finish
import planner_birds as B  # noqa: E402
import planner_gear_train as GT  # noqa: E402
import planner_military_squads as MS  # noqa: E402
from features.f_gear import tool_soldiers  # noqa: E402
from planner import Memory  # noqa: E402

CFG = TA.CFG

# squad 7 in leather: soldier 100 holds axe 41 and wears mail 71, 101 a mace 46 given but lying about; both given by DF
WORLD = r"""
local env, eq, sq7 = ...
local function vec(t) return setmetatable(t, getmetatable(eq.items_assigned.WEAPON)) end
local df, T = env.df, {WEAPON = 24, SHIELD = 27, ARMOR = 28, HELM = 29, PANTS = 30, GLOVES = 31, SHOES = 32}
for k, v in pairs(T) do df.item_type[k] = v; df.item_type[v] = k end
df.uniform_category = {_last_item = 2, body = 0, shield = 1, weapon = 2}
df.entity_material_category = {[-1] = 'None', [3] = 'Leather', [5] = 'Armor'}
IT, HOLD = {}, {}
local other = df.global.world.items.other
local function item(id, kind, sub, name)
    local it = {id = id, mat = 0, flags = {}, subtype = {id = name, skill_melee = 1}}
    function it:getType() return T[kind] end
    function it:getSubtype() return sub end
    function it:getMaterial() return 0 end
    function it:getMaterialIndex() return 0 end
    IT[id] = it
    return it
end
other.WEAPON = vec({[0] = item(41, 'WEAPON', 1, 'ITEM_WEAPON_AXE_BATTLE'), item(46, 'WEAPON', 3, 'ITEM_WEAPON_MACE')})
other.ARMOR = vec({[0] = item(71, 'ARMOR', 0, 'ITEM_ARMOR_MAIL_SHIRT')})
for k in pairs(T) do
    other[k] = other[k] or vec({})
    eq.items_assigned[k], eq.items_unassigned[k] = vec({}), vec({})
end
eq.items_assigned.WEAPON, eq.items_assigned.ARMOR = vec({[0] = 41, 46}), vec({[0] = 71})
U1 = {id = 100, inventory = vec({[0] = {item = IT[41], mode = 1}, {item = IT[71], mode = 2}})}
HOLD[41], HOLD[71] = U1, U1
env.inv_mode_name = function(m) return m == 1 and 'Weapon' or 'Worn' end
env.reqscript('ai-military-gear').inv_mode_name = env.inv_mode_name
df.unit.find = function(id) return id == 100 and U1 or {id = id, inventory = vec({})} end
df.item.find = function(id) return IT[id] end
env.dfhack.items.getHolderUnit = function(it) return HOLD[it.id] end
env.dfhack.items.getPosition = function(it) return 1, 0, 0 end
local function template(name, class)
    local types, subs, info = {[0] = vec({}), vec({}), vec({})}, {[0] = vec({}), vec({}), vec({})}, {[0] = vec({}), vec({}), vec({})}
    local function add(cat, ty, cls, choice)
        types[cat]:insert('#', ty); subs[cat]:insert('#', -1)
        info[cat]:insert('#', {material_class = cls, mattype = -1, matindex = -1, item_color = -1, indiv_choice = {whole = choice}})
    end
    add(0, T.ARMOR, class); add(2, T.WEAPON, -1)
    return {name = name, uniform_item_types = types, uniform_item_subtypes = subs, uniform_item_info = info, flags = {whole = 1}}
end
local fort = {squads = vec({[0] = 7}), uniforms = vec({[0] = template('Melee, leather armor', 3), template('Melee, metal armor', 5)})}
df.historical_entity.find = function() return fort end
sq7.positions[2], sq7.positions[3] = nil, nil
env.dfhack.persistent.saveSiteData('ai-overseer/uniforms', {['7'] = 'Melee, leather armor'})
local function spec(ty, cls, ids) return {item_type = ty, item_subtype = -1, material_class = cls, mattype = -1, matindex = -1, color = -1,
    indiv_choice = {}, assigned = vec(ids), delete = function() end} end
for p, w in pairs({[0] = {71, 41}, [1] = {nil, 46}}) do
    local e = sq7.positions[p].equipment
    e.uniform = {[0] = vec({[0] = spec(T.ARMOR, 3, {[0] = w[1]})}), vec({}), vec({[0] = spec(T.WEAPON, -1, {[0] = w[2]})})}
    e.assigned_items, e.flags = vec({[0] = w[1] or w[2], w[1] and w[2] or nil}), {}
end
"""


def world():
    lua, n, env, eq, sq7, _sq8 = TM.army()
    lua.execute(WORLD, env, eq, sq7)
    return lua, n, env, eq, sq7


def given(n, sq7, p, cat):
    v = sq7.positions[p].equipment.uniform[cat][0].assigned
    return [v[i] for i in range(n(v))]


@test("lua: from leather to metal the soldiers keep the axe, the mace and the mail they were given; what doesn't fit goes as before")
def _():
    need_lua()
    _lua, n, env, eq, sq7 = world()
    assert env.weapon_gaps() == (0, 2)
    r = env.set_uniform(7, "metal", False)
    assert r.ok and r.replaced, dict(r)
    assert given(n, sq7, 0, 2) == [41] and given(n, sq7, 1, 2) == [46] and given(n, sq7, 0, 0) == [71]
    assert env.weapon_gaps() == (0, 2), env.weapon_gaps()
    assert n(eq.items_assigned.WEAPON) == 2 and n(sq7.positions[0].equipment.assigned_items) == 2, "on each list once"


@test("lua: the uniform asks for axes: the axe stays with its man, the mace is no axe")
def _():
    need_lua()
    lua, n, env, _eq, sq7 = world()
    lua.execute("""local df = ... ; df.global.world.raws = {itemdefs = {weapons = {[0] = {id = 'ITEM_WEAPON_AXE_BATTLE', subtype = 1}}}}""", env.df)
    r = env.set_uniform_weapon(7, "ITEM_WEAPON_AXE_BATTLE", False)
    assert r.ok, dict(r)
    assert given(n, sq7, 0, 2) == [41] and given(n, sq7, 1, 2) == [] and given(n, sq7, 0, 0) == [71]


@test("lua: a fort whose uniforms changed before: the weapon in his hand and the mail on him go on his empty entries; another's never")
def _():
    need_lua()
    lua, n, env, eq, sq7 = world()
    lua.execute("""local sq = ... ; for p = 0, 1 do for c = 0, 2 do local v = sq.positions[p].equipment.uniform[c]
        if #v > 0 then local a = v[0].assigned; while #a > 0 do a:erase(0) end; if c == 0 then v[0].material_class = 5 end end end end""", sq7)
    dry = env.assign_weapons(True, 10)
    assert dry.would_assign == 1 and given(n, sq7, 0, 2) == [], dict(dry)
    assert env.assign_weapons(False, 10).assigned == 1 and given(n, sq7, 0, 2) == [41] and given(n, sq7, 1, 2) == []
    r = env.assign_kit(False, 10)
    assert r.ok and r.assigned == 1 and given(n, sq7, 0, 0) == [71], dict(r)
    lua.execute("HOLD[46] = U1; U1.inventory:insert('#', {item = IT[46], mode = 1})")
    r = env.assign_weapons(False, 10)
    assert not r.ok and given(n, sq7, 1, 2) == [], "held by another"


@test("lua: a great axe or a training axe is no woodcutter's: the battle axes are kept back; an archer's crossbow is not the hunter's")
def _():
    need_lua()
    lua, _n, env, eq, _sq7 = world()
    lua.execute("""local env, eq = ... ; env.df.job_skill = {AXE = 1} ; env.gear_mode = function() return true end
        IT[41].subtype.id = 'ITEM_WEAPON_AXE_GREAT'""", env, eq)
    pool = lambda: lua.eval("function() return {{it = IT[41]}, {it = IT[46]}} end")()
    lua.execute("IT[46].subtype = {id = 'ITEM_WEAPON_AXE_BATTLE', skill_melee = 1}")
    p = pool()
    env.keep_axes(p, lua.table())
    assert len(p) == 1 and p[1]["it"].id == 41, "the battle axe is the cutters'"


# the fill's world (test_item4_draft_keep), the leader's seat empty and his office vacant
DRAFT = TD.FILL_CASE.split("-- B: the tavern keeper")[0] + r"""
LAB.MINE, LAB.CUTWOOD, LAB.HUNT = 41, 42, 43
local dropped = {}
env.gear_mode = function() return true end
env.drop_tools = function(u, toks) dropped[u.id] = table.concat(toks, ','); return toks end
local office = {id = 5, histfig = -1, position_id = 1, squad_id = 10}
local base = env.reqscript
env.reqscript = function(n)
    if n == 'ai-nobles' then return {write_appointment = function(_f, a, _i, _p, u) a.histfig = u.id; return true end} end
    return base(n)
end
env.df.historical_entity.find = function() return {squads = zl(10), positions = {assignments = zl(office), own = zl({id = 1})}} end
env.df.historical_figure = {find = function(id) return {id = id, unit_id = id, entity_links = {insert = function() end}} end}
env.df.unit = {find = function(id) for _, u in ipairs(citizens) do if u.id == id then return u end end end}
local gone = {}
env.dfhack.military.removeFromSquad = function(id) if id == 21 then return false end gone[#gone + 1] = id; return true end
local function empty_seat(open, men)
    squad(open + men)
    sq.positions[0].occupant, sq.leader_assignment = -1, 5
    for i = 1, men do sq.positions[i].occupant = 200 + i end
    office.histfig, added, dropped = -1, {}, {}
end
local function person(id, o) local u = dwarf(id, o); u.hist_figure_id = id; return u end

-- nine men whose captain died: his seat is filled, and that is no refusal
citizens = {person(4), person(5)}
empty_seat(0, 9)
local r = env.fill(10, 1, tostring)
assert(r.ok and r.leader_seated and #r.added == 0 and sq.positions[0].occupant == 4, tostring(r.error))
-- one asked for: the captain is the one; two: he and one more
empty_seat(3, 2); citizens = {person(4), person(5), person(6)}
r = env.fill(10, 1, tostring)
assert(r.ok and r.leader_seated and #added == 0, 'one asked for: ' .. #added)
empty_seat(3, 2); citizens = {person(4), person(5), person(6)}
r = env.fill(10, 2, tostring)
assert(r.ok and #added == 1, 'two asked for: ' .. #added)
-- the last farmer leads no squad; one with an axe only when no other is there, and then he puts it down
empty_seat(3, 2); citizens = {person(1, {labors = {'PLANT'}}), person(2, {labors = {'CUTWOOD'}}), person(3)}
r = env.fill(10, 1, tostring)
assert(sq.positions[0].occupant == 3, 'the free hand leads: ' .. sq.positions[0].occupant)
empty_seat(3, 2)
citizens = {person(1, {labors = {'PLANT'}})}
for i = 11, 15 do citizens[#citizens + 1] = person(i, {labors = {'CUTWOOD'}}) end
r = env.fill(10, 1, tostring)
assert(sq.positions[0].occupant == 11 and dropped[11] == 'CUTWOOD', tostring(dropped[11]))
-- asked by name for the training squad
assert(env.kept_at_work(citizens[1]) == 'one of the last at his work', tostring(env.kept_at_work(citizens[1])))
assert(env.kept_at_work(person(9, {post = 0})):find('post') and env.kept_at_work(person(9)) == nil)
-- the game keeps the first of those to go home: the next one goes
citizens = {person(20), person(21, {stress = 3}), person(22)}
for _, u in ipairs(citizens) do u.status.current_soul.skills = zl(); u.military = {squad_id = 10, squad_position = 1} end
env.dfhack.units.isCitizen = function() return true end
squad(2)
for i, u in ipairs(citizens) do sq.positions[i - 1].occupant = u.id end
r = env.trim(1, false, tostring)
assert(r.ok and #gone == 1 and gone[1] == 22, tostring(r.error))
return 'ok'
"""


@test("lua: nine men get a captain again; he counts among those asked for; the last farmer never leads, a leader puts his axe down")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    from lua_modules_util import module_src
    assert LuaRuntime(unpack_returned_tuples=True).execute(DRAFT, module_src("ai-military.lua")) == "ok"


@test("lua: the week's look tells a squad's drill as drill, not as free")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua" / "ai-feat-freetime.lua").read_text(encoding="utf-8")
    i = src.index("KINDS = {SmoothFloor")
    body = src[i:src.index("LOOKS = LOOKS or nil")]
    out = LuaRuntime(unpack_returned_tuples=True).execute(
        "df = {activity_entry = {find = function() end}, activity_entry_type = {}, job_type = {}}\n" + body + """
        local u = {id = 7, job = {}, social_activities = {}, individual_drills = {}}
        return kind_of(u), kind_of(u, {units = {}}), kind_of(u, {units = {[7] = 'TrainingSession'}})""")
    assert out == ("free", "free", "drill"), out


@test("nine men, no captain, one more wanted: the squad is asked for him, not another squad made")
def _():
    import test_1091_drafts as D
    s = D.at(124, [dict(D.squad(200, 9), leader=False)], total=60, adults=60)
    from planner import plan
    got = [p.action for p in plan(s, Memory())[0] if p.action.get("type") in ("squad_fill", "make_squad")]
    assert got and got[0]["type"] == "squad_fill" and got[0]["count"] == 1, got


# --- the brain ------------------------------------------------------------------------------------------

@test("games 7 and 8: the squad on a raid reads power 0.0: it is no green squad to be made archers, nor the greenest to go home")
def _():
    away = dict(TB.sq(203, 10, 0.0), power={"power": 0.0, "skill": 0, "armed": 0})
    assert B.second_squad([away, TB.sq(206, 10, 122.0)], CFG) is None
    assert B.second_squad([away, TB.sq(201, 5, 12.0)], CFG)["id"] == 201
    from planner_army_size import _skill
    assert _skill(away) == 99.0 and _skill({"power": {"power": 12.0, "skill": 1.5}}) == 1.5


@test("Deep mine: one woodcutter beside the commander on the list: in a small fort he comes off it, and the guard is dressed")
def _():
    s = TA.fort(sq=[TA.squad(2, 2)], adults=11)
    s["dwarves"]["total"] = 11
    s["labor"] = {"jobs": {"woodcutting": {"mode": "OnlySelectedDoesThis", "soldiers": 1, "soldier_squads": [181], "doing": 1},
                           "mining": {"mode": "OnlySelectedDoesThis", "soldiers": 0, "doing": 3}}}
    out = []
    tool_soldiers(s, NS(cfg=CFG, memory=Memory()), out, [])
    assert [p.action for p in out] == [{"type": "gear_tools", "jobs": ["woodcutting"]}], out
    assert not GT._tools_clash(s, CFG, 181)
    big = copy.deepcopy(s)
    big["dwarves"]["total"] = 40
    out = []
    tool_soldiers(big, NS(cfg=CFG, memory=Memory()), out, [])
    assert out == [] and GT._tools_clash(big, CFG, 181), "a grown fort: two cutters, as before"


@test("two squads that take turns, one of them short of company: each trains in its turn, none rests or trains for good")
def _():
    m = Memory()
    m.squads_trained, m.squads_rested = [1, 2], [1]
    # (six months; 1 is always badly short)
    s = TA.fort(sq=[TA.squad(8, 8), TA.squad(8, 8)], adults=60)
    a, b = s["military"]["squads"]
    a.update(id=1, routine="Off duty", ai_orders=0)
    b.update(id=2, routine="Constant training", ai_orders=0)
    import planner_leisure as L
    keep = L.company_short, L.squad_mostly_short
    L.company_short, L.squad_mostly_short = (lambda *_a: 9), (lambda _s, _c, sid: sid == 1)
    seen = {1: 0, 2: 0}
    try:
        for month in range(8):
            s["date"] = dict(s["date"], year=250 + month // 12, tick=(month % 12) * 33600 + 100)
            for tick in (0, 9000, 20000):
                s["date"]["tick"] = (month % 12) * 33600 + 100 + tick
                out = []
                MS._training_rotation(s, m, [a, b], "Constant training", "Off duty", CFG, out)
                for p in out:
                    q = a if p.action["squad_id"] == 1 else b
                    q["routine"] = p.action["routine"]
                    m.squads_rested = [x["id"] for x in (a, b) if x["routine"] == "Off duty"]
            for q in (a, b):
                seen[q["id"]] += q["routine"] == "Constant training"
    finally:
        L.company_short, L.squad_mostly_short = keep
    assert seen[1] >= 2 and seen[2] < 8, seen


@test("fifteen adults, three of them on a raid: still a guard of three")
def _():
    s = TA.fort(sq=[TA.squad(3, 3)], adults=12)
    s["dwarves"].update(total=12, adults=12, away=3)
    s["settings"] = dict(s.get("settings") or {}, traits=dict((s.get("settings") or {}).get("traits") or {}, militarism=-40))
    assert MS.soldiers_wanted(s, 12, CFG, False, Memory()) >= 3


finish()
