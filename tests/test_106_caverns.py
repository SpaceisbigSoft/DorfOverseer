"""(0.106 caverns) The ways into the caverns, 5 Dec run (forts C, D, E; fixtures/f106/caverns.json):
the wells' rescue stairs walled at the foot; no last tile into a cavern while another way is not shut or not
known; a planned plug shuts nothing; a refused way plan with its lever built given up and looked for elsewhere;
no hunt through a seal; no cages in the ways; DFHack's sizes a tenth of the raws'.

    python tests/test_106_caverns.py
"""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
import harness  # noqa: E402
from harness import test, finish, skip  # noqa: E402

from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal, abs_tick  # noqa: E402
import planner_cavern_way as CW  # noqa: E402
import planner_cavern_ways as W  # noqa: E402
import planner_killzone as KZ  # noqa: E402
import planner_wellsafe  # noqa: E402
from features.f_caverns import FEATURE  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

REAL = json.loads((ROOT / "tests" / "fixtures" / "f106" / "caverns.json").read_text(encoding="utf-8"))
CFG = dict(PLANNER_CONFIG, **FEATURE["config"])
OFF = dict(CFG, caverns_on=False)


def lua_src(name):
    return __import__("lua_modules_util").hub_src(name)   # (0.112) a hub's parts with it


