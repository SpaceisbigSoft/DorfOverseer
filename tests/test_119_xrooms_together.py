"""(0.119 cross-check rooms) Mends of 28 Dec that worked against each other: a temple dug for a god of the fort's own and shut the day it
stood; the brake on new halls gone for good after its half year; one to three spare seeds below that barred every field; the keep beside
the ground kept for the garden court; a landmark across the main staircase's way down; a cavern well before a cursed dwarf's vault.

    python tests/test_119_xrooms_together.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tests"), str(ROOT / "tools")]
import harness  # noqa: E402

_saved = harness.test, harness.make_test, harness.finish
harness.test, harness.finish = (lambda name: (lambda f: f)), (lambda *a, **k: None)
harness.make_test = lambda **k: (lambda name: (lambda f: f))
import test_119_nbenchcrew_pieces as PW  # noqa: E402
import test_119_nfields_garden as NF  # noqa: E402
import test_119_ntemples_open as TO  # noqa: E402
import test_119_ntimer_sites as TS  # noqa: E402
import test_119_nyearfour_ownworks as OW  # noqa: E402
import test_r47_wellsafe as S  # noqa: E402
harness.test, harness.make_test, harness.finish = _saved
from harness import RESULTS, finish, need_lua, test  # noqa: E402

RESULTS.clear()
from planner import Memory  # noqa: E402

CFG = TO.CFG


# id, to all gods, worth, open: the Monastery of winter 253, 100 dwarves; #15 was finished that year and shut at once
W253 = [(0, True, 1510, True), (2, False, 1117, True), (6, True, 8008, True), (7, False, 1227, False), (9, False, 11824, True)]


def own(n):
    m = Memory()
    m.ext["ownworks"] = {"n": {"god": n}}
    return m


def plan(rows, m):
    return TO.SP.social_places_plan(TO.monastery(rows, 100), CFG, m)


@test("temples: one the fort dug for a god of its own stays open beside the four; none is opened or shut for it; six at most")
def _():
    new = [*W253, (15, False, 914, True)]
    assert plan(new, Memory())["temples"] == 4                               # (what happened: the new one shut)
    assert plan(new, own(1)) is None and plan(W253, own(1)) is None          # done; still being dug: nothing shut or opened
    assert plan([*new, (16, False, 900, True)], own(2)) is None
    assert plan([*new, (16, False, 900, True), (17, False, 900, True)], own(3))["temples"] == 6
    assert plan(new, own(1)) is None and TO.SP.social_places_plan(TO.monastery(new, 100, 0), CFG, None)["temples"] == 3


@test("temples: none more is dug than can stay open")
def _():
    s = OW.fort("Monastery")
    m = own(1)
    m.ext["ownworks"]["n"].update(crypt=3, cells=3)
    assert OW.ask(s, m)[0] == "god"
    m.ext["ownworks"]["n"]["god"] = 2
    assert OW.ask(s, m)[0] is None


@test("the brake: let go after half a year, it holds again for forty new pieces, not for the old ones")
def _():
    m, free = Memory(), [a[1] for a in PW.ASKED]
    assert PW.left(PW.built(1, PW.WINTER), m, *PW.ASKED) == []
    for day in (169, 170, 335):
        assert PW.left(PW.built(day, PW.WINTER), m, *PW.ASKED) == free, day
    more = [*PW.WINTER, PW.level(70, "tavern", 40, Table=20, Chair=20, Box=2)]
    assert PW.left(PW.built(230, more), m, *PW.ASKED) == []
    assert PW.left(PW.built(240, PW.WINTER), m, *PW.ASKED) == free             # the new ones built
    few = [PW.level(65, "tavern", 180, Table=8, Chair=2)]
    assert PW.left(PW.built(250, few), m, *PW.ASKED) == free
    assert PW.left(PW.built(260, PW.WINTER), m, *PW.ASKED) == []               # all built once: counted from nothing


@test("fields: with one to three seeds to spare below, a field under the sky is laid; the rule below asks for four at least")
def _():
    import planner_newfields as N
    from planner_farms import farm_plots_live
    for seeds, want in ((2, True), (3, True), (4, False)):
        s = NF.fort(40, 300, "spring", {**NF.SKY, "MUSHROOM_HELMET_PLUMP": (seeds, True, True, NF.YEAR)}, [(20, False, True)])
        got = N.sky_field(s, Memory(), NF.PLAIN, NF.CFG, 40, farm_plots_live(s, NF.CFG), 80)
        assert bool(got) is want, (seeds, got)


@test("the keep leaves the ground kept for the garden court the strip that the court asks for round it")
def _():
    B, T = NF.B, NF.T
    NF.world()
    NF.ground(30, 30, 90, 90)
    r = B.place_garden_court(False, T({**NF.ROSE, "reserve": True}))
    assert r.ok
    k = B.find_keep_court(B.pasture_anchors())
    k = k[0] if isinstance(k, tuple) else k
    assert k, "no keep at all"
    gap = max(abs(k.x - r.x), abs(k.y - r.y)) - k.r - r.r
    assert gap > B.KEEP_COURT_CLEAR, (k.x, k.y, k.r, r.x, r.y, r.r)


@test("a landmark hung off another staircase leaves the main one its way down; off the main one as before")
def _():
    TS.need()
    TS.D._reset()
    B = TS.B
    TS.LUA.execute("""local B = ...
      REAL, REAL_FIND, OFF = B.check_site, B.find_stairs, {}
      B.find_stairs = function(n)
        local s = REAL_FIND(n)
        if n == 1 then return s end
        local o = {}
        for k, v in pairs(s[1]) do o[k] = v end
        o.x = o.x + 8
        return {s[1], o}
      end
      B.check_site = function(L, extra, ax, ay, z, reserved, ...)
        local n = 0
        for _, r in ipairs(reserved or {}) do if r.stair_x then n = n + 1 end end
        OFF[n > 0 and 'kept' or 'free'] = (OFF[n > 0 and 'kept' or 'free'] or 0) + 1
        return false, 'no' end""", B)
    try:
        r, _n = TS.ask(None, 7, 7, 1)
        off = dict(TS.LUA.eval("OFF"))
        assert not r.ok and off.get("kept") and off.get("free"), (r.error, off)
    finally:
        TS.LUA.execute("local B = ...; B.check_site, B.find_stairs = REAL, REAL_FIND", B)


@test("a cavern well raised to 1 goes back to 2 behind a cursed dwarf's vault; a plain well's hole stays")
def _():
    need_lua()
    import test_119_nwellseal_shutin as NW
    NW.garden_well(dig_done="open")
    for z in range(64, 68):
        S.W.set(71, 58, z, S.LUA.table_from({"shape": "WALL", "designated": True}))
    assert S.B.prioritize_project(67, 1).ok
    S.add_project({"id": 68, "kind": "well", "phase": "dig", "dig_done": "open", "z": 70, "dig_pri": 1,
                   "anchor": S.LUA.table_from({"x": 90, "y": 58}), "stair": S.LUA.table_from({"x": 90, "y": 58})})
    assert list(S.B.yield_dig(2).values()) == [67]
    _, p = S.project(67)
    assert p.dig_pri == 2 and p.params.pri == 2


@test("a training bench is not opened for an order whose jobs are all suspended")
def _():
    import planner_benches as PB
    day = 1200
    for n, off, want in ((3, 3, False), (3, 1, True), (None, None, True)):
        m = Memory()
        m.order_watch = {"7": {"since": 0}}
        s = {"date": {"year": 0, "tick": 40 * day},
             "orders": [{"id": 7, "by_ai": True, "recipe": "stone_table", "jobs": {"at_id": 5, "max_skill": 5, "n": n, "suspended": off}}]}
        assert bool(PB._stood(s, m, {5})) is want, (n, off)


@test("pasture: no place at all is found out in two searches, not three")
def _():
    B, T = NF.B, NF.T
    NF.world()
    NF.ground(66, 50, 68, 52, material="GRASS_LIGHT")
    NF.LUA.execute("local B = ...; N, REALP = 0, B.find_pasture_rect; B.find_pasture_rect = function(...) N = N + 1 return REALP(...) end", B)
    try:
        assert not B.make_pasture(T({"tiles": 123}), False).ok and NF.LUA.eval("N") == 2, NF.LUA.eval("N")
    finally:
        NF.LUA.execute("local B = ...; B.find_pasture_rect = REALP", B)


@test("the model: ground kept for a court is no court")
def _():
    import type_years as TY
    assert not TY.seen([("place_garden_court", '{"reserve": true, "type": "place_garden_court"}')])["builds"]
    assert not TY.seen([("place_garden_court", "garden_court/place_garden_court/reserve")])["builds"]
    assert TY.seen([("place_garden_court", '{"type": "place_garden_court"}')])["builds"]


if __name__ == "__main__":
    finish()
