"""(0.119) The gathering: shrubs marked nearest first and inside the work leash, the AI's old marks taken back in a fed fort,
a grown fort's marks by its gatherers, and its fruit zone paused at 40 food a head (27 Dec, fort B: 45 food a head, 2,800
plants to brew, 250 to 358 zone jobs for two years; the pause asked 150).

    python tests/test_119_gather_marks.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import planner  # noqa: E402,F401
import planner_labor as PL  # noqa: E402
import test_118_hands_work as HW  # noqa: E402
import test_item6_stress as I6  # noqa: E402
from planner import Memory  # noqa: E402

CFG = HW.CFG


def marked(g):
    return sorted(k for k, t in g["tiles"].items() if t.tt == 2 and t.d.dig == 1)


def world(jobs=(), shrubs=((0, 0), (9, 9), (10, 11), (19, 19)), leash=False):
    """The centre at 10,10,10; the save in a table; the leash's burrow holds x 8 to 12."""
    g = HW.gather_game(list(jobs), shrubs)
    g["lua"].globals().LEASH = leash
    g["lua"].execute("""
        local env = G.env
        G.site = {}
        env.dfhack.persistent = {getSiteData = function(k, d) return G.site[k] or d end,
                                 saveSiteData = function(k, v) G.site[k] = v end}
        env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
        env.dfhack.burrows = {isAssignedTile = function(_, p) return p.x >= 8 and p.x <= 12 end}
        local was = env.reqscript
        env.reqscript = function(n)
            if n == 'ai-near-gates' then return {STATE_KEY = 'near', BURROW_NAME = 'B'} end
            if n == 'ai-society' then return {find_burrow = function() return {id = 1} end} end
            if n == 'ai-builder' then return {found_center = function() return {x = 10, y = 10, z = 10, what = 'the wagon'} end} end
            return was(n)
        end
        G.site.near = {on = LEASH}""")
    return g


@HW.lua_test("marks: the nearest shrubs first, not the scan's first corner")
def _():
    g = world()
    assert g["env"].gather_plants(2, False).marked == 2
    assert marked(g) == ["10,11,10", "9,9,10"], marked(g)


@HW.lua_test("marks: none past the leash while it is on, and those past it are not counted as shrubs to gather")
def _():
    g = world(leash=True)
    assert g["env"].survey().shrubs == 2
    assert g["env"].gather_plants(10, False).marked == 2 and marked(g) == ["10,11,10", "9,9,10"]
    assert world()["env"].survey().shrubs == 4


@HW.lua_test("old marks: only the AI's own are taken back, never the player's nor one a dwarf is at")
def _():
    g = world([{"x": 9, "y": 9}, {"x": 0, "y": 0}, {"x": 10, "y": 11, "w": True}])
    assert g["env"].gather_old(False).rejected
    g["lua"].execute("G.site['ai-overseer/gather-marks'] = {['9,9,10'] = true, ['10,11,10'] = true}")
    assert g["env"].survey().gather_own == 1 and g["env"].gather_old(True).cancel == 1
    assert g["env"].gather_old(False).cancelled == 1
    assert [bool(g["lua"].eval(f"G.jobs[{i}].gone")) for i in (1, 2, 3)] == [True, False, False]


def labour(day, meals, standing=30, own=30, total=40, doing=5, season="summer", drink=2000, brew=500, m=None):
    s = HW.DC.state(day)
    s["date"]["season"] = season
    s["dwarves"] = {"total": total, "adults": total}
    s["stocks"] = {"drink": drink, "prepared_meals": meals}
    s["supplies"] = {"brewable_plants": brew, "brewable_growths": 0}
    s["labor"] = {"adults": total, "shrubs": 105, "gather_marked": 0, "gather_jobs": standing, "gather_own": own,
                  "jobs": {"gathering": {"doing": doing}}}
    ps = []
    PL._labor_rules(s, total, CFG, ps, [], m if m is not None else Memory())
    return [p.action for p in ps if p.rule in ("gather", "gather_trim")]


@test("old marks: after a fortnight with none picked a fed fort takes them back; a hungry one keeps them and marks others")
def _():
    m, old = Memory(), {"type": "trim_gathering", "keep": 0, "old": True}
    assert labour(0, 1200, m=m) == [] and labour(7, 1200, m=m) == [] and labour(15, 1200, m=m) == [old]
    m = Memory()
    labour(0, 1200, own=0, m=m)
    assert labour(15, 1200, own=0, m=m) == []                            # (a player's)
    m = Memory()
    labour(0, 400, m=m)
    assert [a["type"] for a in labour(15, 400, m=m)] == ["gather_plants"]


@test("the cap: four a gatherer in a grown fort (20 at least); a young one by its heads, as before")
def _():
    n = lambda **k: labour(0, 400, standing=0, own=0, **k)[0]["count"]  # noqa: E731
    assert n() == 20 and n(doing=12) == 48 and n(doing=0) == 100
    assert labour(0, 60, standing=0, own=0, total=12, doing=2)[0]["count"] == 48


@test("winter: a grown fort marks none unless food or drink is really short; a young one as before")
def _():
    w = dict(standing=0, own=0, season="winter")
    assert labour(0, 400, **w) == [] and labour(0, 200, **w) and labour(0, 400, drink=10, brew=0, **w)
    assert labour(0, 120, total=12, **w)


def fruit(meals, plants, paused=0, citizens=30):
    s = I6.fort(fruit={"paused": paused}, meals=meals * citizens)
    s["supplies"].update({"brewable_plants": plants, "brewable_growths": 0})
    return [r for r in I6.rules(I6.run(s)) if r in ("fruit_pause", "fruit_resume")]


@test("the zone: a grown fort with 45 food a head and plants to brew pauses it; again under 20, or when the plants run out")
def _():
    assert fruit(45, 900) == ["fruit_pause"] and fruit(39, 900) == [] and fruit(45, 40) == []
    assert fruit(30, 900, paused=1) == [] and fruit(19, 900, paused=1) == ["fruit_resume"]
    assert fruit(45, 20, paused=1) == ["fruit_resume"]
    assert fruit(160, 0) == ["fruit_pause"] and fruit(160, 0, paused=1) == []        # (as before: no flapping)


if __name__ == "__main__":
    finish()
