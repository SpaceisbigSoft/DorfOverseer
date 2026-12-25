"""(0.105.151 item18) Three reporting fixes.

1. The death log's killer: a Cyclops or Giantess (semi-megabeasts) and a wild
   Weregiraffe ("has come!") were told as 'outsider' killers (isGreatDanger
   covers neither), killer_visitor was true on every killer (DFHack's isVisitor
   counts DF's uninvited flag: a forgotten beast too), and a Giant Chipmunk's
   kill read as a 'tantrum'. note_heists took such kills for "a visitor's
   killing" (heist lockout, the library shut). lua/ai-killer-kind.lua.
2. C: well_rescue's stair from cavern well 27 (foot x130 y128 z137, its hatch
   on the top step x130 y128 z143) was the gates' "cavern entrance 1": an
   'open' opening (STILL OPEN), and fortify was refused 3 times on its stair.
3. dfhack-run spawned with the game closed crashed in MSVCP140 (80 Windows
   crash reports, 5 Dec): DFHack.run probes DFHack's port first.

    python tests/test_item18_reporting.py
"""

from __future__ import annotations

import copy
import json
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, need_lua  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))
from lua_modules_util import module_src  # noqa: E402

import dfhack  # noqa: E402
from dfhack import DFHack, GameNotRunning  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import abs_tick, player_rules  # noqa: E402

LUA = ROOT / "lua"
BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))


def src(name: str) -> str:
    return __import__("lua_modules_util").hub_src(name)   # (0.112) a hub's parts with it


def runtime():
    need_lua()
    from lupa.lua53 import LuaRuntime
    return LuaRuntime(unpack_returned_tuples=True)


def py(v):
    if hasattr(v, "items"):
        d = dict(v.items())
        if d and all(isinstance(k, int) for k in d):
            return [py(d[k]) for k in sorted(d)]
        return {k: py(x) for k, x in d.items()}
    return v


# --- 1. the killer's kind -----------------------------------------------------------------

KK_GAME = r"""
local src = ...
local F = {}     -- unit -> {fn = true}
local e = setmetatable({F = F}, {__index = _G})
local function flag(n) return function(u) return u.f[n] == true end end
e.dfhack = {units = {isGhost = flag('ghost'), isGreatDanger = flag('great'), isForgottenBeast = flag('fb'),
                     isCitizen = flag('citizen'), isOwnCiv = flag('own'), isAnimal = flag('animal'),
                     isNightCreature = flag('night'),
                     isVisitor = function() return true end}}   -- DFHack's: the uninvited count too
local CASTE = {
    [1] = {name = {[0] = 'cyclops'}, caste = {[0] = {flags = {SEMIMEGABEAST = true}}}},
    [2] = {name = {[0] = 'weregiraffe'}, caste = {[0] = {flags = {NIGHT_CREATURE = true}}}},
    [3] = {name = {[0] = 'bogeyman'}, caste = {[0] = {flags = {}}}},
    [4] = {name = {[0] = 'giant chipmunk'}, caste = {[0] = {flags = {}}}},
    [5] = {name = {[0] = 'human'}, caste = {[0] = {flags = {}}}},
    [6] = {name = {[0] = 'forgotten beast'}, caste = {[0] = {flags = {}}}},
    [7] = {name = {[0] = 'giant'}, caste = {[0] = {flags = {SEMIMEGABEAST = true}}}},
}
e.df = {global = {world = {raws = {creatures = {all = CASTE}}}}}
assert(load(src, 'ai-killer-kind', 't', e))()
function e.unit(race, f, flags2) return {race = race, caste = 0, f = f or {}, flags2 = flags2 or {}} end
return e
"""


def kk():
    lua = runtime()
    return lua, lua.execute(KK_GAME, src("ai-killer-kind.lua"))


def unit(lua, K, race, f=None, flags2=None):
    return K.unit(race, lua.table_from(f or {}), lua.table_from(flags2 or {}))


