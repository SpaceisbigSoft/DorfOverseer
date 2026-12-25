"""(s11) lua/ai-siege-odds.lua, the report's `siege_odds`: can a siege come to this fort at
all? The world is Hammerstirred's (region4, site 1430) as the six forts' reports of 5 Dec 2026
and the siege invitation of 25 Nov give it: the fort at 47,60; goblins 304 (Skirmishing, 51
tiles) and 314 (TotalWar, 53) with every site on another landmass (`missions.targets` empty and
`targets_inaccessible` 117-119 in all six); humans and elves at peace 21-22 tiles off on the
fort's own; 100 dwarves, 386318 of wealth. The levels are DF's Normal preset.

    python tests/test_109_siege_odds.py
"""
from __future__ import annotations

import json
import re
import sys

from harness import ROOT, finish, need_lua, test
from lua_modules_util import module_src
from strict_fakes import install

sys.path.insert(0, str(ROOT / "brain"))

WORLD = r"""
local H, missions, src = ...
local env = setmetatable({}, {__index = _G})
local G = {writes = 0}
local function flags(t) return t end
local ents = {}
local function civ(id, race, name, snatch, states)
  ents[id] = {id = id, type = 'Civilization', race = race, name = name, entity_links = {},
              entity_raw = {flags = {BABYSNATCHER = snatch}}, relations = {diplomacy = {state = states or {}}}}
end
G.civ, G.ents = civ, ents
civ(300, 'DWARF', 'ours', false, {{group_id = 304, relation = 'Skirmishing'}, {group_id = 314, relation = 'TotalWar'},
                                  {group_id = 312, relation = 'Peace'}, {group_id = 278, relation = 'Peace'}})
ents[3169] = {id = 3169, type = 'SiteGovernment', entity_links = {}, relations = {diplomacy = {state = {}}}}
civ(304, 'GOBLIN', 'The Witch of Hardiness', true)
civ(314, 'GOBLIN', 'The Devil of Scalding', true)
civ(312, 'HUMAN', 'The Saturnine Kingdom', false)
civ(278, 'ELF', 'The Destined Snarl', false)
local sites = {}
function G.site(id, c, kind, x, y, extra)
  local s = {id = id, civ_id = c, cur_owner_id = -1, type = kind, pos = {x = x, y = y}, flag = {}}
  for k, v in pairs(extra or {}) do s[k] = v end
  sites[#sites + 1] = s
  return s
end
local fort = G.site(1430, 300, 'PlayerFortress', 47, 60)
G.far = G.site(970, 304, 'DarkFortress', 98, 60)       -- 51 tiles, on the island
G.site(92, 314, 'DarkFortress', 100, 70)               -- 53
G.site(133, 312, 'Town', 68, 60)                       -- 21, the fort's landmass
G.site(871, 278, 'ForestRetreat', 47, 82)              -- 22
G.site(59, 304, 'Monument', 48, 60)                    -- nobody lives there
G.lands = {}                                           -- column x -> landmass
for x = 0, 128 do G.lands[x] = x < 90 and 7 or 9 end
local region_map = setmetatable({}, {__index = function(_, x)
  if G.lands[x] == nil then error('no column') end
  return setmetatable({}, {__index = function() return {landmass_id = G.lands[x]} end})
end})
G.diff = {difficulty_enemies = 1, siege_frequency = 25, min_raids_before_siege = 2, min_raids_between_sieges = 3,
          enemy_pop_trigger = {20, 50, 80, 110, 140}, enemy_prod_trigger = {5000, 25000, 100000, 200000, 300000},
          enemy_trade_trigger = {500, 2500, 10000, 20000, 30000},
          flags = {sieges = false, megabeasts = false}}     -- (bits that ban: Bay 12's *_ATTACKS_BANNED)
G.plot = H.strict('plotinfost', {civ_id = 300, group_id = 3169, site_id = 1430, main = {custom_difficulty = G.diff},
    progress_population = 4, progress_production = 5, progress_trade = 0,
    tasks = {wealth = {total = 386318, exported = 1200}},
    invasions = {list = {{civ_id = -1, flags = {siege = false}}, {civ_id = -1, flags = {siege = false}}}}})
G.pop, G.now, G.walks = 100, 5000, 0
local same = setmetatable({}, {__index = function(_, k) return k end})
env.df = {global = {plotinfo = G.plot, world = {world_data = setmetatable({}, {__index = function(_, k)
                     if k == 'sites' then G.walks = G.walks + 1 return G.no_sites and error('gone') or sites end
                     if k == 'region_map' then return region_map end
                   end})}},
          historical_entity = {find = function(id) return ents[id] end},
          historical_entity_type = same, world_site_type = same, diplomacy_state_type = same,
          entity_entity_link_type = same,
          creature_raw = {find = function(r) return {creature_id = r} end}}
env.dfhack = {world = {getCurrentSite = function() return fort end},
              translation = {translateName = function(n) return n end}}
local lived = {Town = true, Hamlet = true, Fortress = true, DarkFortress = true, MountainHalls = true, ForestRetreat = true, Camp = true}
local mods = {['ai-raids'] = {RAID_LIVED_IN = lived},
              ['ai-util'] = {now_tick = function() return G.now end,
                             enum_name_num = function(e, v) return v ~= nil and e[v] or nil end,
                             report_citizens = function() local l = {} for i = 1, G.pop do l[i] = i end return l end}}
env.reqscript = function(n) return mods[n] or error('no ' .. n) end
local menv = setmetatable({}, {__index = env})
assert(load(missions, 'ai-missions', 't', menv))()
mods['ai-missions'] = menv
assert(load(src, 'ai-siege-odds', 't', env))()
return env, G
"""


