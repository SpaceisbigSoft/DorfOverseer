"""(0.109.1, the owner's yes of 24 Dec) An unconscious patient in bed near death of thirst (B, 24 Dec: two dead
at 75000 with a GiveWater job each): the thirst timer set back through DFHack (lua/ai-patient-water.lua,
brain/planner_patient_water.py), never for a conscious dwarf, one out of bed, asleep, dead or not a citizen.

    python tests/test_1092_patient_water.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

from digest import normalize  # noqa: E402
from planner import Memory, PLANNER_CONFIG, plan  # noqa: E402
from planner_core import abs_tick  # noqa: E402
import planner_patient_water as PW  # noqa: E402
import planner_thirst as PT  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

FAKE = r'''
local src = ...
local W = {units = {}, beds = {}, site = {}, now = 1000000, broken = {}}
local env = setmetatable({}, {__index = _G})
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.df = {unit = {find = function(id) return W.units[id] end}, building_type = {[1] = 'Bed', [2] = 'Table'},
          job_type = {[1] = 'Rest', [2] = 'Sleep', [3] = 'StoreItemInStockpile'}}
local function check(n) if W.broken[n] then error(n .. ' broke') end end
env.dfhack = {df2utf = function(s) return s end,
  units = {isDead = function(u) check('dead') return u.dead == true end,
           isCitizen = function(u) check('citizen') return u.citizen ~= false end},
  buildings = {findAtTile = function(p) check('bed') local t = W.beds[p.x]
                                        return t and {getType = function() return t end} or nil end}}
env.reqscript = function() return {
  now_tick = function() return W.now end, name_of_conv = function(u, conv) return conv('Urist' .. u.id) end,
  site_get = function(k, d) return W.site[k] or d end, site_put = function(k, v) W.site[k] = v; W.puts = (W.puts or 0) + 1 end,
  citizens = function() local o = {} for _, u in pairs(W.units) do table.insert(o, u) end return o end} end
local f = assert(load(src, 'ai-patient-water', 't', env)); f()
function W.unit(id, thirst, hunger, o)
  local u = {id = id, pos = {x = id, y = 1, z = 1}, counters = {unconscious = o.awake and 0 or 50}, job = {current_job = nil},
             counters2 = {thirst_timer = thirst, hunger_timer = hunger}, military = {squad_id = o.squad or -1},
             dead = o.dead, citizen = o.citizen}
  if o.job ~= 0 then u.job.current_job = {job_type = o.job or 1} end
  if not o.floor then W.beds[id] = 1 end
  if o.no_ko then u.counters = nil end
  if o.stuck then u.counters2 = setmetatable({}, {__index = {thirst_timer = thirst, hunger_timer = hunger}, __newindex = function() end}) end
  W.units[id] = u
  return u
end
return env, W
'''


def py(v):
    if not hasattr(v, "items"):
        return v
    d = {k: py(x) for k, x in v.items()}
    return [d[k] for k in sorted(d)] if d and sorted(d) == list(range(1, len(d) + 1)) else d


def world():
    need_lua()
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, w = lua.execute(FAKE, (ROOT / "lua" / "ai-patient-water.lua").read_text(encoding="utf-8"))

    def unit(uid, thirst, hunger=0, **o):
        return w.unit(uid, thirst, hunger, lua.table_from(o))

    def water(*ids, dry=False):
        return py(env.water(lua.table_from({"units": lua.table_from(list(ids)), "dry_run": dry})))
    return env, w, unit, water


@test("lua: unconscious in bed at 50000: thirst 0, hunger under its bar left; a resting soldier too; 66000 hunger fed")
def _():
    _env, w, unit, water = world()
    a, b, c = unit(1, 50000, 60000), unit(2, 63000, squad=7), unit(3, 100, 66000)
    r = water(1, 2, 3)
    assert r["ok"] is True and r["watered"] == 2 and r["fed"] == 1, r
    assert "cheat" in r["how"]
    assert (a.counters2.thirst_timer, a.counters2.hunger_timer) == (0, 60000)
    assert b.counters2.thirst_timer == 0 and (c.counters2.thirst_timer, c.counters2.hunger_timer) == (100, 0)


def refused(word, *, why="", **o):
    _env, w, unit, water = world()
    if why:
        w.broken[why] = True
    u = unit(1, o.pop("thirst", 60000), 70000 if "thirst" not in o else 0, **o)
    r = water(1)
    assert r["ok"] is False and r["rejected"] is True and word in r["error"], (word, r)
    if u.counters2:
        assert u.counters2.thirst_timer != 0 and u.counters2.hunger_timer != 0, r
    assert w.puts is None, "a refusal wrote its record"


@test("lua: conscious at 60000, on the floor, asleep, dead, no citizen, a soldier not resting: never touched, and why")
def _():
    refused("conscious", awake=True)
    refused("not in a bed", floor=True)
    refused("asleep", job=2)
    refused("dead", dead=True)
    refused("no sane citizen", citizen=False)
    refused("not resting", squad=7, job=0)


@test("lua: a live reading that fails is a no")
def _():
    refused("alive or dead", why="dead")
    refused("citizen or not", why="citizen")
    refused("bed or not", why="bed")
    refused("conscious or not", no_ko=True)
    _env, _w, unit, water = world()
    u = unit(1, 60000)
    u.counters2 = None
    assert "thirst could not be read" in water(1)["error"]
    assert "no such unit" in water(99)["error"]


@test("lua: not due at 49999; not again within 600 ticks, again after; a dry run changes nothing; a write that did not take is an error")
def _():
    _env, w, unit, water = world()
    u = unit(1, 49999)
    assert "not due" in water(1)["error"]
    u.counters2.thirst_timer = 50000
    r = water(1, dry=True)
    assert r["ok"] is True and r["watered"] == 1 and u.counters2.thirst_timer == 50000 and w.puts is None, r
    assert water(1)["ok"] is True
    u.counters2.thirst_timer = 60000
    w.now += 599
    assert "half day" in water(1)["error"] and u.counters2.thirst_timer == 60000
    w.now += 1
    assert water(1)["ok"] is True and u.counters2.thirst_timer == 0
    unit(2, 60000, stuck=True)
    r = water(2)
    assert r["ok"] is False and "did not take" in r["error"], r


@test("lua: the section lists only the unconscious in bed from 25000 (or 50000 hunger), the nearest to death first")
def _():
    env, w, unit, water = world()
    unit(1, 30000), unit(2, 60000), unit(3, 70000, awake=True), unit(4, 70000, floor=True), unit(5, 24999), unit(6, 0, 51000)
    r = py(env.report())
    assert [x["id"] for x in r["list"]] == [2, 6, 1] and r["bar_thirst"] == 50000, r
    water(2)
    assert "tried" not in {k for x in py(env.report())["list"] for k in x}      # (2 is off the list; the rest untried)


# --- the brain ------------------------------------------------------------------------

def fort(*rows, thirst=None, errors=None):
    s = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
    s["patient_water"] = {"n": len(rows), "list": list(rows), "bar_thirst": 50000, "bar_hunger": 65000}
    if thirst:
        s["thirst"] = {"list": thirst, "thirsty": len(thirst)}
    if errors:
        s["_errors"] = errors
    return normalize(s)


def row(uid=7, thirst=50000, hunger=100, **kw):
    return {"id": uid, "name": f"Urist{uid}", "thirst": thirst, "hunger": hunger, **kw}


def ask(s, **cfg):
    props, notes = [], []
    PW.rule(s, dict(PLANNER_CONFIG, **cfg), props, notes)
    return [p.action for p in props], notes


@test("brain: at 50000 and at once at 60000+; not at 49999; said as a cheat with its switch; off: nothing")
def _():
    acts, notes = ask(fort(row(), row(8, 66000), row(9, 49999)))
    assert acts == [{"type": "patient_water", "units": [7, 8]}], acts
    assert "a cheat" in notes[0] and "DFHack" in notes[0] and "safety_patient_water_on" in notes[0], notes
    assert ask(fort(row(thirst=0, hunger=65000)))[0]
    for off in ("safety_patient_water_on", "safety_on"):
        assert ask(fort(row()), **{off: False}) == ([], []), off
    assert ask(fort(row(), errors={"patient_water": "x"}))[0] == []


@test("brain: no repeat within 600 ticks of the try, again after; the bar never under the bridge's")
def _():
    now = abs_tick(fort())
    assert ask(fort(row(tried=now - 599)))[0] == []
    assert ask(fort(row(tried=now - 600)))[0]
    assert ask(fort(row(thirst=40000)), patient_water_thirst=30000)[0] == []


@test("brain: the whole plan sends it, once; the thirst rule names it and calls no player; a failed try or the switch off: as before")
def _():
    t = {"id": 7, "name": "Urist7", "timer": 60000, "level": "dehydrated", "reason": "injured", "unconscious": True,
         "can_stand": False, "x": 1, "y": 1, "z": 1}

    def go(r, **cfg):
        was = dict(PLANNER_CONFIG)
        PLANNER_CONFIG.update(cfg)
        try:
            props, notes = plan(fort(r, thirst=[dict(t)]), Memory())
        finally:
            PLANNER_CONFIG.update(was)
        return props, [str(n) for n in notes]
    props, notes = go(row(thirst=60000))
    assert [p.action for p in props if p.action["type"] == "patient_water"] == [{"type": "patient_water", "units": [7]}], props
    assert not [p for p in props if p.action["type"] == "thirst_patient"]
    assert any("nobody can give them water" in n for n in notes) and not any("NEEDS YOU" in n and "Urist7" in n for n in notes), notes
    for r, cfg in ((row(thirst=60000, error="did not take"), {}), (row(thirst=60000), {"safety_patient_water_on": False})):
        props, _n = go(r, **cfg)
        assert [p for p in props if p.action["type"] == "thirst_patient"], (r, cfg)


@test("wiring: survival, an emergency, transient and critical, a cheat never the strategist's; in switches_off; the module on the bridge's list")
def _():
    import hold_classes as HC
    import planner_never as PN
    import planner_refusal_streak as RS
    import switches_off as SO
    from planner_core import EMERGENCY, LIMIT_EXEMPT, NO_COOLDOWN
    assert all("patient_water" in x for x in (EMERGENCY, LIMIT_EXEMPT, NO_COOLDOWN, PN.CHEAT_ACTIONS, RS.TRANSIENT_RULES,
                                             RS.TRANSIENT_ACTIONS, RS.CRITICAL_RULES))
    assert HC.rule_class("patient_water") == "survival"
    assert "'ai-patient-water'" in (ROOT / "lua" / "ai-bridge.lua").read_text(encoding="utf-8")
    try:
        assert "safety_patient_water_on" in SO.apply({"switches_off": ["safety_patient_water_on"]})[0]
        assert PLANNER_CONFIG["safety_patient_water_on"] is False
    finally:
        PLANNER_CONFIG["safety_patient_water_on"] = True
        SO.APPLIED.clear()


finish()
