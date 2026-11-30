"""(r138 G2) The cavern seal acts in time (lua/ai-threats-seal.lua seal_cavern
and its watcher, brain/planner_threats.py _cavern_beasts, brain/planner_cavern_seal.py).

Live cases, 28-29 Nov:
  D 08:23  the alarm cap hit, the tavern keeper below: the seal goes on with shut_out;
  A 09:13  the seal refused for a dwarf in Cavern1 while the beast was in Cavern2: sealed per layer;
  E 10:50  an unseen flier, a way down open: the seal tried at its arrival;
  F 07:11/07:22  one beast died while another was on the map: no reopen (and a quiet hold after the last).
Plus the far-side refusal (the alarm at once, asked again at once, shut_out after SEAL_WAIT_TICKS),
a flier or a destroyer (shut_out), and the Lua side: citizen_in_cavern per layer, shut_out, the watcher.

    python tests/test_r138_g2.py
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
from planner_core import Memory, abs_tick  # noqa: E402

CFG = dict(pt.PLANNER_CONFIG)
DAY = 1200
BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
C1 = {"name": "Cavern1", "discovered": True, "open": True, "z_top": 138, "z_bottom": 132,
      "open_at": {"x": 124, "y": 152, "z": 139}, "column": [{"z": 140, "shape": "STAIR_UPDOWN"}]}
C2 = {"name": "Cavern2", "discovered": True, "open": False, "z_top": 100, "z_bottom": 90}
BEAST = {"id": 50, "name": "Ozkak", "kind": "forgotten beast", "layer": "Cavern2"}
DOOR = {"x": 124, "y": 152, "z": 139, "kind": "way_down", "building": "Door", "lockable": True, "built": True}


def fort(dangers=(BEAST,), down=(), sealed=None, openings=(DOOR,), unseen=(), threats=()):
    s = copy.deepcopy(BASE)
    s["date"]["season"] = "spring"
    s["map"]["elevation_offset"] = -100
    s["others_on_map"] = {"threats": [dict(x) for x in threats], "threats_that_can_reach_dwarves": 0}
    s["threats"] = {"sealed": sealed if sealed is not None else {},
                    "openings": {"list": [dict(o) for o in openings], "n": len(openings)},
                    "cavern_citizens": {"n": len(down), "list": [dict(x) for x in down]}}
    s["deep"] = {"caverns": [dict(C1), dict(C2)], "dangers": [dict(x) for x in dangers],
                 "unseen": [dict(x) for x in unseen], "cursed": []}
    s["civ_alert"], s["civ_alert_ready"] = False, True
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


KEEPER = {"id": 3, "name": "Kib, tavern keeper", "x": 120, "y": 150, "z": 92}     # in Cavern2, with the beast
FISHER = {"id": 4, "name": "Zon, fisherdwarf", "x": 120, "y": 150, "z": 135}      # in Cavern1


# --- the brain -----------------------------------------------------------------------

@test("D 08:23: the alarm cap hit with the tavern keeper below the beast: sealed with shut_out, said")
def _():
    s = fort(down=[KEEPER])
    m = Memory(ai_alert_raised=True)
    m.cavern_alarm = {"since": abs_tick(s) - CFG["cavern_alarm_max_days"] * DAY}
    s["civ_alert"] = True
    props, notes, m = run(s, m)
    sl = seals(props)
    assert sl and sl[0].action.get("shut_out") is True, [(p.rule, p.action) for p in props]
    assert "let back in by their gate" in sl[0].reason, sl[0].reason
    assert any("can't wait on them" in n for n in notes), notes
    # before the cap: the alarm calls them up; the seal is asked per layer, not shut_out
    s = fort(down=[KEEPER])
    props, notes, m = run(s)
    sl = seals(props)
    assert alarm_on(props) and sl and not sl[0].action.get("shut_out"), [(p.rule, p.action) for p in props]
    assert sl[0].action["beast_zs"] == [[90, 100]] and sl[0].action["beast_ids"] == [50], sl[0].action


@test("A 09:13: a dwarf in Cavern1, the beast in Cavern2: the seal per layer now, no alarm; a layer unknown: the whole range")
def _():
    s = fort(down=[FISHER])
    props, notes, m = run(s)
    sl = seals(props)
    assert sl and sl[0].action["beast_zs"] == [[90, 100]] and not sl[0].action.get("shut_out"), sl
    assert sl[0].action["z1"] == 90 and sl[0].action["z2"] == 138, sl[0].action
    assert not alarm_on(props), props
    # (fb-round workers) called up by the seal's recall, waited on the far wait
    assert any("none where it is" in n and "calls them up" in n for n in notes), notes
    assert sl[0].action.get("recall") is True and sl[0].action.get("recall_ticks") == pcs.RECALL_TICKS_FAR, sl
    # the beast's layer can't be told (a forgotten beast in the fort's levels): no beast_zs (the bridge's whole range)
    s = fort(dangers=[dict(BEAST, layer="between_layers")], down=[FISHER])
    sl = seals(run(s)[0])
    assert sl and "beast_zs" not in sl[0].action and sl[0].action["beast_ids"] == [50], sl


@test("E 10:50: an unseen flier and a way down open: the seal tried at its arrival; sealed tight: a note only")
def _():
    flier = {"id": 60, "name": "Paddlecrevice", "kind": "forgotten beast", "layer": "Cavern2", "flier": True,
             "can_reach_dwarves": False}
    s = fort(dangers=[], unseen=[flier])
    props, notes, m = run(s)
    sl = seals(props)
    assert sl and sl[0].action.get("shut_out") is True and "Paddlecrevice" in sl[0].reason, \
        [(p.rule, p.action) for p in props]
    # every way sealed already: no seal asked, the note says they stay locked
    s = fort(dangers=[], unseen=[flier], sealed={pt.ALL_CAVERNS: {"days": 0}},
             openings=[dict(DOOR, locked=True, sealed=True)])
    props, notes, m = run(s)
    assert not seals(props) and not seals(props, True), props
    assert any("not yet seen" in n and "stay locked" in n for n in notes), notes
    # a walker that doesn't fly, can't walk to them: as before (nothing asked)
    s = fort(dangers=[], unseen=[dict(flier, flier=None)])
    assert not seals(run(s)[0])


@test("a beast that flies or breaks buildings: (fb-round) the dwarves below called up and waited on "
      "RECALL_TICKS_NEAR, the alarm raised; past it: shut_out")
def _():
    for row in ({"id": 50, "flier": True}, {"id": 50, "destroyer": True}):
        s = fort(down=[KEEPER], threats=[row])
        props, notes, m = run(s)
        sl = seals(props)
        assert sl and not sl[0].action.get("shut_out"), (row, [(p.rule, p.action) for p in props])
        assert sl[0].action.get("recall") is True and sl[0].action.get("recall_ticks") == pcs.RECALL_TICKS_NEAR, sl
        assert sl[0].action.get("recall_near") == pcs.RECALL_NEAR_TILES, sl
        assert alarm_on(props), props
        # the wait over: locked with shut_out (whoever is still below let back in later)
        m.cavern_seal["wait"] = abs_tick(s) - pcs.RECALL_TICKS_NEAR - 10
        props, notes, m = run(s, m)
        sl = seals(props)
        assert sl and sl[0].action.get("shut_out") is True and "called up and waited on" in sl[0].reason, sl


@test("a far-side refusal: asked again at once (no back-off), the alarm at once; past SEAL_WAIT_TICKS: shut_out")
def _():
    s = fort()                                   # the planner sees nobody down; the bridge found one
    now = abs_tick(s)
    m = Memory()
    key = 'seal_cavern:{"type": "seal_cavern"}'
    why = "Kib is down in all caverns: not sealed while a dwarf is on the far side"
    m.refusals = {key: {"n": 0, "until": now + 2 * DAY, "at": now - 50, "why": why}}
    props, notes, m = run(s, m)
    sl = seals(props)
    assert sl and not sl[0].action.get("shut_out"), [(p.rule, p.action) for p in props]
    assert key not in m.refusals and m.cavern_seal.get("wait") == now - 50, (m.refusals, m.cavern_seal)
    assert alarm_on(props), props
    # refused again, the wait begun 250 ticks ago: shut_out
    m.refusals = {key: {"n": 0, "until": now + 2 * DAY, "at": now - 10, "why": why}}
    m.cavern_seal["wait"] = now - pcs.SEAL_WAIT_TICKS - 50
    props, notes, m = run(s, m)
    sl = seals(props)
    assert sl and sl[0].action.get("shut_out") is True and "waited on" in sl[0].reason, sl
    # sealed: the wait forgotten
    s = fort(sealed={pt.ALL_CAVERNS: {"days": 0}}, openings=[dict(DOOR, locked=True, sealed=True)])
    run(s, m)
    assert "wait" not in m.cavern_seal, m.cavern_seal


@test("F 07:11/07:22: one beast dead, another still on the map (any layer, seen or not): the seal stays")
def _():
    sealed = {pt.ALL_CAVERNS: {"days": 2}}
    tight = [dict(DOOR, locked=True, sealed=True)]
    titan = {"id": 70, "name": "Ubbo", "kind": "titan", "layer": "surface"}
    for extra in ({"dangers": [titan]},
                  {"dangers": [], "threats": [{"id": 71, "name": "Nol", "kinds": ["ForgottenBeast"],
                                               "great_danger": True, "layer": "upper_levels"}]}):
        s = fort(sealed=sealed, openings=tight, **extra)
        s["others_on_map"]["hidden_great"] = []
        props, notes, m = run(s)
        assert not seals(props, True), (extra, [(p.rule, p.action) for p in props])
        assert any("still on the map" in n for n in notes), notes
    # a hidden great beast (others_on_map hidden_great) keeps it too
    s = fort(dangers=[], sealed=sealed, openings=tight)
    s["others_on_map"]["hidden_great"] = [{"id": 72, "name": "Urnut", "layer": "Cavern3", "flier": True}]
    props, notes, m = run(s)
    assert not seals(props, True) and any("Urnut" in n and "still on the map" in n for n in notes), notes
    # an underworld demon doesn't hold it for good
    s = fort(dangers=[{"id": 80, "name": "Specter", "kind": "demon", "layer": "Underworld"}], sealed=sealed,
             openings=tight)
    assert seals(run(s)[0], True)


@test("the quiet hold: the last great danger gone 100 ticks ago: still locked, said; after seal_quiet_ticks: opened")
def _():
    s = fort(dangers=[], sealed={pt.ALL_CAVERNS: {"days": 2}}, openings=[dict(DOOR, locked=True, sealed=True)])
    now = abs_tick(s)
    m = Memory()
    m.cavern_seal = {"seen": now - 100}
    props, notes, m = run(s, m)
    assert not seals(props, True) and any("quiet hold" in n for n in notes), notes
    m.cavern_seal = {"seen": now - pcs.SEAL_QUIET_TICKS - 1}
    props, notes, m = run(s, m)
    op = seals(props, True)
    assert op and op[0].action == {"type": "seal_cavern", "layer": pt.ALL_CAVERNS, "open": True}, props
    # a beast on the map books the tick it was last seen
    s = fort(sealed={pt.ALL_CAVERNS: {"days": 2}}, openings=[dict(DOOR, locked=True, sealed=True)])
    m = Memory()
    run(s, m)
    assert m.cavern_seal.get("seen") == abs_tick(s), m.cavern_seal


# --- the bridge ----------------------------------------------------------------------

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

GAME = r"""
local src = ...
local G = {saved = {}, citizens = {}, tiles = {}, units = {}, groups = {}, timers = {}, halted = false, mods = {}, tick = 0}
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
G.mods['ai-gates'] = {GATES = {entrances = {}}, lever_links = function() return {} end,
                      lever_targets = function() return {} end, pull_instant = function() return true end}
