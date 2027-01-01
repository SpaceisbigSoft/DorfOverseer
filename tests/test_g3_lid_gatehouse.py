"""(G3) A, 2 Dec 2026 08:51 (0.105.149): a forgotten beast on the map; destroyer_gate
asked a drawbridge (fortify_entrance) for both surface ways in, entrance 2 at
x88 y153 z168 and entrance 3 at x108 y149 z170, each the top of an up/down stair
under a hatch, and both were refused ("the way in ... is a stair updown, which
walls and doors can't stand on; a hatch is built or planned ...: it is this
entrance's gate"). Entrance 3's gatehouse had stood (y256) and was gone, but
memory.gatehouses still held it, so it was never asked again and the embark
wagon in its new way never taken down. Now (brain/planner_gatehouse_lid.py):
- a lost gatehouse is asked again (gate_retry_ticks after it was built, at
  most GATEHOUSE_REBUILDS times), in peacetime by the gatehouse rule too;
- a stair under a hatch never gets the drawbridge: its gatehouse, or a note;
- the wagon's take-down is an answer to wait (lua: waiting = true), not a
  refusal the attempt ledger backs off from; a removal job already ordered
  is not ordered twice (lua take_down_wagon).

    python tests/test_g3_lid_gatehouse.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, skip  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
from planner import Memory, PLANNER_CONFIG, plan, record  # noqa: E402
import planner_gates as PG  # noqa: E402
import planner_holdfast as HF  # noqa: E402
import planner_gatehouse_lid as GL  # noqa: E402
from planner_attempts import outcome_of  # noqa: E402
from planner_core import abs_tick, Proposal  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

CFG = dict(PLANNER_CONFIG)
BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))

# A's two ways in as its scan said them (2 Dec, 0.105.149)
A_TWO = {"bridges_unworked": [], "closed": True, "closing": False, "door_spots": 0,
         "equipment": [{"id": 220, "kind": "hatch", "lever_away": False, "levers": []}],
         "gatehouse": "possible", "id": 2, "kind": "surface", "lid": True, "sealed": True, "width": 1,
         "x": 88, "y": 153, "z": 168}
A_THREE = {"bridges_unworked": [], "closed": True, "closing": False, "door_spots": 0,
           "equipment": [{"id": 204, "kind": "hatch", "lever_away": True, "levers": [211]}],
           "gatehouse": "wagon",
           "gatehouse_why": "the embark wagon stands where its walls go (it is taken down first)",
           "id": 3, "kind": "surface", "lid": True, "sealed": True, "width": 1, "x": 108, "y": 149, "z": 170}
BEAST = {"id": 901, "name": "Ilral the Forgotten Beast", "great_danger": True, "destroyer": True,
         "kinds": ["ForgottenBeast"], "can_reach_dwarves": False, "layer": "upper_levels", "invader": False,
         "size": 3_000_000, "pos": {"x": 30, "y": 30, "z": 171}, "distance_to_nearest_dwarf": 90,
         "levels_from_nearest_dwarf": 0}
STAIR_REFUSAL = ("the way in at x88 y153 is a stair updown, which walls and doors can't stand on; a hatch is "
                 "built or planned at x88 y153 z169: it is this entrance's gate, so no wall line goes further in")


def fort(ents=None, threats=()) -> dict:
    s = copy.deepcopy(BASE)
    s["others_on_map"]["threats"] = [copy.deepcopy(t) for t in threats]
    s["others_on_map"]["threats_that_can_reach_dwarves"] = 0
    s["entrances"]["entrances"] = copy.deepcopy(ents if ents is not None else [A_TWO, A_THREE])
    s["entrances"]["citizens_outside"] = 0
    s["entrances"]["stranded"] = []
    s["entrances"]["free_mechanisms"] = 5
    s["entrances"]["scanned"] = True
    return s


def a_memory(years_ago: int = 250) -> Memory:
    m = Memory()
    m.chronicle = {"entries": [{"y": BASE["date"]["year"] - years_ago, "d": "1 Granite", "k": "founded",
                                "t": "the AI overseer began keeping this fort's memory"}], "years": {}}
    m.gatehouses["108,149,170"] = {"tick": 1, "bridge": {"x": 108, "y": 152, "z": 170}, "dir": "gx"}
    return m


def kinds(props):
    return [(p.action.get("type"), p.action.get("entrance_id")) for p in props if isinstance(p.action, dict)]


@test("A 2 Dec (beast on the map): destroyer_gate asks the gatehouse, never the drawbridge on a stair; "
      "entrance 3's lost gatehouse is asked again, past the wagon")
def _():
    s, m = fort(threats=[BEAST]), a_memory()
    props, notes = [], []
    HF._destroyer_gate_rule(s, CFG, props, notes, m)
    assert kinds(props) == [("build_gatehouse", 2)], kinds(props)
    # entrance 2's gatehouse refused lately: entrance 3's (built once, gone) comes next, the wagon first
    now = abs_tick(s)
    m.gate_failures["gatehouse:88,153,168"] = "no open ground in front of the bridge at x88 y157"
    m.gate_failure_ticks["gatehouse:88,153,168"] = now
    props, notes = [], []
    HF._destroyer_gate_rule(s, CFG, props, notes, m)
    assert kinds(props) == [("build_gatehouse", 3)], kinds(props)
    assert "embark wagon" in props[0].reason
    assert any("x88 y153" in n and "refused" in n and "drawbridge can't stand" in n for n in notes), notes
    # both waiting (the wagon being taken down): nothing asked, no fortify_entrance at all
    m.gate_failures["gatehouse:108,149,170"] = "the embark wagon stands where the gatehouse goes: it is being taken down"
    m.gate_failure_ticks["gatehouse:108,149,170"] = now
    props, notes = [], []
    HF._destroyer_gate_rule(s, CFG, props, notes, m)
    assert not props, kinds(props)
    assert any("x108 y149" in n and "being taken down" in n for n in notes), notes
    # an old drawbridge refusal in the walls book (as A's) asks nothing either
    props, notes = [], []
    HF._destroyer_gate_rule(fort([dict(A_TWO, gatehouse="none", gatehouse_why="no room")], [BEAST]),
                            CFG, props, notes, m)
    assert not props and any("no gatehouse fits" in n for n in notes), (kinds(props), notes)


@test("a stair under a hatch with no room for a gatehouse: no drawbridge asked, said why; "
      "a way in that is no stair keeps its drawbridge try")
def _():
    lone = dict(A_TWO, gatehouse="none", gatehouse_why="no room for a gatehouse round the hatch: west: no wall")
    plain = {"bridges_unworked": [], "closed": False, "closing": False, "door_spots": 0,
             "equipment": [{"id": 357, "kind": "door", "lever_away": False, "levers": []}],
             "id": 4, "kind": "surface", "sealed": True, "width": 1, "x": 131, "y": 130, "z": 167}
    props, notes = [], []
    HF._destroyer_gate_rule(fort([lone, plain], [BEAST]), CFG, props, notes, Memory())
    assert kinds(props) == [("fortify_entrance", 4)], kinds(props)
    assert props[0].action["style"] == "drawbridge"
    assert any("no gatehouse fits" in n and "west: no wall" in n for n in notes), notes


@test("gatehouse_wanted: a gatehouse built here and gone is asked again after the wait, at most "
      "GATEHOUSE_REBUILDS times; one standing or built lately is not")
def _():
    s, m = fort(), a_memory()
    now = abs_tick(s)
    e3 = s["entrances"]["entrances"][1]
    assert PG.gatehouse_wanted(s, m, CFG, e3, now)
    m.gatehouses["108,149,170"]["tick"] = now - 1200               # built a day ago: the scan may lag
    assert not PG.gatehouse_wanted(s, m, CFG, e3, now)
    m.gatehouses["108,149,170"] = {"tick": 1, "builds": GL.GATEHOUSE_REBUILDS}
    assert PG.gatehouse_wanted(s, m, CFG, e3, now)
    m.gatehouses["108,149,170"] = {"tick": 1, "builds": GL.GATEHOUSE_REBUILDS + 1}
    assert not PG.gatehouse_wanted(s, m, CFG, e3, now)
    assert not GL.gatehouse_rebuild_ok({"tick": 1}, dict(e3, gatehouse="standing"), now, CFG)
    assert not GL.gatehouse_rebuild_ok({"tick": 1}, dict(e3, gatehouse="none"), now, CFG)


@test("record: a gatehouse built counts its builds (a near record of the same gate merged in)")
def _():
    s, m = fort(), a_memory()
    p = Proposal("destroyer_gate", {"type": "build_gatehouse", "entrance_id": 3, "kind": "cage", "count": 0}, "x", 1)
    record([(p, {"ok": True, "bridge": {"x": 108, "y": 152, "z": 170}, "dir": "gx"})], s, m)
    assert m.gatehouses["108,149,170"]["builds"] == 2, m.gatehouses
    gh = {"107,150,170": {"tick": 1, "builds": 2}, "88,153,168": {"tick": 1}}
    assert GL.gatehouse_builds(gh, "108,149,170") == 2 and "107,150,170" not in gh and "88,153,168" in gh
    assert GL.gatehouse_builds({}, "108,149,170") == 0


@test("peacetime (A, no danger, 250 years on): the gatehouse rule asks the lost gatehouse again")
def _():
    s, m = fort([A_THREE]), a_memory()
    props, _ = plan(s, m)
    g = [p for p in props if isinstance(p.action, dict) and p.action.get("type") == "build_gatehouse"]
    assert len(g) == 1 and g[0].rule == "destroyer_gate" and g[0].action["entrance_id"] == 3, kinds(props)
    assert "embark wagon" in g[0].reason
    assert not [p for p in props if isinstance(p.action, dict) and p.action.get("type") == "fortify_entrance"
                and p.action.get("entrance_id") == 3]


@test("the wagon's take-down answer (waiting) is not counted a refusal by the attempt ledger, "
      "and still holds the gatehouse for the wagon's wait")
def _():
    r = {"ok": False, "wagon": True, "wagons": 1, "waiting": True,
         "error": "the embark wagon stands where the gatehouse goes: it is being taken down; the gatehouse follows"}
    assert outcome_of(r) is None
    s, m = fort([A_THREE]), a_memory()
    p = Proposal("destroyer_gate", {"type": "build_gatehouse", "entrance_id": 3, "kind": "cage", "count": 0}, "x", 1)
    record([(p, r)], s, m)
    assert m.gate_failures["gatehouse:108,149,170"].startswith(PG.GATEHOUSE_WAGON)
    assert not PG.gatehouse_wanted(s, m, CFG, s["entrances"]["entrances"][0], abs_tick(s) + 1200)


@test("a wagon claim keeps elective reinforcement waiting and leaves the destroyer gatehouse eligible")
def _():
    s, m = fort([dict(A_TWO, gatehouse_wagon_conflict=True)], [BEAST]), a_memory()
    s["entrances"]["free_mechanisms"] = 10
    now = abs_tick(s)
    e, = s["entrances"]["entrances"]
    p = Proposal("gatehouse", {"type": "build_gatehouse", "entrance_id": 2, "reinforce": True}, "x", 6)
    reply = {"ok": False, "waiting": True, "wagon_conflict": True, "error": "the wagon road is in the way"}
    record([(p, reply)], s, m)
    assert "gatehouse:88,153,168" not in m.gate_failures
    traits = {"fortification": CFG["gatehouse_fortification"]}
    props = []
    PG._gatehouse_rule(s, m, dict(CFG, gate_reinforcement_on=True), [e], now, traits, props)
    assert not props
    PG._gatehouse_rule(s, m, dict(CFG, gate_reinforcement_on=False), [e], now, traits, props)
    assert kinds(props) == [("build_gatehouse", 2)] and "reinforce" not in props[0].action
    m.gate_failures["gatehouse:88,153,168"] = "no room for a gatehouse round the hatch: west: x88 y153 is on the wagon road"
    m.gate_failure_ticks["gatehouse:88,153,168"] = now
    props = []
    HF._destroyer_gate_rule(s, CFG, props, [], m)
    assert kinds(props) == [("build_gatehouse", 2)] and "reinforce" not in props[0].action


# --- the bridge (lua) ----------------------------------------------------------------------

WAGON_HARNESS = r"""
local src = ...
local env = setmetatable({}, {__index = _G})
assert(load(src, 'ai-gates', 't', env))()
local calls = {}
env.df = {job_type = {DestroyBuilding = 48, ConstructBuilding = 47}}
env.dfhack = setmetatable({buildings = {deconstruct = function(b) table.insert(calls, b.id) return b.instant end}},
                          {__index = dfhack})
return env, calls
"""


@test("lua take_down_wagon: a removal already ordered is not ordered twice (a suspended one let go on); "
      "otherwise ordered: 'queued', or 'gone' when taken down at once")
def _():
    if LuaRuntime is None:
        skip("needs lupa")
        return
    lua = LuaRuntime(unpack_returned_tuples=True)
    M, calls = lua.execute(WAGON_HARNESS, module_src("ai-gates.lua"))
    job = lua.table_from({"job_type": 48, "flags": lua.table_from({"suspend": True})})
    w = lua.table_from({"id": 5, "jobs": lua.table_from({1: job})})
    assert M.take_down_wagon(w) == "queued" and not job.flags.suspend
    assert len(list(calls.values())) == 0
    w2 = lua.table_from({"id": 6, "jobs": lua.table_from({})})
    assert M.take_down_wagon(w2) == "queued" and list(calls.values()) == [6]
    w3 = lua.table_from({"id": 7, "instant": True})
    assert M.take_down_wagon(w3) == "gone"


if __name__ == "__main__":
    finish()
