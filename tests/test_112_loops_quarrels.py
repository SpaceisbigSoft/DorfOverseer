"""(0.112, 2.6 and 3.10) What the merged planner's replayed seasons and today's games showed asked for ever, or set to and fro.

    python tests/test_112_loops_quarrels.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace as N

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tools"))
from harness import finish, test  # noqa: E402

import planner_labor as PL  # noqa: E402
import replay_answers as R  # noqa: E402
from planner_config import PLANNER_CONFIG  # noqa: E402
from planner_core import Memory  # noqa: E402


def work_details(cfg, days=336):
    """A year of B's copy (25 Dec): idle 2% one week, 40% the next; the bridge does as asked."""
    m, narrowed, mode, sets = Memory(), {}, "EverybodyDoesThis", []
    for d in range(0, days, 7):
        idle = 2 if d // 7 % 2 == 0 else 40
        s = {"date": {"year": 257, "tick": d * 1200}, "farms": {"built": 30}, "dwarves": {"total": 100, "adults": 100},
             "needs": {"social": {"citizens": 100, "idle": idle}, "needs": {"BeWithFriends": {"badly": 50}}},
             "labor": {"narrowed": dict(narrowed), "jobs": {"farming": {"mode": mode}}}}
        out = []
        PL._free_time_rule(s, 100, cfg, out, [], m)
        for p in out:
            sets += [(d, p.rule, *x) for x in R.setting(p.action, s)]
            if p.action.get("widen"):
                narrowed, mode = {}, "EverybodyDoesThis"
            else:
                narrowed, mode = {"farming": {"keep": 12}}, "OnlySelectedDoesThis"
    return sets


@test("a work detail given back to everybody stays so for a season: under 5 returns a year (B's copy: weekly to and fro)")
def _():
    old = work_details({**PLANNER_CONFIG, "free_time_again_on": False})
    assert R.to_and_fro(old, 336)[0]["a_year"] >= 40, old
    new = work_details(dict(PLANNER_CONFIG))
    assert not R.to_and_fro(new, 336) and 4 <= len(new) <= 9, new


ACTIONS = {"caverns_switches": {"apart": False, "breach": True, "cages": True, "feet": True, "open": True, "resite": True, "sealed": True},
           "defence_switch": {"switches": {"audit": True, "line": False}}, "finished_mode": {"on": True}, "unmark_project_dig": {"project_id": 1},
           "split_bolts": {"squad_id": 1, "reserve": 400}, "set_uniform": {"squad_id": 1, "kind": "metal", "ranged": True}, "library_first": {},
           "carry_first": {}, "polish_room": {"zone_id": 9}, "smooth_tidy": {"cap": 40, "drop": True, "forget": True},
           "arrivals_set": {"watch": True, "curfew": True}, "redig_projects": {}}


def fort(day=0):
    return {"date": {"year": 257, "tick": day * 1200}, "dwarves": {"total": 100, "adults": 90}, "tier": "daily", "civ_alert": False,
            "caverns": {"switches": {k: False for k in ACTIONS["caverns_switches"]}}, "defence": {"switches": {"audit": False, "line": False}},
            "finished": {"mode": False}, "arrivals": {"on": False}, "paper": {"to_carry": {"books": 2, "paper": 1}}, "carry": {"waiting": 5, "came": 3},
            "projects": {"open": [{"id": 1, "dig": {"marked": 20, "redig_due": 2}}]}, "smoothing": {"mode": True, "open": 3000, "ready": 0, "later": 0},
            "noble_demands": {"nobles": [{"rooms": [{"zone_id": 9, "smooth_left": 6, "engrave_left": 13, "polish_pending": 5, "value": 304}]}]},
            "labor": {"jobs": {}}, "military": {"squads": [{"id": 1, "members": 5, "ai_uniform": "Melee, leather armor", "ammo": {"reserve": 0, "wanted": 500}}]}}


def asked(kind, works, cfg=None, days=182):
    """On which days a rule that asks every other day is let go."""
    import effect_ledger as L
    import planner_attempts as att
    key, m, w, went = f"L112#{kind}{works}{len(cfg or {})}", Memory(), fort(), []
    p, cfg = N(action={"type": kind, **ACTIONS[kind]}, rule="r", priority=5, reason="", guard=False), cfg or {}
    for d in range(0, days, 2):
        s = json.loads(json.dumps({**w, "date": {"year": 257, "tick": d * 1200}}))
        L.cycle(s, key, cfg, m)
        now = 257 * 336 * 1200 + d * 1200
        if att.ledger_wait(m, p, s, now, cfg):
            continue
        went.append(d)
        r = {"ok": True, "designated": 6}
        if works:
            R.WRITERS[kind](w, p.action, r)
        att.record_attempt(m, p, r, now, s, cfg)
        L.note_actions([(p, r)], s, key, cfg)
    L._FORTS.pop(key, None)
    return went


@test("what the bridge takes with ok and never does rests by the ledger; what it does is asked as before; loops_rest_on off: as before")
def _():
    import effect_ledger as L
    for kind in sorted(L.HOLD_LOOPS):
        n = len(asked(kind, False))
        assert 3 <= n <= 10, (kind, n)
        assert len(asked(kind, False, {"loops_rest_on": False})) == 91, kind
        assert len(asked(kind, True)) == 91, kind
    assert {"works_end", "disposal_outside"} <= L.LOOP_RULES
    assert len(asked("arrivals_set", False)) == 91               # it starts the watch for beasts: never rests


@test("each of these checks says yes to what the writer does and no to nothing")
def _():
    import effects
    checks = {e["action"]: e["check"] for q in effects.load() for e in q["effects"] if e["action"] in ACTIONS}
    assert set(checks) == set(ACTIONS), set(ACTIONS) - set(checks)
    for kind, more in ACTIONS.items():
        a, was, now = {"type": kind, **more}, fort(), fort(2)
        assert checks[kind](was, now, a, {"ok": True}) is False, kind
        R.WRITERS[kind](now, a, {"ok": True})
        assert checks[kind](was, now, a, {"ok": True}) is True, kind
        assert checks[kind]({}, {}, a, {}) is None, kind


@test("the replay: a squad joined to another is no loss of soldiers; to and fro is counted; a rota is none")
def _():
    w = {"dwarves": {"in_squads": 7}, "military": {"soldiers": 7, "squads": [{"id": 1, "members": 1, "size": 10}, {"id": 2, "members": 6, "size": 10}]}}
    R.WRITERS["squad_trim"](w, {"type": "squad_trim", "count": 1, "disband": 1, "join": True, "into": [2]}, {})
    assert w["military"]["squads"] == [{"id": 2, "members": 7, "size": 10}] and w["military"]["soldiers"] == 7 and w["dwarves"]["in_squads"] == 7
    orders = {"orders": [{"id": 5, "recipe": "weave"}]}
    sets = []
    for d in range(0, 180, 20):
        sets += [(d, "cloth", *R.setting({"type": "work_order", "recipe": "weave"}, orders)[0]),
                 (d + 5, "stock_word", *R.setting({"type": "cancel_work_order", "order_id": 5}, orders)[0])]
        sets += [(d, "train", "squad 1 routine", "Constant training"), (d + 10, "war_leisure", "squad 1 routine", "Ready")]
    got = R.to_and_fro(sets, 180)
    assert [x["object"] for x in got] == ["order weave"] and got[0]["a_year"] > 25, got


if __name__ == "__main__":
    finish()
