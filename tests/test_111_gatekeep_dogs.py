"""(0.111 5.6) Plain dogs inside the main gate where no war dog is; what the traps killed, by gate.

    python3 tests/test_111_gatekeep_dogs.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402
import atlas  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_defence_audit import gate_kills  # noqa: E402
from planner_gates_lockdown import _gate_dogs_rule  # noqa: E402

CFG = dict(PLANNER_CONFIG)


def ask(cfg=CFG, reach=0, **gate):
    s = {"others_on_map": {"threats_that_can_reach_dwarves": reach}, "society": {"animals": {"gate": gate}},
         "entrances": {"entrances": [{"id": 1, "kind": "surface", "x": 10, "y": 10, "z": 50}]}}
    out: list = []
    _gate_dogs_rule(s, Memory(), cfg, out)
    return [p.action for p in out]


@test("plain dogs are asked for while no war dog is free and fewer than two are posted; never with an enemy about, nor switched off")
def _():
    assert ask(free=0, posted=0, plain=5) == [{"type": "gate_dogs", "x": 10, "y": 10, "z": 50, "max": 2, "plain": True}]
    assert ask(free=0, posted=1, plain=5)[0]["max"] == 1
    assert not ask(free=0, posted=2, plain=5) and not ask(free=0, posted=0, plain=0) and not ask(free=0, posted=0)
    assert not ask(reach=1, free=0, posted=0, plain=5)
    assert not ask(dict(CFG, gate_plain_dogs_on=False), free=0, posted=0, plain=5)
    assert "plain" not in ask(free=3, posted=0, plain=5)[0], "a war dog goes first"


FAKE = r"""
local src = ...
local W = {units = {}, all = {}, made = {}}
local function vec(t)
    t = t or {}
    return setmetatable({}, {__len = function() return #t end, __index = function(_, k)
        if k == 'erase' then return function(_, i) table.remove(t, i + 1) end end
        if k == 'insert' then return function(_, _, x) table.insert(t, x) end end
        if k == 'raw' then return t end
        if type(k) == 'number' then return t[k + 1] end end})
end
W.vec = vec
local env = setmetatable({}, {__index = _G})
env.qerror = error
env.ipairs = function(v) if type(v) == 'table' and getmetatable(v) and getmetatable(v).__len then
    local i = -1; return function() i = i + 1; if i < #v then return i, v[i] end end end return ipairs(v) end
env.require = function() return {insert_sorted = function(v, x) v:insert('#', x) end} end
env.SOCIETY_PART_LOCALS = {report_citizens = function() return {} end, report_units = function() return W.units end, utils = env.require()}
env.visiting_animal = function() return false end
env.df = {global = {world = {buildings = {all = W.all}}, plotinfo = {}}, building_type = {Civzone = 'Civzone'}, civzone_type = {Pen = 'Pen'},
    profession = {[0] = 'NONE', [9] = 'TRAINED_WAR'}, general_ref_type = {BUILDING_CIVZONE_ASSIGNED = 'CZA'},
    general_ref_building_civzone_assignedst = {new = function() local r = {}; r.getType = function() return 'CZA' end; r.delete = function() r.gone = true end return r end},
    unit = {find = function(id) for _, u in ipairs(W.units) do if u.id == id then return u end end end},
    creature_raw = {find = function(r) return {caste = {[0] = {flags = {TRAINABLE_WAR = r ~= 2}, misc = {grazer = r == 3 and 100 or 0}}}} end}}
env.dfhack = {units = {isAlive = function(u) return not u.dead end, isTame = function() return true end, isOwnCiv = function() return true end,
    isAdult = function(u) return not u.pup end, isCitizen = function() return false end, isPet = function(u) return u.pet == true end,
    getGeneralRef = function(u) return u.general_refs[0] end}}
