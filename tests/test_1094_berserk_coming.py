"""(0.109.4) Who of the soldiers sent at a berserk dwarf is really on his way (lua/ai-berserk-coming.lua). The bench of
24 Dec 19:52 (scn-20261224195228-0009): one thirsty soldier kept the squad from gathering for 350 ticks; then three
were sent from 21 tiles and more, one drinking, one asleep soon after; the first got there alone and died, a later one
too, and the call back came after both.

    python tests/test_1094_berserk_coming.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test, test  # noqa: E402

import berserk_hunts as H  # noqa: E402
import test_109_berserk as TB  # noqa: E402
import test_1091_berserk_together as T  # noqa: E402

lua_test = make_test(before=TB.need)
AXE, DRINKER, THIRD, HE, COOK = 16786, 16782, 16787, 16785, 16788


def fort(coming=True, places=((90, 150, 169), (92, 150, 169), (94, 150, 169)), he=(72, 148, 169)):
    """The failing run's squad, nobody moving by himself, nobody else to be drafted."""
    g = H.Hunt("9.3/2", 1, coming, wakes=False)
    for uid in list(g.W.units.keys()):
        g.job(uid, None)
        if uid not in (AXE, DRINKER, THIRD, HE):
            g.move(uid, 140, 165, 166)
            g.W.units[uid].sad = True
    g.sleep(16990)
    g.squad(AXE, DRINKER, THIRD, 16990)
    g.W.M.members_state = lambda *_: g.lua.table_from({"parched": 0})
    for uid, p in zip((AXE, DRINKER, THIRD), places):
        g.move(uid, *p)
    g.move(HE, *he)
    g.mad(HE)
    return g


def look(g, n=1):
    for _ in range(n):
        g.W.look(1)
    r = g.B.report()
    assert not r.coming_error and not r.near_error and not r.wake_error, (r.coming_error, r.near_error, r.wake_error)


def sent(g):
    look(g, 3)
    assert g.row().state == "hunted" and g.row().going == 3, (dict(g.row()), g.log())
    return g


@lua_test("sent, the first 12 tiles from him, the others 40 and more behind, nobody near him: called back at that look, to a spot short of him; the old rule let him go on")
def _():
    for coming in (True, False):
        g = sent(fort(coming))
        g.move(AXE, 84, 148, 169)
        g.move(DRINKER, 122, 155, 167)
        g.move(THIRD, 124, 149, 169)
        look(g)
        assert bool(g.log("back")) is coming, g.log()
        if coming:
            spot = g.B.state().spot
            assert spot and 12 <= max(abs(spot.x - 72), abs(spot.y - 148)) <= 30 and g.row().state == "gathering", g.log()
            for i, uid in enumerate((AXE, DRINKER, THIRD)):
                g.move(uid, spot.x, spot.y + i % 2, spot.z)
            look(g, 6)
            assert len(g.log("sent")) == 2 and g.row().going == 3, g.log()


@lua_test("not called back: the first at him already, he at somebody, a civilian near him, the others close behind")
def _():
    for case in ("contact", "somebody", "civilian", "close"):
        g = sent(fort())
        g.move(DRINKER, 122, 155, 167)
        g.move(THIRD, 124, 149, 169)
        g.move(AXE, 76 if case == "contact" else 84, 148, 169)
        if case == "somebody":
            g.move(COOK, 73, 148, 169)
        if case == "civilian":
            g.move(COOK, 66, 148, 169)
        if case == "close":
            g.move(DRINKER, 92, 148, 169)
        look(g)
        assert not g.log("back") and g.row().state == "hunted", (case, g.log())


@lua_test("a drinker is not counted: two of three left at 40 tiles are not enough, so nobody goes; done drinking, they go; the log says so")
def _():
    g = fort()
    g.job(DRINKER, "DrinkItem")
    look(g, 6)
    assert not g.log("sent") and " DrinkItem not coming" in g.log("men")[0][1], g.log()
    g.job(DRINKER, None)
    look(g)
    assert g.log("sent"), g.log()
    g = fort(coming=False)
    g.job(DRINKER, "DrinkItem")
    look(g, 3)
    assert g.log("sent"), "the old rule"


