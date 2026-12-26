"""0.113, the second water review mended: the stair cut against beasts, fallers, lost records and other people's orders; the
lone builder let out for certain; a well with no age.

    python tests/test_113_mend2_water.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import test_106_caverns as C6  # noqa: E402
import test_113_needs_wells as N  # noqa: E402
import test_113_oldstairs_cut as O  # noqa: E402
import test_113_shorewell_builder as S  # noqa: E402

TOP, BOOK = O.TOP, "ai-overseer/stair-cut"


def off(f):
    f.w.C.set_switches(C6.T(f.L, {"cut": False}), False)


@test("(1) no stair down with a danger near the top, nor with a beast loose and the rescue stair's hatch open or the shaft gate lost; "
      "the wish is kept; a beast far off behind a locked hatch keeps nobody shut in")
def _():
    f = O.Well()
    f.at()
    f.floored()
    off(f)
    f.at(("Stinthad", 134, 131, 150))
    n = len(f.w.texts)
    f.w.dangers = C6.T(f.L, [{"id": 3, "name": "a troll", "x": 130, "y": 131, "z": 166}])
    f.beat()
    assert len(f.w.texts) == n and f.cut.load_book().open[TOP]
    f.w.dangers = C6.T(f.L, [])
    f.w.beasts = C6.T(f.L, [{"name": "Alu", "cavern": True, "x": 278, "y": 262, "z": 117}])
    f.w.bld["134,131,143"].locked = False
    f.beat()
    f.w.bld["134,131,143"].locked = True
    f.w.list[1].gate_state = "no_hatch"
    f.beat()
    assert len(f.w.texts) == n
    f.w.list[1].gate_state = "open"
    f.beat()
    assert f.last() == [f"Cd {TOP}"], f.last()


@test("(2, 14) somebody on the step under the order: the order goes, whoever he is; the step is natural again: nothing watched for ever")
def _():
    f = O.Well()
    f.at()
    assert f.step() == "cut_cut"
    f.tile(134, 131, 166, "STAIR_DOWN", 1, designated=True)
    f.at(("Likot", 134, 131, 166))
    f.beat()
    assert list(f.w.unmarked.values()) == [TOP] and not f.w.F.active() and f.cut.load_book().ours[TOP] is None
    f.at()
    assert f.step() == "cut_cut"
    f.tile(134, 131, 166, "STAIR_DOWN", 1, designated=True)
    assert f.cut.open_for(f.w.list[1], False) is None and not f.w.F.active() and f.step() is None, "held open for them, not watched"
    # the order lost by the game itself
    f = O.Well()
    f.at()
    assert f.step() == "cut_cut"
    f.beat()
    assert f.w.F.active()
    f.w.now += 1300
    f.beat()
    assert not f.w.F.active()


@test("(3) the record not saved: no channel is ordered")
def _():
    f = O.Well()
    f.at()
    f.L.execute("local C, w = ... local was = C.reqscript('ai-util') was.site_put = function(k, v) if w.nosave then return false, 'x' end w.site[k] = v return true end",
                f.cut, f.w)
    f.w.nosave = True
    assert f.step() == "refused" and len(f.w.digs) == 0
    f.w.nosave = None
    assert f.step() == "cut_cut" and len(f.w.digs) == 1


@test("(4) a given-up well is closed only over rock or a floor: a stair, a ramp or what is not known in its shaft's top is a way in")
def _():
    f = O.Well(phase="cancelled")
    f.built(TOP, "FLOOR")
    for shape, shut in (("STAIR_UPDOWN", False), ("STAIR_UP", False), ("RAMP", False), ("BROOK_TOP", False), ("WALL", True), ("FLOOR", True)):
        f.tile(135, 131, 166, shape, 1)
        assert f.cut.closed(f.w.list[1]) is shut, shape


@test("(5) somebody on the landing that is reached over the step alone: it waits; so where that way goes on to another level")
def _():
    f = O.Well()
    f.at(("Kib, drinking", 135, 130, 166))
    assert f.step() is None and "parted" in f.row()["why"], f.row()
    f.at()
    f.tile(135, 130, 166, "STAIR_UP", 1)
    assert f.step() is None and "another level" in f.row()["why"], f.row()
    f.tile(135, 130, 166, "FLOOR", 1)
    assert f.step() == "cut_cut"


@test("(6) the hatch taken off for the cut: the well's door rule puts none back within the day; switched off, or a day on, it does")
def _():
    f = O.Well(hall=True)
    f.at()
    f.w.C.set_switches(C6.T(f.L, {"cut": True, "cutlids": True}), False)
    well = f.w.list[1]
    well.gallery = None
    f.w.bld[TOP] = C6.T(f.L, {"type": "Hatch", "id": 955, "built": True, "locked": True})
    assert f.step() == "cut_lid"
    f.w.bld[TOP] = None
    assert f.w.WS.place_door(well, True).stage == "waiting"
    f.w.now += 1300
    assert f.w.WS.place_door(well, True).stage == "place"
    f.w.now -= 1300
    off(f)
    assert f.w.WS.place_door(well, True).stage == "place"


@test("(7) switched off with a stair of ours open: once nobody is below it is taken away and floored all the same")
def _():
    f = O.Well()
    f.at()
    f.floored()
    f.at(("Stinthad", 134, 131, 150))
    f.beat()
    f.built(TOP, "STAIR_DOWN")
    off(f)
    f.w.now += 10 * 1200
    f.beat()
    assert not len(f.w.removed), "he is still below"
    f.at()
    f.beat()
    assert list(f.w.removed.values()) == [TOP]
    f.channelled()
    f.beat()
    assert f.last() == [f"Cf {TOP}"]
    f.built(TOP, "FLOOR")
    f.beat()
    assert not f.w.F.active()


@test("(8) somebody else's order on our floor: the rescue leaves it alone and does not call the way open")
def _():
    f = O.Well()
    f.at()
    f.floored()
    f.tile(134, 131, 166, "FLOOR", 1, material="CONSTRUCTION", designated=True)
    for dry in (True, False):
        r = f.cut.open_for(f.w.list[1], dry)
        assert r and not r.ok and r.digging, dry
    assert not len(f.w.unmarked)


@test("(9) he can't be let out: the burrow keeps its tiles, the call stays on record and is asked again until he is out")
def _():
    lua, env, W, act = S.world()
    assert act(id=5).ok
    lua.execute("""local env, W = ... local was = env.GAME.join
      env.GAME.join = function(b, u, on) if W.stuck and not on then error('x') end return was(b, u, on) end""", env, W)
    W.stuck = True
    W.alarm = True
    W.run(100)
    assert W.inn[2] and list(W.tiles) and env.section().now
    assert not act(stop=True).ok
    env.loaded()
    W.alarm = False
    W.run(100)
    assert W.inn[2] and env.section().now
    W.stuck = None
    W.run(50)
    s = env.section()
    assert not W.inn[2] and not list(W.tiles) and s.now is None and s.last.why, dict(s)


@test("(10) taken from the near-gates burrow: given back to it on every way out, a failed start too")
def _():
    for fail in (False, True):
        lua, env, W, act = S.world()
        lua.execute("local env, W = ... W.back = {} env.GAME.back_near = function(u) W.back[u.id] = true end", env, W)
        W.units[2].burrows = lua.table_from([50])
        W.break_join = fail
        assert act(id=5).ok is not fail
        if not fail:
            assert not W.back[2]
            W.alarm = True
            W.run(50)
        assert W.back[2] and not W.back[1], fail


@test("(11) a building the bridge refuses for itself lets the next one have its turn; a refusal of the hour does not")
def _():
    lua, env, W, act = S.world()
    W.site.jobs[1].worker = lua.table_from({"id": 9})
    assert act(id=5).building == 5
    W.alarm = True
    assert act(id=5).building is None
    s = S.report([S.WELL, {"id": 2, "kind": "Workshop", "days": 300, "reach": True}])
    a, _, m = S.ask(s)
    S.F.record(a[0], {"ok": False, "rejected": True, "error": "the alarm is on"}, m, 10 ** 6)
    assert S.ask(s, m)[0][0]["id"] == 1403
    S.F.record(a[0], {"ok": False, "rejected": True, "building": 1403}, m, 10 ** 6)
    assert S.ask(s, m)[0][0]["id"] == 2 and S.ask(s, m, 10 ** 6 + 4 * 1200)[0][0]["id"] == 1403


@test("(12) the site's own tiles refused by the game: nobody is called; its rim refused: no matter")
def _():
    for x, ok in ((10, False), (30, False), (9, True)):
        lua, env, W, act = S.world()
        lua.execute("""local env, X = ... local was = env.GAME.tile
          env.GAME.tile = function(b, x, y, z) if x == X then return false end return was(b, x, y, z) end""", env, x)
        r = act(id=5)
        assert r.ok is ok and bool(W.inn[2]) is ok and bool(W.left[2]) is ok, (x, dict(r))


@test("(13) a well ordered whose age is not told holds no other back")
def _():
    row = {"id": 1403, "kind": "Well", "x": 68, "y": 123, "reach": True}
    assert N.ask(N.fort(waits=[row]))[0] and not N.ask(N.fort(waits=[{**row, "days": 0}]))[0]


if __name__ == "__main__":
    finish()
