"""(0.110 1.8) An army the fort can afford (brain/planner_army_size.py, lua/ai-army.lua). Fort A, 24 Dec:
69 soldiers of 101 adults for 55 wanted, 4 let go a season, others drafted meanwhile.

    python tests/test_110_army_size.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import planner_army_size as AS  # noqa: E402
from planner import Memory, plan  # noqa: E402
from planner_military import soldiers_wanted  # noqa: E402
from planner_record import record  # noqa: E402
import test_1091_drafts as D  # noqa: E402

CFG = D.PLANNER_CONFIG
CFG["gear_afford_on"] = True         # (test_1091_drafts looks at the old pace)
RUN = json.loads((ROOT / "tests" / "fixtures" / "army_run200.json").read_text(encoding="utf-8"))
MADE = [q["id"] for q in RUN["military"]["squads"]]


def off(fn):
    CFG["gear_afford_on"] = False
    try:
        return fn()
    finally:
        CFG["gear_afford_on"] = True


def fort_a(day=0, militarism=124, vets=0):
    """Fort A as run200 left it, its `army` section as the bridge would give it."""
    s = D.at(militarism, [], total=105, adults=101)
    s["military"].update(copy.deepcopy(RUN["military"]), gear={})
    s["date"] = dict(s["date"], year=258 + day // 336, tick=(day % 336) * D.DAY)
    s["army"] = {"trades": True, "squads": [
        {"id": q["id"], "office": "MILITIA_CAPTAIN" if q["id"] != 210 else "MILITIA_COMMANDER", "here": q["members"],
         "vets": vets, "walks": [], "no_walk": []} for q in s["military"]["squads"]]}
    return s


def trims(s, m=None):
    if m is None:
        m = Memory()
    m.squads_made = list(MADE)
    p, notes = plan(s, m)[:2]
    return D.by(p, "squad_trim"), notes


@test("45% of the adults stay workers at every Militarism, a guard of 3 all the same; off: as before")
def _():
    for mil in (0, 100, 150, 200):
        s = D.at(mil, D.seven(), total=105, adults=101)
        assert soldiers_wanted(s, 105, CFG) <= 55, mil                    # 101 - 46
    s = D.at(200, D.seven(), total=105, adults=101)
    assert soldiers_wanted(s, 105, CFG) == 55 and off(lambda: soldiers_wanted(s, 105, CFG)) == 70
    s = D.at(-200, [], total=16, adults=15)
    assert soldiers_wanted(s, 16, CFG) == 3
    # the training squad's ten are no workers either
    s = D.at(200, D.seven(), total=105, adults=101)
    s["military"].update(soldiers=55, soldiers_all=65)
    assert soldiers_wanted(s, 105, CFG) == 45


@test("fort A: the greenest squad goes home whole, its veterans to a squad with room; then the rest, within a season")
def _():
    s, m = fort_a(), Memory()
    t, _n = trims(s, m)
    a = t[0].action
    assert a["disband"] == 211 and a["count"] == 10 and a["into"] == [214, 233], a
    # played on: the fort answers each order; how long to the wanted number?
    alive = {q["id"]: [q["id"] * 100 + i for i in range(q["members"])] for q in s["military"]["squads"]}
    m, drafted = Memory(), 0
    for day in range(0, 84):
        s = fort_a(day)
        for q in s["military"]["squads"]:
            q["members"], q["leader"] = len(alive[q["id"]]), bool(alive[q["id"]])
        for r in s["army"]["squads"]:
            r["here"] = len(alive[r["id"]])
        have = s["military"]["soldiers"] = sum(map(len, alive.values()))
        s["military"]["skilled_ids"] = [9] * 44
        m.squads_made = list(MADE)
        p = plan(s, m)[0]
        drafted += len(D.by(p, "squad_fill")) + len(D.by(p, "squad_make"))
        if have <= 55:
            break
        for x in D.by(p, "squad_trim"):
            a, gone = x.action, []
            sid = a.get("disband") or a.get("first")
            for _i in range(a["count"]):
                gone.append({"unit_id": alive[sid].pop(), "squad_id": sid})
            r = {"ok": True, "removed": gone}
            record([(x, r)], s, m)
            AS.book_disband(a, r, m, D.abs_tick(s))
    assert have == 55 and day < 28 and not drafted, (have, day, drafted)
    assert not alive[211] and len(alive[218]) == 5, alive


@test("never a squad the player made, the commander's, one away, or one under half green; off: four a season")
def _():
    s = fort_a()
    m = Memory()
    m.squads_made = []
    assert "disband" not in D.by(plan(s, m)[0], "squad_trim")[0].action
    for key, v in (("office", "MILITIA_COMMANDER"), ("away", 3)):
        s = fort_a()
        for r in s["army"]["squads"]:
            r[key] = v
        assert "disband" not in trims(s)[0][0].action, key
    s = fort_a()
    s.pop("army")                                               # an older bridge: one by one, as it can
    assert trims(s)[0][0].action["first"] == 211
    from planner_squad_trim import note_slider
    m = Memory()
    note_slider(s, m)
    assert off(lambda: trims(s, m))[0][0].action == {"type": "squad_trim", "count": 2, "veterans_stay": True,
                                                     "longing_too": True}


@test("only veterans left: they stay while the workers have their 45%, else the least skilled go")
def _():
    s = fort_a()
    s["military"]["skilled_ids"] = list(range(69))
    s["military"]["squads"] = [dict(q, power=dict(q["power"], skill=30.0)) for q in s["military"]["squads"]]
    a = trims(s)[0][0].action
    assert a["vets_last"] and a["count"] == 2, a
    s = fort_a(militarism=50)                                   # wants 26, the workers have enough at 50
    s["military"]["squads"] = [dict(q, power=dict(q["power"], skill=30.0)) for q in s["military"]["squads"]][:4]
    s["military"].update(soldiers=37, skilled_ids=list(range(37)))
    t, notes = trims(s)
    assert not t and any("they stay" in n for n in notes), (t, notes)


@test("no draft and trim by turns: the number swings 52 - 66, nobody moves; a guard and a real danger at once")
def _():
    m, s = Memory(), D.at(124, D.seven(), total=105, adults=101)
    got = []
    for wk in range(12):
        s["date"] = dict(s["date"], year=258, tick=wk * 7 * D.DAY)
        got.append(AS.held_numbers(s, m, CFG, 66 if wk % 2 else 52, {}, None))
    assert got[0] == (52, 52) and set(got[1:]) == {(52, 66)}, got
    assert AS.held_numbers(s, m, CFG, 66, {"real": 40.0, "soldiers": 60}, None) == (60, 66)
    assert AS.held_numbers(s, m, CFG, 40, {}, 55) == (40, 55)   # over the workers' floor: no waiting for the high
    # a fort that grows: the new number after two weeks
    m = Memory()
    for wk in range(4):
        s["date"] = dict(s["date"], year=258, tick=wk * 7 * D.DAY)
        low = AS.held_numbers(s, m, CFG, 10 if wk == 0 else 14, {}, None)[0]
    assert low == 14
    CFG["gear_afford_on"] = False
    try:
        assert AS.held_numbers(s, m, CFG, 66, {}, None) == (66, 66)
    finally:
        CFG["gear_afford_on"] = True


@test("review: veterans with no place stay in the reckoning: no squad home whole that leaves too few")
def _():
    s = fort_a(vets=6)
    s["dwarves"].update(adults=119, total=123)                  # 65 may be soldiers: 4 over
    assert "disband" in trims(s)[0][0].action
    s = fort_a(vets=6)
    s["dwarves"].update(adults=119, total=123)
    for q in s["military"]["squads"]:
        q["members"] = 10 if q["id"] in (214, 233) else q["members"]        # no room for them
    s["military"]["soldiers"] = 69
    assert "disband" not in trims(s)[0][0].action, trims(s)


@test("review: the fort's only squad is never sent home whole, nor one with a mission still assembling")
def _():
    s = fort_a(vets=3)
    s["dwarves"].update(adults=20, total=20)
    only = next(q for q in s["military"]["squads"] if q["id"] == 211)
    only["members"] = 7
    s["military"].update(squads=[only], soldiers=7)
    s["army"]["squads"] = [dict(r, here=7) for r in s["army"]["squads"] if r["id"] == 211]
    s["settings"]["traits"]["militarism"] = -100
    a = [p.action for p in trims(s)[0]]
    assert a and "disband" not in a[0], a
    s = fort_a()
    s["missions"] = {"squads": [{"id": 211, "away": 0, "controller": 5}, {"id": 214, "away": 0, "controller": 5}]}
    a = trims(s)[0][0].action
    assert a.get("disband") != 211 and 214 not in a.get("into", []), a
    s = fort_a()
    next(r for r in s["army"]["squads"] if r["id"] == 211)["mission"] = True
    assert trims(s)[0][0].action.get("disband") != 211


@test("review: one soldier past the workers' 45% goes home; under it the margin of 3 holds")
def _():
    s = fort_a()
    s["dwarves"].update(adults=122, total=126)                  # 67 may be soldiers, 66 wanted, 69 there
    assert trims(s)[0][0].action["count"] <= 2
    s = fort_a(militarism=100)
    s["dwarves"].update(adults=162, total=166)                  # 66 wanted, 89 may be: 3 over is let be
    assert not trims(s)[0], trims(s)


@test("review: the bridge counts the recruits left: none, and the veterans' turn comes")
def _():
    s = fort_a()
    s["military"]["skilled_ids"] = list(range(60))
    s["military"]["squads"] = [dict(q, power=dict(q["power"], skill=30.0)) for q in s["military"]["squads"]]
    assert "vets_last" not in trims(s)[0][0].action
    s["army"]["green"] = 0
    assert trims(s)[0][0].action["vets_last"] is True


@test("review: a squad whose leader the game keeps: the pace is kept, and it isn't asked again for a season")
def _():
    m, s = Memory(), fort_a()
    act = {"type": "squad_trim", "disband": 211, "count": 10}
    AS.book_disband(act, {"ok": True, "dry_run": True}, m, D.abs_tick(s))
    AS.book_disband(act, {"ok": False, "rejected": True}, m, D.abs_tick(s))
    assert trims(s, m)[0][0].action["disband"] == 211
    AS.book_disband(act, {"ok": True, "kept": 1}, m, D.abs_tick(s))
    assert "disband" not in trims(s, m)[0][0].action
    assert trims(fort_a(15), m)[0][0].action.get("disband") not in (None, 211)


@test("the training squad's volunteers never push the workers under 45%")
def _():
    from planner_training import training_cap
    s = D.at(124, D.seven(), total=105, adults=101)
    s["military"].update(soldiers=52, soldiers_all=52)
    assert training_cap(s, CFG) == 3 and off(lambda: training_cap(s, CFG)) > 3
    s["military"].update(soldiers=20, soldiers_all=20)
    assert training_cap(s, CFG) == off(lambda: training_cap(s, CFG))


@test("the guard's draft: only as many as the guard lacks may be the best at a trade")
def _():
    s = D.at(0, [dict(D.squad(10, 2))], total=60, adults=56)
    s["military"]["soldiers"] = 2
    acts = [p.action for p in D.by(plan(s, Memory())[0], "squad_fill")]
    assert acts and acts[0]["guard"] is True and acts[0]["count"] == 1, acts


@test("off duty: who, by whom, until when; who may rest without leaving fewer than 3 at training")
def _():
    from planner_off_duty import may_rest, off_duty
    s, m = fort_a(), Memory()
    m.squads_made = list(MADE)
    now, qs = D.abs_tick(s), s["military"]["squads"]
    s["military"]["routines"] = ["Off duty", "Constant training", "Ready"]
    for q in qs:
        q["routine"] = "Constant training"
    a, b, c, d = (q["id"] for q in qs[:4])
    qs[0]["routine"] = qs[1]["routine"] = "Ready"
    qs[2]["routine"] = qs[3]["routine"] = "Off duty"
    AS.gear_mem(m).update(rested_at={str(a): now - 5}, off_at={str(c): now - 7})
    got = off_duty(s, m, CFG)
    assert {k: v["by"] for k, v in got.items()} == {a: "ai", b: "player", c: "ai", d: "player"}, got
    assert got[a]["until"] == now - 5 + 28 * D.DAY and got[c]["since"] == now - 7 and got[b]["until"] is None
    assert set(may_rest(s, m, CFG)) == {q["id"] for q in qs[4:]}
    s["military"]["squads"] = qs[:5]
    assert may_rest(s, m, CFG) == []                            # the last one training
    s["military"]["squads"] = qs
    s["civ_alert"] = True
    assert may_rest(s, m, CFG) == []


@test("may_draft, by the report; the bridge is told the switch")
def _():
    s = fort_a()
    assert AS.may_draft(s, RUN["military"]["draft_ids"][0]) is True and AS.may_draft(s, 16785) is False
    assert AS.may_draft({"military": {}}, 1) is None
    p = []
    AS.army_mode(s, CFG, p)
    assert p == []
    off(lambda: AS.army_mode(s, CFG, p))
    assert p[0].action == {"type": "army_mode", "trades": False}


LUA = r"""
local army_src, util = ...
local function zl(...) local t = {n = select('#', ...)}; for i = 1, t.n do t[i - 1] = (select(i, ...)) end
    return setmetatable(t, {__len = function(s) return s.n end}) end
