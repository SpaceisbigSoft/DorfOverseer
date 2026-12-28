"""0.119 cross-check below: nobody is shut in between the two hatches of the cavern lock; a rescue's wall that won't come down is no
open way; one tank is not filled out of another, and a well shut for a tank that is gone is opened; one lost dwarf with no way up does
not keep the others down there; a gauntlet that breaks before its first part goes on.

    python tests/test_119_cbelow_mends.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import test_112_apart as A  # noqa: E402
import test_118v_bench_goes_on as GO  # noqa: E402
import test_118y_buckets_tank as BT  # noqa: E402
import test_118y_farrescue_lock as FL  # noqa: E402
import planner_far_rescue as PF  # noqa: E402
import planner_water_facts as WF  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402

DAY = 1200
FAR_OFF = ("Momuz", 100, 131, 166)


def between():
    """The way open, Fikod on the lower hatch's step, the switch turned off: it ends now."""
    f, _first, top = FL.opened()
    d = f.p.rescue_far.deep
    f.at(("Fikod", d.x, d.y, d.z), FAR_OFF)
    f.w.C.set_switches(FL.C6.T(f.L, {"far": False}), False)
    return f, top


@test("(lua) the way is shut with somebody on the step between its two hatches: the lower one shut, the upper one left open for him")
def _():
    f, top = between()
    r = f.beat()
    assert f.low.locked and not top.locked and r.stage == "over" and not f.door.locked, dict(r)


@test("(lua) ... he holds the lower one open: he is let up behind the well's locked door first; with a beast near the upper one is shut and it goes on")
def _():
    f, top = between()
    f.low.closed = False
    r = f.beat()
    assert f.low.locked and not top.locked and f.door.locked and r.stage == "closing" and "let up" in r.wait, dict(r)
    foot = f.p.rescue_far.foot
    FL.danger(f, name="Troll", x=foot.x + 5, y=foot.y, z=137)
    r = f.beat()
    assert top.locked and f.door.locked and r.stage == "closing", dict(r)
    FL.danger(f)
    f.low.closed = True
    f.at(("Fikod", 134, 131, 150), FAR_OFF)
    r = f.beat()
    assert f.low.locked and top.locked and not f.door.locked and r.stage == "over", dict(r)


@test("(lua) a danger near while the way is open: he between them can still go up")
def _():
    f, _first, top = FL.opened()
    d, foot = f.p.rescue_far.deep, f.p.rescue_far.foot
    f.at(("Fikod", d.x, d.y, d.z), FL.MINER_UP)
    FL.danger(f, name="Troll", x=foot.x + 5, y=foot.y, z=137)
    r = f.beat()
    assert f.low.locked and not top.locked and f.door.locked and r.stage == "open", dict(r)
    f.at(("Fikod", 134, 131, 150), FL.MINER_UP)
    f.beat()
    assert top.locked and f.low.locked


@test("(lua) the game won't take the wall on their way up down: no hatch is unlocked for nothing and called an open way")
def _():
    f, digs = A.rescued()
    key = "{},{},{}".format(*digs[0][:3])
    top = digs[1][:3]
    f.w.list[1].rescue.hatch = FL.C6.T(f.L, {"x": top[0], "y": top[1], "z": top[2]})
    hatch = FL.C6.T(f.L, {"type": "Hatch", "id": 777, "built": True, "locked": True})
    f.w.bld["{},{},{}".format(*top)] = hatch
    f.wall(key)
    f.L.eval("""function(P) P.dfhack = setmetatable({constructions = {designateRemove = function() return false end}}, {__index = P.dfhack}) end""")(
        f.w.F.reqscript("ai-stair-plug"))
    f.w.now += 40 * DAY
    f.at(("Fikod", 131, 135, 137))
    r = f.w.WS.rescue(131, 135, 137, 18, False)
    assert hatch.locked and not r.unlocked and not r.joined, dict(r)


@test("(lua) the upper hatch destroyed, somebody on its step: he is in the lock; the lower hatch stays shut, the door opens for him, a beast near or not")
def _():
    for near in (False, True):
        f, _first, _top = FL.opened()
        t, foot = f.p.rescue_far.shut_by, f.p.rescue_far.foot
        f.at(("Fikod", t.x, t.y, t.z), FAR_OFF)
        if near:
            FL.danger(f, name="Troll", x=foot.x + 25, y=foot.y, z=137)
        FL.gone(f, "shut_by")
        r = f.beat()
        assert f.low.locked and not f.door.locked and "open for Fikod" in str(r.wait), (near, dict(r))


@test("(lua) a stair an older version began, with room for one hatch: given up in peace, no error at every look")
def _():
    f = FL.LF.Lock()
    assert f.start().ok
    f.dig_new()
    f.p.rescue_far.blind[2] = None
    r = f.beat()
    assert r.stage == "over" and not r.error and not f.door.locked, dict(r)


