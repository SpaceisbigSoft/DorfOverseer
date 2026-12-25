"""(0.112, 5.7) The odds: what a fight's record says when it was undecided or the enemy only vanished, the tool that
reads the old forts' journals, and whether the learned factor finds a race's true strength inside its floor and ceiling.

    python tests/test_112_siege_odds.py
"""
from __future__ import annotations

import json
import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tools"))
from harness import finish, test  # noqa: E402

import fight_odds as FO  # noqa: E402
import planner_fight_record as FR  # noqa: E402
import test_1093_fight_record as T  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402

DAY = T.DAY


def five(events):
    """The first game's five goblins (25 Dec): one squad at them, then these deaths, then nobody left."""
    m, ids = Memory(), [1, 2, 3, 4, 5]
    T.cycle(m, T.fort(1000, 5), [(203, ids)])
    dead = tuple(e["unit_id"] for e in events if e["unit_id"] in ids)
    out = T.cycle(m, T.fort(1300, 5, out=(203,), dead=dead), events=events)
    out += T.cycle(m, T.fort(1400 + DAY, 5, dead=ids), cfg=PLANNER_CONFIG)
    assert len(out) == 1, out
    return out[0], m


@test("two killed, three taken off the map, two of ours dead: not '5 killed', no lesson, no fight lost at good odds")
def _():
    gone = [dict(T.death(i, killer=None, killer_kind=None), cause="VANISH") for i in (3, 4, 5)]
    e, m = five([T.death(1), T.death(2), T.death(901, killer=4, hostile=False, killer_kind=None),
                 T.death(902, killer=3, hostile=False, killer_kind=None)] + gone)
    assert (e["killed"], e["by_fort"], e["left"], e["taken_off"], e["outcome"]) == (2, 2, 0, 3, "undecided"), e
    assert e["judged"] == {"undecided": [0, 1]} and "learned" not in e and "only vanished" in e["text"] and not m.fight_factor
    e, _m = five([T.death(i) for i in range(1, 6)])
    assert e["outcome"] == "won" and "taken_off" not in e and sum(v[0] for v in e["judged"].values()) == 1, e


@test("lost is lost: more of ours dead than of them, or a sixth of the squad with half of them still there")
def _():
    est = {"soldiers": 10}
    assert FR.outcome({"n": 5, "left": 5, "by_fort": 1, "lost": 2, "est": est}, False) == "lost"
    assert FR.outcome({"n": 5, "left": 3, "by_fort": 2, "lost": 2, "est": est}, False) == "lost"
    assert FR.outcome({"n": 5, "left": 5, "by_fort": 0, "lost": 0, "est": est}, False) == "undecided"


def night(true, seed, n=30):
    """n armies of a race `true` times as strong as the plain reckoning says, met at 0.8x to 8x by it: they are fought
    from 1x of the odds as learned. How it ends follows the true odds. (the learned factor, [judged at 2x+, won])"""
    rnd, m, two = random.Random(seed), Memory(), [0, 0]
    for _i in range(n):
        now = m.fight_factor.get("race:GOBLIN", 1.0)
        assert FR.FACTOR_LO <= now <= FR.FACTOR_HI, now
        plain = rnd.uniform(0.8, 8.0)
        judged, real = plain / now, plain / true * rnd.uniform(0.85, 1.15)
        if judged < 1.0:
            continue
        share = next(v for top, v in ((2.5, 0.0), (2.0, 0.03), (1.5, 0.1), (1.2, 0.25), (1.0, 0.35), (0.0, 0.5)) if real >= top)
        won = real >= 1.0
        line = {"n": 40, "left": 0 if won else 30, "by_fort": 40 if won else 10, "lost": round(share * 40),
                "est_most": {"raw": 100.0, "army": 100.0 * plain, "soldiers": 40}}
        FR.learn(m, line, {"GOBLIN": 40})
        if judged >= 2 and _i >= 5:
            two[0], two[1] = two[0] + 1, two[1] + won
    return m.fight_factor.get("race:GOBLIN", 1.0), two


@test("thirty armies of a race weaker or stronger than reckoned: the factor goes there, within its bounds; 2x wins nine in ten")
def _():
    for true in (0.5, 1.0, 1.5, 2.2, 3.0):
        got = [night(true, seed) for seed in range(20)]
        mean = sum(f for f, _t in got) / len(got)
        fought, won = sum(t[0] for _f, t in got), sum(t[1] for _f, t in got)
        assert 0.6 * true <= mean <= 1.45 * true, (true, round(mean, 2))
        assert fought and won / fought >= 0.9, (true, won, fought)
    far = [night(9.0, seed)[0] for seed in range(5)]
    assert max(far) <= FR.FACTOR_HI, far


@test("the tool: an order's own odds, not its bar; deaths by the game's date over the rotated files; no odds is said")
def _():
    assert FO.judged("3 enemies (A, B): send 214 (1 of the strongest squads clear them: 5.1x; about even odds (1x)) (9 of 9 armed)") == 5.1
    assert FO.judged("2 enemies: send the squad (10 of 10 armed)") is None
    assert FO.judged("the wait is over: every squad (at least 0.25x) at 0.6x") == 0.6
    with tempfile.TemporaryDirectory() as d:
        def order(tick, kill, why):
            return {"kind": "decision", "date": {"year": 255, "tick": tick}, "reason": why, "result": {"ok": True},
                    "action": {"type": "squad_orders", "squad_id": 7, "kill": kill}}

        def dies(tick, uid, killer=50, kind="citizen", **kw):
            return {"kind": "event", "event": dict({"kind": "death", "year": 255, "tick": tick, "unit_id": uid, "killer_id": killer,
                                                    "killer_kind": kind, "name": "x"}, **kw)}
        old = [order(100, [1, 2], "send it (2.4x)"), dies(200, 1), dies(210, 2), "cut off"]
        new = [order(90000, [8], "send it (1.2x)"), dies(90100, 77, killer=8, kind="outsider"), order(200000, [9], "send the squad")]
        for name, rows in (("journal.4.jsonl", old), ("journal.jsonl", new)):
            Path(d, name).write_text("\n".join(json.dumps(r) if isinstance(r, dict) else '{"kind": "death"' for r in rows), encoding="utf-8")
        fs = FO.fights(Path(d))
        assert [(f["odds"], f["by_fort"], f["lost"], f["won"]) for f in fs] == [(2.4, 2, 0, True), (1.2, 0, 1, False), (None, 0, 0, None)], fs
        t = {r["band"]: r for r in FO.table(fs)}
        assert t["2x or better"]["won"] == 1 and t["1x to 2x"]["lost"] == 1 and t["under 1x"]["fights"] == 0


if __name__ == "__main__":
    finish()
