"""(0.119, night of 28 Dec) Furniture that came too slowly: the War-hold's one mason beside 14 waiting jobs, ten halls asked while
130 pieces stood unbuilt, a dining hall dug again for tables nobody had made, the Monastery's orders at the training bench.

    python tests/test_119_nbenchcrew_pieces.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import planner  # noqa: E402,F401
import planner_bench_crew as C  # noqa: E402
import planner_benches as B  # noqa: E402
import planner_building_rooms as R  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG as CFG, Proposal  # noqa: E402

DAY = 1200
SHOPS = {"Masons": 3, "Craftsdwarfs": 5, "Kitchen": 2, "Still": 3, "MetalsmithsForge": 2, "Farmers": 1, "Loom": 1, "Clothiers": 1, "Carpenters": 2}
# War-hold, end of autumn 253: labor.waiting, bench_crew.want, work_capable 46
WAITING = {"STONE_CARVER": 10, "STONE_CRAFT": 4, "COOK": 5, "BREWER": 3, "SMELT": 3, "WOOD_CRAFT": 2, "MILLER": 1, "PROCESS_PLANT": 1}
WANT = {"cook": 1, "crafter": 1, "farmhand": 1, "mason": 1, "smith": 1}


def fort(day, waiting, want, civ=46, arms=0):
    return {"date": {"year": 253, "tick": day * DAY}, "dwarves": {"work_capable": civ, "total": 95}, "orders": [],
            "bench_crew": {"want": {**{t: 0 for t in C.TRADES}, **want}, "members": []}, "buildings": {"workshops": SHOPS},
            "labor": {"adults": civ, "waiting": [{"labor": k, "jobs": n} for k, n in waiting.items()]},
            "military": {"gear": {"weapon_gaps": arms, "bars": {"IRON": 90}}}}


def play(days, want=WANT, m=None, start=100, **kw):
    """The crew after each day's look at (waiting) of `days`, as the bridge would hold it."""
    m, out = m or Memory(), []
    for i, w in enumerate(days):
        got = C.crew_wanted(fort(start + i, w, want, **kw), m, CFG)
        want = {k: v for k, v in got.items() if v}
        out.append(want)
    return out


@test("War-hold, autumn 253: 14 mason jobs get more hands before a trade with one or two jobs gets its first")
def _():
    last = play([WAITING] * 6)[-1]
    assert last["mason"] >= 2 and sum(last.values()) == 5, last
    assert last["cook"] >= 1 and last["smith"] == 1, last
    assert not last.get("crafter") and not last.get("farmhand"), last


@test("the cook alone behind: the masons get the third hand; the crew then stands still though the numbers move")
def _():
    few = {**WAITING, "COOK": 1, "BREWER": 1}
    assert play([few] * 6)[-1]["mason"] == 3
    many, less = {**few, "STONE_CARVER": 10}, {**few, "STONE_CARVER": 3}        # 14 and 7: on at 8, off under 4
    seen = play([many] * 5 + [less, many] * 5)
    assert all(x == seen[4] for x in seen[4:]), seen
    seen = play([few] * 5 + [{**few, "WOOD_CRAFT": 3}, few] * 4)                # 2 and 3 jobs of a crafter: still next to none
    assert all(x == seen[4] for x in seen[4:]), seen


@test("no crowd: each trade its first before any its second, as before; under 30 hands nobody has two")
def _():
    calm = {"STONE_CARVER": 6, "COOK": 1, "SMELT": 1, "WOOD_CRAFT": 1, "MILLER": 1}
    assert play([calm] * 5)[-1] == {"mason": 1, "cook": 1, "smith": 1, "crafter": 1, "farmhand": 1}
    assert play([WAITING] * 5, civ=28)[-1]["mason"] == 1


@test("the smith keeps his hand beside a crowd while soldiers lack arms")
def _():
    last = play([{**WAITING, "SMELT": 1}] * 5, arms=3)[-1]
    assert last["smith"] == 1 and last["mason"] >= 2, last


def level(i, kind, days, **waiting):
    return {"id": i, "kind": kind, "phase": "furnish", "furnish": {"days": days, "waiting": waiting}}


# War-hold, end of autumn 253 (day 1175) and of winter
AUTUMN = [level(61, "bedrooms", 74, Cabinet=14), level(63, "temple", 46, Chair=1), level(64, "bedrooms", 55, Cabinet=15, Door=26, Box=15),
          level(65, "tavern", 18, Table=19, Chair=19, Box=3), level(66, "dining", 15, Table=8, Chair=8)]
WINTER = [level(61, "bedrooms", 159, Cabinet=7), level(64, "bedrooms", 140, Cabinet=16, Door=15, Box=8), level(65, "tavern", 103, Table=20, Chair=11),
          level(66, "dining", 100, Table=8, Chair=8), level(68, "barracks", 66, Armorstand=17, Weaponrack=2, Statue=1)]
# Garden fort, summer 252, and Monastery, summer 252, their fullest season ends
GARDEN = [level(39, "garden", 29, Statue=7, Chair=3), level(42, "dining", 37, Table=4, Chair=3), level(44, "bedrooms", 10, Bed=7, Box=12, Cabinet=3, Door=9)]
MONASTERY = [level(49, "dining", 78, Chair=2), level(53, "bedrooms", 29, Door=14), level(54, "suites", 4, Table=4, Chair=4),
             level(56, "tavern", 7, Table=20, Chair=20, Statue=2), level(58, "bedrooms", 2, Door=21)]


