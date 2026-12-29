"""(0.109.2) The bench's scenario `siege` (brain/scenario_siegerun.py, lua/ai-scenario-siege.lua) and the
breach line (brain/planner_siege_watch.py, ai-threat-facts' in_fort). No game: a made-up run, the
rule over made facts, and the Lua over a fake world whose vectors count from 0, as DF's do.

    python tests/test_1092_real_siege.py
"""
from __future__ import annotations

import copy
import json
import sys

from harness import ROOT, finish, need_lua, test

sys.path.insert(0, str(ROOT / "brain"))
import scenario_defs as SD  # noqa: E402
import scenario_fake as SF  # noqa: E402
import scenario_siegerun as SR  # noqa: E402

DAY = 1200
GOOD = {"cycles": 5, "errors": 0, "restarts": 0}


def play(how):
    return SF.play("siege", how, log=lambda *_a: None)


@test("the made-up run: a breach seen and answered passes, an unanswered one fails, no army is void; the dead by cause")
def _():
    r = play("pass")
    assert r["outcome"] == "pass" and "TROLL" in r["reasons"][0] and not r.get("trouble"), r["reasons"]
    r = play("fail")
    assert r["outcome"] == "fail" and "not answered within 3 days" in r["reasons"][0], r["reasons"]
    assert "STRUCK_DOWN 3" in r["reasons"][0] and r["deaths_by_cause"], r
    r = play("void")
    assert r["outcome"] == "void" and "DF sent no army: asked The Aqua Doom (GOBLIN, 36 world tiles)" in r["reasons"][0], r["reasons"]