local function zp(t) if getmetatable(t) == nil then return ipairs(t) end
    local i = -1; return function() i = i + 1; if i < #t then return i, t[i] end end end
local units, squads, SITE, cit = {}, {}, {}, {}
local labors = {MINE = 1, FORGE_WEAPON = 2, FORGE_ARMOR = 3, SMELT = 4, BURN_WOOD = 5, STONE_CARVER = 6, COOK = 7}
local function man(id, skills, at)
    local l = {}; for _, v in pairs(labors) do l[v] = true end
    local u = {id = id, skills = skills or {}, status = {labors = l}, g = at or 1,
               military = {squad_id = -1, squad_position = -1}}
    units[id] = u; table.insert(cit, u); return u
end
local function squad(id, ids)
    local sq = {id = id, orders = zl(), leader_assignment = id, positions = zl()}
    for i = 1, 10 do sq.positions[i - 1] = {occupant = ids[i] or -1}; sq.positions.n = i
        if ids[i] then units[ids[i]].military = {squad_id = id, squad_position = i - 1} end end
    squads[id] = sq
end
for i = 1, 40 do man(i) end
units[1].skills = {FORGE_WEAPON = 9}; units[2].skills = {FORGE_WEAPON = 4, COOK = 3}; units[3].skills = {COOK = 8, SMELT = 1}
units[4].skills = {MINING = 3}; units[4].status.labors[1] = false          -- a miner no more
units[5].skills = {MINING = 12}
labors.SURGERY = 8; for i = 1, 40 do units[i].status.labors[8] = true end; units[9].skills = {SURGERY = 6}
man(50, {AXE = 2}); man(51); man(52, {AXE = 9}); man(53, {SWORD = 1}); squad(100, {50, 51, 52, 53})
man(60, {AXE = 12}); man(61, {HAMMER = 7}); squad(101, {60, 61})
local fort = {squads = zl(100, 101), positions = {own = zl({id = 1, code = 'MILITIA_CAPTAIN'}),
    assignments = zl({id = 100, position_id = 1}, {id = 101, position_id = 1})}}
