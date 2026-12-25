"""(0.109.4, review) The new rules for soldiers on their way (lua/ai-berserk-coming.lua) must not keep them from ever going.

    python tests/test_1094_review_berserk.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test  # noqa: E402

import test_109_berserk as TB  # noqa: E402
from test_1094_berserk_coming import AXE, COOK, DRINKER, HE, THIRD, fort, look, sent  # noqa: E402

lua_test = make_test(before=TB.need)
SQUAD = (AXE, DRINKER, THIRD)


@lua_test("soldiers who set out only 150 ticks after an order (24 Dec 18:41: some 170) are called back three times at most, then get to him")
def _():
    g, given = fort(), {}
    for n in range(48):
        look(g)
        for uid in SQUAD:
            to = g.order(uid)
            if given.get(uid, (0, 0))[0] != (to and to[1]):
                given[uid] = (to and to[1], n)
            if to and n - given[uid][1] >= 6:
                x, goal = g.at(uid)[0], to[0][0]
                g.move(uid, x + max(-3, min(3, goal + 1 - x)), 149, 169)
        if g.at(AXE)[0] <= 74:
            break
    assert g.at(AXE)[0] <= 74 and len(g.log("back")) <= 3, (g.at(AXE), g.log("back"))


@lua_test("bowmen standing 12 tiles off to shoot at him are not called back; men with axes standing there are")
def _():
    for bow in (True, False):
        g = fort()
        if bow:
            g.W.M.squad_power = g.lua.eval("function() return {ranged = 1} end")
        sent(g)
        for i, uid in enumerate(SQUAD):
            g.move(uid, 84 + i, 149, 169)
        look(g, 7)
        assert bool(g.log("back")) is not bow, (bow, g.log())


@lua_test("all three at work that never ends: after half a day they go as they are, and aren't called back again")
def _():
    g = fort()
    g.lua.execute("local W = ... W.env.df.job_type[3] = 'PickupEquipment'", g.W)
    for uid in SQUAD:
        g.job(uid, "DrinkItem")
        g.W.units[uid].job.current_job.job_type = 3
    look(g, 22)
    assert not g.log("sent"), g.log()
    look(g, 30)
    assert len(g.log("sent")) == 1 and not g.log("back") and g.row().state == "hunted", g.log()


@lua_test("called back to go together, and somebody comes near him, a civilian or a sleeping soldier: they go at that look, not 100 ticks later")
def _():
    for who in (None, COOK, 16990):
        g = sent(fort())
        g.move(AXE, 84, 148, 169)
        g.move(DRINKER, 122, 155, 167)
        g.move(THIRD, 124, 149, 169)
        look(g)
        assert g.log("back"), g.log()
        for i, uid in enumerate(SQUAD):
            g.move(uid, 95 + 5 * i, 149, 169)
        if who:
            g.move(who, 78, 148, 169)
        look(g)
        assert (g.row().state == "hunted") is bool(who), (who, g.log())


@lua_test("one sent alone at a weak one keeps his order while he drinks up: called back he could never be sent again")
def _():
    g = fort()
    g.W.units[HE].inventory = g.lua.table_from({})
    g.W.units[HE].mining = 0
    for uid in (DRINKER, THIRD, 16990):
        g.W.units[uid].dead = True
    g.move(COOK, 73, 148, 169)
    look(g, 3)
    assert g.row().state == "hunted", g.log()
    g.move(COOK, 140, 165, 166)
    g.job(AXE, "DrinkItem")
    look(g, 6)
    assert g.row().state == "hunted" and not g.log("back"), g.log()


@lua_test("one off for long is replaced: an armed civilian is drafted though the three together would be enough")
def _():
    g = fort()
    g.W.units[16784].sad = None
    g.move(16784, 100, 149, 169)
    for uid in SQUAD:
        g.job(uid, "DrinkItem")
    look(g, 3)
    assert not g.log("drafted"), g.log()
    look(g, 6)
    assert g.W.units[16784].military.squad_id == 192, g.log()


if __name__ == "__main__":
    finish()
