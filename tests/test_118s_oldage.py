"""(0.118s) What two outside readers found in the code an old fort's years stand on, and what the clearing of field clothes may take.

    python tests/test_118s_oldage.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import planner_holdfast as H  # noqa: E402
import planner_war_hold as WH  # noqa: E402
import scenario_siege as SC  # noqa: E402
import test_118q_oldage_field as Q  # noqa: E402
from planner import PLANNER_CONFIG as CFG, Memory  # noqa: E402
from planner_core import abs_tick  # noqa: E402

DAY = 1200


@test("field clothes: a dead dwarf's own, the fort's dead's, a named one, one made here, at the depot, in a shop, in the dump, hidden: all stay")
def _():
    lua, env, w = Q.world()
    for _i in range(30):
        Q.gear(lua, w, forbid=False, flags={"foreign": True})
    w.dump(50, 10, 10, 150)
    dead = lua.table_from({"dead": True})
    far = {"foreign": True}
    stay = [Q.gear(lua, w, forbid=False, owner=dead, flags={**far, "owned": True}),
            Q.gear(lua, w, forbid=False, flags={**far, "dead_dwarf": True}),
            Q.gear(lua, w, forbid=False, flags={**far, "artifact_mood": True}),
            Q.gear(lua, w, forbid=False, maker=77),
            Q.gear(lua, w, forbid=False, pos=(80, 80, 150), flags=dict(far)),
            Q.gear(lua, w, forbid=False, building=lua.table_from({}), flags=dict(far)),
            Q.gear(lua, w, forbid=False, pos=(11, 11, 150), flags=dict(far)),
            Q.gear(lua, w, forbid=False, flags={**far, "hidden": True}),
            Q.gear(lua, w, forbid=False, flags={**far, "in_job": True}),
            Q.gear(lua, w, forbid=False, flags={**far, "on_ground": False, "in_inventory": True}),
            Q.gear(lua, w, forbid=False, flags={**far, "trader": True})]
    go = [Q.gear(lua, w, forbid=False, flags=dict(far), maker=9), Q.gear(lua, w, forbid=False, maker=-1)]
    r = env.empty_dump(lua.table_from({"field": True, "max": 100}), False)
    assert [i for i, x in enumerate(stay) if x.flags.removed] == [], [i for i, x in enumerate(stay) if x.flags.removed]
    assert r.removed == 2 and all(x.flags.removed for x in go), r.removed


def goblins(n, **kw):
    return [dict(SC.army(1, 30)[0], id=1000 + i, **kw) for i in range(n)]


@test("a siege looked at every 1,200 ticks goes on (77 invaders, 27 Dec: begun anew at 24 of 48 looks); a look that saw nobody ends it")
def _():
    m = Memory()
    for i in range(5):
        H.note_siege(SC.at(SC.base_state(), 10 + i * 1.05, goblins(3)), m)
    rec = m.holdfast["siege"]
    assert rec["last"] - rec["since"] >= 4 * DAY, rec
    H.note_siege(SC.at(SC.base_state(), 15.4, []), m)
    H.note_siege(SC.at(SC.base_state(), 16.0, goblins(3)), m)
    assert m.holdfast["siege"]["since"] == m.holdfast["siege"]["last"], m.holdfast["siege"]


@test("91 invaders: the lifted alarm is remembered for each of them, not for 50")
def _():
    s, m = SC.at(SC.base_state(), 40, goblins(91)), Memory()
    ids = [1000 + i for i in range(91)]
    WH.book_unfought(s, m, {"mode": "lift", "ids": ids, "why": "x"})
    assert WH._rec(m)["lifted_ids"] == ids
    WH.note_war_hold(SC.at(SC.base_state(), 41, goblins(60)), m, dict(CFG))
    assert len(WH._rec(m)["lifted_ids"]) == 60, "the gone are forgotten"


@test("an all-out order that stands 30 days and more ends at the alarm's hard limit; a fight of a few days goes on")
def _():
    for fought, want in ((31, "lift"), (55, "fight")):
        s, m = SC.at(SC.base_state(), 100, goblins(3, can_reach_dwarves=True)), Memory()
        s["civ_alert"], m.ai_alert_raised = True, True
        on = abs_tick(s) - 65 * DAY
        q = s["military"]["squads"][0]
        q.update(ai_orders=1, orders=1, kill_ids=[1000])
        had = WH._alarm_on_tick, WH.great_near_dwarves
        WH._alarm_on_tick, WH.great_near_dwarves = (lambda _m: on), (lambda *_a, **_k: None)
        try:
            WH._set_rec(m, {"on": on, "fought": on + fought * DAY, "soldiers": 0, "ratio": 2.0})
            got = WH.unfought(s, m, dict(CFG), [1000, 1001, 1002])
        finally:
            WH._alarm_on_tick, WH.great_near_dwarves = had
        assert got.get("mode") == want, (fought, got)


@test("one flier in the corridors: the melee squads sent at it go; at one outside they don't")
def _():
    for inside in (True, False):
        s = SC.at(SC.base_state(power=50), 5, [])
        bird = {"id": 7, "name": "Giant Raven", "flier": True, "can_reach_dwarves": True, "in_fort": inside or None,
                "distance_to_nearest_dwarf": 3, "power": 1.0, "pos": {"x": 1, "y": 1, "z": 1}}
        s["others_on_map"] = {"threats": [bird]}
        s["entrances"]["intruders_inside"] = [7] if inside else []
        q = s["military"]["squads"][0]
        q["power"] = {"power": 50, "melee_power": 50, "ranged_power": 0, "armed": 10}
        p = H.Proposal("squad_attack", {"type": "squad_orders", "squad_id": q["id"], "kill": [7]}, "a raven", 0)
        out = H._squad_matchup_filter(s, Memory(), dict(CFG), [p], [])
        assert bool([x for x in out if x.action.get("kill")]) is inside, (inside, out)


@test("the artifact a thief named years ago is no word of today's intruder")
def _():
    s, m = SC.at(SC.base_state(), 300, []), Memory()
    s["artifacts"] = {"artifacts": [{"name": "The Gem of Dawn", "x": 1, "y": 2, "z": 3}]}
    for ago, want in ((1, True), (200, False)):
        H.holdfast(m)["named"] = {"tick": abs_tick(s) - ago * DAY, "name": "the gem of dawn"}
        assert bool(H.named_artifact(s, m)) is want, ago


@test("the cleanup's long pass: what it first meets on its 60th day is followed from that day, not from the pass's first")
def _():
    import test_r40_cleanup as C
    lua, env, w = C.world()
    C.fort(lua, w)
    env["os"] = lua.eval("(function() local t = 0 return {clock = function() t = t + 0.015 return t end} end)()")
    w.unit(C.T(lua, {"id": 7001, "danger": True, "race": 4, "pos": C.cavern(lua, w, 30, 30)}))
    env.step(40)                                    # the items, on the first day
    C.advance(lua, env, 90 * DAY)
    for _i in range(40):                            # the creatures, 90 days later
        r = env.report()
        if not r.partial:
            break
    u = C.py(r.units)
    assert u["unreachable"]["hostile"] == 1 and u["unreachable_old"] == 0 and u["list"][0]["days"] == 0, u
    C.advance(lua, env, DAY)
    got = env.cleanup_units(lua.table_from({}), False)
    assert got.ok is False, "seen a day: it stays"


@test("the effect ledger: a section read at the ask's own tick, kept a day, is no witness of what came of it")
def _():
    import test_110_report_ledger as L
    with L.ledger(L.GOOD) as (play, rows):
        play(1, 0, "grow2")
        for d in range(2, 6):
            play(d, 7, perf={"kept_age": {"x": {"days": float(d - 1), "real_s": 9}}})
            assert rows() == [], (d, rows())
        play(6, 7)
        assert [r["verdict"] for r in rows()] == ["seen"], rows()


if __name__ == "__main__":
    finish()
