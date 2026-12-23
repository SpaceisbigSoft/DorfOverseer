"""(0.105.140, G6) What a forgotten beast brings, weighed again, and learned by its traits.

The investigation of 29 Nov (live probes of the creature raws):
- lua/ai-threat-facts.lua read the template target of interaction type 6 (every
  breath shares it: TRAILING_DUST_FLOW of INORGANIC:IRON): every web or gas
  breather also got a false "dust". The target is read only when the ability's
  own material_breath is NONE.
- New facts: main / edged / latching attacks, the venom's class (kill, disable,
  mild), the breath's class (breath_fx), the body's one material, not living,
  strength, historical kills (the row says facts_v 2).
- planner_matchup weighs a facts_v 2 row by strength, attacks, a latching venom,
  webs (more with a latching venom), a cloud by what it does, flight 1.2.
- fight_key's one factor for every forgotten beast: now kind x trait factors
  (planner_military_threats.learned_factor), each learning from its own fights,
  shrunk toward 1 with little data; a beast one dwarf killed (a death event,
  killer_kind citizen) is a "weaker" lesson too.

    python tests/test_r140_g6.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))

from harness import test, finish, need_lua  # noqa: E402
from lua_modules_util import module_src  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
import planner_military as PM  # noqa: E402
import planner_matchup as MU  # noqa: E402
from planner_military_threats import _fight_outcome, _note_fight  # noqa: E402
from planner_beast_factor import fight_traits, learned_factor, note_lone_kills  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

CFG = PLANNER_CONFIG


def lua_list(t):
    return [t[i] for i in range(1, len(t) + 1)] if t is not None else []


# --- the bridge --------------------------------------------------------------------

FAKE = r"""
local src = ...
local env = setmetatable({}, {__index = _G})
local function enum(names, first)
    local e = {}
    for i, n in ipairs(names) do e[n] = i - 1 + (first or 0); e[i - 1 + (first or 0)] = n end
    return e
