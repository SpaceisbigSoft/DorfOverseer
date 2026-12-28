"""(0.119) A great beast behind the cavern seal for a season: judged by its body and attacks though nobody saw it, archers asked for, the
reason told once a season, nothing opened (planner_beast_below, planner_threats.beast_tactic). The rows are fort B's of 28 Dec
(DFBench-2, scn-20261228153738-1ba6, 2 Limestone 257) and Gened's of the night before.

    python tests/test_119_fcavern_below.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import features  # noqa: E402
import planner  # noqa: E402,F401
import planner_threats as T  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory  # noqa: E402

try:
    import planner_beast_below as B
except ImportError:                 # (red: before this lane)
    B = None

DAY = 1200
ALU = {"attacks": {"best": "edged", "count": 9, "deadly": True, "edge": 5, "latch": 1, "main": 9, "syndrome": True, "venom": "kill",
                   "venom_latch": True}, "can_reach_dwarves": False, "facts": 1, "facts_v": 2, "fire_breather": False, "flier": True,
       "great_danger": True, "hidden": True, "id": 16628, "kill_ok": True, "kills": 75, "kinds": ["ForgottenBeast"], "layer": "Cavern2",
       "name": "Alu, Forgotten Beast", "no_exert": True, "no_pain": True, "no_stun": True, "pos": {"x": 278, "y": 262, "z": 117},
       "region": "cavern", "route": {"blocked_by": "seal", "ok": False}, "seen_ticks": 557040, "size": 921778, "strength": 608,
       "syndrome_attack": True, "trap_avoid": True, "wounds": 236}
SQUADS = [(192, 6, 18.3, 0.0), (200, 10, 10.3, 35.8), (203, 10, 133.4, 0.0), (206, 9, 112.6, 0.0), (214, 9, 92.6, 0.0), (215, 7, 84.6, 0.0)]
WAY = {"state": "breach", "layer": "Cavern1", "guard": "bridge", "bridge_linked": True, "bridge_up": True, "gate": "closed"}


def fort(t=None, way=None, bows=1.0, days=1032, year=257):
    hunt, mil = [], []
    for i, n, m, r in SQUADS:
        r *= bows
        hunt.append({"id": i, "name": f"squad {i}", "soldiers": n, "armed": n, "power": m + r, "melee_power": m, "ranged_power": r,
                     "ranged": r > 0, "at_home": True, "sheltering": False})
        mil.append({"id": i, "members": n, "ai_uniform": "Crossbows, metal armor" if r else "Melee, metal armor",
                    "power": {"armed": n, "armored": n, "power": m + r, "melee_power": m, "ranged_power": r, "ranged": 9 if r else 0}})
    return {"date": {"year": year, "tick": 203561}, "hunt": {"targets": [dict(t or ALU)], "squads": hunt, "hunts": [], "history": []},
            "military": {"squads": mil}, "others_on_map": {"threats": []}, "cavern_way": dict(WAY, **(way or {})),
            "threats": {"sealed": {"all caverns": {"days": days, "doors": 1}},
                        "openings": {"list": [{"building": "Hatch", "built": True, "closed": True, "id": 848, "kind": "gate", "lockable": True,
                                               "locked": True, "sealed": True, "x": 131, "y": 128, "z": 161}]}},
            "lures": {"beasts": [{"cavern": True, "destroyer": True, "id": 16628, "immune": True, "kind": "forgotten beast",
                                  "name": "Alu, Forgotten Beast", "x": 278, "y": 262, "z": 117}], "held_beasts": [], "lures": []}}


GENED = dict(ALU, id=5, name="Gened, Forgotten Beast", flier=False, layer="Cavern1", strength=200, attacks={}, syndrome_attack=False)


@test("an unseen beast is judged by the hunt's facts of it: 162 to beat, not 18, and no \"the squads could take it\"")
def _():
    s = fort()
    p = T.beast_tactic(s, Memory(), PLANNER_CONFIG, s["lures"]["beasts"][0])
    assert round(p["melee"][1]) == 162 and p["ready"] is False, p


@test("one the fort sees is judged by the threats' row, as before")
def _():
    s = fort()
    s["others_on_map"]["threats"] = [dict(ALU, strength=100)]
    a = T.beast_tactic(s, Memory(), PLANNER_CONFIG, s["lures"]["beasts"][0])["melee"][1]
    del s["hunt"]
    assert a == T.beast_tactic(s, Memory(), PLANNER_CONFIG, s["lures"]["beasts"][0])["melee"][1]


@test("Alu: only the archers count, far too few: they are asked for, and it is told once a season")
def _():
    s, m = fort(), Memory()
    j = B.judge(s, m, PLANNER_CONFIG, ALU)
    assert j["shot"] and not j["ok"] and j["bar"] == 1.25 and 0.2 < j["r"] < 0.4, j
    B.note(s, m, PLANNER_CONFIG)
    assert "Alu" in m.ranged_need["why"], m.ranged_need
    rows = B.journal(s, m)
    assert len(rows) == 1 and "more archers and bolts" in rows[0]["text"] and "Cavern2" in rows[0]["text"], rows
    s["date"]["tick"] += 80 * DAY
    assert B.journal(s, m) == []
    s["date"]["tick"] += 5 * DAY
    assert len(B.journal(s, m)) == 1


@test("enough archers: the odds are said to be good, no more are asked for")
def _():
    s, m = fort(bows=6.0), Memory()
    assert B.judge(s, m, PLANNER_CONFIG, ALU)["ok"]
    B.note(s, m, PLANNER_CONFIG)
    assert not m.ranged_need


@test("webs, dust, fire: a clear win of archers alone, whatever the axes")
def _():
    for kw in ({"webs": True}, {"breath": ["dust"]}, {"fire_breather": True}):
        j = B.judge(fort(), Memory(), PLANNER_CONFIG, dict(GENED, strength=608, **kw))
        assert j["bar"] == 2.0 and j["shot"] and not j["ok"], (kw, j)


@test("a walker the squads beat: told so, with the way that isn't dug through; nothing asked, nothing proposed")
def _():
    s, m = fort(GENED), Memory()
    j = B.judge(s, m, PLANNER_CONFIG, GENED)
    assert j["ok"] and j["r"] > 2, j
    B.note(s, m, PLANNER_CONFIG)
    text = B.journal(s, m)[0]["text"]
    assert not m.ranged_need and "could beat it" in text and "not dug through" in text, text
    s = fort(GENED, {"state": "ready"})
    assert B.way(s, GENED)[0] and "not tried yet" in B.journal(s, Memory())[0]["text"]
    assert not B.way(fort(GENED, {"state": "ready", "bridge_up": False}), GENED)[0]
    assert "rules" not in features.FEATURES["beastbelow"], "it only judges, asks and tells"


@test("not before a season, not with the seal off, unread, in reach, or already in a pocket")
def _():
    new = dict(ALU, seen_ticks=30 * DAY)
    assert B.held(fort(), PLANNER_CONFIG) and not B.held(fort(new), PLANNER_CONFIG) and not B.held(fort(days=83), PLANNER_CONFIG)
    assert not B.held(fort(dict(ALU, can_reach_dwarves=True)), PLANNER_CONFIG)
    s = fort()
    s["threats"]["sealed"] = {}
    assert not B.held(s, PLANNER_CONFIG)
    s = fort()
    s["_errors"] = {"hunt": "x"}
    assert not B.held(s, PLANNER_CONFIG)
    s = fort()
    s["lures"]["held_beasts"] = [16628]
    assert not B.held(s, PLANNER_CONFIG)


finish(__file__)