env.reqscript = function() return {gate_dog_pen = function(p, dry) if not dry then table.insert(W.all, W.zone(41, p.name, {})) end return {ok = true} end} end
function W.zone(id, name, ids) return {id = id, name = name, type = 'Pen', assigned_units = vec(ids), getType = function() return 'Civzone' end} end
function W.animal(id, o)
    local u = {id = id, race = o.race or 1, caste = 0, profession = o.war and 9 or 0, relationship_ids = {PetOwner = -1}, flags1 = {}, pup = o.pup, pet = o.pet, general_refs = vec()}
    if o.zone then local r = env.df.general_ref_building_civzone_assignedst.new(); r.building_id = o.zone; u.general_refs:insert('#', r) end
    table.insert(W.units, u)
    return u
end
assert(load(src, 'animals', 't', env))()
W.env = env
return W
"""


def world():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    W = lua.execute(FAKE, (ROOT / "lua" / "ai-society-animals.lua").read_text(encoding="utf-8"))
    return lua, W, lua.table_from


@test("the game's side: grown dogs nobody owns, loose or on the AI's own pasture (then taken off it); no pup, pet, cat, grazer or one "
      "in another's pen; two posted, a dead one's place free again")
def _():
    lua, W, t = world()
    W.all[1] = W.zone(7, "AI pasture", t([11]))
    W.all[2] = W.zone(8, "Urist's kennel", t([12]))
    for i, kw in ((11, {"zone": 7}), (12, {"zone": 8}), (13, {"pup": True}), (14, {"pet": True}), (15, {"race": 2}), (16, {"race": 3}), (17, {})):
        W.animal(i, t(kw))
    e = W.env
    assert e.gate_dogs_report().plain == 2, dict(e.gate_dogs_report())
    r = e.gate_dogs(1, 1, 1, 2, True, True)
    assert r.ok and r.dry_run and len(list(W.all.values())) == 2, dict(r)
    r = e.gate_dogs(1, 1, 1, 2, False, True)
    assert r.ok and r.posted == 2, dict(r)
    pen = W.all[3]
    assert sorted(pen.assigned_units.raw.values()) == [11, 17]
    assert list(W.all[1].assigned_units.raw.values()) == [] and list(W.all[2].assigned_units.raw.values()) == [12]
    u = W.units[1]
    assert lua.eval("function(v) return #v end")(u.general_refs) == 1 and u.general_refs[0].building_id == 41
    assert e.gate_dogs_report().posted == 2 and e.gate_dogs_report().plain == 0
    u.dead = True
    assert e.gate_dogs_report().posted == 1
    assert e.gate_dogs(1, 1, 1, 2, False, True).rejected and e.gate_dogs(1, 1, 1, 2, False).rejected


def dies(i, cause, x, **kw):
    return {"kind": "death", "hostile": True, "own_civ": False, "name": f"Goblin {i}", "cause": cause, "x": x, "y": 10, "z": 50, "unit_id": i, **kw}


@test("a kill by a trap is its gate's: trap deaths, not a soldier's; one who bled with no killer named is told apart; far from a gate nobody's")
def _():
    m = Memory()
    s = {"date": {"year": 250, "tick": 1000}, "entrances": {"scanned": True, "entrances": [
        {"id": 1, "kind": "surface", "x": 10, "y": 10, "z": 50}, {"id": 2, "kind": "surface", "x": 100, "y": 10, "z": 50}]}}
    a = atlas._state(m)
    a["entrances"].update({"10,10,50": {}, "100,10,50": {}})
    atlas.note_events(s, m, [dies(1, "TRAP", 12), dies(2, "STRUCK_DOWN", 12, killer="Urist", killer_id=5), dies(3, "BLEED", 11), dies(4, "TRAP", 100),
                             dies(5, "TRAP", 55), dies(6, "BLEED", 11, killer="Urist", killer_id=5),
                             {**dies(7, "TRAP", 12), "own_civ": True, "hostile": False}])
    got = {r["spot"]: r for r in gate_kills(m)}
    assert (got["10,10,50"]["killed"], got["10,10,50"]["by_traps"], got["10,10,50"]["bled"]) == (4, 1, 1), got
    assert got["100,10,50"]["by_traps"] == 1


if __name__ == "__main__":
    finish()