def built(day, open_, roomless=0, **zones):
    return {"date": {"year": 253, "tick": day * DAY}, "projects": {"open": open_, "max_open": 6}, "homes": {"rooms_wanted": roomless},
            "locations": {"count": {"INN_TAVERN": 3}}, "buildings": {"zones": {"DiningHall": 6, "Barracks": 3, **zones}}}


def left(s, m, *asked):
    import planner_pieces_wait as W
    ps = [Proposal(r, {"type": "start_project", "kind": k, **more}, "", 6) for r, k, more in asked]
    W.hold_pass(s, m, ps, [])
    return [p.action["kind"] for p in ps]


ASKED = (("build", "barracks", {}), ("build", "suites", {}), ("build", "dining", {"urgent": True}), ("build", "tavern", {}), ("build", "bedrooms", {}))


@test("War-hold: no new hall while 70 and more old pieces stand unbuilt, until under 20 are; a half year at most")
def _():
    m = Memory()
    assert left(built(1, AUTUMN), m, *ASKED) == ["dining"]                      # one chair of the old pieces: tables aren't the wait
    assert left(built(80, WINTER), m, *ASKED) == []
    thirty = [level(64, "bedrooms", 200, Cabinet=16, Door=4), level(65, "tavern", 180, Table=8, Chair=2)]
    assert left(built(90, thirty), m, *ASKED) == []                              # 30: off only under 20
    assert left(built(91, thirty[1:]), m, *ASKED) == [a[1] for a in ASKED]
    assert left(built(92, thirty), m, *ASKED) == [a[1] for a in ASKED]           # 30 again: on only from 40
    m = Memory()
    assert left(built(1, WINTER), m, *ASKED) == [] and left(built(168, WINTER), m, *ASKED) == []
    assert left(built(170, WINTER), m, *ASKED) == [a[1] for a in ASKED]


@test("what the fort needs is never held: workshops, homes for the roomless, the first hall, the manager's office")
def _():
    ok = (("build", "workshops", {}), ("build", "storage", {}), ("build", "temple", {}), ("build", "garden", {}), ("homes_dig", "bedrooms", {}),
          ("build", "suites", {"urgent": True}), ("build", "tombs", {}), ("build", "hospital", {}), ("build", "library", {}))
    assert left(built(1, WINTER), Memory(), *ok) == [a[1] for a in ok]
    assert left(built(1, WINTER, roomless=5), Memory(), *ASKED) == ["bedrooms"]
    assert left(built(1, WINTER, Barracks=0, DiningHall=0), Memory(), *ASKED) == ["barracks", "dining"]


@test("Garden fort and Monastery at their fullest are not held")
def _():
    for open_ in (GARDEN, MONASTERY):
        assert left(built(1, open_), Memory(), *ASKED) == [a[1] for a in ASKED]


def tables(coming, rows):
    s = {"date": {"year": 253, "tick": 1}, "dwarves": {"total": 99}, "needs": {},
         "buildings": {"zones": {"DiningHall": 7}, "dining": {"hall": 42, "coming": coming}}, "built_watch": {"list": rows}}
    return R.dining_shortfall(s, CFG)


@test("a table that waits to be made is still coming after 60 days; one that lies there with no way to it is not")
def _():
    row = {"kind": "Table", "days": 121, "reach": True, "planned": True, "wants": ["1 Table"]}      # War-hold, day 1284
    assert tables(8, [row] * 8) is None
    lost = {"kind": "Table", "days": 81, "reach": False}                                            # Garden fort, autumn 253
    assert tables(8, [lost] * 8)["have"] == 42


def bench(day, m, capped=True, working=0):
    """Monastery, 4 Hematite 252: 20 tables at the training bench 408, 41 dwarves with the labour, nobody at it."""
    s = {"date": {"year": 252, "tick": day * DAY},
         "orders": [{"id": 649, "by_ai": True, "recipe": "stone_table", "amount_left": 20,
                     "jobs": {"n": 5, "working": working, "at_id": 408, "max_skill": 5, "holders": 41}}],
         "benches": {"kinds": {"Masons": {"skills": [9, 6] + [2] * 39, "shops": [{"id": 13}, {"id": 408, **({"capped": True, "max_level": 5} if capped else {})}]}}}}
    out = []
    B._bench_caps_rule(s, CFG, out, [], m)
    return [p.action for p in out]


@test("a training bench where an order stood two weeks is opened to everybody, and not closed again for a season")
def _():
    m = NS(ext={}, order_watch={"649": {"left": 20, "since": 252 * 336 * DAY + 60 * DAY}})
    assert bench(70, m) == [] and bench(75, m, working=1) == []
    assert bench(75, m) == [{"type": "bench_caps", "kind": "Masons", "release": True}]
    assert bench(76, m, capped=False) == [] and bench(180, m, capped=False) == []
    assert bench(190, m, capped=False) == [{"type": "bench_caps", "kind": "Masons", "level": 5}]


@test("a report without a date: nothing is held, the benches are judged without days")
def _():
    s = built(1, WINTER)
    del s["date"]
    assert left(s, Memory(), *ASKED) == [a[1] for a in ASKED]
    k = {"skills": [9, 6, 2], "shops": [{"id": 13}, {"id": 408, "capped": True, "max_level": 5}]}
    out = []
    B._bench_caps_rule({"orders": [], "benches": {"kinds": {"Masons": k}}}, CFG, out, [], NS(ext={"bench_opened": {"Masons": 5}}, order_watch={}))
    assert out == []


if __name__ == "__main__":
    finish()
