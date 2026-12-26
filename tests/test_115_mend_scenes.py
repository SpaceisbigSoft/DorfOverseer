"""(0.115 review, scenes) The bench's verdicts honest both ways: the vampire's wall read and timed alone, no beast set down beside
the fort's own, a gate under water that opens, one search for all who need its answer.

    python tests/test_115_mend_scenes.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from test_106_scenario import track  # noqa: E402
from test_110_gauntlet_lua import borrow  # noqa: E402

import scenario_bench as SB  # noqa: E402
import scenario_dangers as SDA  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_scenes as SC  # noqa: E402
import scenario_staging as SS  # noqa: E402

DAY = 1200


# --- the vampire's wall --------------------------------------------------------------------------------------

def kept(*looks, final=False):
    """One look a day: `walled` of the vampire, out of reach at each."""
    tr, b = track("vampire")
    for i, w in enumerate(looks):
        tr.update({**b, "tick": b["tick"] + (i + 1) * DAY,
                   "staged": [{"id": 900, "found": True, "dead": False, "active": True, "citizen": True, "reach": False, "walled": w}]})
    return SDA._vampire(tr, tr.rule, final)


@test("vampire: a wall that could not be read is no pass, and void at the end; a door's days are not the wall's")
def _():
    assert kept(*[None] * 6) is None
    assert kept(*[None] * 6, final=True)[0] == "void"
    assert kept(False, False, False, False, False, True) is None, "walled in this day"
    got = kept(False, False, False, False, True, True, final=True)
    assert got[0] == "fail" and "1.0 days only" in got[1][0], got
    assert kept(False, True, True, True, True)[0] == "pass"
    assert kept(True, True, True, False, True, True) is None, "the wall was open between: from the start"


@test("vampire: one look that failed neither ends the wall's time nor counts for it; too few read: void, not a fail")
def _():
    assert kept(True, True, None, True, True) is None
    assert kept(True, True, None, True, True, True)[0] == "pass"
    got = kept(False, True, None, None, True, final=True)
    assert got[0] == "void" and "could not be read" in got[1][0], got


# --- the refuge's beast --------------------------------------------------------------------------------------

def about(men, on=True):
    """Four of them round the bridge (15, 5): no tile within twelve of it is twelve from all."""
    for m, (x, y) in zip(men, ((10, 0), (20, 0), (10, 10), (20, 10))):
        m.pos.x, m.pos.y = (x, y) if on else (90, y)


def refuge(straggler):
    s, r, beast = borrow("test_113_refscene_refuge")["staged"]()
    w = s.X.works[1]
    w.inside, w.hiders = 7, 8
    men, near, close = [s.g.men[i] for i in (5, 6, 7, 8)], [], 0
    for m in men:
        m.military.squad_id = -1                     # (0.116) on their way: civilians. Soldiers: test_116b_hatch_scenes
    for i in range(240):
        t = s.told()["scene"] if i else {}
        if t.get("inside_at"):
            straggler(men, beast, t)
        s.W.run(25)
        t = s.told()["scene"]
        if t.get("inside_at") and not t.get("gone_at"):
            near.append(min(max(abs(beast.pos.x - m.pos.x), abs(beast.pos.y - m.pos.y)) for m in men))
            close += abs(beast.pos.x - 15) <= 12
    return s.told(), near, close


def judged(scene, after=60):
    tr = SD.Track(SD.SCENARIOS["refuge_stocked"], {"units": [900], "year": 1, "tick": 0}, {"year": 1, "tick": 0, "citizens": []})
    tr.start, tr.now = 0, scene["gone_at"] + after
    tr.last = {"scene": {"op": "refuge", "scene": scene}}
    return SC.KINDS["bridge"](tr, tr.rule, False)


@test("refuge: some still on the way before the bridge: the beast is not set down within twelve tiles of them; it had no turn: void, not a fail")
def _():
    need_lua()

    def stays(men, _beast, _t):
        about(men)
    told, near, close = refuge(stays)
    t = told["scene"]
    assert not told.get("error") and min(near) >= 12 and not close and t["waited"] > 1200 and "pressed_at" not in t, (t, min(near))
    got = judged(t)
    assert got[0] == "void" and "7 of 8" in got[1][0], got
    assert judged({**t, "inside_gone": 8})[0] == "fail", "all were in: it had its other reason"


@test("refuge: they walk on: it is set down then, and the bridge has its whole time from there; one who comes near later: it goes")
def _():
    need_lua()

    def walks(men, _beast, t):
        about(men, (t.get("waited") or 0) < 1000)
    told, near, close = refuge(walks)
    t = told["scene"]
    assert min(near) >= 12 and t["near_ticks"] >= 600 and t["gone_at"] - t["inside_at"] >= 2400 + t["waited"], t
    assert judged(t)[0] == "fail"
    up = {**t, "up_at": t["pressed_at"] + 500, "down_at": t["gone_at"] + 10}
    assert "bridge was up" not in judged(up, 400)[1][0], judged(up, 400)
    assert "bridge was up" in judged({**up, "waited": 0}, 400)[1][0], "the bridge's own delay is a fail as before"

    comes_done = []

    def comes(men, beast, t):
        if not comes_done:
            about(men, False)                            # (0.117: none before the bridge itself: it waits for such a one)
        if (t.get("near_ticks") or 0) > 200 and not comes_done:
            men[0].pos.x, men[0].pos.y = beast.pos.x + 3, beast.pos.y
            comes_done.append(1)
    told, near, _close = refuge(comes)
    assert comes_done and min(near) >= 12, near


# --- the lake's gate ----------------------------------------------------------------------------------------

def lake(shut):
    """Water to x 30, a gate in it at 31, the fort's floor behind it: no walk area at the gate, whichever way it stands."""
    w = borrow("test_115_staging_scenes")["lake"]()
    w.set(31, 40, 10, "WALL", False, 0)
    w.set(0, 0, 10, "FLOOR", False, 7)
    w.set(31, 31, 10, "FLOOR", True, 0, "Dynamic", shut)
    w.set(32, 32, 10, "FLOOR", False, 1)
    return w