def rig():
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    H = lua.table()
    install(lua, H)
    env, G = lua.execute(WORLD, H, module_src("ai-missions.lua"),
                         (ROOT / "lua" / "ai-siege-odds.lua").read_text(encoding="utf-8"))
    return lua, env, G


def py(v):
    if hasattr(v, "items"):
        d = {k: py(x) for k, x in v.items()}
        return [d[i] for i in range(1, len(d) + 1)] if d and set(d) == set(range(1, len(d) + 1)) else d
    return v


def ask(env) -> dict:
    env.forget()
    return py(env.report())


@test("Hammerstirred: blocked, the goblins on another landmass; not the size, not the settings")
def _():
    need_lua()
    _, env, _ = rig()
    r = ask(env)
    assert (r["verdict"], r["blockers"]) == ("blocked", ["no_land_way"]), r
    assert "unread" not in r and "another landmass" in r["why"] and "51" in r["why"], r
    assert [(c["id"], c["enemy"], c["nearest"], c["reach"]) for c in r["civs"][:2]] == \
        [(304, "war", 51, "other_land"), (314, "war", 53, "other_land")], r["civs"]
    # the neighbours an army could walk from are named, at peace: no enemies
    assert [(c["id"], c["nearest_land"], c["relation"], c.get("enemy")) for c in r["civs"][2:]] == \
        [(312, 21, "Peace", None), (278, 22, "Peace", None)], r["civs"]
    assert {k: v["level"] for k, v in r["levels"].items()} == {"pop": 3, "wealth": 5, "exports": 1} and r["met"] == "any"
    assert r["levels"]["pop"]["df"] == 4 and r["settings"]["raids_before"] == 2 and r["settings"]["frequency"] == 25
    assert r["invasions"] == {"n": 2, "sieges": 0, "by_no_civ": 2}
    json.dumps(r)


@test("an enemy on the fort's landmass: possible within 30 tiles, too far past it")
def _():
    need_lua()
    lua, env, G = rig()
    s = G.site(2000, 314, "DarkFortress", 17, 60)       # 30 tiles west
    r = ask(env)
    assert (r["verdict"], r["blockers"]) == ("possible", {}) and r["civs"][0]["id"] == 314, r
    s.pos.x = 16
    r = ask(env)
    assert (r["verdict"], r["blocked"], r["civs"][0]["reach"]) == ("blocked", "too_far", "far") and "31" in r["why"], r
    s.flag.RUINED = True
    assert ask(env)["blocked"] == "no_land_way"


