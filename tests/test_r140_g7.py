"""(r140 G7) The cavern seal holds, or says it may not (lua/ai-threats-seal.lua
seal_cavern and its watcher, lua/ai-util-doors.lua's seal door guard,
brain/planner_threats.py _cavern_beasts' seal part, brain/planner_cavern_seal.py).

Live, B, 29 Nov 15:46-15:47: the forgotten beast Crawledace (a building
destroyer) came up B's one cavern way, door 609: seal_cavern returned
"locked: 1" at 15:46:23, 15:46:38 and 15:46:54 (each "1 open" again before),
then "every door and hatch on the way down is locked already"; 21 died, the
alarm only once it was inside. A, C, D read their deep seal door unlocked
too, D with the watcher on (the beast's walk group apart from the dwarves').

    python tests/test_r140_g7.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from lua_modules_util import module_src  # noqa: E402
from harness import test, finish, skip  # noqa: E402

import planner  # noqa: E402,F401
import planner_threats as pt  # noqa: E402
import planner_cavern_seal as pcs  # noqa: E402
from planner_core import Memory  # noqa: E402

CFG = dict(pt.PLANNER_CONFIG)
BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
C1 = {"name": "Cavern1", "discovered": True, "open": True, "z_top": 138, "z_bottom": 132,
      "open_at": {"x": 110, "y": 154, "z": 134}, "column": [{"z": 135, "shape": "STAIR_UPDOWN"}]}
C2 = {"name": "Cavern2", "discovered": True, "open": False, "z_top": 100, "z_bottom": 90}
CRAWL = {"id": 16686, "name": "Crawledace", "kind": "forgotten beast", "layer": "Cavern1"}
DOOR = {"x": 111, "y": 154, "z": 134, "kind": "way_down", "building": "Door", "lockable": True, "built": True}


def fort(dangers=(CRAWL,), sealed=None, openings=(DOOR,), threats=(), alert=False):
    s = copy.deepcopy(BASE)
    s["date"]["season"] = "spring"
    s["map"]["elevation_offset"] = -100
    s["others_on_map"] = {"threats": [dict(x) for x in threats], "threats_that_can_reach_dwarves": 0}
    s["threats"] = {"sealed": sealed if sealed is not None else {},
                    "openings": {"list": [dict(o) for o in openings], "n": len(openings)},
                    "cavern_citizens": {"n": 0, "list": []}}
    s["deep"] = {"caverns": [dict(C1), dict(C2)], "dangers": [dict(x) for x in dangers], "unseen": [], "cursed": []}
    s["civ_alert"], s["civ_alert_ready"] = alert, True
    return s


def run(s, m=None):
    m = m if m is not None else Memory()
    props, notes = [], []
    pt._cavern_beasts(s, CFG, m, s["threats"], pt.threat_rules_of(s), props, notes)
    return props, notes, m


def seals(props, opened=False):
    return [p for p in props if p.action.get("type") == "seal_cavern" and bool(p.action.get("open")) == opened]


def alarm_on(props):
    return [p for p in props if p.action == {"type": "civ_alert", "on": True}]


# --- the brain -----------------------------------------------------------------------

@test("B 15:46: a building destroyer near the cavern way: the alarm at once with the seal, the seal told (destroyer)")
def _():
    row = {"id": 16686, "name": "Crawledace", "destroyer": True, "distance_to_nearest_dwarf": 12, "layer": "Cavern1"}
    s = fort(threats=[row])
    props, notes, m = run(s)
    sl = seals(props)
    assert sl and sl[0].action.get("destroyer") == "Crawledace", [(p.rule, p.action) for p in props]
    assert "may not hold" in sl[0].reason, sl[0].reason
    assert alarm_on(props), [(p.rule, p.action) for p in props]
    assert not [p for p in props if p.action == {"type": "civ_alert", "on": False}]
    assert any("may not hold" in n for n in notes), notes
    # no distance read: its layer has the way down on record -> the alarm; another layer, no way -> none
    s = fort(threats=[{"id": 16686, "destroyer": True}])
    assert alarm_on(run(s)[0])
    s = fort(dangers=[dict(CRAWL, layer="Cavern2")], threats=[{"id": 16686, "destroyer": True}])
    props = run(s)[0]
    assert seals(props) and not alarm_on(props) and "destroyer" not in seals(props)[0].action, \
        [(p.rule, p.action) for p in props]
    # far from every dwarf: the seal as before, no alarm
    s = fort(threats=[dict(row, distance_to_nearest_dwarf=120)])
    props = run(s)[0]
    assert seals(props) and not alarm_on(props) and "destroyer" not in seals(props)[0].action
    # not a destroyer: as before
    s = fort(threats=[dict(row, destroyer=None)])
    props = run(s)[0]
    assert seals(props) and not alarm_on(props)


@test("sealed tight against a destroyer: the seal asked once more to record it (holds false), then only the alarm")
def _():
    row = {"id": 16686, "name": "Crawledace", "destroyer": True, "distance_to_nearest_dwarf": 12}
    tight = [dict(DOOR, locked=True, sealed=True)]
    s = fort(sealed={pt.ALL_CAVERNS: {"doors": 1, "days": 0}}, openings=tight, threats=[row])
    props, notes, m = run(s)
    sl = seals(props)
    assert sl and sl[0].action.get("destroyer") == "Crawledace" and alarm_on(props), [(p.rule, p.action) for p in props]
    s = fort(sealed={pt.ALL_CAVERNS: {"doors": 1, "days": 0, "holds": False, "destroyer": "Crawledace"}},
             openings=tight, threats=[row])
    assert pcs.seal_may_not_hold(s["threats"]) == "Crawledace"
    props, notes, m = run(s)
    assert not seals(props) and not seals(props, True) and alarm_on(props), [(p.rule, p.action) for p in props]
    # the alarm up already: kept (no alarm-off left in the proposals)
    s["civ_alert"] = True
    props, notes, m = run(s)
    assert not alarm_on(props) and not [p for p in props if p.action == {"type": "civ_alert", "on": False}]


# --- the bridge ----------------------------------------------------------------------

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

GAME = r"""
local src = ...
local G = {saved = {}, citizens = {}, tiles = {}, units = {}, groups = {}, timers = {}, halted = false, mods = {},
           pulls = {}, entrances = {}}
