"""(0.112 3.9) The checks of brain/effects/bridge_more.py, on the shapes of the game's own reports.

    python tests/test_112_bridge_effects.py
"""

from __future__ import annotations

import sys

from harness import ROOT, finish, test

sys.path.insert(0, str(ROOT / "brain"))
import effects  # noqa: E402
from effects import bridge_more as M  # noqa: E402


def check(action, before, now, a=None, r=None):
    a, r = dict(a or {}, type=action), dict(r or {}, ok=True)
    es = [e for e in M.EFFECTS if e["action"] == action and (e.get("when") is None or e["when"](a, r))]
    assert len(es) <= 1, action
    return es[0]["check"](before, now, a, r) if es else "not looked at"


@test("the file loads, and no check speaks from an empty report")
def _():
    effects.load()
    assert "bridge_more.py" not in effects.BROKEN, effects.BROKEN
    for e in M.EFFECTS:
        assert e["check"]({}, {}, {"type": e["action"]}, {}) is None, e["action"]


@test("each check tells done from not done")
def _():
    man = lambda sq: {"needs": {"stressed": [{"id": 7, "squad": sq} if sq else {"id": 7}]}}  # noqa: E731
    assert check("squad_swap", {}, man(None), {"unit_id": 7}) is True and check("stress_release", {}, man(180), {"unit_id": 7}) is False
    seal = {"threats": {"sealed": {"all caverns": {"doors": 2}}}}
    assert check("seal_cavern", {}, seal, {"layer": "all caverns", "openings": True}) is True
    assert check("seal_cavern", seal, seal, {"layer": "all caverns", "open": True}) is False
    assert check("seal_cavern", seal, {"threats": {"sealed": {}}}, {"layer": "all caverns", "open": True}) is True
    assert check("seal_cavern", {}, {}, {"recall_only": True}) == "not looked at"
    show = lambda **k: {"artifacts": {"displays": [dict(id=4, **k)]}}  # noqa: E731
    assert check("place_display", {}, show(built=True), r={"building_id": 4}) is True and check("place_display", {}, show(), r={"building_id": 4}) is False
    assert check("unshow_artifact", show(items=1), show(items=0), {"building_id": 4}) is True
    assert check("unshow_artifact", show(items=1), show(items=1), {"building_id": 4}) is False
    ore = lambda n, t: {"industry": {"ore_stock_by": {"HEMATITE": {"n": n}}, "ores": {"IRON": {"tiles": t}}}}  # noqa: E731
    for now, want in ((ore(9, 50), True), (ore(2, 40), True), (ore(2, 50), False)):
        assert check("mine_ore", ore(2, 50), now, {"metal": "IRON"}, {"ore": "HEMATITE"}) is want
    b = lambda **k: {"buildings": {"other": k, "being_built": {}}}  # noqa: E731
    assert check("place_surface", b(), b(TradeDepot=1), {"kind": "depot"}) is True and check("place_surface", b(TradeDepot=1), b(TradeDepot=1), {"kind": "depot"}) is False
    assert check("nest_boxes", b(NestBox=3), b(NestBox=5), r={"placed": 2}) is True and check("nest_boxes", {}, {}, r={"placed": 0}) == "not looked at"
    post = lambda n: {"locations": {"list": [{"id": 6, "jobs": {"SCRIBE": {"posts": n, "filled": 0}}}]}}  # noqa: E731
    ask = {"location_id": 6, "posts": ["SCRIBE"]}
    assert check("add_posts", {}, post(1), ask) is True and check("add_posts", {}, post(0), ask) is False
    tool = lambda n: {"labor": {"jobs": {"mining": {"soldier_tools": n}}}}  # noqa: E731
    assert check("gear_tools", tool(1), tool(0), {"jobs": ["mining"]}) is True and check("gear_tools", tool(2), tool(2), {"jobs": ["mining"]}) is False
    books = lambda n: {"paper": {"to_carry": {"paper": 0, "books": n}}}  # noqa: E731
    assert check("library_first", books(3), books(2)) is True and check("library_first", books(3), books(3)) is False
    assert check("near_gates", {}, {"near_gates": {"on": True}}, {"on": False}) is False
    built = {"built_watch": {"list": [{"id": 9}]}}
    assert check("built_replan", {}, built, r={"placed": [9]}) is False and check("built_replan", {}, built, r={"placed": [10]}) is True


finish()
