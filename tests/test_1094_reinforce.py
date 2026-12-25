"""(0.109.4) A squad added to a sortie already out goes straight after it.

24 Dec, siege bench (scn-20261224184032-8118): at tick 167730 squads 203, 206 and 214 were sent
at 41 enemies at once ("a cycle takes 48 s: no waiting"); 292 ticks on there were 50, and squad 215
gathered alone at the spot until tick 168999, 45 ticks before the first kill.

    python tests/test_1094_reinforce.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

import planner_muster as MU  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal  # noqa: E402
from test_106_muster import ARMED, FAR, fort, squad  # noqa: E402

CFG = dict(PLANNER_CONFIG)
OFF = dict(CFG, muster_join_on=False)
OLD = [("squad_station", 215)]


def goblins(n, start=19700):
    return [{"id": start + i, "name": "Goblin", "invader": True, "size": 60000, "can_reach_dwarves": True,
             "distance_to_nearest_dwarf": 100, "pos": {"x": 285, "y": 10, "z": 175}} for i in range(n)]


def out(q, ids):
    return dict(q, ai_orders=1, orders=1, kill_ids=list(ids))


def cycle(m, squads, foes, wall, cfg=CFG, send=None):
    """The orders of the squads not out yet."""
    s = fort(squads, foes, wall=wall)
    MU.note_cycle(s, m, cfg)
    go = [q for q in squads if send is None or q["id"] in send]
    props = [Proposal("squad_attack", {"type": "squad_orders", "squad_id": q["id"], "kill": [t["id"] for t in foes]},
                      "enemies outside", 0) for q in go]
    MU.muster_filter(s, m, cfg, props, [])
    busy = {q["id"] for q in squads if q.get("kill_ids")}
    return [p for p in props if p.action["squad_id"] not in busy]


def kinds(props):
    return sorted((p.action["type"], p.action["squad_id"]) for p in props)


def bench(cfg):
    m, foes, sq = Memory(), goblins(50), [squad(i) for i in (203, 206, 214)]
    MU._book(m)["last"] = 1000.0 - 48
    first = cycle(m, sq, foes[:41], 1000.0, cfg)
    assert kinds(first) == [("squad_orders", i) for i in (203, 206, 214)], kinds(first)
    now = [out(q, [t["id"] for t in foes[:41]]) for q in sq] + [squad(215, members=7)]
    return m, now, foes, cycle(m, now, foes, 1005.0, cfg)


@test("the bench's siege: the fourth squad goes straight after the three; switched off, it gathers alone as it did")
def _():
    assert kinds(bench(OFF)[3]) == OLD
    m, _sq, _f, p = bench(CFG)
    assert kinds(p) == [("squad_orders", 215)], kinds(p)
    assert "after the squads already out" in p[0].reason, p[0].reason
    assert MU.mustering(m) == set()


@test("several added at once leave in the same cycle")
def _():
    foes = goblins(50)
    sq = [out(squad(1), [t["id"] for t in foes[:41]]), squad(2), squad(3)]
    assert kinds(cycle(Memory(), sq, foes, 1000.0)) == [("squad_orders", 2), ("squad_orders", 3)]


@test("not the same fight: a squad out at a few of them, or at a goblin when a giant comes: they gather, and to the end")
def _():
    foes = goblins(50)
    sq = [out(squad(1), [t["id"] for t in foes[:3]]), squad(2), squad(3)]
    both = [("squad_station", 2), ("squad_station", 3)]
    m = Memory()
    p = cycle(m, sq, foes, 1000.0)
    assert kinds(p) == both, kinds(p)
    # the next cycle squad 1 has them all on its order: the gathering is not broken off (no chatter)
    at = {k: p[0].action[k] for k in "xyz"}
    on = [out(sq[0], [t["id"] for t in foes])] + [dict(q, ai_orders=1, orders=1, sheltering=True, stationed=at) for q in sq[1:]]
    assert kinds(cycle(m, on, foes, 1005.0)) == []
    p = cycle(m, on, foes, 1028.0)
    assert kinds(p) == [("squad_orders", 2), ("squad_orders", 3)], kinds(p)
    two = goblins(1) + [FAR]
    assert kinds(cycle(Memory(), [out(squad(1), [19700]), squad(2)], two, 1000.0)) == [("squad_station", 2)]


@test("the squad out is beaten (two left, or no weapons): the others gather first, as before")
def _():
    foes = goblins(50)
    ids = [t["id"] for t in foes]
    bare = {k: v for k, v in ARMED.items() if k != "weapons"}
    for q in (squad(1, members=2), squad(1, power=bare), squad(1, members=0)):
        assert kinds(cycle(Memory(), [out(q, ids), squad(215)], foes, 1000.0)) == OLD


@test("an added squad without weapons still goes to the spot to pick them up; beside an armed one, a cycle later")
def _():
    foes = goblins(50)
    ids = [t["id"] for t in foes]
    bare = squad(215, power={k: v for k, v in ARMED.items() if k != "weapons"})
    assert kinds(cycle(Memory(), [out(squad(1), ids), bare], foes, 1000.0)) == OLD
    m = Memory()
    assert kinds(cycle(m, [out(squad(1), ids), squad(2), bare], foes, 1000.0)) == [("squad_orders", 2)]
    assert kinds(cycle(m, [out(squad(1), ids), out(squad(2), ids), bare], foes, 1005.0)) == OLD


@test("never slower: an enemy at the gate or inside: on or off, sent the same cycle")
def _():
    near = [dict(t, pos={"x": 110, "y": 145, "z": 170}) for t in goblins(20)]
    inside = [dict(t, inside=True) for t in goblins(20)]
    for cfg in (CFG, OFF):
        for foes in (near, inside):
            for first in (squad(1), out(squad(1), [t["id"] for t in foes])):
                got = kinds(cycle(Memory(), [first, squad(215)], foes, 1000.0, cfg))
                assert ("squad_orders", 215) in got and not any(k == "squad_station" for k, _i in got), got


finish()