G.mods['ai-lure'] = {load_state = function() return {lures = {}} end}
G.tiles['5,5,21'] = {id = 30, jobs = {}, door_flags = {forbidden = false, closed = false},
    getType = function() return 'Door' end, getBuildStage = function() return 1 end, getMaxBuildStage = function() return 1 end}
assert(load(src, 'ai-threats', 't', e))()
return e
"""


def lua_rig():
    if LuaRuntime is None:
        skip("lupa not installed")
    L = LuaRuntime(unpack_returned_tuples=True)
    E = L.execute(GAME, module_src("ai-threats.lua"))
    return L, E


def place(L, E, rows):
    """units: citizens (in G.citizens and G.units) and beasts, each with its walk group."""
    E.G.citizens = L.table_from([])
    for i in range(len(E.G.units), 0, -1):
        E.G.units[i] = None
    ci = ui = 0
    for r in rows:
        u = L.table_from({"id": r["id"], "name": r["name"], "citizen": r.get("citizen", False),
                          "beast": r.get("beast", False),
                          "pos": L.table_from({"x": r["x"], "y": r["y"], "z": r["z"]}),
                          "flags1": L.table_from({}), "enemy": L.table_from({"caste_flags": L.table_from({"FLIER": r.get("flier", False)})})})
        E.G.groups[f"{r['x']},{r['y']},{r['z']}"] = r.get("group", 0)
        ui += 1
        E.G.units[ui] = u
        if r.get("citizen"):
            ci += 1
            E.G.citizens[ci] = u


def T(L, v):
    if isinstance(v, dict):
        return L.table_from({k: T(L, x) for k, x in v.items()})
    if isinstance(v, (list, tuple)):
        return L.table_from([T(L, x) for x in v])
    return v


DWARF1 = {"id": 1, "name": "Zon", "citizen": True, "x": 1, "y": 1, "z": 15, "group": 7}     # Cavern1 (z 12-18)
DWARF2 = {"id": 2, "name": "Kib", "citizen": True, "x": 2, "y": 2, "z": 5, "group": 9}      # Cavern2 (z 2-8)
FB = {"id": 50, "name": "Ozkak", "beast": True, "x": 3, "y": 3, "z": 4, "group": 9}          # in Cavern2
HOME = {"id": 9, "name": "Urist", "citizen": True, "x": 9, "y": 9, "z": 30, "group": 1}      # in the fort


@test("lua citizen_in_cavern: per layer (the beast's own layer, or its walk group), the whole range without one")
def _():
    L, E = lua_rig()
    place(L, E, [DWARF1, FB])
    far = T(L, {"zs": [[2, 8]], "groups": {9: True}})
    assert E.citizen_in_cavern(1, 20, None).name == "Zon"                  # as before: anyone in the range
    assert E.citizen_in_cavern(1, 20, far) is None                         # Zon is in Cavern1, the beast in Cavern2
    place(L, E, [DWARF2, FB])
    assert E.citizen_in_cavern(1, 20, far).name == "Kib"                   # in the beast's own layer
    place(L, E, [dict(DWARF1, group=9), FB])
    assert E.citizen_in_cavern(1, 20, far).name == "Zon"                   # Cavern1, but the beast can walk to them


@test("lua seal_cavern: A sealed per layer; refused in the beast's layer (the wait booked, the watcher on); shut_out seals, says who")
def _():
    L, E = lua_rig()
    door = E.G.tiles["5,5,21"]
    opts = T(L, {"beast_zs": [[2, 8]], "beast_ids": [50]})
    tiles = T(L, [{"x": 5, "y": 5, "z": 21}])
    place(L, E, [DWARF1, FB, HOME])
    r = E.seal_cavern("all caverns", tiles, False, False, 1, 20, False, opts)
    assert r.ok and r.locked == 1 and door.door_flags.forbidden, dict(r)
    E.seal_cavern("all caverns", T(L, []), True, False)                    # opened again: the plan cleared
    assert not door.door_flags.forbidden and E.load_state().seal_plan is None
    # without the layer: refused as before
    r = E.seal_cavern("all caverns", tiles, False, False, 1, 20, False, None)
    assert not r.ok and r.waiting and r.far_side and r.who == "Zon" and not door.door_flags.forbidden, dict(r)
    # in the beast's own layer: refused, the first refusal kept, the watcher started
    place(L, E, [DWARF2, FB, HOME])
    E.df["global"].cur_year_tick = 100
    r = E.seal_cavern("all caverns", tiles, False, False, 1, 20, False, opts)
    first = r.wait_since
    assert not r.ok and r.far_side and r.per_layer and first is not None, dict(r)
    assert E.SEAL_WATCH.on and E.load_state().seal_plan.layer == "all caverns"
    E.df["global"].cur_year_tick = 150
    r = E.seal_cavern("all caverns", tiles, False, False, 1, 20, False, opts)
    assert r.wait_since == first, dict(r)
    # shut_out: sealed with Kib below, said
    r = E.seal_cavern("all caverns", tiles, False, False, 1, 20, False, T(L, {"beast_zs": [[2, 8]], "shut_out": True}))
    assert r.ok and r.locked == 1 and r.shut_out and r.shut_out_who == "Kib" and door.door_flags.forbidden, dict(r)
    assert E.load_state().seal_wait is None
    # the bridge action passes shut_out and the layers on
    src = (ROOT / "lua" / "ai-bridge-actions-works.lua").read_text(encoding="utf-8")
    assert "shut_out = a.shut_out == true, beast_zs = zs, beast_ids = ids" in src


@test("lua watcher: seals between the planner's cycles once the dwarf is out; shut_out after SEAL_WAIT_TICKS; "
      "inert when halted, after a dry run, and once opened")
def _():
    L, E = lua_rig()
    door = E.G.tiles["5,5,21"]
    opts = T(L, {"beast_zs": [[2, 8]], "beast_ids": [50]})
    tiles = T(L, [{"x": 5, "y": 5, "z": 21}])
    place(L, E, [DWARF2, dict(FB, group=1), HOME])          # the beast can walk to the fort (group 1)
    r = E.seal_cavern("all caverns", tiles, False, False, 1, 20, False, opts)
    assert not r.ok and E.SEAL_WATCH.on
    # halted: nothing done
    E.G.halted = True
    assert E.seal_watch_beat().skipped == "halted" and not door.door_flags.forbidden
    E.G.halted = False
    # Kib still down, under the wait: refused again
    E.df["global"].cur_year_tick = E.df["global"].cur_year_tick + 50
    r = E.seal_watch_beat()
    assert not r.ok and r.far_side and not door.door_flags.forbidden, dict(r)
    # past SEAL_WAIT_TICKS: the watcher seals with shut_out
    E.df["global"].cur_year_tick = E.df["global"].cur_year_tick + int(E.SEAL_WAIT_TICKS)
    r = E.seal_watch_beat()
    assert r.ok and r.shut_out_who == "Kib" and door.door_flags.forbidden, dict(r)
    assert E.seal_watch_beat().skipped == "in place"
    # opened by the planner: the plan gone, the watcher off
    E.seal_cavern("all caverns", T(L, []), True, False)
    assert not E.SEAL_WATCH.on and E.seal_watch_beat().skipped == "no seal on record"
    # the dwarf comes up between cycles: the watcher seals at once
    r = E.seal_cavern("all caverns", tiles, False, False, 1, 20, False, opts)
    assert not r.ok and E.SEAL_WATCH.on
    place(L, E, [dict(DWARF2, z=30, group=1), dict(FB, group=1), HOME])
    r = E.seal_watch_beat()
    assert r.ok and r.locked == 1 and not r.shut_out and door.door_flags.forbidden, dict(r)
    # no danger that can walk to them or flies: nothing done
    E.seal_cavern("all caverns", T(L, []), True, False)
    place(L, E, [HOME, dict(FB, group=9)])
    E.seal_cavern("all caverns", tiles, False, True, 1, 20, False, opts)          # (0.105.139) a dry run: nothing
    assert E.SEAL_WATCH.stopped != "dry run"
    def plan():
        d = E.load_state()
        d.seal_plan = T(L, {"layer": "all caverns", "tiles": [{"x": 5, "y": 5, "z": 21}], "z1": 1, "z2": 20})
        E.G.saved["ai-overseer/threats"] = d
    plan()
    # (0.105.139) can't walk to them, no wings, nothing sealed: the plan is dropped
    r = E.seal_watch_beat()
    assert r.skipped == "no danger and nothing sealed" and E.load_state().seal_plan is None, (dict(r), E.load_state().sealed)
    plan()
    place(L, E, [HOME, dict(FB, group=9, flier=True)])
    r = E.seal_watch_beat()
    assert r.ok and door.door_flags.forbidden, dict(r)                           # a flier: sealed
    # the in-game timer: each beat sets the next while the watcher is on
    E.seal_watch_stop("test")
    n = len(E.G.timers)
    assert E.seal_watch_start() and len(E.G.timers) == n + 1
    E.G.timers[n + 1]()
    assert len(E.G.timers) == n + 2 and E.SEAL_WATCH.on and E.SEAL_WATCH.error is None, E.SEAL_WATCH.error



@test("(0.105.139, the verifier) a stale plan never seals against a danger that isn't its beast: a titan on the "
      "surface ten days on, Kib below, nothing locked; the plan dropped")
def _():
    L, E = lua_rig()
    door = E.G.tiles["5,5,21"]
    opts = T(L, {"beast_zs": [[2, 8]], "beast_ids": [50]})
    tiles = T(L, [{"x": 5, "y": 5, "z": 21}])
    place(L, E, [DWARF2, dict(FB, group=1), HOME])
    r = E.seal_cavern("all caverns", tiles, False, False, 1, 20, False, opts)    # refused: Kib below
    assert not r.ok and E.SEAL_WATCH.on
    # the beast dies; a titan (not in the plan, on the surface at z 40) comes, flying, later on
    titan = dict(FB, id=77, name="Titan", z=40, group=1, flier=True)
    place(L, E, [DWARF2, titan, HOME])
    E.df["global"].cur_year_tick = E.df["global"].cur_year_tick + 300
    r = E.seal_watch_beat()
    assert not door.door_flags.forbidden and r.skipped == "no danger and nothing sealed", dict(r)
    assert E.load_state().seal_plan is None and not E.SEAL_WATCH.on
    # a plan the planner never renewed for SEAL_PLAN_STALE: dropped even with its beast about
    place(L, E, [DWARF2, dict(FB, group=1), HOME])
    E.seal_cavern("all caverns", tiles, False, False, 1, 20, False, opts)
    E.df["global"].cur_year_tick = E.df["global"].cur_year_tick + int(E.SEAL_PLAN_STALE) + 10
    r = E.seal_watch_beat()
    assert r.skipped == "the seal plan is stale" and not door.door_flags.forbidden, dict(r)


if __name__ == "__main__":
    finish()
