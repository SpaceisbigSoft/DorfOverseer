"""(0.118g) beast_ambush in the ninth game, twice: "FAIL: 3 citizens died, 2 allowed" on day 0.5 and 1.6 of 10, the slab never asked.

    python tests/test_118g_fight_asks.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
import scenario_defs as SD  # noqa: E402

OK = {"cycles": 5, "errors": 0, "restarts": 0}


def play(name, dead_ids, killed_at=None):
    sc = SD.SCENARIOS[name]
    folk = list(range(1, 9))
    b = {"year": 257, "tick": 3000, "citizens": folk, "soldiers": [], "outside": [], "entrances": [], "staged": []}
    tr = SD.Track(sc, {"units": [900], "avoids_traps": True}, b)
    for i in range(1, sc["days"] * 4 + 1):
        gone = dead_ids if i >= 2 else []
        over = killed_at is not None and i >= killed_at
        facts = {**b, "tick": 3000 + i * 300, "citizens": [c for c in folk if c not in gone], "fates": {str(c): {"dead": True} for c in gone},
                 "ambush": {"state": "resting" if over else "armed", "inside": [900] if over else [],
                            **({"fired": {"beast": 900, "result": "killed"}, "killed": [{"id": 900, "cause": "CAVEIN"}]} if over else {})},
                 "staged": [{"id": 900, "found": True, "dead": over, "active": not over, "reach": True}]}
        tr.update(facts)
        if gone and not tr.deaths:
            tr.deaths = [{"id": c, "day": tr.day(), "soldier": False, "staged": False, "name": str(c)} for c in gone]
        got = SD.judge(tr, OK, final=i == sc["days"] * 4)
        if got:
            return i / 4, got
    raise AssertionError("never judged")


@test("beast_ambush with three dead on day 0.5: still a fail, but only once the slab has answered or the days are over, and both are told")
def _():
    day, got = play("beast_ambush", [1, 2, 3], killed_at=12)
    assert got[0] == "fail" and day == 3.0 and "3 citizens died" in got[1][0] and "killed by the ambush's slab" in got[1][1], (day, got)
    day, got = play("beast_ambush", [1, 2, 3])
    assert got[0] == "fail" and day == 10 and "never went into the pit" in got[1][1], (day, got)
    assert play("beast_ambush", [1, 2], killed_at=12)[1][0] == "pass"


@test("the scenes that ask for one work's own deed have it; those that ask who lives end at the deaths as before")
def _():
    have = {n for n, sc in SD.SCENARIOS.items() if sc["rule"].get("asks_first")}
    assert have == {"beast_bait", "beast_ambush", "beast_drop", "beast_choke"}, have


if __name__ == "__main__":
    finish()