def _quiet(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tests" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    real = harness.test
    harness.test = lambda *_a, **_k: (lambda fn: fn)
    try:
        spec.loader.exec_module(mod)
    finally:
        harness.test = real
    return mod


G1 = _quiet("test_g1_cavern_plug")


def ctx(memory=None, cfg=None):
    return SimpleNamespace(memory=memory or Memory(), cfg=cfg or CFG, traits={}, citizens=40, rules={}, now=0)


def run(s, cfg=None, memory=None):
    props, notes = [], []
    CW._cavern_way_rule(s, cfg or CFG, props, notes, memory or Memory())
    return props, notes


# --- the brain: the breach ---------------------------------------------------------------------------

BREACH = dict(G1.B_WAY, bridge_linked=True, bridge_id=30, guard="bridge")
SHUT = {"complete": True, "closed": True, "n_open": 0, "open": []}


@test("no last tile into the cavern without a whole survey that says every other way is shut: none, unfinished, "
      "one open, a cavern joined already: held and said; all shut: asked. Switched off: asked as before")
def _():
    asked = lambda p: any(x.action.get("type") == "cavern_way" and x.action.get("step") == "build" for x in p)   # noqa: E731
    for ways, word in ((None, "not surveyed yet"), ({"complete": False, "closed": False, "why": "still being"}, "still"),
                       ({"complete": True, "closed": False, "n_open": 1, "words": "1 way(s) ... a stair at x134"}, "x134"),
                       ({"closed": True}, "not whole")):
        s = G1.state(dict(BREACH, **({"ways": ways} if ways else {})))
        p, n = run(s)
        assert not asked(p) and any("last tile" in x and word in x for x in n), (ways, p, n)
        assert asked(run(s, OFF)[0]), ways
    assert asked(run(G1.state(dict(BREACH, ways=SHUT)))[0])
    # E's last report: Cavern1 joined to the fort by the wells' stairs (its way set back to 'breach')
    s = G1.state(dict(BREACH, ways=SHUT), deep=copy.deepcopy(REAL["E"]["deep"]))
    p, n = run(s)
    assert not asked(p) and any("Cavern1 is joined to the fort by another way" in x for x in n), (p, n)


@test("a plug only planned shuts nothing (the claim checked: the old rules opened the gate for silk while the "
      "drawbridge was being built): no job; an open gate shut; someone beyond: let back in")
def _():
    w = dict(G1.A_WAY, state="bridge_building", joined=[{"x": 1}], door_locked=None, gate="closed",
             plug=dict(G1.A_WAY["plug"], state="planned"))
    p, _n = run(G1.state(w), OFF)
    assert any(x.rule == "cavern_way_open" for x in p), p          # the old behaviour
    p, n = run(G1.state(w))
    assert not any(x.rule == "cavern_way_open" for x in p) and any("plug is not built yet" in x for x in n), (p, n)
    p, _n = run(G1.state(dict(w, gate="open", open_for="silk")))
    assert any(x.rule == "cavern_way_shut" for x in p), p
    for job in ("build", "plug"):
        p, _n = run(G1.state(dict(w, gate="open", open_for=job)))
        assert not any(x.rule == "cavern_way_shut" for x in p), (job, p)
    p, _n = run(G1.state(dict(w, beyond=1, beyond_first="Urist")))
    assert [x.action.get("why") for x in p if x.rule == "cavern_way_open"] == ["stranded"], p


# --- the brain: hunts, the recall, the traps, the sizes ----------------------------------------------

@test("no hunt opens a sealed way: the kill plan's next opening put off before planning; one proposed all the "
      "same leaves the list with its squads, the seal's own steps stay")
def _():
    s = G1.state(G1.C_WAY)
    m = Memory()
    m.beast_hunt = {"id": 77, "stage": "posting", "name": "Crawledace"}
    FEATURE["note_cycle"](s, m, CFG)
    assert m.beast_hunt["stage"] == "sealed" and m.beast_hunt["retry"] > abs_tick(s) + 20 * 1200, m.beast_hunt
    m2 = Memory()
    m2.beast_hunt = {"id": 77, "stage": "open"}
    props = [Proposal("beast_hunt", {"type": "seal_cavern", "layer": "all caverns", "open": True}, "x", 1),
             Proposal("beast_hunt", {"type": "squad_orders", "squad_id": 1, "kill": [77]}, "x", 0),
             Proposal("seal_cavern", {"type": "seal_cavern", "layer": "all caverns", "openings": True}, "x", 1)]
    notes = []
    kept = list(props)
    W.no_hunt_opening(s, ctx(m2, OFF), kept, notes)
    assert len(kept) == 3
    W.no_hunt_opening(s, ctx(m2), props, notes)
    assert [p.rule for p in props] == ["seal_cavern"] and m2.beast_hunt["stage"] == "sealed" and notes, props


@test("citizens beyond the open way with a danger at it: called up at once (the recall alone, nothing locked); "
      "none while the seal's own call is there, nobody is out or no danger is about")
def _():
    w = dict(G1.C_WAY, gate="open", open_for="silk", beyond=2, dangers=[{"id": 5, "name": "a cave crocodile", "d": 20}])
    s = G1.state(w, deep={"caverns": [{"name": "Cavern1", "z_top": 146, "z_bottom": 123}]})
    p, n = [], []
    W.way_recall(s, ctx(), p, n)
    assert len(p) == 1 and p[0].action["recall_only"] is True and (p[0].action["z1"], p[0].action["z2"]) == (123, 146), p
    W.way_recall(s, ctx(), p, n)
    assert len(p) == 1
    # a hunt's opening of the seal is no recall (the filter takes it off the list later)
    p = [Proposal("beast_hunt", {"type": "seal_cavern", "layer": "all caverns", "open": True}, "x", 1)]
    W.way_recall(s, ctx(), p, n)
    assert len(p) == 2 and p[1].action["recall_only"] is True, p
    for other in (dict(w, beyond=0), dict(w, dangers=[]), dict(w, gate="closed")):
        p = []
        W.way_recall(dict(s, cavern_way=other), ctx(), p, n)
        assert not p, other


@test("E's last state: no cage zone in the cavern way's tunnel is gone on with or begun, none in a way into the "
      "caverns; the surface gate still gets its cages; the traps rules pass the cavern entrances over")
def _():
    s = G1.state(REAL["E"]["cavern_way"], killzones=copy.deepcopy(REAL["E"]["killzones"]),
                 entrances=copy.deepcopy(REAL["E"]["entrances"]))
    s["killzones"].update(mechanics=2, free_mechanisms=20)
    rows = s["killzones"]["entrances"]
    assert any(e["kind"] == "cavern" and e["state"] == "building" and e["traps"]["planned"] == 5 for e in rows)
    own = [e for e in rows if W.own_way_entrance(s, e)]
    assert [(e["x"], e["y"]) for e in own] == [(97, 139)], own
    # its zone looked at as new, a surface one beside it
    way_row = dict(own[0], state="possible", trap_tiles=5, corridor=6, drawbridge={"possible": False, "why": "x"})
    gate = {"id": 9, "kind": "surface", "x": 60, "y": 60, "z": 170, "state": "possible", "trap_tiles": 5,
            "corridor": 6, "drawbridge": {"possible": False, "why": "x"}}
    s["killzones"]["entrances"] = [way_row, gate]
    m = Memory()
    m.atlas = {"entrances": {"97,139,137": {"threats": 9, "deaths": 3}, "60,60,170": {"threats": 9}}}

    def zones(cfg):
        p, n = [], []
        KZ._killzone_rule(s, m, cfg, p, n)
        return [(x.action["entrance_id"], x.action["traps"]) for x in p if x.action["type"] == "build_killzone"]
    assert [i for i, _t in zones(OFF)] == [3], zones(OFF)             # the old behaviour: cages in the way
    z = zones(CFG)
    assert [i for i, _t in z] == [9] and z[0][1] > 0, z
    W.no_way_cages(s, m, CFG)
    assert set(m.gate_failures) == {"traps:97,139,137", "traps:128,128,137", "traps:134,131,137"}, m.gate_failures
    W.no_way_cages(s, m, OFF)
    assert not m.gate_failures and not m.gate_failure_ticks


@test("sizes: a report's size is a tenth of the raws' (the run's titan and forgotten beasts read about 1,000,000, "
      "the raws say 10,000,000): no drawbridge moves under one; a goblin's does; unread: no")
def _():
    assert W.raw_size(1_000_000) == 10_000_000 and W.raw_size(None) is None and W.raw_size(True) is None
    big = [x for f in "CDE" for x in REAL[f]["sizes"] if "ForgottenBeast" in (x["kind"] or [])]
    for x in big + [{"size": 805_988}, {"size": 1_000_000}, {"size": None}]:
        assert W.bridge_can_move(x["size"]) is False, x
    assert W.bridge_can_move(6_000) is True and W.bridge_can_move(120_000) is True and not W.bridge_can_move(120_001)


@test("the bridge's switches follow the config, only when its section is there; the feature file's keys")
def _():
    p = []
    W.switches_rule({}, CFG, p)
    s = {"caverns": {"switches": {k: True for k in W.LUA_SWITCHES}}}
    W.switches_rule(s, dict(CFG, caverns_apart_on=True, caverns_plug_wells_on=True, caverns_cut_on=True, caverns_lost_on=True, caverns_cut_lids_on=True, caverns_lids_stair_on=True, caverns_far_rescue_on=True), p)       # (0.111) apart ships off
    assert not p
    W.switches_rule(s, OFF, p)
    assert p[0].action == {"type": "caverns_switches", "feet": False, "breach": False, "resite": False,
                           "sealed": False, "cages": False, "open": False, "apart": False, "plug": False, "plugwells": False,
                           "cut": False, "cutlids": False, "lids": False, "lidstair": False, "lost": False, "far": False, "breachlids": False}, p
    assert all(k.startswith("caverns_") for k in FEATURE["config"]) and FEATURE["name"] == "caverns"
    assert "feet" in planner_wellsafe.WELL_SAFETY_TODO


# --- the Lua side ------------------------------------------------------------------------------------

WORLD = r"""
local srcs = ...
local W = {tiles = {}, bld = {}, site = {}, placed = {}, cits = {}, dangers = {}, beasts = {}, sealed = {}, removed = {},
           now = 5000, jobs = {}, groups = {}, list = {}, no = {}}
local function k(x, y, z) return x .. ',' .. y .. ',' .. z end
W.k = k
function W.set(x, y, z, shape, feature, extra)
    local t = {shape = shape, feature = feature or false, material = 'STONE'}
    for kk, v in pairs(extra or {}) do t[kk] = v end
    W.tiles[k(x, y, z)] = t
end
function W.get(x, y, z) return W.tiles[k(x, y, z)] or {shape = 'WALL', material = 'STONE', feature = false} end
local B = {
    tile_info = function(x, y, z)
        local t = W.get(x, y, z)
        local c = {}
        for a, b in pairs(t) do c[a] = b end
        c.building = W.bld[k(x, y, z)] ~= nil
        return c
    end,
    walk_group = function(x, y, z) return W.groups[k(x, y, z)] or 0 end,
    anchor_of = function(p) return p.anchor end,
    elevation_offset = function() return -129 end,
    load_projects = function() return {list = W.list} end, save_projects = function() end,
    shaft_left_open = function() return false end,
    shaft_bottom_open = function(p) return p.open_shaft == true end,
    shaft_gate_state = function(p) return {state = p.gate_state or 'open'} end,
    quickfort_apply = function(mode, cells, z, x, y, cmd, dry)
        if W.no[k(x, y, z)] then return {} end
        if mode == 'build' and dry ~= true then
            W.placed[#W.placed + 1] = k(x, y, z)
            W.bld[k(x, y, z)] = {type = 'Construction', id = 900 + #W.placed}
        end
        return {[mode .. '_designated'] = 1}
    end,
    stat = function(st, key) return st and st[key] or 0 end,
    well_up_advance = function() return nil end,
}
W.B = B
local U = {site_get = function(key, def) return W.site[key] or def end, site_put = function(key, v) W.site[key] = v end,
           abs_tick = function() return W.now end}
local mods = {}
local env = setmetatable({print = function() end}, {__index = _G})
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.dfhack = {constructions = {designateRemove = function(p) W.removed[#W.removed + 1] = k(p.x, p.y, p.z) return true end},
              timeout = function() return 1 end}
env.df = {global = {cur_year = 0, cur_year_tick = 0}}
local stub = {['ai-util'] = U, ['ai-builder'] = B,
              ['ai-threats'] = {load_state = function() return {sealed = W.sealed} end},
              ['ai-status'] = {is_halted = function() if W.halted == 'unread' then error('x') end return W.halted == true end},
              ['ai-lure'] = {great_beasts = function() return W.beasts end},
              ['ai-cavern-junctions'] = {JSTATE = {}},
              ['ai-cavern-way'] = {plan_cells = function(plan) return plan.cells or {} end,
                                   beyond = function() return {n = W.beyond or 0} end}}
env.reqscript = function(n)
    if stub[n] then return stub[n] end
    if mods[n] then return mods[n] end
    if not srcs[n] then error('no module ' .. n) end
    local e = setmetatable({}, {__index = env})
    mods[n] = e
    assert(load(srcs[n], n, 't', e))()
    return e
end
local WS = env.reqscript('ai-well-safety')
WS.BUILDER = B
WS.CITIZENS_FN = function() return W.cits end
WS.DANGERS_FN = function() return W.dangers end
WS.now_tick = function() return W.now end
WS.BUILDING_FN = function(x, y, z) return W.bld[k(x, y, z)] end
WS.UNLOCK_FN = function(b) b.locked = false return true end
WS.LOCK_FN = function(b) b.locked = true return true end
WS.TRAFFIC_FN = function() return false end
local F = env.reqscript('ai-cavern-feet')
F.STONES_FN = function() return W.stones or 30 end
F.JOB_FN = function(x, y, z) return W.jobs[k(x, y, z)] end
local C = env.reqscript('ai-cavern-ways')
W.WS, W.F, W.C, W.stub = WS, F, C, stub
-- the ways' reader over the same tiles
C.READER_FN = function() return function(x, y, z)
    local t = W.get(x, y, z)
    return {cave = t.feature, g = W.groups[k(x, y, z)] or 0, shape = t.shape}
end end
C.DIMS_FN = function() return 12, 12 end
C.CELLS_FN = function(bx, by, z, visit)
    for key, g in pairs(W.groups) do
        local x, y, zz = key:match('(%d+),(%d+),(%d+)')
        x, y, zz = tonumber(x), tonumber(y), tonumber(zz)
        if g ~= 0 and zz == z and x // 16 == bx and y // 16 == by then visit(x, y, g) end
    end
end
C.GROUPS_FN = function() return {[1] = true}, W.nobody and 0 or 1 end
C.RAISED_FN = function(x, y, z) return W.raised and W.raised[k(x, y, z)] == true end
B.SHAFT_WATCH = {on = true, timer = 1}
C.BREAK_FN = function() return W.breakable or {} end
return W
"""

# E's cavern well 26: its rescue stair x134 y131 z143..137 (well_rescue, 7 steps, foot elevation 8), its shaft x135
NO_FLOOR = ((0, 0), (1, 1), (1, 0))    # the stair, rock, the well's own drop


def T(L, v):
    if isinstance(v, dict):
        return L.table_from({k: T(L, x) for k, x in v.items()})
    if isinstance(v, (list, tuple)):
        return L.table_from([T(L, x) for x in v])
    return v


def e_world(hatch_locked=True):
    """E's well 26 (5 Dec): the stair column z143-166, the shaft beside it, the rescue stair to the cavern
    floor at z137 (floor on six sides, rock on one, the well's drop on one), its hatch at z143."""
    if LuaRuntime is None:
        skip("needs the lupa package (pip install lupa)")
    L = LuaRuntime(unpack_returned_tuples=True)
    w = L.execute(WORLD, T(L, {n: lua_src(n + ".lua") for n in ("ai-well-safety", "ai-cavern-feet", "ai-cavern-ways", "ai-cavern-lids")}))
    w.C.set_switches(T(L, {"lids": False}), False)        # (0.113) a locked hatch over air held shut, as then: tests/test_113_hatch_lids.py has the rest
    for z in range(143, 167):
        w.set(134, 131, z, "STAIR_UPDOWN")
        w.set(135, 131, z, "EMPTY")
        w.groups[w.k(134, 131, z)] = 1
    for z in range(138, 143):
        w.set(134, 131, z, "STAIR_UPDOWN")
        w.groups[w.k(134, 131, z)] = 5
    w.set(134, 131, 137, "STAIR_UP")
    w.groups[w.k(134, 131, 137)] = 5
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            if (dx, dy) not in NO_FLOOR:
                w.set(134 + dx, 131 + dy, 137, "FLOOR", True)
                w.groups[w.k(134 + dx, 131 + dy, 137)] = 5
    for z in range(137, 143):
        w.set(135, 131, z, "EMPTY", True)                 # the drop to the lake (its water at z136, 5 Dec)
    w.set(135, 131, 136, "EMPTY", True, T(L, {"liquid": True}))
    w.bld[w.k(134, 131, 143)] = T(L, {"type": "Hatch", "id": 782, "built": True, "locked": hatch_locked})
    p = {"id": 26, "kind": "well", "phase": "done", "z": 166, "anchor": {"x": 135, "y": 131},
         "shaft": list(range(165, 142, -1)), "open_shaft": True,
         "shaft_stairs": [{"x": 134, "y": 131, "z": z} for z in range(166, 142, -1)],
         "rescue": {"cells": [{"x": 134, "y": 131, "z": z, "key": "i"} for z in range(143, 137, -1)]
                    + [{"x": 134, "y": 131, "z": 137, "key": "u"}],
                    "hatch": {"x": 134, "y": 131, "z": 143}, "tick": 10}}
    w.list = T(L, [p])
    return L, w


def both(r):
    return r if isinstance(r, tuple) else (r, None)


def ll(t):
    return list(t.values())


def wall_all(w):
    """Every wall the module places built as it is asked, the watcher after each; the places in their order."""
    order = []
    for _i in range(4):
        w.F.step(None, False)
        w.F.watch(w.B.load_projects())
        new = [k for k in ll(w.placed) if k not in order]
        order += new
        build(w, [k for k in new if k.endswith(",137")])
    w.F.watch(w.B.load_projects())
    return order


def build(w, keys):
    for k in keys:
        x, y, z = (int(v) for v in k.split(","))
        w.bld[k] = None
        w.set(x, y, z, "WALL", False, w.env_t)
        w.groups[k] = None


@test("(lupa) E's well 26: six walls round the rescue stair's foot, its hatch unlocked for the builders and kept "
      "so (rescue_close holds off), locked again once they stand; the shaft and its water tile untouched")
def _():
    L, w = e_world()
    w.env_t = T(L, {"material": "CONSTRUCTION"})
    rows = ll(w.F.report())
    assert len(rows) == 1 and rows[0].closed is False and rows[0].due == "walls" and rows[0].walls_left == 6, dict(rows[0])
    assert "feet" in ll(w.WS.report().todo)
    dry = w.F.step(None, True)
    assert dry.walls == 5 and not ll(w.placed)
    r = w.WS.step(False)
    assert r.ok and r.feet.placed == 5 and r.feet.unlocked is True, dict(r)
    want = {f"{134 + dx},{131 + dy},137" for dx in (-1, 0, 1) for dy in (-1, 0, 1) if (dx, dy) not in NO_FLOOR}
    first = {k for k in ll(w.placed) if k.endswith(",137")}
    assert len(first) == 5 and first < want, ll(w.placed)
    last = (want - first).pop()
    assert last in ("133,131,137", "134,130,137", "134,132,137"), last      # square to the foot
    hatch = w.bld["134,131,143"]
    w.WS.step(False)
    assert hatch.locked is False, "locked on its builders"
    assert w.F.holding_open(26) is True
    # two gaps never close together: the last wall only once the five stand and nobody is below
    build(w, sorted(first)[:-1])
    w.F.watch(w.B.load_projects())
    assert last not in ll(w.placed)
    build(w, first)
    w.cits = T(L, [{"id": 3, "name": "Onol", "x": 132, "y": 131, "z": 137}])
    w.set(132, 131, 137, "FLOOR", True)
    w.F.watch(w.B.load_projects())
    w.F.step(None, False)
    assert last not in ll(w.placed)
    w.cits = T(L, [])
    w.F.watch(w.B.load_projects())
    assert last in ll(w.placed)
    build(w, [last])
    assert w.F.watch(w.B.load_projects()).done == 1 and hatch.locked is True and w.F.holding_open(26) is False
    assert ll(w.F.report())[0].closed is True and w.F.step(None, False) is None
    assert w.get(135, 131, 142).shape == "EMPTY" and w.get(135, 131, 143).shape == "EMPTY"


@test("(lupa) not begun with a beast below, a seal, a danger near the foot, someone in the caverns, too few stones, "
      "or the beasts unread; switched off: nothing")
def _():
    L, w = e_world()

    def due():
        d, why = both(w.F.due())
        return None if d is None else d.what, why
    w.beasts = T(L, [{"name": "Knotechoes", "cavern": True}])
    assert due()[0] is None and "Knotechoes" in due()[1]
    w.beasts = T(L, [])
    w.sealed = T(L, {"all caverns": {"ids": []}})
    assert due()[0] is None and "sealed" in due()[1]
    w.sealed = T(L, {})
    w.dangers = T(L, [{"name": "a crundle", "x": 140, "y": 131, "z": 137}])
    assert due()[0] is None and "crundle" in due()[1]
    w.dangers = T(L, [])
    w.cits = T(L, [{"id": 3, "name": "Onol", "x": 133, "y": 131, "z": 137}])
    assert due()[0] is None and "Onol" in due()[1]
    w.cits = T(L, [])
    w.stones = 2
    assert due()[0] is None and "stones" in due()[1]
    w.stones = 30
    great, w.stub["ai-lure"].great_beasts = w.stub["ai-lure"].great_beasts, None
    assert due()[0] is None and "could not be read" in due()[1]
    w.stub["ai-lure"].great_beasts = great
    assert due()[0] == "walls"
    w.C.set_switches(T(L, {"feet": False}), False)
    assert due()[0] is None and w.F.step(None, False) is None


@test("(lupa) the last wall's job is held as long as its builder or anyone is on the cavern side (no cap), let go "
      "after, not while the AI is halted; a job the player suspended is left; a danger at the foot locks the hatch at "
      "once; open too long: locked, begun again later")
def _():
    L, w = e_world()
    w.env_t = T(L, {"material": "CONSTRUCTION"})
    w.F.step(None, False)
    build(w, ll(w.placed))
    w.F.watch(w.B.load_projects())
    last = ll(w.placed)[-1]
    row = L.eval("function() local r = {id = 41, suspended = false} r.set = function(v) r.suspended = v end return r end")()
    w.jobs[last] = row
    w.set(133, 129, 137, "FLOOR", True)
    out = T(L, [{"id": 1, "name": "Urist", "x": 133, "y": 129, "z": 137}])
    w.cits = out
    data = w.B.load_projects()
    assert w.F.watch(data).held == 1 and row.suspended is True
    for _i in range(6):
        w.F.watch(data)
        assert row.suspended is True
    w.cits = T(L, [])
    for h in (True, "unread"):
        w.halted = h
        w.F.watch(data)
        assert row.suspended is True, h
    w.halted = False
    assert w.F.watch(data).resumed == 1 and row.suspended is False
    row.suspended = True                       # someone else's
    w.F.watch(data)
    assert row.suspended is True and w.F.active() is True
    w.dangers = T(L, [{"name": "a troll", "x": 140, "y": 131, "z": 137}])
    hatch = w.bld["134,131,143"]
    assert hatch.locked is False
    assert w.F.watch(w.B.load_projects()).shut == 1 and hatch.locked is True
    w.dangers = T(L, [])
    assert both(w.F.due())[0] is None and "stays shut" in both(w.F.due())[1]
    w.now = w.now + 3 * 1200
    w.F.watch(w.B.load_projects())
    assert both(w.F.due())[0] is not None


@test("(lupa) a dwarf stranded beside the walls later: one wall taken down for them, no second stair dug; water or "
      "open air beside the stair is said and never counts walled")
def _():
    L, w = e_world()
    w.env_t = T(L, {"material": "CONSTRUCTION"})
    # the player's own wall in the same place is never touched, nor any with the switch off
    build(w, ["133,131,137"])
    w.set(132, 131, 137, "FLOOR", True)
    w.groups["132,131,137"] = 8
    p26 = w.list[1]
    assert w.F.open_for(p26, 8, False) is None and not ll(w.removed)
    L, w = e_world()
    w.env_t = T(L, {"material": "CONSTRUCTION"})
    wall_all(w)
    w.set(132, 131, 137, "FLOOR", True)
    w.groups["132,131,137"] = 8
    w.C.set_switches(T(L, {"feet": False}), False)
    assert w.F.open_for(w.list[1], 8, False) is None
    w.C.set_switches(T(L, {}), False)
    r = w.WS.rescue(132, 131, 137, 26, False)
    assert r.ok and r.unwall.x == 133 and len(ll(w.removed)) == 1 and w.bld["134,131,143"].locked is False, dict(r)
    L, w = e_world()
    w.set(133, 131, 137, "FLOOR", True, T(L, {"liquid": True}))
    row = ll(w.F.report())[0]
    assert row.closed is False and row.blocked is not None, dict(row)
    assert w.F.look(ll(w.F.sources())[0]).done is False
    # E: the well's own drop runs down beside the stair (x135 z137-142): left open, the hatch must be locked for it
    L, w = e_world()
    w.env_t = T(L, {"material": "CONSTRUCTION"})
    wall_all(w)
    w.bld["134,131,143"].locked = False
    row = ll(w.F.report())[0]
    assert row.air == 6 and row.closed is False and "hatch is not locked" in row.why, dict(row)
    w.bld["134,131,143"].locked = True
    assert ll(w.F.report())[0].closed is True


def way_rec(L, w):
    return T(L, {"plan": {"cells": [], "door": {"x": 20, "y": 20, "z": 137}}, "layer": "Cavern1", "z_bottom": 123,
                 "z_top": 146, "started": 1})


def gate(L, w, d, st, dry=False):
    L.execute("PULLS = 0; function SP(st, close) PULLS = PULLS + 1; st.bridge_up = close; return {ok = true} end")
    return w.C.breach_gate(d, st, L.globals().SP, dry)


@test("(lupa) E: the breach waits for the well's stair with its hatch LOCKED (the fort's walk is cut off there, the "
      "junction search saw nothing); walled: the drawbridge seen raised first, then the breach goes on")
def _():
    L, w = e_world()
    d = way_rec(L, w)
    st = T(L, {"state": "breach", "bridge": {"built": True}, "bridge_linked": True, "bridge_up": False})
    r = gate(L, w, d, st)
    assert r.ok is False and r.waiting and "a stair at x134 y131" in r.error, dict(r)
    out = T(L, {})
    w.C.report(out, d, st)
    assert out.ways.complete is True and out.ways.closed is False and out.ways.n_open >= 1, dict(out.ways)
    # a wall only planned is no wall
    w.F.step(None, False)
    assert gate(L, w, d, st).ok is False
    w.env_t = T(L, {"material": "CONSTRUCTION"})
    build(w, ll(w.placed))
    wall_all(w)
    w.bld["134,131,143"].locked = False
    assert gate(L, w, d, st).ok is False                      # the hatch open over the drop's air
    w.bld["134,131,143"].locked = True
    r = gate(L, w, d, st)
    assert r.ok and r.stage == "raise_for_breach" and st.bridge_up is True, dict(r)
    assert gate(L, w, d, st) is None
    # not linked, someone in the tunnel: held
    assert "not built and linked" in gate(L, w, d, T(L, {"bridge": {"built": True}})).error
    w.beyond = 1
    st.bridge_up = False
    assert "tunnel" in gate(L, w, d, st).error


@test("(lupa, 0.109.2) the last tile's mark gone after each marking (B: 39 times in half a year): three tries, then the way "
      "shut and asked again only weeks later, with what the tile shows")
def _():
    L, w = e_world()
    d = way_rec(L, w)
    st = T(L, {"state": "breach", "bridge": {"built": True}, "bridge_linked": True, "bridge_up": False})
    for n in (None, 1, 2):
        d.breach_marks, d.opened_tick = n, w.now
        assert "dig mark" not in str(gate(L, w, d, st).error), n
    d.breach_marks = 3
    w.set(20, 21, 137, "FLOOR", True, T(L, {"liquid": "water"}))
    w.beyond = 1
    assert "took its dig mark away 3 times (water beside it)" in gate(L, w, d, st).error and not st.bridge_up   # a dwarf in it
    w.beyond = 0
    r = gate(L, w, d, st, True)
    assert r.waiting and not st.bridge_up                                   # dry: nothing pulled
    assert gate(L, w, d, st).waiting and st.bridge_up is True               # left shut
    pulls = L.globals().PULLS
    assert gate(L, w, d, st).waiting and L.globals().PULLS == 0 and pulls == 1
    w.now = w.now + 28 * 1200
    assert "dig mark" not in str((gate(L, w, d, st) or T(L, {})).error)     # once more
    d.breach_marks, d.opened_tick = 4, w.now
    w.now = w.now + 28 * 1200
    assert "4 times" in gate(L, w, d, st).error                             # twice as long now


@test("(lupa) a stair far outside the citizens' box, a door or a locked hatch at open cavern, a hall's open edge, a "
      "well's shaft with no working gate: each an open way; a survey cut, or no citizen read: not closed")
def _():
    L, w = e_world()
    w.list = T(L, [])
    for k in list(w.groups):
        if w.groups[k] == 5:
            w.groups[k] = None
    for z in range(137, 144):
        w.tiles[w.k(134, 131, z)] = None
    d = way_rec(L, w)
    st = T(L, {"state": "breach", "bridge": {"built": True}, "bridge_linked": True, "bridge_up": True})
    assert gate(L, w, d, st) is None
    w.set(10, 180, 130, "STAIR_UP")
    w.groups["10,180,130"] = 9                                  # its own walk: a locked hatch above
    w.set(11, 180, 130, "FLOOR", True)
    assert "x10 y180" in gate(L, w, d, st).error
    w.tiles["10,180,130"] = None
    w.groups["10,180,130"] = None
    w.set(50, 50, 137, "FLOOR")
    w.set(51, 50, 137, "FLOOR", True)
    w.breakable = T(L, [{"x": 50, "y": 50, "z": 137, "type": "DOOR"}])
    assert gate(L, w, d, st) is None                             # (0.118w) rock behind it: who breaks it stands before the rock
    w.set(49, 50, 137, "FLOOR")
    w.groups["49,50,137"] = 1                                   # the fort's own floor behind it: a way
    assert "a door at x50" in gate(L, w, d, st).error
    w.tiles["49,50,137"] = None
    w.groups["49,50,137"] = None
    w.breakable = T(L, [])
    w.set(51, 50, 137, "EMPTY", True)                           # a hall's edge over the cavern (a flier's way)
    w.groups["50,50,137"] = 1
    assert "a floor at x50" in gate(L, w, d, st).error
    w.groups["50,50,137"] = None
    # a tunnel's end beside open cavern, a LOCKED door two tiles in: DF's walk is cut there, a beast's is not
    w.set(51, 50, 137, "FLOOR", True)
    for x in (47, 48, 49):
        w.set(x, 50, 137, "FLOOR")
    w.groups["50,50,137"], w.groups["49,50,137"], w.groups["47,50,137"] = 7, 7, 1        # the door at x48: none
    assert "a floor at x50" in gate(L, w, d, st).error
    w.raised = T(L, {"48,50,137": True})                       # a raised drawbridge there instead: shut
    assert gate(L, w, d, st) is None
    w.raised = None
    w.set(47, 50, 137, "WALL")                                 # a pocket that leads nowhere: no way
    w.groups["47,50,137"] = None
    assert gate(L, w, d, st) is None
    w.set(47, 50, 137, "FLOOR")
    w.groups["47,50,137"] = 1
    # a pass begun an hour ago is not gone on with at the marking; a tile unread: not whole
    w.C.advance(d, 0, False)
    w.now = w.now + 50
    assert "a floor at x50" in gate(L, w, d, st).error and w.C.SURVEY.done.at == w.now
    for x in range(47, 51):
        w.tiles[w.k(x, 50, 137)] = None
        w.groups[w.k(x, 50, 137)] = None
    w.tiles["51,50,137"] = None
    L.globals().NOREAD = None
    w.C.READER_FN = L.eval("function(old) return function() local r = old() return function(x, y, z) "
                           "if x .. ',' .. y .. ',' .. z == NOREAD then return nil end return r(x, y, z) end end end")(w.C.READER_FN)
    w.set(50, 50, 137, "FLOOR")
    w.groups["50,50,137"] = 1
    assert gate(L, w, d, st) is None
    L.globals().NOREAD = "51,50,137"
    assert "could not be read" in gate(L, w, d, st).error
    L.globals().NOREAD = None
    w.C.CONTACTS_MAX = 0
    r = gate(L, w, d, st)
    assert r.ok is False and "more than" in r.error, dict(r)
    w.C.CONTACTS_MAX = 60
    w.nobody = True
    assert "survey failed" in gate(L, w, d, st).error or "still being surveyed" in gate(L, w, d, st).error
    w.nobody = None
    assert gate(L, w, d, st) is None
    L, w = e_world()
    w.list[1].rescue = None
    w.list[1].gate_state = "unlinked"
    for z in range(137, 143):
        w.tiles[w.k(134, 131, z)] = None
        w.groups[w.k(134, 131, z)] = None
    d = way_rec(L, w)
    st = T(L, {"state": "breach", "bridge": {"built": True}, "bridge_linked": True, "bridge_up": True})
    assert "a shaft at x135" in gate(L, w, d, st).error
    w.list[1].gate_state = "closed"
    assert gate(L, w, d, st) is None
    w.list[1].gate_state = "pulling"
    assert "a shaft at x135" in gate(L, w, d, st).error
    w.list[1].gate_state = "open"                              # as it stands for the bucket: its watcher shuts it
    assert gate(L, w, d, st) is None
    w.B.SHAFT_WATCH.on = False
    assert "a shaft at x135" in gate(L, w, d, st).error
    w.C.set_switches(T(L, {"breach": False}), False)
    w.list[1].gate_state = "unlinked"
    assert gate(L, w, d, st) is None


@test("(lupa) B: a refused way plan whose lever stands is given up (its pieces down) and looked for elsewhere at "
      "once; a cell that is rock no more: at the first refusal; the cavern opened already: never dropped")
def _():
    I16 = _quiet("test_item16_loops")

    def world():
        ST, L, w, dig = I16.dig_world(lever=True)
        w.gone = T(L, [])
        wrap = L.eval("function(real) return function(n) if n == 'ai-cavern-ways' then return "
                      "{switch = function() return SW ~= false end} end return real(n) end end")
        dig.reqscript = wrap(dig.reqscript)
        L.execute("function mk(w) w.env.dfhack.buildings.deconstruct = function(b) w.gone[#w.gone + 1] = b.kind end end")
        L.globals().mk(w)
        lv = w.mk("Trap", 12, 10, 20, T(L, {"trap_type": "Lever"}))
        w.site[I16.SITE].lever_id = lv.id
        w.set(6, 10, 5, "WALL")
        return ST, L, w, dig

    ST, L, w, dig = world()
    # (the dig refused at once where the cell is rock no more: x6 a floor someone else dug)
    # the unmarked cells of this map read as open: rock put back where the way still has to dig
    for x in range(2, 10):
        w.set(x, 10, 5, "WALL")
    rs = [ST.py(w.env.build_step(T(L, {}), False)) for _i in range(3)]
    assert [bool(r.get("given_up")) for r in rs] == [False, False, True] and rs[2]["resited"] is True, rs
    assert ll(w.gone) == ["Trap"] and ST.py(w.site[I16.SITE]) in ({}, []), (ll(w.gone), ST.py(w.site[I16.SITE]))
    assert dig.blocked(6, 10, 5)
    # B's own case: a step of its column is a floor of another level by now: no mark ever takes, given up at once
    ST, L, w, dig = world()
    w.set(10, 10, 12, "FLOOR")
    w.bad = T(L, {"10,10,12": True})
    r = ST.py(w.env.build_step(T(L, {}), False))
    assert r.get("given_up") is True and r["refusals"] == 1 and dig.blocked(10, 10, 12), r
    # another building where its lever stood (not the id on record): left alone
    ST, L, w, dig = world()
    w.site[I16.SITE].lever_id = 999
    assert dig.take_down(w.site[I16.SITE]) == 0 and not ll(w.gone)
    # switched off: as before, never given up with a lever
    ST, L, w, dig = world()
    for x in range(2, 10):
        w.set(x, 10, 5, "WALL")
    L.globals().SW = False
    assert not any(ST.py(w.env.build_step(T(L, {}), False)).get("given_up") for _i in range(5))
    # the last tile dug already: the plan is an open way, kept
    ST, L, w, dig = world()
    for x in range(3, 10):
        w.set(x, 10, 5, "WALL")
    w.set(2, 10, 5, "FLOOR")
    assert not any(ST.py(w.env.build_step(T(L, {}), False)).get("given_up") for _i in range(5))


@test("(lupa) set_gate: no job through a sealed way or one whose plug is not built; the lure's builders and the "
      "stranded aside")
def _():
    L, w = e_world()
    plug = L.execute("local src, req = ... local e = setmetatable({reqscript = req}, {__index = _G}) "
                     "assert(load(src, 'plug', 't', e))() return e", lua_src("ai-cavern-plug.lua"),
                     w.WS.reqscript)
    yes, no = L.eval("function() return true end"), L.eval("function() return false end")
    good = T(L, {"breached": True, "bridge": {"built": True}, "bridge_linked": True})
    bare = T(L, {"breached": True, "plug": {"planned": True, "built": False}})
    assert plug.no_job(good, "hunt", no) is None and "sealed" in plug.no_job(good, "hunt", yes)
    assert plug.no_job(good, "lure", yes) is None
    assert "plug is not built" in plug.no_job(bare, "silk", no) and plug.no_job(bare, "stranded", no) is None


@test("(lupa) a junction's stair open with no well left to watch: the watcher goes on (todo 'watch')")
def _():
    L, w = e_world()
    w.F.step(None, False)
    assert w.F.active() is True
    w.list = T(L, [])
    w.WS.STATE.on, w.WS.STATE.timer = False, None
    assert "watch" in ll(w.WS.report().todo)


@test("(lupa) breached, its door not built yet, a beast comes: the seal and the shut raise the linked drawbridge (it "
      "was not even read: only the hatch shut); it counts held (no plug); lowered again for the door's builder once "
      "nothing is near and no seal is on")
def _():
    for door in (False, None):                       # being built, not placed
        ST, L, w, plug, hatch = G1.plug_world(door_built=door)
        br = w.mk("Bridge", 9, 10, 5)
        lv2 = w.mk("Trap", 12, 12, 20, ST.T(L, {"trap_type": "Lever"}))
        w.site[G1.SITE].bridge_lever = ST.T(L, {"x": 12, "y": 12, "z": 20})
        w.links[br.id] = ST.T(L, [lv2.id])
        br.gate_flags.raised = False
        hatch.door_flags.closed = False
        st = w.env.status(w.site[G1.SITE])
        assert st.state == ("door" if door is None else "door_building") and st.bridge_linked is True, st.state
        assert st.gate == "open" and plug.held(st) is True
        r = w.env.shut_bridge(False, "all caverns")
        assert r.raised == 1 and br.gate_flags.raised is True, dict(r)
        br.gate_flags.raised = False
        assert w.env.set_gate(False, "a danger", False).ok and br.gate_flags.raised is True \
            and hatch.door_flags.closed is True
    # back to the door
    ST, L, w, plug, hatch = G1.plug_world(door_built=False)
    br = w.mk("Bridge", 9, 10, 5)
    lv2 = w.mk("Trap", 12, 12, 20, ST.T(L, {"trap_type": "Lever"}))
    w.site[G1.SITE].bridge_lever = ST.T(L, {"x": 12, "y": 12, "z": 20})
    w.links[br.id] = ST.T(L, [lv2.id])
    br.gate_flags.raised = True
    L.globals().SEALED = True
    mod = L.execute("local src, W = ... local e = setmetatable({}, {__index = W.env}) "
                    "e.reqscript = function(n) if n == 'ai-cavern-way' then return W.env end return W.env.reqscript(n) end "
                    "assert(load(src, 'ways', 't', e))() return e", lua_src("ai-cavern-ways.lua"), w)
    L.eval("function(W, m) local real = W.env.reqscript W.env.reqscript = function(n) if n == 'ai-cavern-ways' then "
           "return m end if n == 'ai-threats' then return {load_state = function() return {sealed = SEALED and {a = {}} "
           "or {}} end} end return real(n) end end")(w, mod)
    w.lure = L.eval("{great_beasts = function() return {} end, held_open = function() return {} end}")
    r = w.env.build_step(ST.T(L, {}), False)
    assert r.ok is False and "sealed" in r.error and br.gate_flags.raised is True, dict(r)
    L.globals().SEALED = False
    r = w.env.build_step(ST.T(L, {}), False)
    assert r.ok and r.stage == "open_for_door" and br.gate_flags.raised is False, dict(r)
    # the brain: asked when nothing is near, never with a danger at it
    way = dict(G1.C_WAY, state="door_building")
    p, _n = run(G1.state(way))
    assert [x.action for x in p] == [{"type": "cavern_way", "step": "build"}], p
    p, n = run(G1.state(dict(way, dangers=[{"id": 7, "name": "a troll", "d": 9}])))
    assert not p and any("door waits behind" in x for x in n), (p, n)


@test("(lupa) a builder below when a danger comes: the hatch locks (not with them on the stair), and is unlocked as soon "
      "as the danger is gone, not after the 2 days' rest and not never")
def _():
    L, w = e_world()
    data = w.B.load_projects()
    w.F.step(None, False)
    hatch = w.bld["134,131,143"]
    w.cits = T(L, [{"id": 1, "name": "Urist", "x": 134, "y": 131, "z": 140}])
    w.dangers = T(L, [{"name": "a troll", "x": 140, "y": 131, "z": 137}])
    w.F.watch(data)
    assert hatch.locked is False
    w.cits = T(L, [{"id": 1, "name": "Urist", "x": 133, "y": 131, "z": 137}])
    assert w.F.watch(data).shut == 1 and hatch.locked is True
    w.now = w.now + 5 * 1200                             # the danger stays: shut, still on record
    w.F.watch(data)
    assert hatch.locked is True and w.F.active() is True
    w.dangers = T(L, [])
    w.halted = True
    w.F.watch(data)
    assert hatch.locked is True
    w.halted = False
    assert w.F.watch(data).reopened == 1 and hatch.locked is False and w.F.holding_open(26) is True
    # the rescue finds the same way back: the hatch unlocked, no second stair dug
    hatch.locked = True
    r = w.WS.rescue(133, 131, 137, 26, False)
    assert r.ok and r.unlocked == 1 and hatch.locked is False, dict(r)


@test("(lupa) the survey is finished in slices however far apart the reports are (every ~1,300 ticks: it was thrown "
      "away each time, so the breach was never asked)")
def _():
    L, w = e_world()
    d = way_rec(L, w)
    done = False
    clock = L.eval("function() local t = 0 os.clock = function() t = t + 0.01 return t end end")
    clock()
    for i in range(1, 400):
        w.now = w.now + 1330
        if w.C.advance(d, 1.0):
            done = True
            break
    assert done and i > 3, i
    assert w.C.verdict(d).complete is True


@test("(lupa) a new rescue stair goes down clear of the well's drop where the rock allows (walls alone shut it then); a "
      "hatch once locked and then gone is said and counts open")
def _():
    L, w = e_world()
    w.list[1].rescue = None
    for z in range(137, 143):
        w.set(134, 131, z, "WALL")
        w.groups[w.k(134, 131, z)] = None
    w.set(134, 131, 137, "FLOOR", True)
    w.groups["134,131,137"] = 5
    for x in (134, 135):                                  # both columns beside the bottom step reach the floor
        w.set(x, 131, 138 if x == 134 else 137, "WALL" if x == 134 else "EMPTY", x == 135)
    w.set(133, 131, 137, "WALL")
    w.set(132, 131, 137, "FLOOR", True)
    w.groups["132,131,137"] = 5
    for y in (130, 132):
        w.set(134, y, 137, "WALL")
        w.set(133, y, 137, "FLOOR", True)
    plan = w.WS.rescue_plan(w.list[1], 5)
    assert plan.foot.x == 133 and plan.air == 0 and plan.cells[1].key == "j", (plan.foot.x, plan.air)
    L, w = e_world()
    w.env_t = T(L, {"material": "CONSTRUCTION"})
    wall_all(w)
    assert ll(w.F.report())[0].closed is True
    w.bld["134,131,143"] = None
    row = ll(w.F.report())[0]
    assert row.hatch_lost is True and row.closed is False and w.F.capped(134, 131, 140) is False


@test("the Lua files compile and stay under 60,000 bytes; the feature file names its section and action")
def _():
    if LuaRuntime is None:
        skip("needs the lupa package (pip install lupa)")
    L = LuaRuntime()
    chk = L.eval("function(s) local f, e = load(s) return e end")
    for n in ("ai-cavern-way", "ai-cavern-ways", "ai-cavern-feet", "ai-cavern-dig", "ai-cavern-plug",
              "ai-cavern-junctions", "ai-well-safety", "ai-killzone", "ai-feat-caverns"):
        src = lua_src(n + ".lua")
        assert chk(src) is None, (n, chk(src))
        assert (ROOT / "lua" / (n + ".lua")).stat().st_size < 60_000, n
    src = lua_src("ai-feat-caverns.lua")
    assert "PART_VERSION = '" in src and "caverns_switches" in src and "pulse = {'caverns'}" in src


if __name__ == "__main__":
    finish()