def run(days, told=(9.3,), die=0, change=None, how="pass"):
    base = {"year": 250, "tick": 0, "citizens": list(range(1, 101)), "soldiers": [], "outside": [], "staged": [], "entrances": []}
    tr = SD.Track(SD.SCENARIOS["siege"], {"what": "siege", "units": []}, base)
    zero, got = tr.start, None
    for i in range(1, int(days * 4) + 1):
        t = zero + i * DAY // 4
        g, _ = SR.fake(how, zero, t)
        if change:
            change(g, (t - zero) / DAY)
        f = {**base, "year": t // SD.YEAR, "tick": t % SD.YEAR, "siege": g}
        if (t - zero) / DAY >= 8 and die:
            f["citizens"] = list(range(1 + die, 101))
        tr.update(f)
        tr.fates([{"id": x, "found": True, "dead": True, "cause": "STRUCK_DOWN"} for x in tr.missing(f)])
        rows = [{"kind": "siege", "what": "siege_breach", "tick": zero + int(d * DAY)} for d in told if zero + int(d * DAY) <= t]
        got = SD.judge(tr, {**GOOD, **SR.from_journal(rows)}, final=i == int(days * 4))
        if got:
            return got
    return got


@test("the rule: a quarter dead, a late alarm, an unseen breach fail; no breach, a raid, a siege gone at once are void")
def _():
    assert run(30)[0] == "pass"
    assert run(30, die=25)[0] == "pass" and run(30, die=26)[0] == "fail"
    got = run(30, told=())
    assert got[0] == "fail" and "did not see" in got[1][0], got
    assert run(30, told=(11.5,))[0] == "fail", "seen two days and a half after"

    def late(g, day):
        if "alarm_at" in g:
            g["alarm_at"] = g["arrived"] + 2 * DAY if day >= 8 else None
    assert "no alarm" in run(30, change=late)[1][0]
    got = run(30, change=lambda g, day: g.pop("breach", None))
    assert got[0] == "void" and "the fort HELD" in got[1][0] and "untested" in got[1][0], got

    def raid(g, day):
        if g["sieges"]:
            g.update(sieges=0, raids=1)
    assert run(30, change=raid)[0] == "void"

    def brief(g, day):
        g.pop("breach", None)
        if g.get("arrived"):
            g.update(state="over", last_seen=g["arrived"] + 100, alive=0)
    assert "left again" in run(30, change=brief)[1][0]
    got = run(20, change=lambda g, day: (g.clear() if day > 0 else None))
    assert got[0] == "void" and "could not be read" in got[1][0], got

    def stays(g, day):                       # (still outside at the deadline: the fort stands, the breach was answered)
        if g.get("arrived"):
            g.update(state="here", alive=40, last_seen=g["since"] + int(day * DAY))
    got = run(16, change=stays)
    assert got[0] == "pass" and "still outside" in got[1][0], got


@test("the scenario: grown forts only by its staging, its own `ask`, listed, and the bench's estimate works")
def _():
    sc = SD.SCENARIOS["siege"]
    assert sc["stage"][0] == "siege" and sc["ask"] == {"siege": True} and sc["rule"]["lost_pct"] == 25
    import scenario_times as ST
    assert ST.estimate("siege", sc, None, [])[0] > 20
    src = (ROOT / "lua/ai-feat-scenario.lua").read_text(encoding="utf-8")
    assert "STAGE.siege = function" in src and "q.siege" in src
    assert "'ai-scenario-siege'" in (ROOT / "lua/ai-bridge.lua").read_text(encoding="utf-8")


# --- the breach line --------------------------------------------------------------------------------

@test("the AI's own line: an invader inside is told once, with the gates' state and the squads on it; the switch; the summary")
def _():
    import scenario_siege as SS
    from planner import Memory, PLANNER_CONFIG
    from planner_siege_watch import note_siege_watch, siege_journal
    base = SS.base_state()
    ent = copy.deepcopy(base["entrances"])
    for e in ent["entrances"]:
        e["closed"] = True

    def at(day, inside, **kw):
        rows = SS.army(5, 8)
        for t in rows[:inside]:
            t["in_fort"] = True
        return SS.at(base, day, rows, **{"entrances": ent, **kw})

    def told(m):
        return [e for e in siege_journal(m) if e.get("what") == "siege_breach"]
    m = Memory()
    note_siege_watch(at(1, 0), m, PLANNER_CONFIG)
    assert not told(m)
    note_siege_watch(at(1.1, 2), m, PLANNER_CONFIG)
    got = told(m)
    assert len(got) == 1 and got[0]["gates_shut"] is True and got[0]["ids"] == [7000, 7001] and "BREACH: 2" in got[0]["text"], got
    assert got[0]["squads_on_them"] == 0 and isinstance(got[0]["tick"], int)
    for d, n in ((1.2, 3), (1.3, 0), (1.4, 1), (2.0, 0)):       # in and out: the same breach
        note_siege_watch(at(d, n), m, PLANNER_CONFIG)
    assert not told(m) and m.holdfast["siege_watch"]["breach"]["most"] == 3
    note_siege_watch(at(3.2, 1), m, PLANNER_CONFIG)
    assert len(told(m)) == 1, "a day with none inside: told anew"
    m = Memory()
    ent["entrances"][0]["closed"] = False
    s = at(1, 1)
    s["military"]["squads"][0]["kill_ids"] = [7000]
    note_siege_watch(s, m, PLANNER_CONFIG)
    got = told(m)
    assert got[0]["gates_shut"] is False and got[0]["squads_on_them"] == 1 and "stands open" in got[0]["text"], got
    note_siege_watch(SS.at(base, 3, []), m, PLANNER_CONFIG)
    end = [e for e in siege_journal(m) if e.get("what") == "siege_summary"]
    assert end and end[0]["breach"]["most"] == 1 and "inside the walls" in end[0]["text"], end
    m = Memory()
    note_siege_watch(at(1, 2), m, dict(PLANNER_CONFIG, siege_breach_on=False))
    assert not told(m)


# --- the game's side --------------------------------------------------------------------------------

WORLD = r"""
local src, facts_src, odds = ...
-- DF's vectors: from 0, # their length, ipairs from 0, :insert(at or '#', v), :resize(n)
local V = {}
V.__index = function(t, k)
  if type(k) == 'number' then return rawget(t, '_')[k] end
  return V[k]
end
V.__newindex = function(t, k, v) rawget(t, '_')[k] = v end
V.__len = function(t) return rawget(t, 'n') end
function V.insert(t, at, v)
  if at == '#' then at = t.n end
  if type(v) == 'table' and v.new then v.new = nil end
  for i = t.n, at + 1, -1 do t._[i] = t._[i - 1] end
  t._[at] = v
  rawset(t, 'n', t.n + 1)
end
function V.resize(t, n) rawset(t, 'n', n) end
local function vec(l)
  local t = setmetatable({_ = {}, n = 0}, V)
  for _, v in ipairs(l or {}) do t:insert('#', v) end
  return t
end
local function enum(names, from)
  local e = {}
  for i, n in ipairs(names) do e[n], e[i - 1 + (from or 0)] = i - 1 + (from or 0), n end
  return e
end
local env = setmetatable({}, {__index = _G})
env.ipairs = function(t)
  if getmetatable(t) ~= V then return ipairs(t) end
  return function(_, i) i = i + 1 if i < t.n then return i, t._[i] end end, t, -1
end
local W = {env = env, tick = 1000, timers = {}, vec = vec, pop = 100, walkers = {}}
W.odds = odds
local ents = {}
local function civ(id, race, snatch, states, type, parent)
  ents[id] = {id = id, race = race, name = 'civ ' .. id, type = type or 0, entity_raw = {flags = {BABYSNATCHER = snatch}},
              entity_links = vec(parent and {{type = 0, target = parent}} or {}), relations = {diplomacy = {state = vec(states)}}}
end
civ(300, 1, false, {{group_id = 278, relation = 0}, {group_id = 312, relation = 0}})
civ(294, 2, true, {}); civ(312, 3, false, {{group_id = 300, relation = 0}}); civ(278, 4, false, {}); civ(5000, 2, true, {}, 1, 294)
W.ents = ents
local races = {[1] = 'DWARF', [2] = 'GOBLIN', [3] = 'HUMAN', [4] = 'ELF', [5] = 'TROLL'}
W.diff = {difficulty_enemies = 1, siege_frequency = 25, min_raids_before_siege = 2, min_raids_between_sieges = 3, invader_dig_speed = 50,
  flags = {sieges = true, no_digging_invaders = true, no_deconstructing_invaders = false, no_building_invaders = false, no_freeing_invaders = false},
  enemy_pop_trigger = vec{20, 50, 80, 110, 140}, enemy_prod_trigger = vec{5000, 25000, 100000, 200000, 300000},
  enemy_trade_trigger = vec{500, 2500, 10000, 20000, 30000}}
local plot = {civ_id = 300, main = {custom_difficulty = W.diff}, tasks = {wealth = {total = 400000, exported = 8000}},
              invasions = {list = vec{}, next_id = 7}, timed = nil}
W.plot = plot
W.site = {id = 1430, pos = {x = 47, y = 60}}
local g = {cur_year = 0, cur_season = 1, cur_season_tick = 5, plotinfo = plot, timed_events = vec{},
           world = {armies = {all = vec{}}, army_controllers = {all = vec{}}, units = {active = vec{}}}}
setmetatable(g, {__index = function(_, k) if k == 'cur_year_tick' then return W.tick end end})
W.g = g
local controllers = {}
W.controllers = controllers
env.df = {global = g, historical_entity = {find = function(i) return ents[i] end}, creature_raw = {find = function(r) return {creature_id = races[r]} end},
  army_controller = {find = function(i) return controllers[i] end}, diplomacy_statest = {},
  historical_entity_type = enum{'Civilization', 'SiteGovernment'}, entity_entity_link_type = enum{'PARENT', 'CHILD'},
  diplomacy_state_type = enum{'Peace', 'TotalWar', 'NoContact'}, setting_difficulty_enemies_type = enum{'Off', 'Normal', 'Hard', 'Custom'},
  timed_event_type = enum{'Caravan', 'EvaluateAttackAndSendImmediateArmy'}, army_controller_goal_type = enum{'HOLD', 'HARASS', 'SITE_INVASION'},
  invasion_intent_type = enum{'OBLITERATION'}, invasion_stage_type = enum{'ORGANIZE', 'TRAVEL'},
  army_controller_section_role_type = enum({'AMBUSHER', 'MAIN_FORCE', 'RAM', 'ENGINEER'})}
env.dfhack = {world = {getCurrentSite = function() return W.site end}, translation = {translateName = function(n) return n end},
  timeout = function(n, _, f) table.insert(W.timers, {at = W.tick + n, f = f}) end,
  units = {getCitizens = function() local t = {} for i = 1, W.pop do t[i] = {} end return t end,
           isActive = function(u) return u.active ~= false end, isDead = function(u) return u.dead == true end}}
W.gates = {GATES = {scanned = true, inside = {[500] = true}}, key = function(x) return x end}
local mods = {['ai-util'] = {}, ['ai-gates'] = W.gates, ['ai-siege-odds'] = {survey = function() return {civs = W.odds} end},
  ['ai-missions'] = {landmass_at = function(x) return x <= 48 and 7 or 9 end}}
env.reqscript = function(n) return assert(mods[n], n) end
assert(load(src, 'ai-scenario-siege', 't', env))()
function W.run(ticks)
  local stop = W.tick + ticks
  while true do
    table.sort(W.timers, function(a, b) return a.at < b.at end)
    if not W.timers[1] or W.timers[1].at > stop then break end
    local t = table.remove(W.timers, 1)
    W.tick = t.at
    t.f()
  end
  W.tick = stop
end
function W.unit(id, race, role, x)
  local u = {id = id, race = race, invasion_id = 7, invasion_role = role, pos = {x = x or 1, y = 0, z = 0}, flags1 = {}}
  g.world.units.active:insert('#', u)
  return u
end
function W.invade(siege)
  plot.invasions.list:insert('#', {id = 7, civ_id = 294, flags = {siege = siege, active = true}, next_dig_progress_ind = 4,
                                   plan = vec{{flag = {path_has_natural_wall = true}}}})
end
function W.army(id, ent, site, n, home)
  local c = {id = id, entity_id = ent, site_id = site, goal = 2, parent_id = -1, master_id = -1,
             data = {goal_site_invasion = {flag = {RETURNING_HOME = home or false}, invasion_intent = -1, invasion_stage = 0, arrive_year = 3, arrive_season_count = 9}}}
  local a = {id = id * 10, controller_id = id, controller = c, flags = {player = false}, members = vec{{}}, squads = vec{{count = n}},
             pos = {x = 5, y = 5, z = -1}, last_pos = {x = 5, y = 5, z = -1}, block_path_x = vec{1, 2}, block_path_y = vec{1, 2}, path_x = vec{3}, path_y = vec{3}}
  g.world.armies.all:insert('#', a)
  g.world.army_controllers.all:insert('#', c)
  controllers[id] = c
  return a
end
return W
"""

ODDS = [{"id": 278, "race": "ELF", "name": "elves", "nearest_land": 22}, {"id": 312, "race": "HUMAN", "name": "humans", "nearest_land": 21},
        {"id": 294, "race": "GOBLIN", "name": "The Aqua Doom", "nearest_land": 36}, {"id": 314, "race": "GOBLIN", "name": "over the water"}]


def world(odds=ODDS):
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    to = lambda v: lua.table_from({k: to(x) for k, x in v.items()} if isinstance(v, dict) else [to(x) for x in v]) \
        if isinstance(v, (dict, list)) else v  # noqa: E731
    W = lua.execute(WORLD, (ROOT / "lua/ai-scenario-siege.lua").read_text(encoding="utf-8"), "", to(odds))
    W.tools = lua.execute("""local W = ... W.shut = true W.alarm = false W.orders = {}
      return {entrances = function() return {{id = 1, kind = 'surface', shut = W.shut}} end, alarm_on = function() return W.alarm end,
              ordered = function() return W.orders end}""", W)

    def stage(dry=False, **a):
        return py(W.env.stage(to(a), dry, W.tools))
    return lua, W, stage


def py(v):
    if not hasattr(v, "items"):
        return v
    d = {k: py(x) for k, x in v.items()}
    return [d[i] for i in sorted(d)] if d and all(isinstance(k, int) for k in d) else d


@test("Lua: the event way: the settings and the war, read back; goblins on the landmass first; no army: the next civ, then none")
def _():
    need_lua()
    lua, W, stage = world()
    before = W.g.timed_events.n
    r = stage(dry=True)
    assert r["ok"] and [c["id"] for c in r["civs"]] == [294, 312, 278], r
    assert W.diff.siege_frequency == 25 and W.g.timed_events.n == before and W.diff.flags.sieges is True, "dry changed something"
    r = stage()
    assert r["ok"] and r["what"] == "siege" and r["civ"] == 294 and r["at_war"] is True and r["was"]["frequency"] == 25, r
    assert r["was"]["bans"] == ["sieges", "no_digging_invaders"], r["was"]
    d = W.diff
    assert (d.siege_frequency, d.min_raids_before_siege, d.min_raids_between_sieges, d.difficulty_enemies) == (100, 0, 0, 3)
    assert d.flags.sieges is False and d.flags.no_digging_invaders is False and d.invader_dig_speed == 50
    assert d.enemy_trade_trigger[0] == 500
    assert d.enemy_trade_trigger[2] == 8000 and d.enemy_pop_trigger[2] == 80, "only the level this fort has not passed is lowered"
    mine = W.ents[300].relations.diplomacy.state
    assert [mine[i].group_id for i in range(mine.n)] == [278, 294, 312] and mine[1].relation == 1, "sorted by group, at war"
    assert W.ents[294].relations.diplomacy.state[0].group_id == 300
    e = W.g.timed_events[W.g.timed_events.n - 1]
    assert e.type == 1 and e.entity.id == 294 and e.feature_ind == -1
    assert stage()["rejected"] is True, "one at a time"
    W.run(3 * 1200 - 200)
    assert len(py(W.env.facts()["tried"])) == 1
    W.run(400)
    f = py(W.env.facts())
    assert [t["id"] for t in f["tried"]] == [294, 312] and f["tried"][0]["outcome"] == "no army" and f["state"] == "waiting", f
    W.run(8 * 1200)
    f = py(W.env.facts())
    assert f["state"] == "no_army" and len(f["tried"]) == 3 and "errors" not in f, f


@test("Lua: the siege watched: the army on its way, roles and races, DF's mark, the breach with the gates shut, ordered, cleared, over")
def _():
    need_lua()
    lua, W, stage = world()
    assert stage()["ok"]
    W.army(90, 5000, 1430, 30)
    W.run(200)
    f = py(W.env.facts())
    assert f["state"] == "army" and "arrived" not in f, f
    W.run(5 * 1200)
    assert len(py(W.env.facts())["tried"]) == 1, "an army on its way: nobody else is asked"
    W.invade(True)
    W.unit(1, 2, 1), W.unit(2, 5, 2)
    eng = W.unit(3, 2, 3)
    W.run(100)
    f = py(W.env.facts())
    assert f["state"] == "here" and f["sieges"] == 1 and f["total"] == 3 and f["races"] == {"GOBLIN": 2, "TROLL": 1}, f
    assert f["roles"] == {"MAIN_FORCE": 1, "RAM": 1, "ENGINEER": 1} and f["digs"] == 4 and f["plans"] == {"path_has_natural_wall": True}, f
    assert "alarm_at" not in f and "breach" not in f
    W.alarm = True
    eng.pos.x = 500
    W.run(100)
    b = py(W.env.facts())["breach"]
    assert b["role"] == "ENGINEER" and b["race"] == "GOBLIN" and b["shut"] is True and "ordered" not in b and "cleared" not in b, b
    W.orders = lua.table_from([3])
    W.run(100)
    assert py(W.env.facts())["breach"]["ordered"] > b["tick"] and py(W.env.facts())["inside"] == 1
    eng.dead = True
    W.run(100)
    f = py(W.env.facts())
    assert f["breach"]["cleared"] and f["inside"] == 0 and f["alive"] == 2 and f["alarm_at"], f
    for i in range(3):
        W.g.world.units.active[i].active = False
    W.run(1000)
    assert py(W.env.facts())["state"] == "over"
    json.dumps(py(W.env.facts()))


@test("Lua: the march: a goblin army bound elsewhere is given this site and set down on land beside it; nothing is made")
def _():
    need_lua()
    lua, W, stage = world()
    r = stage(way="march")
    assert r["ok"] is False and "no goblin army" in r["error"] and W.diff.siege_frequency == 25, r
    W.army(80, 312, 99, 200)                       # humans: no
    W.army(81, 294, 99, 90, True)                  # on its way home: no
    W.army(82, 5000, 99, 20)
    a = W.army(83, 5000, 99, 40)
    n = W.g.world.armies.all.n
    r = stage(way="march")
    assert r["ok"] and r["army"] == 830 and r["size"] == 41 and r["civ"] == 294, r
    c = a.controller
    assert c.site_id == 1430 and a.controller_id == c.id and W.g.world.armies.all.n == n and W.g.timed_events.n == 0
    assert c.data.goal_site_invasion.invasion_stage == 1 and c.data.goal_site_invasion.invasion_intent == 0
    assert (a.pos.x, a.pos.y) == (45 * 48 + 24, 60 * 48 + 24) and a.last_pos.x == a.pos.x and a.pos.z == -1, "x 49 is another landmass"
    assert a.block_path_x.n == 0 and a.path_y.n == 0
    W.run(100)
    assert py(W.env.facts())["state"] == "army"


@test("Lua: refused: a young fort, a bad way, no civ on the landmass, an attack under way; nothing changed by it")
def _():
    need_lua()
    lua, W, stage = world()
    W.pop = 40
    r = stage()
    assert r["ok"] is False and "only 40 citizens" in r["error"] and not r.get("rejected"), r
    assert stage(min_citizens=30, dry=True)["ok"]
    W.pop = 100
    assert stage(way="spawn")["rejected"] and stage(civ="x")["rejected"]
    W.invade(True)
    assert "under way" in stage()["error"]
    lua, W, stage = world([ODDS[3]])
    assert "no army can walk here" in stage()["error"]
    assert W.diff.siege_frequency == 25 and W.g.timed_events.n == 0


@test("Lua: in_fort: an invader on the gate scan's map of the inside; not one outside, a wild beast, or with no map")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = (ROOT / "lua/ai-threat-facts.lua").read_text(encoding="utf-8")
    body = src[src.index("function add_facts"):src.index("-- (r34b) A were by its curse")]
    f = lua.execute("""local body = ...
      local G = {GATES = {scanned = true, inside = {[7] = true}}, key = function(x) return x end}
      local env = setmetatable({raw_facts = function() return {} end, body_facts = function() return {} end,
                                reqscript = function() return G end}, {__index = _G})
      assert(load(body, 'f', 't', env))()
      return function(invader, x, scanned) G.GATES.inside = scanned and {[7] = true} or nil
        return env.add_facts({invader = invader}, {pos = {x = x, y = 0, z = 0}}).in_fort end""", body)
    assert f(True, 7, True) is True and f(True, 8, True) is None and f(False, 7, True) is None and f(True, 7, False) is None


@test("Lua: only the marked copy: the feature refuses an unmarked fort before the siege's file is even asked")
def _():
    need_lua()
    from test_1071_bench import lua_world
    ask, w, to = lua_world(None)
    r = ask("siege", args={})
    assert r["ok"] is False and r["unmarked"] is True and "no scenario mark" in r["error"], r
    assert w.site["ai-overseer/scenario"] is None


# --- the variant hold=inside ------------------------------------------------------------------------

@test("the variant's rule: the same, each reason under its name; the fort fallen with nobody inside is void")
def _():
    def held(ended=9.0, why="inside", breach=True):
        def f(g, day):
            if g:
                g["hold"] = {"what": "inside", "refused": 6}
                if day >= ended:
                    g["hold"].update(squads_ended=g["since"] + int(ended * DAY), squads_why=why)
            if not breach:
                g.pop("breach", None)
        return f
    def early(g, day):                          # (in before the dead of day 8)
        held(6.5)(g, day)
        if day >= 6.5:
            g["breach"] = {"tick": g["since"] + int(6.5 * DAY), "ordered": g["since"] + 7 * DAY}
    for want, kw in (("pass", {"change": held()}), ("fail", {"change": held(), "told": ()}), ("fail", {"change": early, "die": 26}),
                     ("void", {"change": held(14, "over", False)}), ("void", {"change": held(14, "over", False), "die": 26})):
        got = run(30, **kw)
        assert got[0] == want and got[1][0].startswith("variant hold=inside (") and "6 kill order(s) refused" in got[1][0], (want, got)
    assert "let go on day 9.0: an invader was inside" in run(30, change=held())[1][0]
    got = run(30, change=held(14, "over", False), die=26)
    assert "nobody ever got in" in got[1][0] and "the fort fell" in got[1][0], got
    assert "variant" not in run(30)[1][0]


HOLD = r"""
local W = ...
local env, g = W.env, W.g
W.mark, W.gone = 'scn-1', {}
env.dfhack.isMapLoaded = function() return W.unloaded ~= true end
env.df.unit = {find = function(id) for _, u in env.ipairs(g.world.units.active) do if u.id == id then return u end end end}
local old = env.reqscript
W.M = {orders = function(id, kill, clear) W.sent = {id = id, n = kill and #kill, clear = clear} return {ok = true} end}
local G = old('ai-gates')
G.GATES.entrances = {{id = 1, kind = 'surface', equipment = {{id = 11}}, outer = {{id = 12}}}, {id = 2, kind = 'cavern', equipment = {{id = 21}}}}
G.entrance_gate_ids = function(e)
  local t = {}
  for _, l in ipairs({e.equipment or {}, e.outer or {}}) do for _, p in ipairs(l) do t[p.id] = true end end
  return t
end
W.lure = {[21] = true}
G.lure_holds = function() return W.lure end
W.G, W.first_orders, W.first_holds = G, W.M.orders, G.lure_holds
env.reqscript = function(n) if n == 'ai-military' then return W.M end return old(n) end
W.tools.mark = function() return W.mark end
W.tools.ordered = function(ids)            -- as ai-feat-scenario's: those of `ids` a kill order names
  local out = {}
  for _, id in ipairs(ids) do for _, o in ipairs(W.orders) do if o == id then out[#out + 1] = id end end end
  return out
end
function W.back() return W.M.orders == W.first_orders, G.lure_holds == W.first_holds end
"""


def hold_world():
    lua, W, stage = world()
    lua.execute(HOLD, W)
    W.shut = False
    W.tools.entrances = lua.eval("function(W) return function() return {{id = 1, kind = 'surface', shut = W.shut}, {id = 2, kind = 'cavern', shut = false}} end end")(W)
    kill = lambda *ids: py(W.M.orders(5, lua.table_from(ids), False))  # noqa: E731
    return lua, W, stage, kill, lambda: set(W.G.lure_holds().keys())


@test("Lua: hold=inside: no kill order on a besieger, the surface gates left alone; the squads free at the first one inside, the gates at five")
def _():
    need_lua()
    lua, W, stage, kill, held = hold_world()
    r = stage(hold="inside")
    assert r["ok"] and r["hold"] == "inside", r
    W.invade(True)
    a = [W.unit(i, 2, 1) for i in range(1, 8)]
    W.g.world.units.active.insert(W.g.world.units.active, "#", lua.eval("{id = 99, race = 5, invasion_id = -1, pos = {x=1,y=0,z=0}, flags1 = {}}"))
    W.run(100)
    assert held() == {11, 12, 21} and W.lure[11] is None, "the lure's own record is not written to"
    r = kill(99, 3)
    assert r["ok"] is False and r["rejected"] and "hold=inside" in r["error"] and W.sent is None, r
    assert kill(99)["ok"] and W.M.orders(5, None, True).ok, "another enemy, and calling back, are the AI's"
    a[0].pos.x = 500
    W.run(100)
    f = py(W.env.facts())
    assert f["breach"]["id"] == 1 and f["hold"]["squads_why"] == "inside" and f["hold"]["refused"] == 1, f
    assert "gates_ended" not in f["hold"] and held() == {11, 12, 21}
    assert kill(3)["ok"], "at any of them, inside or not"
    assert W.back()[0] is True, "the module's own function stands again"
    W.orders = lua.table_from([3])
    W.run(100)
    assert "ordered" not in py(W.env.facts())["breach"], "an order on one still outside answers no breach"
    for u in a[1:5]:
        u.pos.x = 500
    W.run(100)
    f = py(W.env.facts())
    assert f["inside"] == 5 and f["hold"]["gates_why"] == "inside" and f["breach"]["ordered"], f
    assert held() == {21} and W.back() == (True, True)
    json.dumps(f)


@test("Lua: the hold ends by itself: a day after one got in, 14 days with nobody in, no army; it holds nothing once its looks stop, or in another fort")
def _():
    need_lua()
    lua, W, stage, kill, held = hold_world()
    assert stage(hold="inside")["ok"]
    W.invade(True)
    u = W.unit(1, 2, 1)
    W.run(200)
    u.pos.x = 500
    W.run(1100)
    assert held() == {11, 12, 21}
    W.run(300)
    assert held() == {21} and W.back() == (True, True)

    lua, W, stage, kill, held = hold_world()
    assert stage(hold="inside")["ok"]
    W.invade(True)
    W.unit(1, 2, 1)
    W.run(13 * 1200)
    assert not kill(1)["ok"]
    W.run(1400)
    assert kill(1)["ok"] and W.back() == (True, True) and py(W.env.facts())["hold"]["squads_why"] == "time"

    lua, W, stage, kill, held = hold_world()
    assert stage(hold="inside")["ok"]
    W.run(12 * 1200)
    f = py(W.env.facts())
    assert f["state"] == "no_army" and f["hold"]["gates_why"] == "no_army" and W.back() == (True, True), f

    for stop in ("W.mark = 'scn-2'", "W.mark = nil", "W.unloaded = true", "W.tick = W.tick + 400", "W.tick = W.tick - 400"):
        lua, W, stage, kill, held = hold_world()
        assert stage(hold="inside")["ok"]
        W.invade(True)
        W.unit(1, 2, 1)
        W.run(100)
        assert not kill(1)["ok"], stop
        lua.execute("local W = ... " + stop, W)
        assert kill(1)["ok"] and held() == {21}, stop


@test("Lua: hold: never unasked, nor without the bench's mark or an open way in, nor under another name; no file of the bridge names it")
def _():
    need_lua()
    lua, W, stage, kill, held = hold_world()
    assert stage()["ok"] and W.back() == (True, True) and "hold" not in py(W.env.facts())
    lua, W, stage, kill, held = hold_world()
    assert stage(hold="outside")["rejected"]
    W.shut = True
    assert "nobody could get in" in stage(hold="inside")["error"]
    W.shut, W.mark = False, None
    assert "no scenario mark" in stage(hold="inside")["error"]
    assert W.back() == (True, True) and W.g.timed_events.n == 0 and W.diff.siege_frequency == 25
    names = [p.name for p in (ROOT / "lua").glob("*.lua") if "hold=inside" in p.read_text(encoding="utf-8")]
    assert names == ["ai-scenario-siege.lua"], names


@test("the hold's two swaps reach the real code: the bridge orders squads by ai-military's `orders`, every gate look asks `lure_holds`")
def _():
    src = lambda n: (ROOT / f"lua/{n}.lua").read_text(encoding="utf-8")  # noqa: E731
    assert "reqscript('ai-military').orders(id, ids, false, a.stay_at)" in src("ai-bridge-actions-civic")
    assert "\nfunction orders(squad_id, kill, clear, stay_at)" in src("ai-military-duty")
    assert "\nfunction lure_holds()" in src("ai-gates-watch") and "local lure = lure_holds()" in src("ai-gates-watch-look")
    assert "mark = run_mark" in src("ai-feat-scenario")


if __name__ == "__main__":
    finish()