TWO = BT.MAP.replace("if W.second then", "if W.other then wells[#wells + 1] = own2; zones[#zones + 1] = pond2 end\n            if W.gone then table.remove(zones, 1) end\n            if W.second then", 1) \
    .replace("local shore =", """local own2 = well(20, 20, 5)
W.own2 = own2
local pond2 = {id = 80, type = 'Pond', name = 'AI winter cistern', centerx = 20, centery = 20, z = 5, x1 = 20, y1 = 20, x2 = 20, y2 = 20,
               zone_settings = {pond = {flag = {keep_filled = true}}}}
W.flag2 = pond2.zone_settings.pond.flag
local shore =""", 1) \
    .replace("if z == 9 and", "if z == 4 and x == 20 and y == 20 then return W.other end\n    if z == 9 and", 1) \
    .replace("return id == 77 and pond or nil", "return id == 77 and pond or id == 80 and pond2 or nil", 1)


def two(**kw):
    old, BT.MAP = BT.MAP, TWO
    try:
        return BT.Tank(**kw)
    finally:
        BT.MAP = old


@BT.lua_test("two tanks: the empty one is not filled while the other's well gives water (it is the nearest source); both low: both filled")
def _():
    f = two(zone=True, depth=1, other=4)
    f.days(1, 9)
    assert not f.W.flag.keep_filled and not f.W.flag2.keep_filled and f.W.own_open()
    f.W.other = 2
    f.days(1, 9)
    assert f.W.flag.keep_filled and f.W.flag2.keep_filled and not f.W.own_open()


@BT.lua_test("a tank's pond zone gone while its well is shut for it: the well is opened again, over a reload too")
def _():
    for again in (False, True):
        f = two(zone=True, depth=1)
        f.days(1, 9)
        assert not f.W.own_open()
        f.W.gone = True
        if again:
            f.W.load()
        f.days(1, 9)
        assert f.W.own_open(), again


@test("the longest lost has no way up: the next one is asked for; none left with a way: the rows go back")
def _():
    class M:
        ext: dict = {}
    rows = [{"id": i, "name": f"n{i}", "cause": "no_path", "out_ticks": t, "x": 10 * i, "y": 5, "z": 3} for i, t in ((1, 9 * DAY), (2, 5 * DAY))]
    real, none = WF.rescue_no_way, {10}
    WF.rescue_no_way = lambda _m, r, _w: {"tick": 1} if r["x"] in none else None
    try:
        cfg, p = {**PLANNER_CONFIG, "caverns_far_rescue_on": True}, []
        assert PF.far_rescue({}, cfg, rows, p, [], lambda r: r["name"], lambda r: "days", M()) == []
        assert [x.action["x"] for x in p] == [20]
        none.add(20)
        p.clear()
        assert PF.far_rescue({}, cfg, rows, p, [], lambda r: r["name"], lambda r: "days", M()) == rows and not p
    finally:
        WF.rescue_no_way = real


@test("a gauntlet whose game breaks before its first part: opened again from the copy it was loaded from")
def _():
    s = GO.Slot()
    s.copy = Path("the-copy")
    g = GO.SG.Gauntlet(GO.SB, s, clock=s.clock, sleep=s.sleep, log=lambda *_a: None, names=["goblins", "ambush"])
    real, bad = g.pick, [1]

    def pick(todo):
        if bad:
            bad.pop()
            s.gone = True
            raise GO.SB.Void("no facts from the game for 240 s")
        return real(todo)
    g.pick = pick
    r = g.run()
    assert GO.outcomes(r) == {"goblins": "pass", "ambush": "pass"} and s.reloaded == [s.copy], (r["reasons"], GO.outcomes(r), s.reloaded)


@test("the lock that loses both hatches is played after all the others, second goes too")
def _():
    s = GO.Slot()
    s.breaks = {"ambush": 1}
    g = GO.SG.Gauntlet(GO.SB, s, clock=s.clock, sleep=s.sleep, log=lambda *_a: None, names=["cavern_fetch_both", "cavern_fetch_one", "ambush", "goblins"])
    played, real = [], g.one

    def one(name, *a, **kw):
        played.append(name)
        return real(name, *a, **kw)
    g.one = one
    g.run()
    assert played[-1] == "cavern_fetch_both" and played.count("cavern_fetch_both") == 1 and played.count("ambush") == 2, played


@test("were_visitor's real time holds the moon more that one bitten may need; no other scene's does")
def _():
    for bitten, most in ((True, True), (False, False)):
        s = GO.SF.LongFake()
        p = GO.SG.Gauntlet(GO.SB, s, clock=s.clock, sleep=s.sleep, log=lambda *_a: None, names=["goblins"]).Part("goblins")
        p.sc = {**p.sc, "rule": {**p.sc["rule"], **({"bitten_moon": True} if bitten else {})}}
        t, began = [0], []

        def clock():
            return s.clock() + t[0]

        def verdict():
            if not began:
                began.append(1)
                t[0] = 900 + p.days * 90 + 600
                return None
            return "pass", ["seen"]
        p.clock, p.verdict = clock, verdict
        p.good_at = 1e12
        try:
            got = p.watch()[0]
        except GO.SB.Void as e:
            got = str(e)
        assert (got == "pass") is most and (most or "too long" in got), (bitten, got)


if __name__ == "__main__":
    sys.exit(finish())
