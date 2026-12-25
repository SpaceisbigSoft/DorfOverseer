"""(0.109.4, second review) Going in as one (lua/ai-berserk-coming.lua): what could send them one by one all the same,
keep them from going, or leave something behind.

    python tests/test_1095_review_berserk.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test  # noqa: E402

import berserk_hunts as H  # noqa: E402
import test_109_berserk as TB  # noqa: E402
import test_1091_berserk_together as T  # noqa: E402
import test_1092_berserk_shut as SH  # noqa: E402
from test_1094_berserk_coming import FAR3, THREE, bench, gone, look, put  # noqa: E402

lua_test = make_test(before=TB.need)
HE = 16782


def spot(g):
    p = g.B.state().spot
    return (p.x, p.y, p.z)


def posts(g, sid=192):
    return [(o.pos.x, o.pos.y, o.pos.z) for o in T.squad_orders(g, sid) if o.pos]


def ticks(g, n):
    """n looks 3 ticks apart, as while a soldier is near him."""
    for _ in range(n):
        g.W.t = g.W.t + 3
        g.B.look(False)


@lua_test("the place they gather at is on their side of him, whichever side they come from: never past him, one by one")
def _():
    for x in (138, 62):
        g = bench((100, 150, 168))
        put(g, m16787=(x, 150, 168), m16785=(x, 151, 168), m16965=(x, 149, 168))
        look(g, 2)
        p = spot(g)
        assert (p[0] > 100) is (x > 100) and 5 <= max(abs(p[0] - 100), abs(p[1] - 150)) <= 12, (x, p)


@lua_test("shut in, he right behind the door and the first of them outside it: he is at nobody, the door stays locked until they go as one")
def _():
    g = SH.bench()
    g.lua.execute(H.STUBS.replace("env.dfhack.maps.getWalkableGroup =", "local _ =").replace("W.door(59, 113, 154, 168)", "")
                  .replace("W.B.room_doors =", "local _ ="), g.W, *(H.read(f"ai-berserk-{n}.lua") for n in ("near", "wake", "coming")), None)
    look(g, 4)
    assert g.B.state().shut, g.log()
    p, he = spot(g), g.at(SH.MAD)
    men = [i for i, u in g.W.units.items() if u.military.squad_id != -1 and len(u.inventory)]
    door = min((d for d in g.W.doors.values() if d.door_flags.forbidden), key=lambda d: max(abs(d.x - p[0]), abs(d.y - p[1])))
    g.move(SH.MAD, door.x, door.y + (1 if he[1] > door.y else -1), door.z)
    g.move(men[0], door.x, door.y - (1 if he[1] > door.y else -1), door.z)
    look(g, 2)
    assert not g.log("opened") and not g.log("sent"), g.log()
    L = g.B.report().loose
    assert L.met is None, "nobody has met him through a door"


@lua_test("enough of them at the spot but 3 apart, and he comes at them: they go at him; not sent off to another place, their backs to him")
def _():
    g = bench(**FAR3)
    look(g, 2)
    p = spot(g)
    put(g, m16787=p, m16785=(p[0] + 1, p[1], p[2]), m16965=(p[0] + 3, p[1], p[2]))
    look(g)
    assert not g.log("sent"), g.log()
    g.move(HE, p[0] - 4, p[1], p[2])
    look(g)
    assert g.log("sent") and g.row().going == 3, (spot(g), p, g.log())


@lua_test("two berserk at once: one place to gather, not another one at every look; and they go")
def _():
    g = bench((90, 150, 168), **FAR3)
    g.move(16788, 125, 160, 168)
    g.mad(16788)
    look(g, 3)
    p = posts(g)
    look(g, 4)
    assert len(g.log("gather")) <= 2 and posts(g) == p, g.log("gather")
    put(g, m16787=p[0], m16785=(p[0][0] + 1, *p[0][1:]), m16965=(p[0][0] + 1, p[0][1] + 1, p[0][2]))
    look(g, 2)
    assert g.log("sent"), g.log()


@lua_test("a soldier asleep near him where they are to gather, nobody up beside him yet: a man in danger, they go; a comrade there: they gather")
def _():
    for up in (False, True):
        g = bench(**FAR3)
        look(g, 2)
        p = spot(g)
        put(g, m16990=(p[0], p[1] - 1, p[2]), **({"m16965": p} if up else {}))
        look(g)
        assert bool(g.log("sent")) is not up, (up, g.log())


@lua_test("drafted: one with a pick at his drink before one with empty hands and nothing to do")
def _():
    for how in ("DrinkItem", None):
        g = bench()
        for uid in THREE:
            g.W.units[uid].military.squad_id = -1
            g.W.units[uid].sad = False
            if how:
                g.job(uid, how)
        g.W.squads[192] = None
        for uid in (16788, 16989, 16783):
            TB.give(g, uid, None)
            g.W.units[uid].sad = False
            g.move(uid, 137, 148, 169)
        put(g, **FAR3)
        look(g, 2)
        got = g.log("drafted")[0][1].split(" and ")
        assert set(got) == {g.W.units[u].name for u in THREE}, (how, got)


@lua_test("a bowman who stands 14 tiles off to shoot is with those going in: they are not called back for him; an axe standing there: they are")
def _():
    for bow in (True, False):
        g = gone(bench(**FAR3))
        if bow:
            g.W.M.squad_power = g.lua.eval("function() return {ranged = 1} end")
        put(g, m16787=(111, 157, 168), m16785=(111, 149, 168), m16965=(112, 149, 168))
        look(g)
        assert bool(g.log("back")) is not bow, (bow, g.log())


@lua_test("one squad of two that can't be posted: those who gather still go as one, not each from wherever he is")
def _():
    g = bench(**FAR3)
    g.squad(16786, id=300)
    g.W.places(300)
    g.move(16786, 139, 148, 169)
    real = g.W.M.station
    g.W.M.station = lambda sid, *a: g.lua.table_from({"ok": False, "error": "refused"}) if sid == 300 else real(sid, *a)
    look(g, 6)
    assert g.log("gather") and not g.log("sent"), g.log()


@lua_test("looks every 3 ticks end: a soldier near him whom he never meets; and none with the switch off")
def _():
    g = bench(**FAR3)
    look(g, 2)
    g.move(16990, 111, 158, 168)
    look(g)
    assert g.B.unsure()
    ticks(g, 400)
    assert not g.B.unsure(), "1200 ticks at eight times the cost"
    g = bench(**FAR3)
    g.B.state().coming_off = True
    look(g, 2)
    g.move(16990, 111, 158, 168)
    look(g)
    assert not g.B.unsure()


@lua_test("a civilian on his way past him is still turned back three times at 25 ticks each, not three times within 9 ticks")
def _():
    g = bench(**FAR3)
    look(g, 2)
    c = g.W.units[16788]
    g.move(16788, 130, 163, 168)
    g.lua.execute("""local W, c = ...
      W.B.state().alarm = {id = 16782}
      W.env.dfhack.maps.getTileFlags = function() return {} end
      W.dropped = 0
      W.mods['ai-threats'].drop_path = function(u) if u == c then W.dropped = W.dropped + 1 end end
      c.path = {path = {x = {[0] = 120, 112}, y = {[0] = 163, 163}, z = {[0] = 168, 168}}}
      setmetatable(c.path.path.x, {__len = function() return 2 end})""", g.W, c)
    ticks(g, 6)
    assert not g.B.report().near_error, g.B.report().near_error
    n = g.W.dropped
    assert n >= 1, "turned at all"
    ticks(g, 6)
    assert g.W.dropped > 3, (n, g.W.dropped)


@lua_test("he is dead, or it is halted: nothing of this hunt is left for the next one")
def _():
    for halted in (False, True):
        g = bench(**FAR3)
        g.W.M.station = lambda *_: g.lua.table_from({"ok": False, "error": "refused"})
        look(g, 3)
        S = g.B.state()
        S.wounds, S.off_at, S.close = g.lua.table_from({16787: 0}), g.lua.table_from({"x": 1, "y": 1, "z": 1}), True
        if not halted:
            g.W.units[HE].dead = True
        g.W.look(2, halted)
        left = {k: S[k] for k in ("close", "wounds", "off_at", "kept_off", "spot_how", "spot", "gather_why", "bouts") if S[k] is not None}
        assert not left and not g.B.unsure(), (halted, left)


if __name__ == "__main__":
    finish()