local e = setmetatable({G = G}, {__index = _G})
e.reqscript = function(n) return G.mods[n] end
e.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
e.SC_MAP_UNLOADED = 'unloaded'
e.df = {global = {cur_year = 1, cur_year_tick = 0, world = {units = {active = G.units}}},
        building = {find = function(id) for _, b in pairs(G.tiles) do if b.id == id then return b end end end},
        building_type = {Door = 'Door', Hatch = 'Hatch'},
        unit = {find = function(id) for _, u in ipairs(G.units) do if u.id == id then return u end end end}}
e.dfhack = {persistent = {getSiteData = function(k, d) return G.saved[k] or d end,
                          saveSiteData = function(k, v) G.saved[k] = v end},
            units = {getReadableName = function(u) return u.name end, getCitizens = function() return G.citizens end,
                     isActive = function() return true end, isDead = function() return false end,
                     isCitizen = function(u) return u.citizen == true end,
                     isForgottenBeast = function(u) return u.beast == true end,
                     isTitan = function() return false end, isMegabeast = function() return false end,
                     isDemon = function() return false end, isGreatDanger = function(u) return u.beast == true end},
            buildings = {findAtTile = function(p) return G.tiles[p.x .. ',' .. p.y .. ',' .. p.z] end},
            maps = {getTileFlags = function(x, y, z) return {feature_global = z <= 20} end,
                    getWalkableGroup = function(p) return G.groups[p.x .. ',' .. p.y .. ',' .. p.z] or 0 end},
            gui = {showAnnouncement = function() end},
            timeout = function(n, unit, fn) table.insert(G.timers, fn); return #G.timers end,
            timeout_active = function(id, ...) if select('#', ...) > 0 then G.timers[id] = false end
                                              return G.timers[id] or nil end,
            onStateChange = {}}
G.mods['ai-status'] = {is_halted = function() return G.halted end}
G.mods['ai-gates'] = {GATES = {entrances = G.entrances}, lever_links = function() return {} end,
                      lever_targets = function() return {} end,
                      bridge_hold = function() return false end,
                      pull_instant = function(l)
                          table.insert(G.pulls, l)
                          for _, b in pairs(G.tiles) do
                              if b.lever == l and b.gate_flags then b.gate_flags.raised = not b.gate_flags.raised end
                          end
                          return true end}