@lua_test("sent and none of them moving for 100 ticks: called back; three times at most for being strung out")
def _():
    g = sent(fort())
    look(g, 6)
    assert "none of the 3" in g.log("back")[0][1], g.log()
    g = sent(fort())
    n = 0
    for _ in range(80):
        for i, uid in enumerate((AXE, DRINKER, THIRD)):
            g.move(uid, *((84, 148, 169) if uid == AXE else (110 + n % 2 * 5, 149 + i, 169)) if g.row().state == "hunted" else (90, 149 + i, 169))
        n += 1
        look(g)
    assert g.B.state().bouts[HE].recalls == 3 and len(g.log("back")) >= 3, g.log("back")


@lua_test("nobody near him and more than 15 tiles off: the three gather first; nearer, or with a civilian near him, at once as before")
def _():
    far = ((100, 150, 169), (106, 150, 169), (112, 150, 169))
    for he, folk, goes in (((72, 148, 169), None, False), ((88, 148, 169), None, True), ((72, 148, 169), (78, 148, 169), True)):
        g = fort(places=far, he=he)
        if folk:
            g.move(COOK, *folk)
        look(g, 2)
        assert bool(g.log("at once")) is goes and bool(g.log("gather")) is not goes, (he, folk, g.log())


@lua_test("one thirsty soldier no longer keeps the squad from gathering for him; a post asked for by anybody else is still refused")
def _():
    for coming in (True, False):
        g = fort(coming, places=((130, 150, 169), (120, 150, 169), (100, 150, 169)))
        g.W.M.members_state = lambda *_: g.lua.table_from({"parched": 1})
        look(g, 2)
        assert bool(g.log("gather")) is coming, (dict(g.row()), g.log())
        assert "eat and drink first" in g.W.M.station(192, 100, 149, 168).error


@lua_test("a sleeper is woken while another drinks: the drinker's strength is not there")
def _():
    g = fort()
    g.sleep(THIRD)
    g.job(DRINKER, "DrinkItem")
    look(g, 2)
    assert any(x[1].startswith(str(THIRD)) for x in g.log("wake")), g.log()


@lua_test("the switch off, or the file missing: as before, and said")
def _():
    g = fort(coming=False)
    assert g.B.report().coming is False
    g = fort()
    g.W.mods["ai-berserk-coming"] = None
    g.W.look(3)
    assert g.row().state == "hunted" and "ai-berserk-coming" in g.B.report().coming_error, dict(g.row())


@lua_test("the six hunts of 24 Dec played on: the failed one with fewer dead and sooner over; the five that passed no worse, and over within ten ticks of before")
def _():
    old, new = H.table(8, coming=False, wakes=False), H.table(8, coming=True, wakes=False)
    for run in H.HUNTS:
        a, b = old[run], new[run]
        if run == "9.3/2":
            assert b["dead"] < a["dead"] and b["at"] < a["at"] / 2, (run, a, b)
        else:
            assert b["dead"] <= a["dead"] and b["at"] <= a["at"] + 10 and b["first"] <= a["first"] + 25, (run, a, b)      # (9.2/1: sent one look later)


@test("the switch reaches the game: asked only where it differs, and never of an older game side")
def _():
    s = TB.fort({"state": "gathering"})
    ask = lambda cfg: [p.action for p in T._hold(s, cfg) if p.action["type"] == "berserk_kill"]  # noqa: E731
    assert ask({"safety_berserk_coming_on": False}) == []
    s["insane_spared"]["berserk"]["coming"] = True
    assert ask({}) == [] and ask({"safety_berserk_coming_on": False}) == [{"type": "berserk_kill", "on": True, "coming": False}]


if __name__ == "__main__":
    finish()