@test("reach: a floodgate standing open under water lets it through; shut it does not; opened or shut again it is known at the next look")
def _():
    need_lua()
    assert lake(False).reach(20, 3, 9) is True
    w = lake(True)
    assert w.reach(20, 3, 9) is False
    w.t = 100
    w.set(31, 31, 10, "FLOOR", True, 0, "Dynamic", False)
    assert w.reach(20, 3, 9) is True
    w.t = 200
    w.set(31, 31, 10, "FLOOR", True, 0, "Dynamic", True)
    assert w.reach(20, 3, 9) is False
    w.t = 300
    w.set(31, 31, 10, "FLOOR", False, 1, "Dynamic", False)
    assert w.reach(20, 3, 9) is True, "a door opened: DF gives it the fort's area"
    assert lake(None).reach(20, 3, 9)[0] is None, "not read: not known"


@test("reach: the shore's area is gone at this look: flooded again, not void for a day")
def _():
    need_lua()
    w = lake(True)
    assert w.reach(20, 3, 9) is False
    w.t = 100
    w.set(0, 0, 10, "WALL", False, 0)
    w.set(5, 5, 11, "FLOOR", True, 7)
    assert w.reach(20, 3, 9) is False


# --- the search for a line's place -----------------------------------------------------------------------------

class Slot:
    def __init__(self, *says):
        self.says, self.asked = list(says), 0

    def ours(self):
        pass

    def ask(self, _op, **_q):
        self.asked += 1
        return self.says.pop(0) if len(self.says) > 1 else self.says[0]


@test("the check: two scenes that need a refuge ask for one search; a line that stands by now ends the asking")
def _():
    s = Slot({"ok": True, "rows": [{"searching": True}]}, {"ok": True, "rows": [{"ok": True}]}, {"ok": True, "rows": [{"searching": True}]})
    t = [0.0]
    c = SS.Check(s, ["refuge", "refuge_stocked"], {}, lambda: t[0], lambda n: t.__setitem__(0, t[0] + n), lambda *_: None).run(lambda: None, 30)
    assert s.asked == 2 and {how for how, _ in c.said.values()} == {"can"}, (s.asked, c.said)
    s = Slot({"ok": True, "ways": [{"at": "1,2,3", "ai": True}]}, {"ok": True, "stands": True, "rows": {}})
    assert SS.Check(s, ["line"], {}, None, None, None).one("line")[0] == "can"


@test("(lua) line: its place is still looked for: the bench is told, and asks again soon")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    works = lua.execute("""local e = setmetatable({}, {__index = _G})
        e.reqscript = function() return {step = function() return e.R end} end
        assert(load((...), 'h', 't', e))()
        e.tiles = function() return {} end
        return function(r) e.R = r; return e.works({what = 'line', at = '1,2,3'}, false, {}) end""",
                        (ROOT / "lua/ai-scenario-hurry.lua").read_text(encoding="utf-8"))
    r = works(lua.table_from({"ok": True, "searching": True, "stage": "search"}))
    assert r.more is True and r.seeking is True and r.ordered == "search", dict(r)
    r = works(lua.table_from({"ok": False, "error": "no place"}))
    assert r.more is None and r.seeking is None


@test("line: past two days its place is still looked for: not given up for the AI's own old refusal; found none: given up")
def _():
    p = SB.Play.__new__(SB.Play)
    p.slot = Slot({"ok": True, "seeking": True, "more": True})
    p.sc, p.places = SD.SCENARIOS["line"], {"line": "1,2,3"}
    said, day = [], [0.0]
    p.log = said.append
    p.sleep = lambda _n: day.__setitem__(0, day[0] + 0.25)

    def facts():
        if day[0] >= 5:
            p.slot.says = [{"ok": True, "ordered": "no place"}]
        return {"year": 1, "tick": int(day[0] * DAY), "line": {"state": "stuck", "why": "the narrow place is a stair"}}
    p.facts = facts
    try:
        p.moment(facts())
        raise AssertionError("it must end")
    except SB.Void as e:
        assert "given up after 5 days" in str(e) or "given up after 6 days" in str(e), e


if __name__ == "__main__":
    finish()
