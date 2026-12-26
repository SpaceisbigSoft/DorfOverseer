"""(0.118, lane game8) What the eighth game's passes hid: one soldier shut out alone walked at five goblins by his squad's kill
order while nineteen stood at the gate; the work leash was let go for the alarm's own cancelled jobs.

    python tests/test_118_game8_lone.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import test_106_arrivals as TA  # noqa: E402
import test_111_muster_fight as F  # noqa: E402
import test_113_armies_together as A3  # noqa: E402
from features import f_arrivals as FA  # noqa: E402

NONE_NEAR = "MODS['ai-past-beast'].instead = function() return nil end\n"       # (shut out, no danger near yet: as the game's own says)


@test("lua: shut out alone on his squad's kill order, the enemy far: he stands; one near: he fights; no kill order: left at his work")
def _():
    L, C, g = F.world(F.FOE + NONE_NEAR + "SHUT = true man(7, 1, -10, 4) kill(7)")
    C.set(True)
    assert g.own(7, 1) == (1, -10, 4), g.own(7, 1)
    g.beat(300)
    assert g.own(7, 1) == (1, -10, 4) and C.report().given == 1, "given once"
    L.execute("FOES[1].pos.x = -20")
    g.beat()
    assert g.own(7, 1)[0] == 0, "ten tiles off: the squad's order again"
    _L, C, g = F.world(F.FOE + NONE_NEAR + "SHUT = true man(7, 1, -10, 4)")
    C.set(True)
    assert g.own(7, 1)[0] == 0


@test("lua: two shut out on a kill order: the one the other goes to stands too; the way open again: both come in")
def _():
    L, C, g = F.world(F.FOE + NONE_NEAR + "SHUT = true man(7, 1, -30, 4) man(8, 2, -10, 4) kill(7) kill(8)")
    C.set(True)
    assert g.own(7, 1) == (1, -10, 4) and g.own(8, 2) == (1, -10, 4), (g.own(7, 1), g.own(8, 2))
    L.execute("SHUT = false")
    g.beat(300)
    p = C.posts()["1"]
    assert g.own(8, 2) == (1, p.x, p.y), g.own(8, 2)


@test("lua: the party at the gate goes for one of its own outside with the enemy at 25 tiles from him, not for one far from it")
def _():
    def stage(x):
        _L, A, g = A3.world(A3.MEN + A3.GOBLINS + f"man(1, 77, {x}, 4) send(1) send(2)")
        A.set(_L.table(1, 2), _L.table(x=6, y=4, z=5))
        # he stands there on ai-muster-call's order: none of the party's men
        _L.execute("SQ[1].positions[#SQ[1].positions].orders:insert('#', {move = true, pos = {x = %d, y = 4, z = 5}})" % x)
        g.play(230, None, False)
        p = A.report().parties[1]
        return p.stage, p.why
    assert stage(-70) == ("out", "one of ours is at grips"), stage(-70)
    assert stage(-20)[0] == "gather", stage(-20)


def _leash(cancels, tick, alarm, book, birds=False):
    s = TA.st(near={"on": True, "radius": 25, "far": [], "since": TA_NOW - 9000}, a=TA.arr(leash={
        "on": not birds, "birds": birds, "radius": 25, "wood": False, "tick": TA_NOW, "parched": 0, "cancels": cancels}), tick=tick)
    s["civ_alert"] = alarm
    return FA.leash_stop(s, TA.CFG, book, birds, birds)


TA_NOW = 253 * 403200 + 50000


@test("the leash: 1,171 jobs called off under the alarm are the alarm's, and for a day after it; from then on its own again; thirst counts always")
def _():
    for birds in (False, True):
        book = {"leash_cancels": 4}
        for t in range(50000, 57200, 600):                                 # game 8: six days of alarm
            assert _leash(1171, t, True, book, birds) == "", (birds, t)
        assert _leash(1171, 57300, False, book, birds) == "" and _leash(1171, 57900, False, book, birds) == ""
        assert book["leash_cancels"] == 4
        assert _leash(60, 58600, False, book, birds) == "" and "60 jobs" in _leash(60, 59900, False, book, birds), birds
    s = TA.st(near={"on": True, "radius": 40, "far": [], "since": TA_NOW - 9000},
              a=TA.arr(leash={"on": True, "radius": 40, "wood": False, "tick": TA_NOW, "parched": 3, "cancels": 0}))
    s["civ_alert"] = True
    assert "thirsty" in FA.leash_stop(s, TA.CFG, {"leash_cancels": 4})


@test("the leash off under an alarm: its cancelled jobs are no measure of the days without it either")
def _():
    s = TA.st(a=TA.arr(leash={"on": False, "cancels": 900}))
    s["civ_alert"], book = True, {"leash_cancels": 4}
    FA.leash_stop(s, TA.CFG, book)
    assert book["leash_cancels"] == 4 and "leash_read" not in book


@test("lua: the refuge scene's record says why its bridge moved, each reason once, none from before the scene")
def _():
    need_lua()
    import test_117_pf_refuge_scenes as R
    s, _w, _b = R.staged(inside=7)
    s.g.lua.execute("""local W, src = ...; local real, how, M = W.env.reqscript, nil, setmetatable({}, {__index = _G})
        M._ENV, W.watcher = M, {id = 'refuge', up = false, why = 'old', tick = -9}
        M.reqscript = function(n) return n == 'ai-defence-works' and {LAST = W.watcher} or real(n) end
        assert(load(src, 'how', 't', M))()
        W.env.reqscript = function(n) if n == 'ai-scenario-how' then return M end return real(n) end""",
                    s.W, (ROOT / "lua" / "ai-scenario-how.lua").read_text(encoding="utf-8"))
    s.W.run(100)
    assert "pulls" not in s.told()["scene"]
    for i, (up, why) in enumerate(((True, "all who hide are in"), (True, "all who hide are in"), (False, "no danger is inside the fort"))):
        at = s.told()["scene"]["sent_at"] + 10 ** 6 + i
        s.W.watcher = s.g.to({"id": "refuge", "up": up, "why": why, "tick": at})
        s.W.run(50)
    got = s.told()["scene"]["pulls"]
    assert [(r["up"], r["why"]) for r in got] == [(True, "all who hide are in"), (False, "no danger is inside the fort")], got
    assert not s.told().get("error")


if __name__ == "__main__":
    finish()
