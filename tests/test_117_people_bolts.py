"""(0.117 people) What the archers' bolts waited for, from the seventh game (0.115, 26 Dec, fort B's save) and the night of
24 Dec: 91 bones in 6 stacks and "at most 1", nine orders of five bolts in 112 days; and an alert that counted the range's
bolts, which are there to be shot away, as a gap.

    python tests/test_117_people_bolts.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import planner_bolt_supply as S  # noqa: E402
import planner_quiet as Q  # noqa: E402
from planner import PLANNER_CONFIG as CFG  # noqa: E402
from planner_moods import reserve_room, reserve_spend  # noqa: E402
from test_114_bolts_supply import fort_b, orders  # noqa: E402


def room(cfg=CFG, **kw):
    return reserve_room(fort_b(**kw)[0], cfg)


@test("one stack over the moods' five: its bones may go, not one of them; crafts still count stacks")
def _():
    r = room(bones=6, bone_units=91)
    assert r["bone_bolts"][0] == 15, r["bone_bolts"]
    assert "6 bones kept for strange moods (a reserve of 5" in r["bone_bolts"][1]
    assert all(v[0] == 1 for k, v in r.items() if k != "bone_bolts" and "bones kept" in v[1])
    (recipe, n, _p), = orders(*fort_b(units=250, kept=250, bones=6, bone_units=91))
    assert recipe == "bone_bolts" and n == r["bone_bolts"][0], (recipe, n)       # asked and let through alike


@test("no stack over the reserve: none; an old bridge or the switch off: as before; spending is shared")
def _():
    assert room(bones=5, bone_units=64)["bone_bolts"][0] <= 0
    assert room(bones=6, bone_units=None)["bone_bolts"][0] == 1
    assert room(bones=6, bone_units=6)["bone_bolts"][0] == 1
    assert room({**CFG, "gear_bolt_supply_on": False}, bones=6, bone_units=91)["bone_bolts"][0] == 1
    r = room(bones=6, bone_units=91)
    reserve_spend(r, {"recipe": "bone_bolts", "amount": 15})
    assert all(v[0] <= 0 for v in r.values() if "bones kept" in v[1]), r


@test("the alert: the fight's bolts are there, the range is shot empty: no gap (it said 240 of 500)")
def _():
    s, g = fort_b(units=240, kept=235)
    assert Q._bolts(s, CFG) == ""
    s, g = fort_b(units=110, kept=100)
    assert Q._bolts(s, CFG) == "100 bolts kept for a fight, 10 crossbow soldiers carry 250"
    s, g = fort_b(units=60, kept=0, reserve=0)
    assert Q._bolts(s, CFG).startswith("60 bolts kept")
    s, g = fort_b(units=240, kept=235)
    s["military"]["squads"][1]["ammo"].pop("reserve_units")              # an older bridge: by the stock, as before
    assert "240 bolts for 10" in Q._bolts(s, CFG)


@test("a second squad without crossbows waits for those (seventh game: 0 bolts for ten men without one)")
def _():
    s, g = fort_b(units=255, kept=255, crossbows_total=11, ranged_armed=2)
    q = dict(s["military"]["squads"][1], id=999)
    q["ammo"] = dict(q["ammo"], units=0, reserve_units=0, reserve_metal=0, reserve=250)
    s["military"]["squads"].append(q)
    assert S.fight_lack(s, CFG) == ""
    g["crossbows_total"] = 20
    assert S.fight_lack(s, CFG) == ""                                    # half of all: just enough
    s["military"]["squads"][1]["ammo"]["reserve_units"] = 200
    assert S.fight_lack(s, CFG) == "200 bolts kept for a fight, 20 crossbow soldiers carry 500"


@test("the rules that act for the bolts and for the bare soldiers' shoes are known as such")
def _():
    t = {x["id"]: x["rules"] for x in Q.TARGETS}
    assert "bolts" in t["bolts"] and "stores_dress" in t["shoes"]


if __name__ == "__main__":
    finish()