@test("1 kind: a Cyclops and a Giantess (semi-megabeasts, no great danger) are great beasts, not outsiders")
def _():
    lua, K = kk()
    assert K.kind(unit(lua, K, 1)) == "great beast"
    assert K.kind(unit(lua, K, 7, flags2={"visitor_uninvited": True})) == "great beast"
    assert K.kind(unit(lua, K, 6, {"fb": True})) == "great beast"


@test("1 kind: a wild Weregiraffe is a 'were', another night creature a 'night creature'")
def _():
    lua, K = kk()
    assert K.kind(unit(lua, K, 2, {"night": True})) == "were"
    assert K.kind(unit(lua, K, 3, {"night": True})) == "night creature"
    assert K.kind(unit(lua, K, 2)) == "were"          # by the caste's NIGHT_CREATURE flag alone


@test("1 kind: citizens, animals, ghosts and plain outsiders as before")
def _():
    lua, K = kk()
    assert K.kind(unit(lua, K, 5, {"citizen": True})) == "citizen"
    assert K.kind(unit(lua, K, 5, {"own": True})) == "citizen"
    assert K.kind(unit(lua, K, 4, {"animal": True})) == "animal"
    assert K.kind(unit(lua, K, 5, {"ghost": True})) == "ghost"
    assert K.kind(unit(lua, K, 5)) == "outsider"
    assert K.kind(unit(lua, K, 99)) == "outsider"      # no raws: fails open


@test("1 guest: only DF's visitor flag without the uninvited one; never a beast, were or animal")
def _():
    lua, K = kk()
    assert K.is_guest(unit(lua, K, 5, flags2={"visitor": True})) is True
    assert K.is_guest(unit(lua, K, 5, flags2={"visitor": True, "visitor_uninvited": True})) is False
    assert K.is_guest(unit(lua, K, 5, flags2={"visitor_uninvited": True})) is False
    assert K.is_guest(unit(lua, K, 5)) is False
    assert K.is_guest(unit(lua, K, 6, {"fb": True}, {"visitor": True})) is False
    assert K.is_guest(unit(lua, K, 2, {"night": True}, {"visitor": True})) is False
    assert K.is_guest(unit(lua, K, 4, {"animal": True}, {"visitor": True})) is False


@test("1 tantrum: no tantrum, berserk or possessed for an animal, beast, night creature or ghost")
def _():
    lua, K = kk()
    for k in ("animal", "great beast", "night creature", "were", "ghost"):
        assert not K.tantrum_ok(k), k
    for k in ("citizen", "outsider"):
        assert K.tantrum_ok(k), k


@test("1 bridge: death_details takes the kind and the guest flag from ai-killer-kind, DFHack's isVisitor gone, "
      "kill_kind asked only of a kind that can be in a tantrum")
def _():
    s = src("ai-bridge-report-world.lua")
    assert "reqscript, 'ai-killer-kind'" in s and "KK.kind(k)" in s and "KK.is_guest(k, ev.killer_kind)" in s
    j = s.index("ev.killer_id = k.id")
    assert "dfhack.units.isVisitor(k)" not in s[j:j + 4000]
    i = s.index("reqscript('ai-tantrums').kill_kind(k")
    assert "KK.tantrum_ok(ev.killer_kind)" in s[i - 200:i]


KILL = {"kind": "death", "own_civ": True, "killer": "Lor Kadolmigrur, Scholar", "killer_kind": "outsider",
        "killer_visitor": True}


@test("1 heists: a beast's, were's or animal's kill with killer_visitor set is no visitor's killing; an outsider's is")
def _():
    from planner_visitors import note_heists
    s = copy.deepcopy(BASE)
    for kind, name in (("great beast", "Ngokang, Cyclops"), ("were", "Weregiraffe"),
                       ("night creature", "Bogeyman"), ("animal", "Giant Chipmunk")):
        m = Memory()
        assert note_heists(s, m, [dict(KILL, killer=name, killer_kind=kind)]) == 0, kind
        assert not m.heists and not m.visitor_kills, kind
    m = Memory()
    assert note_heists(s, m, [KILL]) == 1 and m.visitor_kills


