"""(0.118y) A bedroom whose bed is only placed is no free bedroom: not given away (the household then counted as housed, and
the beds lost their place before the chests, f_finished.beds_wanted), not dug for a second time either. And the pit's rule
sees the caged invaders before the caged beasts.

    python tests/test_118y_y-visitors_beds.py
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import test, finish  # noqa: E402


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tests" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


import harness  # noqa: E402
real = harness.finish, harness.test
harness.finish, harness.test = (lambda *a, **k: None), (lambda *a, **k: (lambda f: f))     # (their fakes, not their tests)
H, C = load("test_homes"), load("test_captives")
harness.finish, harness.test = real

# a bed at stage `stage` of 3 (nil: a full one)
FAKE = H.FAKE.replace("table.insert(subs, {getType = function() return BT.Bed end,",
                      "table.insert(subs, {getBuildStage = function() return s.stage or 3 end, getMaxBuildStage = function() return 3 end,"
                      " getType = function() return BT.Bed end,")
assert FAKE != H.FAKE


def game(units, zones):
    H.FAKE, was = FAKE, H.FAKE
    try:
        return H.game(units, zones)
    finally:
        H.FAKE = was


BED = [{"v": 10}]


@test("census: a room whose bed is placed and not built waits, and is not free")
def _():
    env, _, _ = game([{"id": 1}, {"id": 2}], [{"id": 10, "items": BED}, {"id": 11, "stage": 0}])
    c = env.census()
    assert (c.free_bedrooms, c.free_waiting, c.rooms_wanted, c.rooms_reachable) == (1, 1, 2, 2), dict(c)


@test("house: only a room with its bed built is given; the other household stays on the list")
def _():
    env, owner, _ = game([{"id": 1}, {"id": 2}], [{"id": 10, "stage": 0}, {"id": 11, "items": BED}])
    r = env.house(5, 0)
    assert r.housed == 1 and owner(10) == -1 and owner(11) in (1, 2), dict(r)
    assert env.census().rooms_wanted == 1


@test("house: a couple in two rooms keeps the one with a bed to sleep in")
def _():
    env, owner, _ = game([{"id": 1, "spouse": 2}, {"id": 2, "spouse": 1}],
                         [{"id": 10, "owner": 1, "stage": 0, "items": [{"v": 900}]}, {"id": 11, "owner": 2, "items": BED}])
    env.house(5, 0)
    assert owner(11) == 2 and owner(10) == -1, (owner(10), owner(11))


def homes(**h):
    import planner_homes
    from planner_core import PLANNER_CONFIG
    s = {"homes": {"free_bedrooms": 0, "rooms_wanted": 7, "rooms_reachable": 0, **h}, "projects": {"open": []}, "_errors": {}}
    out = []
    planner_homes._homes_rules(s, dict(PLANNER_CONFIG), {}, out, [])
    return s, [p for p in out if p.rule == "homes_dig"]


@test("homes_dig: rooms that wait for their bed are not dug a second time; the rest is")
def _():
    assert not homes(free_waiting=7)[1]
    got = homes(free_waiting=3)[1]
    assert len(got) == 1 and got[0].action["rooms"] == homes(rooms_wanted=4)[1][0].action["rooms"], got
    from planner_newfields import many_bedless
    s = dict(homes(free_waiting=7)[0], dwarves={"total": 7})
    assert not many_bedless(s) and many_bedless(dict(s, homes=dict(s["homes"], free_waiting=0)))


@test("the beds keep their place before the chests while they wait to be built")
def _():
    from features.f_finished import beds_wanted
    env, _, _ = game([{"id": 1}], [{"id": 10, "stage": 0}])
    env.house(5, 0)                                  # (as the homes rule does on the day the beds are placed)
    s = {"homes": {"rooms_wanted": env.census().rooms_wanted}}
    assert beds_wanted(s, [{"id": 5, "kind": "Bed", "level_kind": "bedrooms"}]) == {5}


@test("captives: an invader behind forty caged beasts is on the list")
def _():
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, W = lua.execute(C.FAKE, C.module_src("ai-captives.lua"))
    for i in range(40):
        W.unit(lua.table_from({"id": 100 + i, "caged": True, "race": 2}))
    W.unit(lua.table_from({"id": 7, "caged": True, "race": 1, "invader": True}))
    r = env.report(None)
    ids = [x["id"] for x in r["list"].values()]
    assert r["caged"] == 41 and len(ids) == 30 and ids[0] == 7, ids


finish()