local zones = {[7] = {id = 7, x1 = 1, x2 = 2, y1 = 1, y2 = 1, z = 1}, [8] = {id = 8, x1 = 5, x2 = 5, y1 = 1, y2 = 1, z = 1}}
local out_of = {}
local env = setmetatable({}, {__index = _G})
env.ipairs = zp
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.df = {job_skill = setmetatable({}, {__index = function(_, k) return k end}), unit_labor = labors,
    squad = {find = function(i) return squads[i] end}, unit = {find = function(i) return units[i] end},
    historical_figure = {find = function(i) return {unit_id = i} end}, building = {find = function(i) return zones[i] end}}
env.dfhack = {units = {isAdult = function() return true end, isActive = function(u) return not u.gone end, isDead = function() return false end,
        getNominalSkill = function(u, k) return u.skills[k] or 0 end, getPosition = function(u) return u.g, 0, 1 end,
        getReadableName = function(u) return 'd' .. u.id end},
    buildings = {containsTile = function() return true end},
    maps = {getWalkableGroup = function(p) return p.y == 0 and p.x or (p.x == 5 and 9 or 1) end},
    military = {updateRoomAssignments = function(s, z) table.insert(out_of, s .. ':' .. z) end,
        removeFromSquad = function(id) local m = units[id].military
            squads[m.squad_id].positions[m.squad_position].occupant = -1; m.squad_id = -1 return true end,
        addToSquad = function(id, s, at) squads[s].positions[at].occupant = id; units[id].military = {squad_id = s, squad_position = at} return true end}}
