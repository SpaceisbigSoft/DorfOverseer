"""(0.112, the outside review: works) What was mended after the merge: a royal suite let go stays let go, a bedrooms level
is not lost because the homes could not be read, and no fort on ice when both of the stair's switches are off.

    python tests/test_112_mend_works.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

DAY = 1200


@test("a royal suite nobody asked for in a year: its first room given to a household does not lock the other three again")
def _():
    from test_111_court_suite import Game, suite, world
    lua, W, E, _put = world()
    W = Game(W, lua)
    new = suite(W)
    kept = lambda: list(E.royal_zones().keys())  # noqa: E731
    lua.globals().E = E
    W.projects[1].furnish_started = lua.table_from({"year": 250, "tick": 0})
    lua.execute("NOW = 252 * 403200; E.GAME.tick = function() return NOW end")
    assert len(kept()) == 0
    W.unit(1)
    E.GAME.give(new[0], W.units[1])
    assert len(kept()) == 0, kept()
    lua.execute("NOW = 250 * 403200 + 5 * 1200")
    assert len(kept()) == 3, "a new suite's other rooms are kept for him who has the first"


def asked(homes, cancel):
    from features import f_asdug as F
    from planner_core import Proposal
    s = {"date": {"year": 254, "tick": 200 * DAY}, "homes": homes,
         "asdug": {"levels": [{"id": 71, "rooms": 24, "ready": 20, "left": 100}]},
         "projects": {"open": [{"id": 71, "kind": "bedrooms", "phase": "dig", "started": {"year": 254, "tick": 0}}]}}
    ps = [Proposal("slots", {"type": "cancel_project", "project_id": 71}, "x", 5)] if cancel else []
    F.rule(s, NS(cfg={}, memory=NS(ext={}), now=0), ps, [])
    return [p.action["type"] for p in ps]


@test("the homes not read this cycle: a bedrooms level about to be given up keeps its whole rooms; any other waits")
def _():
    for homes in ({"error": "x"}, {}, None):
        assert asked(homes, True) == ["level_cut"], homes
        assert asked(homes, False) == [], homes
    assert asked({"rooms_wanted": 0}, True) == ["cancel_project"], "everybody has a room: nothing to furnish it for"
    assert asked({"rooms_wanted": 9}, True) == ["level_cut"] == asked({"rooms_wanted": 9}, False)


@test("brain: stairsite_ice_on off is asked for without a site too")
def _():
    import planner
    import test_planner as TPL
    from planner_core import Memory, PLANNER_CONFIG
    s = TPL.fort()
    s["founding"] = {"stairs": False, "near": "the wagon"}

    def act(**kw):
        return TPL.by_rule(planner.plan(s, Memory(), cfg=dict(PLANNER_CONFIG, stairs_wide_on=False, **kw))[0], "found")[0].action
    assert act(stairsite_on=False, stairsite_ice_on=False, stairsite_shaft_on=False) == {"type": "found_fort", "ice": False}
    assert act(stairsite_on=False, stairsite_shaft_on=False) == {"type": "found_fort"}
    on = act(stairsite_ice_on=False)
    assert "ice" not in on and on["site"]["ice"] is False, on


@test("lua: on a glacier, no site asked for: founded with the switch on, not with it off, and founded once it is on again")
def _():
    need_lua()
    import embark_world as EW
    E = EW.Embark("glacier")
    r = E.act("found_fort", dry_run=True)
    assert r.get("ok"), r
    r = E.act("found_fort", dry_run=True, ice=False)
    assert not r.get("ok") and "frozen water" in r["error"], r
    assert E.act("found_fort", dry_run=True).get("ok")


if __name__ == "__main__":
    sys.exit(finish())
