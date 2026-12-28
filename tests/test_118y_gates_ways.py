"""(0.118y, gates) The outside reader's findings on gates, levers and the way out (27 Dec), those that were true:
the waiter that lost its end, a gate asked for behind a squad out there, a bridge left up that turned the player's,
the second try at the same gate, newcomers hidden behind twelve soldiers.

    python tests/test_118y_gates_ways.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

harness.finish = lambda *a: None
need = need_lua
import test_109_shutout_replay as TR  # noqa: E402
import test_111_gatekeep_race as RA  # noqa: E402
import test_r47_surface_dangers as SD  # noqa: E402
import test_r47_way_out as WO  # noqa: E402
harness.finish = finish
t = TR.t


@test("a waiter the waiter makes itself (the entrance's first tile moved by a scan) has an end, and its look goes on")
def _():
    E, G, F, env = TR.stage()
    e = E.GATES.entrances[1]
    assert not E.open_entrance(1).ok
    assert len(list(F.ST.wait.keys())) == 1
    old = (e.x, e.y, e.z)
    k = next(iter(e.outs.keys()))
    e.x, e.y, e.z = E.unkey(k)
    assert (e.x, e.y, e.z) != old
    G.advance(200)
    assert F.ST.error is None, F.ST.error
    assert all(w["until"] for w in F.ST.wait.values())


@test("a soldier with an order outside, the gate shut on him, a goblin seen as coming: opened, as `hold` would keep it open")
def _():
    def ask(target):
        E, G, F, R = RA.rig(foe=30, comes=False, foe_pace=1000)
        RA.gone(G)
        F.SWITCH.race = True
        RA.squad(E, x=RA.HATCH + 29, target=target)
        return E.open_entrance(1)
    assert ask(901).ok
    r = ask(999)                                 # (no such order: as before)
    assert not r.ok and r.race, dict(r)


@test("way_out: a bridge left up for whoever stands by it stays the AI's; one whose lever was pulled is let go")
def _():
    L, env = WO.way_world()
    L.execute("G.GATES.mine = {[7] = true, [8] = true}; HOLD = true")
    r = env.open_way(1, L.eval("{instant = true}"))
    assert r.waiting == 1 and L.eval("B[8].gate_flags.raised") is True
    assert L.eval("G.GATES.mine[8]") is True and L.eval("G.GATES.mine[7]") is None
    L.execute("HOLD = false")
    env.open_way(1, L.eval("{instant = true}"))
    assert L.eval("G.GATES.mine[8]") is None


@test("way_out: the second try goes to another gate of the AI's where there is one")
def _():
    import planner_way_out as pw

    def ask(tries, gates):
        s = {"date": {"year": 251, "tick": 5521}, "missions": {}, "others_on_map": {"threats_that_can_reach_dwarves": 0},
             "settings": {"traits": {}}, "entrances": {"entrances": [], "stranded": []},
             "way_out": {"known": True, "open": False, "inside_group": 1500, "edge_groups": 1, "nearest_entrances": gates,
                         "shut_by": [{"entrance": g, "id": 80 + g, "kind": "bridge", "raised": True, "ai": True} for g in gates],
                         "cause": {"invaders": 0, "great": 0, "seen": 0}}}
        props = []
        pw._way_out_rule(s, pw.PLANNER_CONFIG, props, [], SimpleNamespace(way_out={"tries": tries}, way_in={}, second_way={}))
        return props[0].action["id"]
    assert (ask(0, [2, 5]), ask(1, [2, 5]), ask(1, [2])) == (2, 5, 2)


@test("near gates: twelve soldiers far out do not hide a newcomer who belongs in the burrow")
def _():
    lua, env, w = SD.lua_world(SD.NG_FAKE, "ai-near-gates.lua")
    for i in range(1, 15):
        w.cit(SD.T(lua, {"id": i, "pos": {"x": 180, "y": 180, "z": 101}, **({"squad": 4} if i < 14 else {})}))
    r = SD.py(env.status(None))
    assert r["far_total"] == 14 and len(r["far"]) == 12
    assert [f["id"] for f in r["far"] if not f.get("member") and not f.get("skip")] == [14], r["far"]


finish()