local M = {MELEE_SKILLS = {'AXE', 'SWORD', 'HAMMER'}, SKILL_FLOOR = 6, SHOT_FLOOR = 4,
    fort_squad = function(i) return squads[i] end, ai_uniforms = function() return {['100'] = 'Melee', ['101'] = 'Melee'} end,
    barracks_report = function() return {{id = 7, squads = {100}}, {id = 8, squads = {}}} end, ranges_report = function() return {} end,
    nursing_mothers = function() return {} end, care_need = function() return {} end, last_hands = function() return {} end,
    is_last_hand = function(_, id) return id == 6 end, draft_bar = function() end, post_bar = function() end,
    draftable = function(u) return u.id ~= 7 end}
env.reqscript = function(n)
    if n == 'ai-util' then return {site_get = function(k, d) return SITE[k] or d end, site_put = function(k, v) SITE[k] = v return true end,
        report_citizens = function() return cit end, fort_entity = function() return fort end} end
    if n == 'ai-military' then return M end
    error('no ' .. n)
end
assert(load(army_src, 'ai-army', 't', env))()
local K = env.kept_trades()
local _, last = env.trades_read()
assert(last[9] and last[3] and last[5] and not last[2] and not last[1], 'the last at it')
assert(K[9] == 'surgeon' and K[1] == 'weaponsmith' and K[2] == 'cook' and K[3] == 'smelter' and K[5] == 'miner' and not K[4] and not K[8], 'kept')
local function may(i) return (env.may_draft(units[i])) end
assert(may(8) and not may(1) and not may(6) and not may(7) and not may(50))
assert(select(2, env.may_draft(units[5])):find('miner'))
-- the report: who can walk where, who is good at what
local r = env.report()
assert(r.squads[1].office == 'MILITIA_CAPTAIN' and r.squads[1].vets == 1 and r.squads[1].here == 4 and r.squads[1].arms.AXE.n == 2)
assert(r.squads[1].walks[1] == 7 and r.squads[1].no_walk[1] == 8 and #r.kept == 5, #r.kept)
-- a squad home whole: the veteran to the other squad, its rooms given up
assert(env.disband({disband = 100, into = {101}, dry_run = true}).moved[1].unit_id == 52 and units[50].military.squad_id == 100)
units[51].gone = true
assert(env.disband({disband = 100}).error:find('away')); units[51].gone = nil
assert(env.disband({disband = 100, into = {101}, most = 2}).rejected and units[50].military.squad_id == 100, 'more than may go')
squads[100].assigned_army_controller_id = 4
assert(env.disband({disband = 100}).error:find('mission') and env.report().squads[1].mission == true)
squads[100].assigned_army_controller_id, squads[101].assigned_army_controller_id = -1, 4
assert(env.disband({disband = 100, into = {101}, dry_run = true}).moved[1] == nil and not env.report().squads[1].mission)
squads[101].assigned_army_controller_id = nil
local add = env.dfhack.military.addToSquad                 -- the other squad won't have the veteran: he stays where he was
env.dfhack.military.addToSquad = function(id, s, at) return s ~= 101 and add(id, s, at) end
local half = env.disband({disband = 100, into = {101}})
assert(half.ok and half.kept == 1 and not half.disbanded and #half.removed == 3 and units[52].military.squad_id == 100)
env.dfhack.military.addToSquad = add
for i, id in ipairs({50, 51, 53}) do add(id, 100, ({0, 1, 3})[i]) end
local d = env.disband({disband = 100, into = {101}})
assert(d.ok and d.disbanded == 100 and #d.removed == 3 and d.moved[1].unit_id == 52 and units[52].military.squad_id == 101)
assert(units[52].military.squad_position == 2 and out_of[1] == '100:7' and squads[100].positions[0].occupant == -1)
fort.positions.own[0].code = 'MILITIA_COMMANDER'
assert(env.disband({disband = 101}).rejected and units[60].military.squad_id == 101)
-- switched off: nobody kept for his trade
assert(env.mode({trades = false}).ok and next(env.kept_trades()) == nil and may(1) and env.report().trades == false)
return 'ok'
"""


@test("lua: the best at each trade kept, a green squad home whole, who can walk where")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    assert LuaRuntime(unpack_returned_tuples=True).execute(LUA, (ROOT / "lua" / "ai-army.lua").read_text(encoding="utf-8")) == "ok"


GUARD = r"""
-- 1 and 2 plain, 3 the best cook (others cook too), 4 the only smith
citizens = {dwarf(4), dwarf(3), dwarf(1), dwarf(2)}
KEPT, LAST = {[3] = 'cook', [4] = 'weaponsmith'}, {[4] = true}
local function ask(n, guard) added = {}; squad(8); return env.fill(10, n, tostring, nil, nil, nil, nil, guard) end
local r = ask(2, true)
assert(r.ok and got() == '1,2', got())              -- the plain ones first, the guard's draft too
r = ask(3, true)
assert(r.ok and got() == '1,2,3', got())            -- then one of the best, never the last at it
r = ask(4, true)
assert(got() == '1,2,3' and r.kept_out["the fort's trades"] == 1, got())
r = ask(4, false)
assert(got() == '1,2' and r.kept_out["the fort's trades"] == 2, got())
-- two smiths, 5 the better: once he is in, 4 is the last
citizens = {dwarf(4), dwarf(5), dwarf(1)}
KEPT, LAST = {[5] = 'weaponsmith'}, setmetatable({}, {__index = function(_, id)
    for _, a in ipairs(added) do if id == 9 - a and (a == 4 or a == 5) then return true end end end})
r = ask(3, true)
assert(#added == 2 and got():find('^1,[45]$'), got())
return 'ok'
"""


@test("lua fill: the guard of 3 takes a kept trade's man after everyone else, the last smith never")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    import test_item4_draft_keep as K
    head = K.FILL_CASE[:K.FILL_CASE.index("-- B: the tavern keeper")]
    said = "if name == 'ai-tantrums' then return T end"
    assert said in head
    head = head.replace("local env =", "local KEPT, LAST = {}, {}\nlocal env =", 1).replace(
        said, said + " if name == 'ai-army' then return {trades_read = function() return KEPT, LAST end} end")
    assert LuaRuntime(unpack_returned_tuples=True).execute(head + GUARD, K.module_src("ai-military.lua")) == "ok"


if __name__ == "__main__":
    raise SystemExit(finish())