G.mods['ai-lure'] = {load_state = function() return {lures = {}} end}
local function door(id, sticky)
    local flags = {forbidden = false, closed = true}
    if sticky then   -- a door whose lock won't stay (the flag write lost)
        flags = setmetatable({}, {__index = function(_, k) if k == 'closed' then return true end return false end,
                                  __newindex = function() end})
    end
    return {id = id, jobs = {}, door_flags = flags, centerx = 111, centery = 154, z = 134,
            getType = function() return 'Door' end, getBuildStage = function() return 1 end,
            getMaxBuildStage = function() return 1 end}
end
G.door = door
G.tiles['111,154,134'] = door(609)
assert(load(src, 'ai-threats', 't', e))()
return e
"""


def lua_rig():
    if LuaRuntime is None:
        skip("lupa not installed")
    L = LuaRuntime(unpack_returned_tuples=True)
    E = L.execute(GAME, module_src("ai-threats.lua"))
    return L, E


def T(L, v):
    if isinstance(v, dict):
        return L.table_from({k: T(L, x) for k, x in v.items()})
    if isinstance(v, (list, tuple)):
        return L.table_from([T(L, x) for x in v])
    return v


def place(L, E, rows):
    for i in range(len(E.G.units), 0, -1):
        E.G.units[i] = None
    E.G.citizens = L.table_from([])
    ci = 0
    for i, r in enumerate(rows, 1):
        u = L.table_from({"id": r["id"], "name": r["name"], "citizen": r.get("citizen", False),
                          "beast": r.get("beast", False),
                          "pos": L.table_from({"x": r["x"], "y": r["y"], "z": r["z"]}),
                          "flags1": L.table_from({}),
                          "enemy": L.table_from({"caste_flags": L.table_from({"FLIER": False})})})
        E.G.groups[f"{r['x']},{r['y']},{r['z']}"] = r.get("group", 0)
        E.G.units[i] = u
        if r.get("citizen"):
            ci += 1
            E.G.citizens[ci] = u


HOME = {"id": 9, "name": "Urist", "citizen": True, "x": 120, "y": 154, "z": 155, "group": 1}
BEAST = {"id": 16686, "name": "Crawledace", "beast": True, "x": 105, "y": 154, "z": 134, "group": 44}
TILES = [{"x": 111, "y": 154, "z": 134}]


def seal(L, E, opts=None):
    o = {"beast_ids": [16686]}
    o.update(opts or {})
    return E.seal_cavern("all caverns", T(L, TILES), False, False, 130, 140, False, T(L, o))


@test("lua: a sealed door unlocked by another rule (the gate watcher, thirst, unstick): refused while sealed; the seal's own open unlocks")
def _():
    L, E = lua_rig()
    place(L, E, [HOME, BEAST])
    door = E.G.tiles["111,154,134"]
    r = seal(L, E)
    assert r.ok and r.locked == 1 and door.door_flags.forbidden, dict(r)
    U = E.reqscript("ai-util")
    for why in ("gate", "thirst", "unstick", "insane"):
        changed, ok = U.lock_door(door, False, why)
        assert not changed and not ok and door.door_flags.forbidden, why
    g = U.seal_door_guard()
    assert g.held == 1 and g.refused["gate"] == 1 and g.last.id == 609, dict(g)
    # opened by the seal: unlocked, the guard let go (another rule may lock/unlock it again)
    r = E.seal_cavern("all caverns", T(L, []), True, False)
    assert r.ok and r.unlocked == 1 and not door.door_flags.forbidden, dict(r)
    assert U.seal_door_guard().held == 0
    U.lock_door(door, True, "gate")
    changed, ok = U.lock_door(door, False, "gate")
    assert changed and ok and not door.door_flags.forbidden


@test("lua: B 15:46 the door found unlocked between calls (no rule asked: DF or the beast): the watcher locks it again "
      "within a beat, the beast's walk group apart; the seal says 'found open'")
def _():
    L, E = lua_rig()
    place(L, E, [HOME, BEAST])          # the beast in group 44, the dwarves in 1: "can't reach" once sealed
    door = E.G.tiles["111,154,134"]
    r = seal(L, E)
    assert r.ok and E.SEAL_WATCH.on and door.door_flags.forbidden
    door.door_flags.forbidden = False   # a bare flag write, as the live door read
    E.df["global"].cur_year_tick = 50
    r = E.seal_watch_beat()
    assert r.ok and r.locked == 1 and door.door_flags.forbidden, dict(r)
    assert r.open_or_lost[1].why == "found open" and "open or lost" in r.open_or_lost_text, dict(r)
    assert E.SEAL_WATCH.found_open == 1
    assert E.seal_watch_beat().skipped == "in place"
    # the planner's call finds it open again: said, not a bare "locked: 1"
    door.door_flags.forbidden = False
    r = seal(L, E)
    assert r.ok and r.locked == 1 and "x111 y154 z134 found open" in r.open_or_lost_text, dict(r)


@test("lua: the door gone or not locking after a lock: 'open or lost' in the result, never a silent 'locked already'")
def _():
    L, E = lua_rig()
    place(L, E, [HOME, BEAST])
    r = seal(L, E)
    assert r.ok
    # gone (broken by the beast): every other door locked -> said, not nothing_to_do
    E.G.tiles["111,154,134"] = None
    r = seal(L, E)
    assert not r.ok and r.nothing_to_do is None and r.open_or_lost[1].why == "lost", dict(r)
    assert "open or lost" in r.error and "locked already" not in r.error, r.error
    assert len(E.load_state().sealed["all caverns"].ids) == 0     # said once, off the record
    # a door whose lock won't stay: locked again once, then said
    E.G.tiles["111,154,134"] = E.G.door(610, True)
    r = seal(L, E)
    assert not r.ok and r.open_or_lost[1].why == "would not lock", dict(r)
    assert "would not lock" in r.error and not r.nothing_to_do, r.error
    # everything locked and on record: "locked already" as before
    E.G.tiles["111,154,134"] = E.G.door(611)
    assert seal(L, E).ok
    r = seal(L, E)
    assert not r.ok and r.nothing_to_do and r.error == "every door and hatch on the way down is locked already", dict(r)


@test("lua: a building destroyer: seal_holds false in the result and on record, the way's drawbridge raised; lowered on open")
def _():
    L, E = lua_rig()
    place(L, E, [HOME, BEAST])
    E.G.tiles["113,154,134"] = L.table_from({"id": 700, "lever": 118, "jobs": L.table_from([]),
                                             "gate_flags": L.table_from({"raised": False, "raising": False})})
    E.G.entrances[1] = T(L, {"id": 1, "kind": "cavern", "equipment": [{"id": 609, "kind": "door"}],
                             "outer": [{"id": 700, "kind": "bridge", "lever_id": 118}]})
    r = seal(L, E, {"destroyer": "Crawledace"})
    assert r.ok and r.seal_holds is False and r.destroyer == "Crawledace" and r.raised == 1, dict(r)
    assert "may not hold" in r.holds_note and r.locked == 2, dict(r)
    rec = E.load_state().sealed["all caverns"]
    assert rec.holds is False and rec.destroyer == "Crawledace" and rec.raised["700"] == 118
    assert E.G.tiles["113,154,134"].gate_flags.raised is True
    assert E.load_state().seal_plan.destroyer == "Crawledace"
    # the watcher repeats it with the destroyer: still said
    E.G.tiles["111,154,134"].door_flags.forbidden = False
    E.df["global"].cur_year_tick = 50
    r = E.seal_watch_beat()
    assert r.ok and r.seal_holds is False, dict(r)
    # opened: the bridge lowered again
    r = E.seal_cavern("all caverns", T(L, []), True, False)
    assert r.ok and E.G.tiles["113,154,134"].gate_flags.raised is False, dict(r)
    # no destroyer: no seal_holds word
    r = seal(L, E)
    assert r.ok and r.seal_holds is None and E.load_state().sealed["all caverns"].holds is None, dict(r)


@test("source: the bridge action passes destroyer; the threats report's sealed rows carry holds")
def _():
    src = (ROOT / "lua" / "ai-bridge-actions-works.lua").read_text(encoding="utf-8")
    assert "beast_ids = ids,\n" in src and "destroyer = (a.destroyer" in src
    sv = (ROOT / "lua" / "ai-threats-survey.lua").read_text(encoding="utf-8")
    assert "holds = s.holds, destroyer = s.destroyer" in sv


if __name__ == "__main__":
    finish()
