"""(0.118y) The way in of 27 Dec, armies 3 and 8: "every gate was shut", and the hatch on the stair at x133 y127, booked as shut,
was no more (the map of the entrances drawn 186 ticks after the breach: "closed": true, "equipment": []). Booked as shut it was
taken for a shut gate by every rule that asks, till the siege was over.

    python tests/test_118y_defence_brokengate.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import planner_siege_watch as SW  # noqa: E402
import test_1094_breachwatch as BW  # noqa: E402
import test_k48_gate_halt as K  # noqa: E402
from defence_world import World  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402


@test("a scan: a way in with no gate left on it is booked as shut no more; one whose outer bridge stands stays booked")
def _():
    L, M = K.gates_world()
    L.execute("""
      local G = M.GATES
      local function ent(id, x, eq, outer) return {id = id, kind = 'surface', x = x, y = 8, z = 0, inside_list = {}, outs = {}, equipment = eq, outer = outer} end
      G.entrances = {ent(1, 10, {{id = 7, kind = 'hatch'}}), ent(2, 20, {{id = 20, kind = 'hatch'}}, {{id = 8, kind = 'bridge'}}), ent(3, 30, {{id = 21, kind = 'hatch'}})}
      G.closed, G.opening = {[1] = true, [2] = true, [3] = true}, {[1] = true}
      NEW = {ent(1, 10, {}), ent(2, 20, {}, {{id = 8, kind = 'bridge'}}), ent(3, 30, {{id = 21, kind = 'hatch'}})}
      M.find_entrances = function() return NEW, {}, 0 end
      M.gate_buildings = function() return {} end
      M.fort_starts = function(s) return s end
      M.pick_levers, M.drive_levers, M.cut_survey = function() end, function() end, function() end""")
    M.scan_map(1 * 403200 + 6000)
    G = M.GATES
    assert G.closed[1] is None and G.opening[1] is None, "nothing stands there"
    assert G.closed[2] is True and G.closed[3] is True


def booked(g, broken=False):
    g.W.G.GATES.closed[1] = True
    g.W.env.df.building.find(7).door_flags.forbidden = True
    if broken:
        g.W.b[7] = None


@test("the game's watch: booked as shut and broken is not shut; it names the way in, and a gate just found gone doesn't blind it")
def _():
    g = BW.Game()
    booked(g)
    g.foe(1, 30)
    g.W.run(1300)
    r = g.seen()[0]
    assert r["shut"] is True and "ways" not in r, r
    g = BW.Game()
    booked(g, broken=True)
    g.W.G.GATES.scanned, g.W.G.GATES.gone_ids = False, g.L.table_from({7: True})      # (ai-gates-watch-look: a new map asked for)
    g.foe(1, 30)
    g.W.run(1300)
    assert g.seen(), "nobody saw who came in by the broken gate"
    r = g.seen()[0]
    assert r["shut"] is False and BW.RS.py(r["ways"]) == [{"x": 108, "y": 149, "z": 170, "why": "gone"}], r


@test("the brain says by which way in; a gate opened once and left open is opened once")
def _():
    m = Memory()
    rec = {"id": 1, "ids": [1], "most": 1, "x": 137, "y": 125, "z": 165, "shut": False, "ways": [{"x": 133, "y": 127, "z": 165, "why": "gone"}]}
    s, t = BW.state(14.05, rec, foes=5)
    rec["tick"] = t - 100
    SW.note_siege_watch(s, m, PLANNER_CONFIG)
    e, = SW.siege_journal(m)
    assert "x133 y127 z165 has no gate any more" in e["text"], e["text"]
    m = Memory()
    for i, shut in enumerate((True, False, False, False, True, False)):
        s, _t = BW.state(14 + i / 10, foes=5)
        s["entrances"]["entrances"] = [{"id": 1, "x": 1, "y": 1, "z": 1, "kind": "surface", "closed": shut, "equipment": [{"id": 7}]}]
        SW.note_siege_watch(s, m, PLANNER_CONFIG)
    assert m.holdfast["siege_watch"]["gates"]["1"]["opened"] == 2, m.holdfast["siege_watch"]["gates"]


@test("the brain's own look: a way in with nothing on it is no shut gate")
def _():
    m = Memory()
    s, _t = BW.state(14.05, inside=1, foes=5)
    s["entrances"]["entrances"] = [{"id": 1, "x": 1, "y": 1, "z": 1, "kind": "surface", "closed": True, "equipment": []}]
    SW.note_siege_watch(s, m, PLANNER_CONFIG)
    e = next(e for e in SW.siege_journal(m) if e["what"] == "siege_breach")
    assert e["gates_shut"] is False, e


finish()
