"""(0.118c) A level behind another level's hall: the hall is raised with it, and its place is not blamed while the hall is
being dug (ai-builder-floors-keep hall_way, brain/dig_owner "behind").

The Merchant city of 26 Dec (0.116): two dining halls of 8 tables hung on the west hall of a bedrooms level. Both were raised to
the front where nobody could stand, their hall was not, and they were given up after 58 and 57 days: 4 tables for 20 dwarves.

    python tests/test_118c_tables_way.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import test_117_digging_hall as T  # noqa: E402
from harness import finish, make_test  # noqa: E402

E, LUA, B, W = T.E, getattr(T, "LUA", None), getattr(T, "B", None), getattr(T, "W", None)
test = make_test(before=T._reset)


if LUA is not None:
    # who can walk where: every tile that is no wall is one ground, a citizen stands by the stair; a job nobody holds has no worker
    LUA.execute("""local B = ...
      B.xyz2pos = B.xyz2pos or function(x, y, z) return {x = x, y = y, z = z} end
      WALK = function(pos) local t = B.tile_info(pos.x, pos.y, pos.z) return t and t.shape ~= 'WALL' and 1 or 0 end
      WORKER = false""", B)


def behind():
    """Two levels on one arm; the first one's hall is dug but for its last two columns, the nearer of them with jobs."""
    first, second, near, last = T.two_levels()
    E.project(first).phase = "dig"
    LUA.execute("""local B = ...
      local maps = B.dfhack.maps or {}
      B.dfhack.maps, dfhack.maps = maps, maps
      maps.getWalkableGroup = WALK
      B.dfhack.job = B.dfhack.job or {}; dfhack.job = B.dfhack.job
      dfhack.job.getWorker = function() if WORKER then return {} end end
      local st = B.anchor_of(B.load_projects().list[1])
      B.citizen_positions = function() return {{x = st.x, y = st.y, z = 63}} end""", B)
    return first, second, near, last


@test("the report: how many tiles of another level's hall are still on the way, while a dwarf can get to them")
def _():
    _a, b, near, last = behind()
    d = B.dig_progress(E.project(b))
    assert d.dug == 0 and d.reach.reachable == 0
    assert d.hall_way == len(near | last) == 6, d.hall_way
    for x, y in near:                       # (its marks lost: nobody is on the way to it, and they are put back)
        W.jobs[f"{x},{y},63"] = None
    d = B.dig_progress(E.project(b))
    assert d.hall_way is None and d.redig_due == 3, (d.hall_way, d.redig_due)


@test("the first level's own hall is not on its way; a level that can be dug says nothing")
def _():
    a, b, near, last = behind()
    assert B.dig_progress(E.project(a)).hall_way is None
    t = sorted(E.proj_tiles(E.project(b)))[0]
    T.job(t[0], t[1], 63)
    assert B.dig_progress(E.project(b)).hall_way is None


@test("raised with it: every tile on the way, but not one a dwarf is digging, and not when it is put back")
def _():
    _a, b, near, last = behind()
    r = B.prioritize_project(b, 2)
    assert r.ok and r.hall == 6, dict(r)
    LUA.execute("WORKER = true")
    try:
        for x, y in near:
            T.job(x, y, 63)
        r = B.prioritize_project(b, 1)
    finally:
        LUA.execute("WORKER = false")
    assert r.ok and r.hall == 3, dict(r)
    r = B.prioritize_project(b, 3, False, True)
    assert r.hall is None, dict(r)


# --- the brain

def report(way, day, dug=0, digging=0):
    return {"date": {"year": 250, "tick": day * 1200}, "labor": {"miners": 2, "picks": 3, "adults": 13}, "civ_alert": False,
            "stocks": {"drink": 300, "prepared_meals": 200}, "dwarves": {"total": 20}, "dig_crew": {"n": 2, "size": 2},
            "projects": {"open": [
                {"id": 12, "kind": "bedrooms", "phase": "dig", "started": {"year": 250, "tick": 209 * 1200},
                 "dig": {"total": 370, "dug": dug, "digging": digging, "queued": 9}},
                {"id": 15, "kind": "dining", "phase": "dig", "urgent": True, "started": {"year": 250, "tick": 219 * 1200},
                 "dig": {"total": 86, "dug": 0, "reach": {"checked": 86, "reachable": 0, "tiles": 86}, **({"hall_way": way} if way else {})}}]}}


def play(way):
    import dig_owner
    from types import SimpleNamespace
    from features.f_dig_crew import CONFIG
    from planner_core import PLANNER_CONFIG
    mem, ends = SimpleNamespace(ext={}, dig_seen={}), []
    for day in range(219, 290):
        out, notes = [], []
        said = dig_owner.settle(report(way, day, dug=day, digging=2), mem, {**CONFIG, **PLANNER_CONFIG, "dig_crew_on": True}, out, notes, 2)
        ends += [(day, p.action) for p in out if p.action.get("type") == "cancel_project" and p.action["project_id"] == 15]
    return said, ends, notes


@test("the brain: behind a hall that is being dug its place is not to blame; behind nothing it is given up as before")
def _():
    from planner_slots import cut_off
    said, ends, notes = play(48)
    assert said[15]["cause"] == "behind" and not ends, (said, ends)
    assert any("48 tiles" in n and "its site is kept" in n for n in notes), notes
    said, ends, _n = play(None)
    assert ends and ends[0][1]["unreached"] is True and ends[0][0] <= 279, ends[:1]
    p = report(48, 230)["projects"]["open"][1]
    assert cut_off(p, p["dig"], []) is False


if __name__ == "__main__":
    sys.exit(finish())