@test("goblins at peace still count as enemies (they snatch); humans only at war")
def _():
    need_lua()
    lua, env, G = rig()
    G.civ(823, "GOBLIN", "The Pulpy Ooze Monster", True)
    G.site(2001, 823, "Camp", 60, 60)
    r = ask(env)
    assert r["verdict"] == "possible" and (r["civs"][0]["id"], r["civs"][0]["enemy"]) == (823, "race"), r
    lua, env, G = rig()
    G.ents[300].relations.diplomacy.state[3].relation = "TotalWar"
    r = ask(env)
    assert r["verdict"] == "possible" and (r["civs"][0]["id"], r["civs"][0]["enemy"]) == (312, "war"), r


@test("too small, attacks off, a trigger of 0 never met; each is a blocker beside the land")
def _():
    need_lua()
    lua, env, G = rig()
    G.pop, G.plot.tasks.wealth.total = 79, 99999
    r = ask(env)
    assert r["blockers"] == ["no_land_way", "too_small"] and r["met"] == "none", r
    G.pop, G.diff.enemy_pop_trigger = 300, lua.table_from([0] * 5)
    G.diff.flags.sieges = True              # ALL_ENTITY_ATTACKS_BANNED
    r = ask(env)
    assert r["blockers"] == ["attacks_off", "no_land_way", "too_small"] and r["levels"]["pop"]["level"] == 0, r


@test("what can't be read is never 'no siege': unknown, and it is named")
def _():
    need_lua()
    lua, env, G = rig()
    G.lands[98] = None                                   # the enemy site's landmass
    r = ask(env)
    assert r["verdict"] == "unknown" and r["blockers"] == {}, r
    lua, env, G = rig()
    G.no_sites = True
    r = ask(env)
    assert r["verdict"] == "unknown" and "sites" in r["unread"], r
    lua, env, G = rig()
    G.ents[312].entity_raw = None
    r = ask(env)
    assert r["verdict"] == "unknown" and "civ 312" in r["unread"], r
    lua, env, G = rig()
    G.site(2000, 314, "DarkFortress", 40, 60)
    G.plot.main.custom_difficulty = None
    r = ask(env)
    assert r["verdict"] == "unknown" and {"settings", "pop", "wealth", "exports"} <= set(r["unread"]), r


@test("read once a week: the world's sites are not walked every report; a load reads again")
def _():
    need_lua()
    _, env, G = rig()
    env.report()
    n = G.walks
    G.now = 5000 + 7 * 1200 - 1
    env.report()
    assert G.walks == n
    G.now += 1
    env.report()
    assert G.walks > n
    n, G.now = G.walks, 10                               # another save
    env.report()
    assert G.walks > n


@test("read only, its names are DF's, and it is wired in as the siege feature's section")
def _():
    src = (ROOT / "lua" / "ai-siege-odds.lua").read_text(encoding="utf-8")
    code = re.sub(r"--[^\n]*", "", src)
    assert not re.search(r"(df\.global|\bd|\bs|\be|\bv|st|fort)\.[\w.]+\s*=[^=]", code), "writes to the game"
    assert "saveSiteData" not in code and "run_command" not in code and ":insert" not in code
    names = json.loads((ROOT / "tests" / "fixtures" / "df-names.json").read_text(encoding="utf-8"))["types"]
    for f in set(re.findall(r"\bd\.(\w+)", code)) - {"flags"}:
        assert f in names["difficultyst"]["f"], f
    assert "sieges" in names["difficulty_enemy_flag"]["v"] and "BABYSNATCHER" in names["entity_raw_flags"]["v"]
    import planner  # noqa: F401  (loads the features)
    import digest
    assert digest.SECTION_DEFAULTS.get("siege_odds") == {}
    feat = (ROOT / "lua" / "ai-feat-siege.lua").read_text(encoding="utf-8")
    assert "reqscript('ai-siege-odds').report()" in feat and "reqscript('ai-siege-odds').forget()" in feat


if __name__ == "__main__":
    finish()
