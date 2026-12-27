"""(0.109.2, inbox) A level's own stair cells stay stairs when its digging is raised or renewed.

Night of 24 Dec: the chronicle halls of A (levels 83/84) and B (86/87): two weeks in, prioritize_project
marked every wall tile of both levels again as a plain 'd', the '>' and '<' of the drawing too. The upper
level was dug and furnished, its way down a floor; the lower one stood at 0 of 247 for 336 days, no tile in
reach, in one of the fort's two building slots. B's Deep Tombs (92/93) were on the same road at the end.

    python tests/test_1092_inbox_stairs.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test  # noqa: E402

import test_r37_dig_jobs as R37  # noqa: E402
from planner import Memory  # noqa: E402
from planner_building_rooms import _dig_stall_rule  # noqa: E402
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY  # noqa: E402

LUA, B, W, job = R37.LUA, R37.B, R37.W, R37.job
test = make_test(before=R37.reset)


def hall(key="j", dig_pri=None):
    """x 50-52 y 50 z 20: two floors and the stair at 52, marked as the drawing says."""
    R37.need()
    R37.lua_setup()
    p = R37.level(dig_pri=dig_pri)
    p.cells.dig = LUA.table_from({1: LUA.table_from({"x": 0, "y": 0, "text": "d(2x1)"}),
                                  2: LUA.table_from({"x": 2, "y": 0, "text": key})})
    W.set(52, 50, 20, LUA.table_from({"designated": True, "dig_text": key}))
    return p


@test("a raise keeps the way down a stair, at the new priority; the floors as before")
def _():
    for key in ("j", "u", "i"):
        hall(key)
        r = B.prioritize_project(1, 2)
        assert r.ok and r.tiles == 3, dict(r)
        assert [W.get(x, 50, 20).dig_text for x in (50, 51, 52)] == ["d2", "d2", key + "2"], key


@test("a renewed stair job comes back as a stair")
def _():
    hall("j", dig_pri=2)
    LUA.globals().set_jobs(LUA.table_from({1: job(52, 50, 20)}))
    assert B.free_dig_jobs(1).renewed == 1
    assert W.get(52, 50, 20).dig_text == "j2"


@test("a way down dug as a floor is not done: reported, put back as a stair by redig, then done")
def _():
    p = hall("j")
    for x in (50, 51, 52):
        W.set(x, 50, 20, LUA.table_from({"shape": "FLOOR", "designated": False}))
    d = B.dig_progress(p)
    assert d.total == 3 and d.dug == 2 and d.redig_due == 1 and d.stuck == 0, dict(d)
    r = B.redig_projects()
    assert r.ok and r.tiles == 1 and W.get(52, 50, 20).dig_text == "j", dict(r)
    W.set(52, 50, 20, LUA.table_from({"shape": "STAIR_DOWN", "designated": False}))
    d = B.dig_progress(p)
    assert d.dug == 3 and d.redig_due is None, dict(d)


@test("a save already hurt (B's Deep Tombs): the stair marked for a plain dig is marked as a stair again, once")
def _():
    p = hall("u")
    W.set(52, 50, 20, LUA.table_from({"designated": True, "dig": "Default", "dig_text": "d2"}))
    assert B.dig_progress(p).redig_due == 1 and W.get(52, 50, 20).dig_text == "d2"      # the report changes nothing
    r = B.redig_projects()
    assert r.ok and r.tiles == 1 and W.get(52, 50, 20).dig_text == "u", dict(r)
    W.set(52, 50, 20, LUA.table_from({"designated": True, "dig": "UpStair", "dig_text": "u"}))
    assert B.dig_progress(p).redig_due is None


@test("(review) the same with DF's job already made of the plain mark: a stair again; a stair's own job and one a miner holds are left")
def _():
    for kind, worker, mended in (("Dig", None, True), ("CarveDownwardStaircase", None, False), ("Dig", True, False)):
        p = hall("j")
        W.set(52, 50, 20, LUA.table_from({"designated": False, "dig_text": "d2"}))
        j = job(52, 50, 20)
        j.job_type = 7
        j.worker = LUA.table_from({"id": 9}) if worker else None
        LUA.globals().set_jobs(LUA.table_from({1: j}))
        LUA.globals().df.job_type[7] = kind
        kept, B.job_tiles = B.job_tiles, LUA.eval("function() local o = {} for _, q in ipairs(JOBS) do "
                                                  "o[q.pos.x .. ',' .. q.pos.y .. ',' .. q.pos.z] = q end return o end")
        try:
            assert (B.dig_progress(p).redig_due == 1) is mended, (kind, worker)
            B.redig_projects()
        finally:
            B.job_tiles = kept
        assert (W.get(52, 50, 20).dig_text == "j") is mended, (kind, worker, W.get(52, 50, 20).dig_text)


@test("an up stair's tile dug to a floor is left (nothing can be cut there): it counts as dug, no loop")
def _():
    p = hall("u")
    for x in (50, 51, 52):
        W.set(x, 50, 20, LUA.table_from({"shape": "FLOOR", "designated": False}))
    d = B.dig_progress(p)
    assert d.dug == 3 and d.redig_due is None and d.stuck == 0, dict(d)


@test("no level waits for ever for its way down: whatever stands there (a built floor, open air, a ramp the game won't cut), "
      "three times marked again, then furnished without it")
def _():
    for shape, takes in (("EMPTY", False), ("RAMP", False), ("FLOOR", True)):
        p = hall("j")
        # a full level's worth of floors: one lost tile among them, as in every drawing with a stair
        p.cells.dig[1].text = "d(2x9)"
        for x in (50, 51):
            for y in range(50, 59):
                W.set(x, y, 20, LUA.table_from({"shape": "FLOOR", "designated": False}))
        asked = 0
        B.REDIG_REST = 0                        # (0.118: a refused one rests three days between two tries; no clock runs here)
        for _i in range(12):
            W.set(52, 50, 20, LUA.table_from({"shape": shape, "designated": False}))       # the game drops the mark each time
            if not B.dig_progress(p).redig_due:
                break
            f = B.furnish_project(1, True)
            assert not f.ok and "not finished" in f.error, (shape, dict(f))
            B.redig_projects()
            asked += 1
        d = B.dig_progress(p)
        assert asked == B.REDIG_MAX and d.stuck == 1 and d.dug == 18, (shape, asked, dict(d))
        f = B.furnish_project(1, True)
        assert "not finished" not in str(f.error), (shape, dict(f))


def raised(reach, kind="landmark"):
    m, ps = Memory(), []
    for day in range(40):
        s = {"date": {"year": 256, "tick": 1000 + day * TICKS_PER_DAY}, "labor": {"miners": 4}}
        lv = {"id": 87, "kind": kind, "phase": "dig", "dig": {"dug": 0, "total": 247, "digging": 0, "reach": reach}}
        _dig_stall_rule(s, m, PLANNER_CONFIG, [lv], ps, [])
    return [p for p in ps if p.action["type"] == "prioritize_dig"]


@test("brain: a landmark's lower level with no tile in reach isn't raised week after week; in reach, or untested, it is")
def _():
    assert not raised({"checked": 247, "reachable": 0, "tiles": 247})
    assert raised({"checked": 3, "reachable": 1, "tiles": 247}) and raised({"checked": 600, "reachable": 0, "tiles": 900, "partial": True})
    assert raised({"checked": 247, "reachable": 0, "tiles": 247}, "tombs")       # (every other kind as before)


if __name__ == "__main__":
    finish()