@test("1 ai-threats note_death: marks only an 'outsider' killer (a beast's kind keeps it unmarked)")
def _():
    s = src("ai-threats.lua")
    i = s.index("function note_death(ev)")
    assert "ev.killer_kind ~= 'outsider'" in s[i:i + 400]


# --- 2. the rescue stair -------------------------------------------------------------------

WS_GAME = r"""
local src = ...
local e = setmetatable({}, {__index = _G})
e.HATCHES = {}
e.BUILDING_FN = function(x, y, z) return e.HATCHES[x .. ',' .. y .. ',' .. z] end
assert(load(src, 'ai-well-safety', 't', e))()
e.BUILDING_FN = function(x, y, z) return e.HATCHES[x .. ',' .. y .. ',' .. z] end
return e
"""


def c_wells(lua, hatch=True, fails=None):
    cells = [{"x": 130, "y": 128, "z": z, "key": "i" if z < 143 else "j"} for z in range(143, 136, -1)]
    rescue = {"cells": [lua.table_from(c) for c in cells], "x": 131, "y": 128, "z": 137}
    if hatch:
        h = {"x": 130, "y": 128, "z": 143}
        if fails:
            h["fails"] = fails
        rescue["hatch"] = lua.table_from(h)
    p = {"id": 27, "kind": "well", "shaft_stairs": lua.table_from([lua.table_from({"x": 1})]),
         "rescue": lua.table_from({k: (lua.table_from(v) if isinstance(v, list) else v) for k, v in rescue.items()})}
    return lua.table_from({"list": lua.table_from([lua.table_from(p)])})


@test("2 rescue_stair_at: the stair's foot (C's cavern entrance 1) is cavern well 27's rescue stair; built or not")
def _():
    lua = runtime()
    W = lua.execute(WS_GAME, src("ai-well-safety.lua"))
    data = c_wells(lua)
    r = W.rescue_stair_at(lua.table_from(["130,128,137"]), data)
    assert py(r) == {"project_id": 27, "x": 130, "y": 128, "z": 143, "built": False}, py(r)
    W.HATCHES["130,128,143"] = lua.table_from({"type": "Hatch", "built": True})
    r = W.rescue_stair_at(lua.table_from([lua.table_from({"x": 130, "y": 128, "z": 137})]), data)
    assert r.built is True
    assert W.rescue_stair_at(lua.table_from(["131,128,137"]), data) is None        # off the stair
    assert W.rescue_stair_at(lua.table_from(["130,128,137"]), c_wells(lua, hatch=False)) is None
    assert W.rescue_stair_at(lua.table_from(["130,128,137"]), c_wells(lua, fails=3)) is None


SURVEY_GAME = r"""
local src = ...
local G = {saved = {}, tiles = {}, mods = {}, rescue = nil}
local e = setmetatable({G = G}, {__index = _G})
e.reqscript = function(n) return G.mods[n] end
e.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
e.df = {global = {cur_year = 1, cur_year_tick = 0, world = {features = {map_features = {}, feature_global_idx = {}}}},
        building = {find = function() return nil end},
        building_type = {Door = 'Door', Hatch = 'Hatch', Wall = 'Wall'},
        feature_init_subterranean_from_layerst = {is_instance = function() return false end}}
e.dfhack = {persistent = {getSiteData = function(k, d) return G.saved[k] or d end,
                          saveSiteData = function(k, v) G.saved[k] = v end},
            units = {getReadableName = function(u) return u.name end, getCitizens = function() return {} end},
            buildings = {findAtTile = function(p) return G.tiles[p.x .. ',' .. p.y .. ',' .. p.z] end},
            maps = {getTileFlags = function() return {} end, getTileBlock = function() return nil end}}
local PROJ = {list = {}}
G.mods['ai-builder'] = {load_projects = function() return PROJ end, projects_read_only = function() return PROJ end,
                        well_shaft_hatches = function() return {} end}
G.mods['ai-gates'] = {GATES = {entrances = {{id = 1, kind = 'cavern', x = 130, y = 128, z = 137,
                                             inside_list = {'130,128,137'}, equipment = {}}}}}
G.mods['ai-well-safety'] = {
    citizens = function() return {} end,
    fort_doors = function() return {} end,
    rescue_stair_at = function(tiles, data) return G.rescue end,
}
assert(load(src, 'ai-threats', 't', e))()
return e
"""