end
local function ce(name) return {getType = function(self) return env.df.creature_interaction_effect_type[name] end} end
local function syn(...) local l = {} for _, n in ipairs({...}) do l[#l + 1] = ce(n) end
                        return {syndrome = {syndrome = {{ce = l}}}, flags = {}, strength = {yield = {[1] = 20000}}} end
local mats = {
    ['0:9'] = {inorganic = {id = 'IRON'}, material = {flags = {IS_METAL = true}, syndrome = {syndrome = {}},
                                                       strength = {yield = {[1] = 310000}}}},
    ['6:1'] = {material = syn('IMPAIR_FUNCTION', 'PAIN')},     -- a venom that kills
    ['6:2'] = {material = syn('PARALYSIS')},                   -- one that lays out
    ['6:3'] = {material = syn('PAIN', 'SWELLING')},            -- one that hurts
    ['19:1'] = {material = {flags = {}, strength = {yield = {[1] = 20000}}}, token = 'CREATURE:X:SKIN'},
    ['30:0'] = {material = {flags = {}, strength = {yield = {[1] = 20000}}}, token = 'WATER'},
}
for _, m in pairs(mats) do m.getToken = function(self) return self.token or 'MAT' end end
local interactions = {
    -- interaction type 6: every breath's, its template target a trailing dust of iron
    [6] = {targets = {{breath_attack_type = 0, mat_type = 0, mat_index = 9}}, effects = {}},
}
local function cdi(breath, type_id, s0, s1)
    return {type = 1, interaction = {material_breath = breath, type_id = type_id or -1,
                                     material_str0 = s0 or '', material_str1 = s1 or '', material_str2 = ''}}
end
local function att(name, fl, mt, mi)
    return {name = name, flags = fl or {}, skill = -1, specialattack_type = mt and {0} or {},
            specialattack_mat_type = mt and {mt} or {}, specialattack_mat_index = mi and {mi} or {}}
end
env.RACES = {
    -- B's Crawledace: a web spray (type 6), a latching bite that impairs, two edged horns
    [1] = {tissue = {{id = 'CHITIN', mat_type = 19, mat_index = 1}, {id = 'HAIR', mat_type = 6, mat_index = 3}},
           material = {},
           caste = {[0] = {body_info = {interactions = {cdi(8, 6)},
                                        attacks = {att('BITE', {main = true, latch = true}, 6, 1),
                                                   att('GORE', {main = true, edge = true}),
                                                   att('GORE', {main = true, edge = true}),
                                                   att('KICK', {})}},
                           flags = {THICKWEB = true}}}},
    -- F's Deathlobster: an undirected vapour (type 6) whose material lays dwarves out
    [2] = {tissue = {{id = 'SKIN', mat_type = 19, mat_index = 1}, {id = 'HAIR', mat_type = 6, mat_index = 3}},
           material = {{id = 'VAPOR', syndrome = {syndrome = {{ce = {ce('UNCONSCIOUSNESS'), ce('PAIN')}}}}}},
           caste = {[0] = {body_info = {interactions = {cdi(6, 6, 'LOCAL_CREATURE_MAT', 'VAPOR')},
                                        attacks = {att('PUNCH', {main = true, edge = true}),
                                                   att('BITE', {main = true}, 6, 2)}},
                           flags = {}}}},
    -- a true dust breather: material_breath NONE, the interaction's own target
    [3] = {tissue = {}, material = {},
           caste = {[0] = {body_info = {interactions = {cdi(-1, 6)}, attacks = {att('STING', {}, 6, 3)}},
                           flags = {NOT_LIVING = true}}}},
    -- a beast of water (one material for every tissue)
    [4] = {tissue = {{id = 'A', mat_type = 30, mat_index = 0}, {id = 'B', mat_type = 30, mat_index = 0}},
           material = {}, caste = {[0] = {body_info = {interactions = {}, attacks = {}}, flags = {}}}},
}
env.df = {
    breath_attack_type = enum({'NONE', 'TRAILING_DUST_FLOW', 'TRAILING_VAPOR_FLOW', 'TRAILING_GAS_FLOW', 'SOLID_GLOB',
                               'LIQUID_GLOB', 'UNDIRECTED_GAS', 'UNDIRECTED_VAPOR', 'UNDIRECTED_DUST', 'WEB_SPRAY',
                               'DRAGONFIRE', 'FIREJET', 'FIREBALL'}, -1),
    specialattack_type = enum({'INJECT_EXTRACT', 'SUCK_BLOOD', 'INTERACTION'}),
    interaction_effect_type = enum({'ANIMATE', 'ADD_SYNDROME'}),
    creature_interaction_effect_type = enum({'PAIN', 'NECROSIS', 'PARALYSIS', 'REGROW_PARTS', 'IMPAIR_FUNCTION',
                                             'UNCONSCIOUSNESS', 'SWELLING'}),
    job_skill = enum({'BITE'}),
    strain_type = {SHEAR = 1},
    interaction = {find = function(id) return interactions[id] end},
    creature_raw = {find = function(id) return env.RACES[id] end},
    syndrome = {find = function(id) return nil end},
    historical_figure = {find = function(id) if id == 77 then
        return {info = {kills = {events = {1, 2, 3, 4}, killed_count = {15, 5}}}} end end},
    global = {world = {cur_savegame = {save_dir = 'region1'}}},
}
env.dfhack = {matinfo = {decode = function(t, i) return mats[tostring(t) .. ':' .. tostring(i)] end,
                         find = function() return nil end},
              units = {}}       -- no computeMovementSpeed (it fails in the game): no speed
assert(load(src, 'ai-threat-facts', 't', env))()
return env
"""


def facts_env():
    lua = LuaRuntime(unpack_returned_tuples=True)
    env = lua.execute(FAKE, module_src("ai-threat-facts.lua"))
    return lua, env


def unit(lua, race, **kw):
    u = {"race": race, "caste": 0, "hist_figure_id": -1,
         "body": {"wounds": lua.table(), "blood_max": 100, "blood_count": 100,
                  "physical_attrs": {"STRENGTH": {"value": 1000}}}}
    u.update(kw)
    return lua.table_from(u, recursive=True)


@test("bridge: a web sprayer and a vapour breather (interaction type 6) get no false dust; a true dust breather does")
def _():
    need_lua()
    lua, env = facts_env()
    b = env.add_facts(lua.table(), unit(lua, 1))
    assert lua_list(b["breath"]) == ["web"] and b["webs"], lua_list(b["breath"])
    f = env.add_facts(lua.table(), unit(lua, 2))
    assert "dust" not in lua_list(f["breath"]) and "poison_gas" in lua_list(f["breath"]), lua_list(f["breath"])
    assert f["breath_fx"] == "disable", f["breath_fx"]
    d = env.add_facts(lua.table(), unit(lua, 3))
    assert lua_list(d["breath"]) == ["dust"], lua_list(d["breath"])
    assert d["not_living"] is True


@test("bridge: attacks counted (main, edged, latching) and the venom's class: kill / disable / mild")
def _():
    need_lua()
    lua, env = facts_env()
    b = env.add_facts(lua.table(), unit(lua, 1))
    a = b["attacks"]
    assert (a["count"], a["main"], a["edge"], a["latch"]) == (4, 3, 2, 1), (a["count"], a["main"], a["edge"])
    assert a["venom"] == "kill" and a["venom_latch"] is True and a["deadly"]
    f = env.add_facts(lua.table(), unit(lua, 2))
    assert f["attacks"]["venom"] == "disable" and f["attacks"]["venom_latch"] is None
    d = env.add_facts(lua.table(), unit(lua, 3))
    assert d["attacks"]["venom"] == "mild" and not d["attacks"]["deadly"]
    assert env.effect_class(lua.table_from(["PAIN", "BLEEDING"])) == "kill"
    assert env.effect_class(lua.table_from(["UNCONSCIOUSNESS"])) == "disable"
    assert env.effect_class(lua.table_from(["SWELLING"])) == "mild"
    assert env.effect_class(lua.table()) is None


@test("bridge: strength, historical kills, the body's one material; no speed when the game can't say; facts_v 2")
def _():
    need_lua()
    lua, env = facts_env()
    b = env.add_facts(lua.table(), unit(lua, 1, hist_figure_id=77, body={
        "wounds": lua.table(), "blood_max": 100, "blood_count": 100, "physical_attrs": {"STRENGTH": {"value": 1162}}}))
    assert b["strength"] == 1162 and b["kills"] == 24 and b["speed"] is None, (b["strength"], b["kills"])
    assert b["facts"] == 1 and b["facts_v"] == 2 and b["body_mat"] is None
    w = env.add_facts(lua.table(), unit(lua, 4))
    assert w["body_mat"] == "WATER", w["body_mat"]


@test("bridge: the arrival and death events carry the beast's kinds and facts; both files compile, under 60 KB")
def _():
    src = (ROOT / "lua" / "ai-bridge-report-world.lua").read_text()
    assert "pcall(beast_facts, ev, id)" in src and src.count("pcall(beast_facts, ev, id)") == 2
    assert "TF.add_facts, ev, u" in src
    need_lua()
    lua = LuaRuntime(unpack_returned_tuples=True)
    for f in ("ai-threat-facts.lua", "ai-bridge-report-world.lua"):
        text = (ROOT / "lua" / f).read_text()
        assert len(text.encode()) < 60 * 1024, f
        lua.execute("local s = ...; assert(load(s, 'x', 't', {}))", text)


# --- the matchup: the live cases ---------------------------------------------------

def beast(**kw):
    t = {"id": 7001, "name": "beast", "great_danger": True, "kinds": ["ForgottenBeast"], "facts": 1, "facts_v": 2,
         "abilities": 1}
    t.update(kw)
    return t


def sq(power):
    return [{"id": 1, "members": 10, "power": {"power": power, "melee_power": power, "ranged_power": 0}}]


TOUGH = {"no_pain": True, "no_exert": True, "no_stun": True}
CRAWLEDACE = beast(size=1140000, strength=1162, webs=True, breath=["web"], armor=2, armor_kind="chitin", kills=24,
                   syndrome_attack=True, attacks={"count": 11, "main": 3, "edge": 2, "latch": 1, "venom": "kill",
                                                  "venom_latch": True, "deadly": True, "syndrome": True}, **TOUGH)
DEATHLOBSTER = beast(size=1120000, strength=1316, breath=["poison_gas", "deadly"], breath_fx="disable", kills=3,
                     attacks={"count": 9, "main": 5, "edge": 4, "latch": 1}, no_pain=True, no_exert=True)
BEASTCUT = beast(size=840000, strength=773, webs=True, breath=["web"], armor=1, syndrome_attack=True,
                 attacks={"count": 4, "main": 1, "edge": 1, "latch": 1, "venom": "disable", "venom_latch": True,
                          "deadly": True, "syndrome": True}, **TOUGH)
BAITINSECTS = beast(size=1470000, strength=1743, webs=True, breath=["web"], armor=2, armor_kind="chitin",
                    attacks={"count": 10, "main": 4, "edge": 2, "latch": 0}, **TOUGH)


def raw_ratio(t, power):
    j = MU.judge([t], sq(power))
    return j["total"] / j["need"]


@test("live B: Crawledace 390 against its new need is 0.68 (was 2.6x at factor 0.45): below the inside floor 0.8")
def _():
    r = raw_ratio(CRAWLEDACE, 390)
    assert abs(r - 0.68) < 0.03, r
    old = dict(CRAWLEDACE)
    del old["facts_v"]
    assert raw_ratio(old, 390) > r * 1.8          # the old breath-led weights rated it half as strong
    assert r < MU.inside_floor(CFG)
    m = Memory()
    m.fight_factor = {"ForgottenBeast": 0.45}     # the old lesson from weaker beasts no longer lowers it
    go, words = MU.fight_or_hide({}, m, CFG, [CRAWLEDACE], sq(390), inside=True)
    assert not go, words
    _, why = MU.facts_mult(CRAWLEDACE)
    assert any("holds on" in w for w in why) and any("killed 24" in w for w in why), why


@test("live F: Deathlobster's vapour that only lays dwarves out weighs 2 (was 6): its need falls, still short of even")
def _():
    old = dict(DEATHLOBSTER)
    del old["facts_v"]
    new_r, old_r = raw_ratio(DEATHLOBSTER, 100), raw_ratio(old, 100)
    assert old_r < new_r < 1.0, (old_r, new_r)
    assert 0.55 < new_r < 0.75, new_r
    _, why = MU.facts_mult(DEATHLOBSTER)
    assert any("lays dwarves out (x2)" in w for w in why), why


@test("live C: Beastcut (paralysing latch bite, webs, weak) about even with C's squads (1.01; 208 against ~200)")
def _():
    r = raw_ratio(BEASTCUT, 208)
    assert 0.9 < r < 1.15, r


@test("live F: Baitinsects (webs, chitin, strength 1743: 29 soldiers died) well short of even (0.56)")
def _():
    need = MU.judge([BAITINSECTS], sq(100))["need"]
    assert 200 < need < 250, need
    assert raw_ratio(BAITINSECTS, 0.56 * need) < 0.8


@test("live A/E: a plain beast (no venom, webs or breath; a dwarf's strength) stays near its old need")
def _():
    plain = beast(size=1000000, strength=1000, attacks={"count": 4, "main": 2, "edge": 1, "latch": 0}, no_pain=True)
    old = dict(plain)
    del old["facts_v"]
    n_new, n_old = (PM.threat_power(plain), PM.threat_power(old))
    assert 0.8 < n_new / n_old < 1.5, (n_new, n_old)


@test("matchup: a row from an older bridge (facts 1, no facts_v) is weighed as before; the weights are named")
def _():
    t = dict(DEATHLOBSTER)
    del t["facts_v"]
    m, why = MU.facts_mult(t)
    assert any("(x6)" in w for w in why), why
    for k in ("STR_REF", "MAIN_STEP", "EDGE_STEP", "VENOM_LATCHED", "WEBS_V2", "WEBS_VENOM", "CLOUD_V2", "FLIER_V2"):
        assert hasattr(MU, k), k
    assert MU.CLOUD_V2["disable"] == 2.0 and MU.VENOM_LATCHED == {"kill": 2.5, "disable": 2.0, "mild": 1.3}
    flier = beast(size=1000000, flier=True)
    assert abs(MU.facts_mult(flier)[0] - 1.2 * MU.OTHER_ABILITY) < 1e-9


# --- the learned factor by traits --------------------------------------------------

@test("fight_traits: venom class, webs, breath class, flier, armour 2+, strength band; none without facts")
def _():
    assert fight_traits(CRAWLEDACE) == ["venom:kill", "webs", "armor", "str:mid"]
    assert fight_traits(DEATHLOBSTER) == ["breath:disable", "str:mid"]
    assert fight_traits(BAITINSECTS)[-1] == "str:high"
    assert fight_traits({"kinds": ["Titan"]}) == []
    assert PM.fight_key(CRAWLEDACE) == "ForgottenBeast"        # the kind, as before (other rules read it)


def quiet_state():
    return {"military": {"soldiers": 20, "squads": []}, "others_on_map": {"threats": [], "threats_that_can_reach_dwarves": 0},
            "date": {"year": 5, "tick": 1000}}


@test("learning: a lost fight with a web spinner teaches webs (and only webs), shrunk toward 1 with one fight")
def _():
    m = Memory()
    webber = beast(size=1000000, webs=True, breath=["web"])
    venomous = beast(size=1000000, attacks={"count": 2, "venom": "kill", "venom_latch": True})
    _note_fight(quiet_state(), m, [webber])
    m.fight["soldiers"] = 30                        # 30 went, 20 left: a third lost
    _fight_outcome(quiet_state(), m, CFG)
    ff = m.fight_factor
    assert ff.get("ForgottenBeast|webs") == 1.5 and ff.get("ForgottenBeast|webs#n") == 1, ff
    assert "ForgottenBeast" not in ff and not any("venom" in k for k in ff), ff
    one = learned_factor(ff, webber)
    assert abs(one - (1 + 0.5 / 3)) < 1e-3, one       # one fight: a third of its lesson
    assert learned_factor(ff, venomous) == 1.0          # the venomous beast learned nothing from it
    for _i in range(5):                                 # more fights: more of the lesson kept
        _note_fight(quiet_state(), m, [webber])
        m.fight["soldiers"] = 30
        _fight_outcome(quiet_state(), m, CFG)
    assert learned_factor(m.fight_factor, webber) > 2.0, m.fight_factor


@test("learning: a fight with a beast of no traits teaches its kind; an old kind lesson carries only 'stronger'")
def _():
    m = Memory()
    plain = {"id": 1, "kinds": ["ForgottenBeast"], "great_danger": True, "size": 1000000}
    _note_fight(quiet_state(), m, [plain])
    _fight_outcome(quiet_state(), m, CFG)               # (0.106) no squad seen on it: nothing learned
    assert not m.fight_factor, m.fight_factor
    _note_fight(quiet_state(), m, [plain])
    m.fight["sq"] = {"1": [10, 0, 10]}
    s = quiet_state()
    s["military"] = dict(s.get("military") or {}, squads=[{"id": 1, "members": 10}])
    _fight_outcome(s, m, CFG)                           # a squad fought it, nobody lost: weaker
    assert m.fight_factor == {"ForgottenBeast": 0.9}, m.fight_factor     # as before
    assert learned_factor(m.fight_factor, plain) == 0.9
    assert learned_factor(m.fight_factor, CRAWLEDACE) == 1.0             # not carried to a beast with traits
    assert learned_factor({"ForgottenBeast": 0.45}, CRAWLEDACE) == 1.0
    assert learned_factor({"ForgottenBeast": 0.45}, plain) == 0.45
    assert learned_factor({"ForgottenBeast": 3.0}, CRAWLEDACE) == 3.0
    # an old fight record (no beasts in it): the kind as before
    m2 = Memory()
    m2.fight = {"tick": 1, "keys": ["Titan"], "soldiers": 20}
    _fight_outcome(quiet_state(), m2, CFG)
    assert m2.fight_factor == {"Titan": 0.9}, m2.fight_factor


def _lone_lessons():
    m = Memory()
    ev = dict(DEATHLOBSTER, kind="death", great=True, hostile=True, killer_kind="citizen",
              killer="Urist the militia captain", name='"Deathlobster"')
    words = note_lone_kills(quiet_state(), m, [ev, {"kind": "death", "great": True, "killer_kind": "great beast"}])
    ff = m.fight_factor
    assert ff.get("ForgottenBeast|breath:disable") == 0.9 and ff.get("ForgottenBeast|str:mid#n") == 1, ff
    assert len(words) == 1 and "weaker" in words[0]
    assert learned_factor(ff, DEATHLOBSTER) < 1.0
    # told again (a ghost laid to rest): no second lesson; a squad fight on: its outcome teaches
    note_lone_kills(quiet_state(), m, [dict(ev, again=True)])
    assert ff.get("ForgottenBeast|breath:disable#n") == 1
    m.fight = {"tick": 1, "keys": ["ForgottenBeast"], "soldiers": 20}
    assert note_lone_kills(quiet_state(), m, [ev]) == []


@test("learning: a beast killed by one citizen teaches nothing (0.106); with muster_lone_kill_teaches on, 'weaker' as before")
def _():
    ev0 = dict(DEATHLOBSTER, kind="death", great=True, hostile=True, killer_kind="citizen", killer="Urist")
    m0 = Memory()
    assert note_lone_kills(quiet_state(), m0, [ev0]) == [] and not m0.fight_factor, m0.fight_factor
    from planner_core import PLANNER_CONFIG
    PLANNER_CONFIG["muster_lone_kill_teaches"] = True
    try:
        _lone_lessons()
    finally:
        PLANNER_CONFIG["muster_lone_kill_teaches"] = False


@test("the military rule judges with learned_factor (kind x traits)")
def _():
    m = Memory()
    m.fight_factor = {"ForgottenBeast|webs": 4.0, "ForgottenBeast|webs#n": 8}
    webber = beast(size=1000000, webs=True, breath=["web"])
    info = {}
    MU.fight_or_hide({}, m, CFG, [webber], sq(1000), info=info, inside=True)
    need1 = info["need"]
    m.fight_factor = {}
    MU.fight_or_hide({}, m, CFG, [webber], sq(1000), info=info, inside=True)
    assert abs(need1 / info["need"] - (1 + 3 * 8 / 10)) < 1e-2, (need1, info["need"])


finish()
