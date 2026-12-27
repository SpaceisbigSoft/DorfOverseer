"""(0.118d) The day games' beast_choke of 27 Dec, both runs: the squad left the gallery while the beast lived.

Run 1: posted day 0; the beast in the tunnel (x110 y156) at tick 1,300 and hurt; day 2 more than 25 tiles from the door: "comes up
from the cavern gallery: no beast is near the way". Run 2: on day 1.2 squad_attack took the squad, the target out of the section.
The bench said "the squad stood there from day 0.49".

    python tests/test_118d_choke_hold.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
import test_110_caverns_choke as C  # noqa: E402
import test_118g_fight_gallery as G  # noqa: E402

DAY = 1200


def fought(d=10):
    f = C.Way()
    f.build()
    f.beast(d=d)
    assert f.do("open")["ok"]
    f.W.wander = f.lua.eval("function(W, x, y, z) W.env.GAME.below = function(id) if id == 9 and x then return {id = 9, name = 'Fire Eye', d = 60, x = x, y = y, z = z} end end end")
    f.W.dangers = f.lua.table_from([])
    return f


@test("lua: the beast walked off but still in the cavern stays the target, the hatch open; seven days after it was last near, or gone, it is over")
def _():
    f = fought()
    f.W.wander(f.W, 80, 10, 5)
    for _i in range(6):
        f.W.now += DAY
        t = f.env.report()["target"]
        assert t and t["id"] == 9 and t["held"], _i
        assert f.do("open")["ok"] and f.env.beat() is True and not f.W.hatch_closed
    f.W.now += 2 * DAY
    assert f.env.report()["target"] is None and f.env.beat() is False and f.W.hatch_closed
    f = fought()
    f.W.wander(f.W, None)
    assert f.env.report()["target"] is None and f.env.beat() is False


@test("lua: near again, its seven days start anew; another danger by the way ends it all the same; far off and never fought, no target")
def _():
    f = fought()
    f.W.wander(f.W, 80, 10, 5)
    f.W.now += 5 * DAY
    f.do("open")
    f.beast(d=22)
    f.env.beat()
    f.W.dangers = f.lua.table_from([])
    f.W.now += 5 * DAY
    assert f.env.report()["target"]["held"]
    f.W.dangers = f.lua.table_from([f.lua.table_from({"id": 3, "name": "a goblin bowman", "d": 9})])
    assert "with it" in f.env.report()["unsafe"]
    f = C.Way()
    f.build()
    f.W.dangers = f.lua.table_from([])
    f.env.GAME.below = f.lua.eval("function() return {id = 9, d = 60} end")
    assert f.env.report()["target"] is None and not f.do("open")["ok"]


@test("lua: the watcher counts what the brain's looks miss: shooters there, the beast in the tunnel, before an opening, its wounds")
def _():
    f = fought()
    f.env.GAME.gunners = f.lua.eval("function() return 2 end")
    f.env.GAME.wounds = f.lua.eval("function() return 3, 3 end")
    for x in (80, 21, 13, 12):
        f.W.wander(f.W, x, 10, 5)
        f.env.beat()
    w = f.env.report()["fight"]
    assert (w["looks"], w["manned"], w["most"], w["tunnel"], w["front"], w["both"], w["wounds"], w["ours"]) == (4, 4, 2, 3, 2, 2, 3, 3), dict(w)


@test("brain: with the held target the squad keeps its post against the kill order that took it in run 2")
def _():
    there = {**G.BOWS, "stationed": G.POST, "ai_orders": 1, "orders": 1}
    got, _n = G.ask(there, [G.kill(200, 19719)], target={**G.BEAST, "d": 60, "held": True})
    assert not [a for _r, a in got if a["type"] == "squad_orders"], got


@test("bench: the verdict tells how long the squad was there and what the beast did, not the first day alone")
def _():
    import scenario_defs as SD
    b = {"year": 251, "tick": 3000, "citizens": [1, 2], "soldiers": [], "outside": [], "entrances": [], "staged": []}
    sc = SD.SCENARIOS["beast_choke"]

    def judged(fight):
        tr = SD.Track(sc, {"units": [900]}, b)
        for i in range(1, sc["days"] * 4 + 1):
            down = i in range(2, 8)
            ch = {"state": "ready", **({"hatch": True, "hatch_for": "fight", "manned": 2, "target": {"id": 900}} if down else {}), **fight}
            tr.update({**b, "tick": 3000 + i * 300, "choke": ch, "staged": [{"id": 900, "found": True, "dead": False, "active": True, "reach": False}]})
            got = SD.judge(tr, {"cycles": 5, "errors": 0, "restarts": 0}, final=i == sc["days"] * 4)
            if got:
                return got, [x["what"] for x in tr.timeline]
    (how, why), notes = judged({})
    assert how == "fail" and "not at the last look" in why[0] and "nobody shoots from the gallery any more" in notes, (why, notes)
    (how, why), notes = judged({"fight": {"id": 900, "looks": 20, "manned": 15, "most": 2, "tunnel": 3, "front": 1, "both": 1, "wounds": 3, "ours": 3}})
    assert how == "fail" and "at 15 of 20 looks" in why[0] and "3 wounds" in why[0] and "the beast is in the cavern way's tunnel" in notes, (why, notes)


if __name__ == "__main__":
    finish()