def survey():
    lua = runtime()
    return lua, lua.execute(SURVEY_GAME, module_src("ai-threats.lua"))


def rows(E):
    return {(r["x"], r["y"], r["z"]): r for r in py(E.openings_report(E.load_state(), 0, None))["list"] or []}


@test("2 gather_openings: no rescue stair there, the entrance is an 'open' opening as before")
def _():
    lua, E = survey()
    r = rows(E)
    assert r[(130, 128, 137)]["kind"] == "open" and r[(130, 128, 137)]["source"] == "cavern entrance 1", r


@test("2 gather_openings: its hatch built, no row for the stair (and C's old 'open' row is dropped)")
def _():
    lua, E = survey()
    d = E.load_state()
    E.gather_openings(d, 0, None)
    assert d.openings["130,128,137"].kind == "open"
    E.G.rescue = lua.table_from({"project_id": 27, "x": 130, "y": 128, "z": 143, "built": True})
    E.gather_openings(d, 0, None)
    assert d.openings["130,128,137"] is None


@test("2 gather_openings: its hatch not built yet, the row names the rescue stair and its hatch (rescue_hatch); "
      "the hatch given up later, the row is a plain cavern entrance again")
def _():
    lua, E = survey()
    E.G.rescue = lua.table_from({"project_id": 27, "x": 130, "y": 128, "z": 143, "built": False})
    r = rows(E)[(130, 128, 137)]
    assert r["source"] == "cavern well 27 rescue stair", r
    assert r["rescue_hatch"] == {"x": 130, "y": 128, "z": 143, "project_id": 27}, r
    d = E.load_state()
    E.gather_openings(d, 0, None)
    E.G.rescue = None
    E.gather_openings(d, 0, None)
    o = d.openings["130,128,137"]
    assert o.source == "cavern entrance 1" and o.rescue_hatch is None


@test("2 seal_open_words: an unbuilt rescue hatch is said as waiting on its hatch, not STILL OPEN")
def _():
    from planner_threats import seal_open_words
    hatch = {"x": 130, "y": 128, "z": 137, "kind": "open", "source": "cavern well 27 rescue stair",
             "rescue_hatch": {"x": 130, "y": 128, "z": 143, "project_id": 27}}
    w = seal_open_words({}, [hatch], [], 10)
    assert "STILL OPEN" not in w, w
    assert "cavern well 27 rescue stair at x130 y128 elevation 147" in w and "elevation 153 is not built yet" in w, w
    other = {"x": 5, "y": 6, "z": 7, "kind": "open", "source": "cavern entrance 2"}
    w = seal_open_words({}, [hatch, other], [], 0)
    assert w.startswith("; STILL OPEN: 1 way(s) down") and "x5 y6" in w and "rescue stair" in w, w


@test("2 gates: summary marks the rescue stair; fortify refuses it at once (its hatch is its gate)")
def _():
    wings, works = src("ai-gates-wings.lua"), src("ai-gates-works.lua")
    assert "function rescue_stair_of(e, data)" in wings and "rescue_stair = rescue," in wings
    i = works.index("function fortify(id, style, starts)")
    body = works[i:i + 4000]
    assert "pcall(rescue_stair_of, e)" in body and "rescue_stair = rs" in body
    assert body.index("rescue_stair_of") < body.index("plan_gate(")


def gate_fort(rescue=None):
    s = copy.deepcopy(BASE)
    e = {"id": 1, "kind": "cavern", "x": 130, "y": 128, "z": 137, "width": 1, "equipment": [], "door_spots": 0,
         "bridges_unworked": []}
    if rescue is not None:
        e["rescue_stair"] = rescue
    s["entrances"] = {"scanned": True, "scanned_tick": abs_tick(s), "entrances": [e]}
    return s


