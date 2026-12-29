"""(0.119 review) What two outside readers found in the beasts' rules, 28 Dec: the gates lifted with a titan behind the raised bridges,
another rule's squads sent out before the civilians were in, the days out counted anew, a second beast joining the first one's odds, the
stuck gate worked for a messenger 135 tiles off, a hill's goblins no enemy to the bridge below, a troll's six hours by a goblin's clock.

    python tests/test_119_gbeasts_review.py
"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, test  # noqa: E402
_test, harness.test = harness.test, (lambda name, *_a, **_k: (lambda f: f))
_finish, harness.finish = harness.finish, (lambda *a, **k: None)
with contextlib.redirect_stdout(io.StringIO()):
    import test_119_fcross1_beasts as X  # noqa: E402
    import test_item2_gate_near_bridge as B  # noqa: E402
    import test_119_ebeast_lure as L  # noqa: E402
    import test_item11_gate_rescue as R  # noqa: E402
harness.test, harness.finish = _test, _finish
import planner_alarm as PA  # noqa: E402
import planner_beast_below as BB  # noqa: E402
import planner_beast_gate as BG  # noqa: E402
import planner_shut_in as SI  # noqa: E402
from planner_core import Proposal, abs_tick  # noqa: E402
from planner_gate_rescue import far_out, outside_rescue  # noqa: E402
from planner_military_threats import threat_power  # noqa: E402

T, E, CFG, DAY, titan, fort = X.T, X.E, X.CFG, X.T.DAY, X.titan, X.fort


def order(ids, sid=1):
    return Proposal("squad_attack", {"type": "squad_orders", "squad_id": sid, "kill": list(ids)}, "another rule's", 0)


@test("the alarm down at its cap for one far goblin, a titan far off behind raised bridges alone: the gates stay shut (red before)")
def _():
    f = X.play(X.calm(30.0), 0, 6, [titan(destroyer=True)], ways=X.BRIDGE)
    far = dict(titan(destroyer=True), can_reach_dwarves=False, distance_to_nearest_dwarf=150, pos={"x": 400, "y": 400, "z": 173})
    gob = dict(T.SC.army(1, 150, reach=True)[0], pos={"x": 400, "y": 10, "z": 173}, distance_to_nearest_dwarf=150)

    def lift(rows):
        s = dict(f.s, civ_alert=False, others_on_map={"threats": rows, "threats_that_can_reach_dwarves": 1})
        s["entrances"] = dict(f.s["entrances"], armed=True, entrances=[dict(e, closed=True) for e in f.s["entrances"]["entrances"]])
        s["beast_held"] = [8000]
        f.m.alarm_gov, f.m.atlas["lockdown"] = {"reach_capped": abs_tick(s)}, {"new": abs_tick(s) - DAY}
        return PA.reach_raise_held(s, f.m, CFG, [gob["id"]]), PA.reach_gates_lift(s, f.m, CFG, [gob["id"]])
    held, gates = lift([gob, far])
    assert held and gates == "", gates
    assert lift([gob])[1], "the goblin alone, far off: they open as before"


@test("other rules' kill orders while it is looked at, and till the civilians are in: none behind raised bridges; by a hatch, or in reach: kept (red before)")
def _():
    f = fort()
    f.look(0, [titan(destroyer=True)])
    f.m.holdfast.pop(BG.KEY, None)

    def left(ways, reach=False, civ=None, look=True):
        s = dict(f.s, civ_alert=civ, others_on_map={"threats": [titan(destroyer=True, reach=reach, can_reach_dwarves=reach)]})
        s["entrances"] = dict(f.s["entrances"], scanned=True, armed=True, citizens_outside=2, entrances=[
            dict(e, closed=True, equipment=ways, outer=[], bridges_unworked=[]) for e in f.s["entrances"]["entrances"]])
        f.m.holdfast.pop(BG.KEY, None)
        BG.note(s, f.m, CFG)
        if not look:
            f.m.holdfast[BG.KEY]["since"] -= 600
            BG.note(s, f.m, CFG)
            assert BG.record(f.m)["mode"] == "go", BG.record(f.m)
        else:
            assert BG.record(f.m).get("mode") is None, BG.record(f.m)
        got = BG.rule(s, f.m, CFG, [order([8000]), order([8000, 77], 2)], [])
        return sorted((p.action["squad_id"], *p.action["kill"]) for p in got if p.action["type"] == "squad_orders")
    hatch = [{"id": 5, "kind": "hatch"}]
    assert left(X.BRIDGE) == [(2, 77)], left(X.BRIDGE)
    assert left(X.BRIDGE, look=False) == [(2, 77)] and left(X.BRIDGE, civ=True, look=False) == [(2, 77)]
    assert left(hatch) == [(1, 8000), (2, 8000, 77)] and left(X.BRIDGE, reach=True) == [(1, 8000), (2, 8000, 77)]


@test("out of sight for one report with the squads still out: the days out go on, and home after six (red before)")
def _():
    f = E.play(fort(), 0, 1.5, titan())
    assert f.out() == 4 and BG.record(f.m)["mode"] == "go"
    s, now = f.s, abs_tick(f.s)
    s["military"] = dict(s["military"], squads=[dict(q, kill_ids=[8000], ai_orders=1) for q in s["military"]["squads"]])
    f.m.holdfast[BG.KEY]["out"] = now - 5 * DAY
    for _i in range(2):
        BG.note(dict(s, others_on_map={"threats": []}), f.m, CFG)
        assert not BG.record(f.m).get("mode")
    near = dict(s, others_on_map={"threats": [titan(distance_to_nearest_dwarf=90)]})
    BG.note(near, f.m, CFG)
    r = BG.record(f.m)
    assert r["mode"] == "go" and r["out"] == now - 5 * DAY and r["men"] and "trip" not in r, r
    f.m.holdfast[BG.KEY]["out"] -= DAY
    BG.note(near, f.m, CFG)
    assert BG.record(f.m)["mode"] == "hold" and "rest" in BG.record(f.m), BG.record(f.m)


@test("squads about to go at an ettin and a titan comes beside it: judged at the bar for going, not at three quarters of it (red before)")
def _():
    foe = titan(destroyer=True)
    second = titan(destroyer=True, id=8001)
    need = threat_power(foe) + threat_power(second)
    f = fort(need * 1.1)
    X.play(f, 0, 0.5, [foe])
    assert BG.record(f.m)["mode"] == "go", BG.record(f.m)
    for q in f.sq:
        q["kill"] = []
    s = dict(f.s, others_on_map={"threats": [dict(t, can_reach_dwarves=False) for t in (foe, second)]})
    s["military"] = dict(s["military"], squads=[dict(q, kill_ids=[], ai_orders=0, orders=0) for q in s["military"]["squads"]])
    f.m.holdfast[BG.KEY] = {k: v for k, v in BG.record(f.m).items() if k not in ("out", "who", "men")}
    s["entrances"] = dict(s["entrances"], armed=True, entrances=[dict(e, closed=True) for e in s["entrances"]["entrances"]])
    BG.note(s, f.m, CFG)
    r = BG.record(f.m)
    assert r["mode"] == "hold" and 1.0 < r["r"] < 1.25 and "too strong" in r["why"], r


@test("the entrances not read while it is held, or the day of an old line unread: no rule falls over (red before)")
def _():
    f = X.play(fort(30.0), 0, 2, [titan()])
    f.m.holdfast[BG.KEY]["off"] = abs_tick(f.s)
    s = {k: v for k, v in f.s.items() if k != "entrances"}
    assert BG.rule(s, f.m, CFG, [order([8000])], []) == []
    f.m.ext["beastgate"] = {"told": ["hold", "x", BG.record(f.m)["name"], None]}
    assert BG.journal(f.s, f.m)


@test("the gate to be opened as a lure: the alarm need not come down for that one; asked seven times and never opened: no more (red before)")
def _():
    foe = T.beast(**E.ETTIN)
    f = E.play(fort(20.0), 0, 3, foe)
    c = dict(CFG, beastgate_lure_on=True)
    s = E.trapped(dict(f.s, civ_alert=True))
    BG.note(s, f.m, c)
    assert BG.record(f.m)["mode"] == "trap" and BG.held_ids(f.m) == set()
    n = 0
    for _i in range(20):
        BG.note(s, f.m, c)
        got = []
        BG.lure(s, SimpleNamespace(memory=f.m, cfg=c, now=abs_tick(s)), got, [])
        n += len(got)
        f.m.holdfast[BG.KEY].pop("asked", None)
    assert n == 7 and BG.record(f.m)["mode"] == "hold" and BG.held_ids(f.m) == {8000}, (n, BG.record(f.m))


@test("a stuck gate with an army about: not worked for one 135 tiles off; near it, or the enemy all under the ground: as before (red before)")
def _():
    s = R.fort(stranded=1, gate_danger=60, danger_near=100)
    foe = s["others_on_map"]["threats"][0]
    s["others_on_map"] = {"threats": [dict(foe, id=900 + i, invader=True, great_danger=False) for i in range(20)], "threats_that_can_reach_dwarves": 20}
    row, pc = s["entrances"]["stranded"][0], R.PIECE
    row.update(x=108 + 135)
    ok, why = outside_rescue(s, pc, [row], CFG)
    assert not ok and "far from the gate" in why, (ok, why)
    assert outside_rescue(s, pc, [row, dict(row, x=115)], CFG)[0]
    assert far_out(s, [row], CFG) == [row]
    row.pop("gate_danger")
    assert far_out(s, [row], CFG) == [], "seen, and none with a way to the gate"
    row.pop("danger_near")
    assert far_out(s, [row], CFG) == [row], "an army nobody sees: shut"
    assert far_out(s, [dict(row, danger_sealed=True)], CFG) == []


@test("goblins on the hill over a surface gate's bridge: one of ours beside it holds it no more; under rock, or no gate of the fort's: he does (red before)")
def _():
    for up, sub, kind, pulls in ((6, False, "surface", [137]), (6, True, "surface", []), (6, False, "cavern", []), (13, False, "surface", [])):
        L_E, G = B.bridge_rig()
        B.LUA.execute("function rock(sub) return function() return {subterranean = sub, feature_global = false} end end")
        L_E.dfhack.maps.getTileFlags = B.LUA.globals().rock(sub)
        L_E.GATES.entrances[1].kind = kind
        B.unit(G, 107, 149, 171)
        B.unit(G, 100, 149, 171 + up, own=False, danger=True)
        B.close(L_E)
        assert B.pulls(G) == pulls, (up, sub, kind, B.pulls(G))


@test("the lure's gate shut again: its lever pulled at once, not by a dwarf out of the shelter (red before)")
def _():
    env, W = L.rig()
    seen = L.LuaRuntime  # noqa: F841
    env.load("""local W = ...; local was = W.G.set_entrance
        W.pulls = {}
        W.G.set_entrance = function(e, close, o) W.pulls[#W.pulls + 1] = (close and 'shut' or 'open') .. tostring(W.G.GATES.pull_now) return was(e, close, o) end""")(W)
    assert W.ask(True)["ok"] and W.ask(False)["ok"]
    assert list(W.pulls.values()) == ["opennil", "shuttrue"] and W.G.GATES.pull_now is None, list(W.pulls.values())


@test("archers strong enough only with those who must stay at home: more are asked for (red before)")
def _():
    s = {"date": {"year": 250, "tick": 1000}, "threats": {"sealed": {"all caverns": {"days": 200}}}, "hunt": {
        "targets": [{"id": 5, "name": "Alu", "great_danger": True, "region": "cavern", "flier": True, "seen_ticks": 200 * DAY, "size": 1000}],
        "squads": [{"id": 1, "at_home": True, "soldiers": 8, "power": 900.0, "melee_power": 0.0, "ranged_power": 900.0, "ranged": 8, "ranged_ready": 8}]}}
    j = BB.judge(s, None, CFG, s["hunt"]["targets"][0])
    if not j["shot"] or j["ok"] or j["r"] < j["bar"]:
        raise AssertionError(j)
    m = SimpleNamespace(ranged_need={})
    BB.note(s, m, CFG)
    assert "Alu" in m.ranged_need.get("why", ""), m.ranged_need


@test("the Monastery: a goblin six days outside and a troll come today: the troll's own six hours first (red before)")
def _():
    f = fort()
    f.base["settings"].update(attack_policy="never", preset="Monastery")
    gob = dict(T.SC.army(1, 60, reach=False)[0], id=77)
    troll = T.beast(great_danger=False, kinds=[], destroyer=True, invader=True, name="troll", size=200000, distance_to_nearest_dwarf=90)
    X.play(f, 0, 6, [gob])
    s, now = f.s, abs_tick(f.s)

    def ask(days, rows=(gob, troll)):
        f.m.ext[SI.KEY] = {"foes": {"77": [now - 6 * DAY, now], "8000": [now - int(days * DAY), now]}}
        s2 = dict(s, others_on_map={"threats": [dict(t, can_reach_dwarves=False) for t in rows]}, settings=dict(s["settings"]))
        return SI.note(s2, f.m, CFG)
    assert ask(0) == "" and ask(0.3) and ask(0, (gob,)) == ""


if __name__ == "__main__":
    finish()
