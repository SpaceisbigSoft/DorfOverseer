"""(0.109.4) Who of the soldiers sent at a berserk dwarf is really on his way (lua/ai-berserk-coming.lua). The bench of
24 Dec 19:52 (scn-20261224195228-0009): one thirsty soldier kept the squad from gathering for 350 ticks; then three
were sent from 21 tiles and more, one drinking, one asleep soon after; the first got there alone and died, a later one
too, and the call back came after both.

    python tests/test_1094_berserk_coming.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test, test  # noqa: E402

import berserk_hunts as H  # noqa: E402
import scenario_rules as SR  # noqa: E402
import test_109_berserk as TB  # noqa: E402
import test_1091_berserk_together as T  # noqa: E402
import test_1092_berserk_shut as SH  # noqa: E402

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


def to_spot(g, men=(AXE, DRINKER, THIRD), n=2):
    """These at the place they gather at, side by side."""
    look(g, n)
    p = g.B.state().spot
    for i, uid in enumerate(men):
        g.move(uid, p.x + i, p.y, p.z)
    return g


def sent(g):
    if g.B.report().coming:
        to_spot(g)
        look(g)
    else:
        look(g, 3)
    assert g.row().state == "hunted" and g.row().going == 3, (dict(g.row()), g.log())
    return g


@lua_test("sent, the first 12 tiles from him, the others 40 and more behind, nobody near him: called back at that look, to a spot close by; the old rule let him go on")
def _():
    for coming in (True, False):
        g = sent(fort(coming))
        g.move(AXE, 84, 148, 169)
        g.move(DRINKER, 122, 155, 167)
        g.move(THIRD, 124, 149, 169)
        look(g)
        assert bool(g.log("back")) is coming, g.log()
        if coming:
            to_spot(g, n=1)
            look(g, 6)
            assert len(g.log("sent")) == 2 and g.row().going == 3, g.log()


@lua_test("not called back: the first at him already, he at somebody, a civilian near him, the others at his heels")
def _():
    for case in ("contact", "somebody", "civilian", "close"):
        g = sent(fort())
        g.move(DRINKER, 122, 155, 167)
        g.move(THIRD, 124, 149, 169)
        g.move(AXE, 75 if case == "contact" else 78, 148, 169)
        if case == "somebody":
            g.move(COOK, 73, 148, 169)
        if case == "civilian":
            g.move(COOK, 66, 148, 169)
        if case == "close":
            g.move(DRINKER, 80, 148, 169)
        look(g)
        assert not g.log("back") and g.row().state == "hunted", (case, g.log())


@lua_test("a drinker is not counted: with him at his mug at the spot two are not enough, so nobody goes; done drinking, they go; the log says so")
def _():
    g = fort()
    g.job(DRINKER, "DrinkItem")
    g.W.units[DRINKER].mining = 3
    g.W.units[AXE].axe = 0
    to_spot(g)
    look(g, 4)
    assert not g.log("sent") and " DrinkItem not coming" in g.log("men")[0][1], g.log()
    g.job(DRINKER, None)
    look(g)
    assert g.log("sent"), g.log()


@lua_test("strung out again and again: called back three times, then by the old rule: it ends")
def _():
    g = sent(fort())
    n = 0
    for _ in range(80):
        if g.row().state == "hunted":
            for i, uid in enumerate((AXE, DRINKER, THIRD)):
                g.move(uid, *((82, 148, 169) if uid == AXE else (110 + n % 2 * 5, 149 + i, 169)))
        else:
            to_spot(g, n=0)
        n += 1
        look(g)
    assert g.B.state().bouts[HE].recalls == 3 and len(g.log("back")) == 3 and g.row().state == "hunted", g.log("back")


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


def bench(he=(111, 163, 168), **places):
    """The fort of 24 Dec 21:21: he is 16782 (4.0), often in the room off the west stair; 16787 (3.7), 16785 (3.3), 16965 (1.0)."""
    g = H.Hunt("9.3/3", 1, True, wakes=False)
    g.reached = 0                                              # (no door to shut)
    for uid in list(g.W.units.keys()):
        g.job(uid, None)
        g.W.units[uid].sad = True
        g.move(uid, 140, 132, 166)
    g.sleep(16990)
    g.squad(16787, 16785, 16965, 16990)
    g.W.M.members_state = lambda *_: g.lua.table_from({"parched": 0})
    g.move(16782, *he)
    put(g, **places)
    g.mad(16782)
    return g


def put(g, **places):
    for k, p in places.items():
        g.move(int(k[1:]), *p)


THREE = (16787, 16785, 16965)
FAR3 = {"m16787": (138, 148, 169), "m16785": (137, 147, 169), "m16965": (138, 147, 169)}


@lua_test("(21:26, F2) three side by side 33 tiles off, nobody near him: not sent, but to a spot 5 to 15 tiles from him; a civilian near him, or no post to be had: at once")
def _():
    g = bench((107, 156, 168), **FAR3)
    look(g, 3)
    p = g.B.state().spot
    d = max(abs(p.x - 107), abs(p.y - 156)) + 3 * abs(p.z - 168)
    assert not g.log("sent") and g.log("gather") and 5 <= d <= 15, (d, g.log())
    g = bench((107, 156, 168), **FAR3, m16788=(104, 156, 168))
    look(g, 3)
    assert g.log("sent"), g.log()
    g = bench((107, 156, 168), **FAR3)
    g.W.M.station = lambda *_: g.lua.table_from({"ok": False, "error": "refused"})
    look(g, 3)
    assert g.log("sent"), (g.log(), dict(g.row()))


@lua_test("at the spot they go in only within 2 tiles of each other, all in one look; two strong ones there and the third 4 off: not yet, after 100 ticks they do")
def _():
    g = bench(**FAR3)
    look(g, 2)
    p = g.B.state().spot
    put(g, m16787=(p.x, p.y, p.z), m16785=(p.x + 1, p.y + 1, p.z))
    look(g, 6)
    assert not g.log("sent"), "two are not enough for him"
    put(g, m16965=(p.x + 4, p.y, p.z))
    look(g, 3)
    assert not g.log("sent"), g.log()
    put(g, m16965=(p.x + 2, p.y, p.z))
    look(g)
    assert "3 together" in g.log("go in")[0][1] and g.row().going == 3, g.log()
    g = bench(**FAR3)
    look(g, 2)
    p = g.B.state().spot
    put(g, m16787=(p.x, p.y, p.z), m16785=(p.x + 1, p.y + 1, p.z), m16965=(p.x + 4, p.y, p.z))
    look(g, 6)
    assert "within 4 tiles" in g.log("go in")[0][1] and g.log("sent"), g.log()


@lua_test("shut in: they gather at his door, and it opens in the look they go in, not before")
def _():
    g = SH.bench()                                             # (its locked doors part the floor, as DF's do)
    g.lua.execute(H.STUBS.replace("env.dfhack.maps.getWalkableGroup =", "local _ =").replace("W.door(59, 113, 154, 168)", "")
                  .replace("W.B.room_doors =", "local _ ="), g.W, *(H.read(f"ai-berserk-{n}.lua") for n in ("near", "wake", "coming")), None)
    look(g, 4)
    p, he = g.B.state().spot, g.at(SH.MAD)
    group = lambda x, y, z: g.W.env.dfhack.maps.getWalkableGroup(g.lua.table_from({"x": x, "y": y, "z": z}))  # noqa: E731
    assert g.B.state().shut and p and p.z == he[2], g.log()
    assert group(p.x, p.y, p.z) != group(*he) and max(abs(p.x - he[0]), abs(p.y - he[1])) <= 6, ((p.x, p.y, p.z), he, g.log())
    men = [i for i, u in g.W.units.items() if u.military.squad_id != -1 and len(u.inventory)]
    assert len(men) == 3, men
    for i, uid in enumerate(men):
        g.move(uid, p.x - (4 if i == 2 else i), p.y, p.z)
    look(g, 2)
    assert not g.log("opened") and any(d.door_flags.forbidden for d in g.W.doors.values()), g.log()
    g.move(men[2], p.x - 2, p.y, p.z)
    look(g)
    assert g.log("opened")[0] and g.log("sent") and not any(d.door_flags.forbidden for d in g.W.doors.values()), g.log()


def gone(g):
    to_spot(g, THREE)
    look(g)
    assert g.log("sent") and g.row().state == "hunted", g.log()
    return g


@lua_test("(F2 at 105) one of three fell asleep on the way: the two left, 4.3 against his 4.0, are called back; with a civilian near him they go on")
def _():
    for folk in (False, True):
        g = gone(bench(**FAR3))
        g.sleep(16965)
        g.W.units[16787].mining = 0
        if folk:
            g.move(16788, 111, 158, 168)
        look(g)
        assert bool(g.log("back")) is not folk, g.log()


@lua_test("(E2 at 716) the first 7 tiles from him, the next 5 behind: called back before he is alone at him; within 3 of each other: on")
def _():
    g = gone(bench(**FAR3))
    put(g, m16787=(108, 151, 168), m16785=(109, 156, 168), m16965=(108, 150, 168))
    look(g)
    assert "1 of 3" in g.log("back")[0][1], g.log()
    g = gone(bench(**FAR3))
    put(g, m16787=(109, 154, 168), m16785=(109, 156, 168), m16965=(108, 153, 168))
    look(g)
    assert not g.log("back"), g.log()


@lua_test("(21:29, F3) the bare-handed one not sent has an order of his own 25 tiles from him, at the gathering and after `sent`; he bare-handed himself: none")
def _():
    for his in (True, False):
        g = bench(m16787=(138, 148, 169), m16785=(137, 147, 169), m16965=(120, 149, 169))
        TB.give(g, 16965, None)
        g.squad(16787, 16785, 16965, 16786)
        g.move(16786, 138, 146, 169)
        TB.give(g, 16786, T.AXE)
        g.W.units[16785].mining = 9                            # (so that the three armed are enough)
        g.W.places(192)
        if not his:
            TB.give(g, 16782, None)
        own = lambda: g.lua.eval("function(p) local o = p.orders and p.orders[0] return o and o.pos and o.pos.x end")(g.W.squads[192].positions[2])  # noqa: E731
        look(g, 2)
        x = own()
        assert (x is not None and x >= 130) is his, (his, x, g.log(), g.B.report().coming_error)
        if his:                                                # (the muster's own sweep leaves it while the squad gathers)
            g.W.mods['ai-feat-muster'].sweep(False)
            assert own() == x
        if his:
            to_spot(g, (16787, 16785, 16786), n=0)
            look(g)
            assert g.log("sent") and own() is not None and own() >= 130, (own(), g.log())


@lua_test("counted: who is beside him at the first blow, armed or not, looked at every 3 ticks from 6 tiles on; the bench says it beside its verdict")
def _():
    g = bench(**FAR3)
    look(g, 2)
    assert not g.B.unsure()
    for uid in (16782, *THREE):
        g.W.units[uid].body = g.lua.table_from({"wounds": g.lua.table_from([])})
    put(g, m16787=(111, 158, 168))
    look(g)
    assert g.B.unsure()
    put(g, m16787=(111, 162, 168), m16785=(110, 163, 168), m16965=(111, 159, 168))
    look(g)
    L = g.B.report().loose
    assert L.met == 2 and L.blow is None
    g.W.units[16782].body.wounds = g.lua.table_from([1])
    look(g)
    assert (L.blow, L.blow_armed) == (2, 2) and "2 soldier(s) beside him, 2 with" in g.log("first blow")[0][1], g.log()
    look(g)
    assert not g.B.unsure(), "every 25 ticks again after it"
    row = {k: L[k] for k in ("ticks", "among", "at", "blow", "blow_armed", "blow_at", "met")}
    said = SR.loose_words(NS(hunt={"loose": row}))
    assert "2 soldier(s) beside him at the first blow, 2 with a weapon, at tick" in said, said
    row.pop("blow")
    assert "at the first meeting" in SR.loose_words(NS(hunt={"loose": {**row, "met_armed": 1, "met_at": 9}}))


@lua_test("drafted from a drink, or drowsy: after those free to come, though the better fighters")
def _():
    for how in ("DrinkItem", "drowsy", None):
        g = bench()
        g.squad(16786, 16990)
        g.W.places(192)
        for uid in THREE:
            g.W.units[uid].sad = False
            g.W.units[uid].military.squad_id = -1
        put(g, m16786=(120, 149, 169), **FAR3)
        if how == "drowsy":
            g.W.units[16787].counters2 = g.lua.table_from({"sleepiness_timer": 60000})
        elif how:
            g.job(16787, how)
        look(g, 2)
        first = g.log("drafted")[0][1].split(" and ")[0]
        assert (first == g.W.units[16787].name) is (how is None), (how, first)


@lua_test("held for ever by nothing: the six earlier hunts played on, with sleepers who never wake: soldiers sent in each, within a day")
def _():
    for run in H.HUNTS:
        g = H.Hunt(run, 1, True, wakes=False)
        g.mad(g.madman)
        while g.t < 1400 and not g.log("sent") and g.killed_at is None:
            g.tick()
        assert g.log("sent") or g.killed_at, (run, g.log())    # (who falls there is guessed blows: no verdict)


@test("the switch reaches the game: asked only where it differs, and never of an older game side")
def _():
    s = TB.fort({"state": "gathering"})
    ask = lambda cfg: [p.action for p in T._hold(s, cfg) if p.action["type"] == "berserk_kill"]  # noqa: E731
    assert ask({"safety_berserk_coming_on": False}) == []
    s["insane_spared"]["berserk"]["coming"] = True
    assert ask({}) == [] and ask({"safety_berserk_coming_on": False}) == [{"type": "berserk_kill", "on": True, "coming": False}]


if __name__ == "__main__":
    finish()