def gate_props(s):
    from planner_gates import _gate_rules
    ps, notes = [], []
    _gate_rules(s, Memory(), PLANNER_CONFIG, player_rules(s), False, ps, notes, s["settings"]["traits"])
    return ps, notes


@test("2 planner_gates: a cavern entrance on a rescue stair gets no fortify; an unbuilt hatch is noted")
def _():
    ps, _ = gate_props(gate_fort())
    assert [p for p in ps if p.action.get("entrance_id") == 1], [p.action for p in ps]
    ps, notes = gate_props(gate_fort({"project_id": 27, "x": 130, "y": 128, "z": 143, "built": False}))
    assert not [p for p in ps if p.action.get("entrance_id") == 1], [p.action for p in ps]
    assert any("cavern well 27's rescue stair" in n and "not built yet" in n for n in notes), notes
    ps, notes = gate_props(gate_fort({"project_id": 27, "x": 130, "y": 128, "z": 143, "built": True}))
    assert not [p for p in ps if p.action.get("entrance_id") == 1]
    assert not any("rescue stair" in n for n in notes), notes


# --- 3. dfhack-run with the game closed ---------------------------------------------------

EXE = Path(__file__)          # a file that exists (the probe is skipped for a missing dfhack-run)


class Spawns:
    def __init__(self):
        self.n = 0

    def __call__(self, cmd, **kw):
        self.n += 1
        return subprocess.CompletedProcess(cmd, 0, "ok\n", "")


def with_run(fake, fn):
    real = dfhack.subprocess.run
    dfhack.subprocess.run = fake
    try:
        return fn()
    finally:
        dfhack.subprocess.run = real


@test("3 port_listening: True with a server on the port, False when refused")
def _():
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port = srv.getsockname()[1]
    try:
        assert dfhack.port_listening(port) is True
    finally:
        srv.close()
    assert dfhack.port_listening(port) is False


@test("3 run: nothing listening -> GameNotRunning, dfhack-run never spawned; the probe asked the configured port")
def _():
    seen, fake = [], Spawns()
    d = DFHack(EXE, port=5011, port_probe=lambda p: seen.append(p) or False)
    try:
        with_run(fake, lambda: d.run("ai-bridge", "status"))
        raise AssertionError("no error")
    except GameNotRunning as e:
        assert "5011" in str(e)
    assert fake.n == 0 and seen == [5011]


@test("3 run: the port listening, or the probe erring or unsure (fail open): dfhack-run spawned as before")
def _():
    def boom(p):
        raise RuntimeError("probe broke")
    for probe in (lambda p: True, lambda p: None, boom):
        fake = Spawns()
        assert with_run(fake, lambda: DFHack(EXE, port_probe=probe).run("x")) == "ok\n" and fake.n == 1


@test("3 run: no probe for PROBE_AFTER_OK_S after an answer; the default port 5000 (DFHACK_PORT if set)")
def _():
    seen, fake = [], Spawns()
    d = DFHack(EXE, port_probe=lambda p: seen.append(p) or True)
    with_run(fake, lambda: [d.run("x") for _ in range(3)])
    assert fake.n == 3 and len(seen) == 1, (fake.n, seen)
    import os
    keep = os.environ.pop("DFHACK_PORT", None)
    try:
        assert seen == [5000] and DFHack(EXE).probe_port() == 5000
        os.environ["DFHACK_PORT"] = "5123"
        assert DFHack(EXE).probe_port() == 5123 and DFHack(EXE, port=5011).probe_port() == 5011
    finally:
        os.environ.pop("DFHACK_PORT", None)
        if keep is not None:
            os.environ["DFHACK_PORT"] = keep


@test("3 run: 'auto' probes nothing while subprocess.run is faked (the old tests), nor for a missing dfhack-run")
def _():
    fake = Spawns()
    assert with_run(fake, lambda: DFHack(EXE).run("x")) == "ok\n" and fake.n == 1
    d = DFHack(Path("/nonexistent/dfhack-run"), port_probe=lambda p: False)
    assert d.game_down() is False


if __name__ == "__main__":
    finish()
