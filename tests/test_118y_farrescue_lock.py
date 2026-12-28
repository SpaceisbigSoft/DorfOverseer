"""0.118y farrescue: the lock that lets the lost out of the caverns (lua/ai-far-rescue.lua, off as shipped). A hatch destroyed
shuts nobody in: there is a second one. Both destroyed: the door stays locked, but another well may fetch them. Nothing is
opened with a beast about that breaks buildings; the door is not opened on steps still marked; a wall that won't come down is
no digging; a tunnel down there is no home.

    python tests/test_118y_farrescue_lock.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import features  # noqa: E402
features.load()
import test_106_caverns as C6  # noqa: E402
import test_115_lostfar_rescue as LF  # noqa: E402

DAY = 1200
WORKS = """function(w) return {undesignate = function(l) if w.stuck then return end
        for _, c in ipairs(l) do local t = w.tiles[w.k(c.x, c.y, c.z)]; if t then t.designated = nil end end end,
    cancel_dig_jobs = function() return 0 end, job_on = function() return false end} end"""
MINER_UP = ("Momuz", 134, 131, 150)


def opened(lost=("Fikod", 180, 131, 137), miner=MINER_UP):
    """At stage `open`: the cavern open below, the door locked, both hatches open."""
    f = LF.Lock()
    f.w.stub["ai-waterworks"] = f.L.eval(WORKS)(f.w)
    first, h = f.to_break()
    f.at(("Fikod", 180, 131, 137), ("Momuz", *first[1][:3]))
    f.beat()
    f.dig_new()
    assert f.beat().stage == "open"
    f.at(lost, miner)
    return f, first, h


def gone(f, *which):
    for n in which:
        s = f.p.rescue_far[n]
        if s is None:                                          # (before 0.118y there was one)
            continue
        f.w.bld[f"{s.x},{s.y},{s.z}"] = None


def danger(f, **row):
    f.w.dangers = C6.T(f.L, [row] if row else [])


@test("(lua) the lower hatch destroyed, or the upper one: the other is shut, then the door opens for whoever is in the lock; it ends")
def _():
    for lost in ("deep", "shut_by"):
        f, _first, h = opened(miner=("Momuz, Miner", 134, 131, 150))
        gone(f, lost)
        other = h if lost == "deep" else f.low
        r = f.beat()
        assert other.locked and not f.door.locked and r.stage == "closing" and "open for Momuz" in r.wait, (lost, dict(r))
        f.at(("Fikod", 180, 131, 137), ("Momuz, Miner", 100, 131, 166))
        assert f.beat().stage == "over" and other.locked and not f.door.locked, lost


@test("(lua) ... somebody still on the stair comes up past the other hatch first, the door shut; not with a danger at 12 tiles")
def _():
    f, first, h = opened()
    f.at(("Fikod", *first[3][:3]), MINER_UP)
    gone(f, "deep")
    r = f.beat()
    assert not h.locked and f.door.locked and "let up" in r.wait, dict(r)
    f.at(("Fikod", 134, 131, 143), MINER_UP)
    f.beat()
    assert h.locked and not f.door.locked
    f, first, h = opened()
    f.at(("Fikod", *first[3][:3]), MINER_UP)
    foot = f.p.rescue_far.foot
    danger(f, name="Troll", x=foot.x + 10, y=foot.y, z=137)
    gone(f, "deep")
    f.beat()
    assert h.locked and not f.door.locked


@test("(lua) ... the lock empty and what did it still near: shut at both ends until it is gone")
def _():
    f, _first, h = opened()
    foot = f.p.rescue_far.foot
    danger(f, name="Troll", x=foot.x + 25, y=foot.y, z=137)
    gone(f, "deep")
    f.beat()
    assert h.locked and not f.door.locked                      # (Momuz is in it: let out)
    f.at(("Fikod", 180, 131, 137), ("Momuz", 100, 131, 166))
    r = f.beat()
    assert h.locked and f.door.locked and "empty lock" in r.wait, dict(r)
    danger(f)
    assert f.beat().stage == "over" and not f.door.locked


@test("(lua) both hatches gone: the door stays locked and is guarded on; another well's rescue may begin, for those shut in the lock too")
def _():
    f, _first, _h = opened()
    gone(f, "deep", "shut_by")
    r = f.beat()
    assert r.stage == "damaged" and f.door.locked and f.far.holds(500) and r.damaged[1].inside == 1, dict(r)
    assert f.w.held is None
    assert f.far.in_lock(134, 131, 150) and not f.far.in_lock(100, 131, 166)
    # a second well, 40 tiles off, over the same cavern
    for z in range(143, 167):
        f.tile(174, 131, z, "STAIR_UPDOWN" if z > 143 else "STAIR_UP", 1)
        f.tile(175, 131, z, "EMPTY", 0)
    for x in range(150, 185):
        for y in range(128, 135):
            if x not in (171, 172, 173, 174):
                f.tile(x, y, 137, "FLOOR", 5, True)
            else:
                f.w.tiles[f"{x},{y},137"] = None
    two = {"id": 19, "kind": "well", "phase": "done", "z": 166, "anchor": {"x": 175, "y": 131}, "shaft": list(range(165, 142, -1)),
           "open_shaft": True, "shaft_stairs": [{"x": 174, "y": 131, "z": z} for z in range(166, 142, -1)],
           "gallery": [{"x": x, "y": 131} for x in range(167, 174)], "fort_door": {"x": 167, "y": 131, "z": 166, "kind": "door"}}
    for x in range(166, 174):
        f.tile(x, 131, 166, "FLOOR", 1)
    f.w.list[2] = C6.T(f.L, two)
    f.w.bld["167,131,166"] = C6.T(f.L, {"type": "Door", "id": 501, "built": True, "locked": False})
    f.w.stub["ai-gates"] = f.L.eval("{fort_interior = function() return {group = 1} end}")
    f.w.groups["134,131,150"] = 5                              # (the stair is open: the lock's walk is the cavern's)
    r = f.start()
    assert r.ok and r.project_id == 19 and sorted(f.w.list[2].rescue_far.lost.values()) == [1, 2], dict(r)
    r = f.beat()
    assert r.project_id == 19 and r.stage == "dig" and r.damaged[1].project_id == 18 and f.door.locked, dict(r)
    f.door.locked = False                                      # (whoever opens it: the guard goes on)
    f.beat()
    assert f.door.locked and f.far.holds(500)


@test("(lua) one that breaks buildings within 60 tiles: not begun, nothing opened, the hatches shut; another beast there holds up nothing")
def _():
    for breaks in (True, False):
        f = LF.Lock()
        danger(f, name="Ogre", x=180, y=131 + 50, z=137, breaks=breaks)
        r = f.start()
        assert r.ok is not breaks and (not breaks or r.waiting and "breaks buildings" in r.error), dict(r)
        f = LF.Lock()
        assert f.start().ok
        f.dig_new()
        f.beat()
        h = f.hatch()
        foot = f.p.rescue_far.foot
        danger(f, name="Ogre", x=foot.x, y=foot.y + 50, z=137, breaks=breaks)
        assert f.beat().stage == ("hatch" if breaks else "break")
        f, _first, h = opened()
        danger(f, name="Ogre", x=foot.x, y=foot.y + 50, z=137, breaks=breaks)
        f.beat()
        assert (h.locked, f.low.locked) == (breaks, breaks) and f.door.locked


@test("(lua) both hatches have to stand, and to shut, before anything is dug below them; no rock for the second: refused")
def _():
    f = LF.Lock()
    assert f.start().ok
    f.dig_new()
    f.beat()
    h = f.hatch()
    d = f.p.rescue_far.deep
    n = len(list(f.w.digs.values()))
    f.w.bld[f"{d.x},{d.y},{d.z}"] = None
    assert f.beat().stage == "hatch" and len(list(f.w.digs.values())) == n and not h.locked
    f.w.bld[f"{d.x},{d.y},{d.z}"] = f.low
    f.low.closed = False
    r = f.beat()
    assert r.stage == "hatch" and "does not shut" in r.wait and len(list(f.w.digs.values())) == n
    f = LF.Lock()                                              # (two blind steps, then a gap in the rock beside the third)
    for x, y in ((131, 130), (133, 128), (133, 134)):
        f.tile(x, y, 141, "EMPTY", 0, True)
    r = f.start()
    assert not r.ok and "second hatch" in r.error and not list(f.w.digs.values()), dict(r)


@test("(lua) the miner leaves the stair with the last steps ordered: the door waits for him, and opens only once they are called off")
def _():
    def left(stuck):
        f = LF.Lock()
        f.w.stub["ai-waterworks"] = f.L.eval(WORKS)(f.w)
        first, _h = f.to_break()
        f.at(("Fikod", 180, 131, 137), ("Momuz", *first[1][:3]))
        f.beat()
        assert f.door.locked and f.p.rescue_far.ordered == "all"
        rest = [(c.x, c.y, c.z) for c in f.p.rescue_far.rest.values()]
        for c in rest:
            f.tile(*c, "WALL", 0, designated=True)
        f.w.stuck = stuck
        f.at(("Fikod", 180, 131, 137), MINER_UP)
        f.beat()
        return f, rest
    f, rest = left(False)
    assert f.door.locked, "opened with the steps that open the cavern still marked"
    n = len(list(f.w.digs.values()))
    f.beat(DAY // 4)
    assert not f.door.locked and not any(f.w.get(*c).designated for c in rest)
    assert [(g.x, g.y, g.z) for g in list(f.w.digs.values())[n:]] == [rest[0]] and f.p.rescue_far.ordered == "lead"
    f, _rest = left(True)
    f.beat(DAY // 4)
    assert f.door.locked, "marks that stay keep it locked"


@test("(lua) up is the lock or the fort's own ground: a tunnel down there that joins nothing is no home")
def _():
    f, _first, _h = opened()
    f.w.stub["ai-gates"] = f.L.eval("{fort_interior = function() return {group = 1} end}")
    f.tile(170, 140, 137, "FLOOR", 8)
    f.at(("Fikod", 170, 140, 137), MINER_UP)
    assert f.beat().stage == "open" and f.door.locked
    f.tile(100, 131, 166, "FLOOR", 1)
    f.at(("Fikod", 100, 131, 166), MINER_UP)
    assert f.beat().stage == "over"
    f = LF.Lock()                                              # (and asked for again there: he is lost like anybody)
    f.w.stub["ai-gates"] = f.L.eval("{fort_interior = function() return {group = 1} end}")
    f.tile(180, 131, 137, "FLOOR", 5)
    assert f.start().ok


def walled():
    """An earlier rescue is over, its wall stands; Fikod is lost there again."""
    f, _first, _h = opened()
    f.at(("Fikod", 134, 131, 143), MINER_UP)
    f.beat()
    f.at()
    f.w.F.step(f.data(), False)
    f.wall("{},{},{}".format(*f.seen[0][:3]))
    f.w.now += 50 * DAY
    f.at(("Fikod", 180, 131, 137))
    return f


@test("(lua) the game won't take the old wall down: said as a refusal, not as digging")
def _():
    f = walled()
    f.L.eval("""function(P) P.dfhack = setmetatable({constructions = {designateRemove = function() return false end}}, {__index = P.dfhack}) end""")(
        f.w.WS.reqscript("ai-stair-plug"))
    r = f.start()
    assert not r.ok and not r.digging and r.waiting and "would not take down" in r.error, dict(r)


@test("(lua) one of the old stair's hatches gone: that lock is not used again; a stranded dwarf's own rescue opens both")
def _():
    f = walled()
    d = f.p.rescue.deep
    f.w.bld[f"{d.x},{d.y},{d.z}"] = None
    r = f.start()
    assert not r.unwall and not list(f.w.removed.values()), dict(r)
    f = walled()
    top, low = f.p.rescue.hatch, f.p.rescue.deep
    top, low = f.w.bld[f"{top.x},{top.y},{top.z}"], f.w.bld[f"{low.x},{low.y},{low.z}"]
    assert top.locked and low.locked
    f.at(("Fikod", 131, 135, 137))
    r = f.w.WS.rescue(131, 135, 137, 18, False)
    assert r.ok and not top.locked and not low.locked, dict(r)


@test("brain: a lock that lost both its hatches is told and holds up no other rescue; one shut in it is asked for as lost, by no nearer rule")
def _():
    import planner_wellsafe as PW
    s = LF.stranded(x=134, y=131, z=140, far_lock=True)
    s["well_safety"]["far"] = {"project_id": 18, "stage": "damaged", "both": False, "damaged": [{"project_id": 18, "inside": 1}]}
    assert PW.well_rescue_rows(s, {}) == []
    p, notes = LF.told(s, caverns_far_rescue_on=True)
    assert [x.action.get("far") for x in p if x.action["type"] == "well_rescue"] == [True], [x.action for x in p]
    assert any("lost both its hatches" in str(n) and "1 citizen" in str(n) for n in notes), notes


if __name__ == "__main__":
    raise SystemExit(finish())
