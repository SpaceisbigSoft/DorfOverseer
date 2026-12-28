"""(0.119 f longread) Old fort A's three years, 28 Dec evening (scn-20261228165951-bc64), read half way.

1 A bolt thrower waited 331 days for a bin beside 69 of them: each was a pile's, buildingplan takes none, and no rule made one more.
2 Two caravans at the depot, both dealt with on 24 Limestone 258: five more hauls, 137 loads, for nothing (112 the visit before).
3 Meals taken out of the depot after a caravan lay on its floor with no haul job: 9 stacks rotted there.
4 Its 12 miners always had 24 tiles and more: the program's own search tunnels, dug for want of work. No room of its own was ever begun.

    python tests/test_119_flongread_oldfort.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import planner  # noqa: E402,F401
import features  # noqa: E402

features.load()
import planner_building_stores as ST  # noqa: E402
import planner_trade_terms as TT  # noqa: E402
from planner_core import PLANNER_CONFIG as CFG  # noqa: E402

THROWER = {"id": 1344, "kind": "SiegeEngine", "x": 114, "y": 144, "z": 170, "why": "Managed by buildingplan", "items": [
    {"queue": 0, "want": "0 Bolt thrower part"}, {"queue": 1, "want": "1 Bin"}, {"queue": 0, "want": "0 Mechanism"}, {"queue": 0, "want": "0 Chain"}]}


def parts(orders=()):
    props = []
    ST._planned_parts_rule({"planned": {"list": [THROWER], "n": 1}, "orders": list(orders), "stocks": {"bins": 69, "bins_free": 69}}, props, [])
    return [(p.action["recipe"], p.action["amount"]) for p in props]


@test("the bolt thrower's bin is made though 69 stand in the piles; not twice while one is on order")
def _():
    assert parts() == [("wooden_bin", 1)], parts()
    real, ST.queued = ST.queued, lambda s, r: 1 if "wooden_bin" in r else 0
    try:
        assert parts() == []
    finally:
        ST.queued = real


@test("the bins made for it are judged by it: not one after the other for ever; mechanisms are not, as before")
def _():
    import order_effect as OE
    s = {"planned": {"list": [THROWER]}, "projects": {"open": []}}
    assert OE.waiting_for(s, "planned_parts", "wooden_bin") == {"b1344": 1}
    s["planned"]["list"] = [{"id": 4, "kind": "Well", "items": [{"want": "1 Mechanism"}]}]
    assert OE.waiting_for(s, "planned_parts", "mechanisms") is None


@test("no goods to the depot once every caravan there is dealt with; one not dealt with, or one still coming: they go")
def _():
    two = [{"civ": "The Stockade of Heat", "state": "AtDepot"}, {"civ": "The Moral Wire", "state": "AtDepot"}]
    done, fresh = {"trader": {"fresh": False}}, {"trader": {"fresh": True}}
    assert TT.dealt(done, two, CFG) and TT.dealt(done, two[:1], CFG)
    assert not TT.dealt(fresh, two, CFG)
    assert not TT.dealt(done, [two[0], {"civ": "The Moral Wire", "state": "Approaching"}], CFG)
    assert not TT.dealt(done, [], CFG) and not TT.dealt({"trader": {}}, two, CFG)


def depot(*meals, at=5, kind="TradeDepot", citizens=2):
    """The kitchen's world of lane meals; the stacks named lie on the floor at x `at`, a building of `kind` on it."""
    from test_119_nmeals_kitchen import kitchen
    env, w, clear, m = kitchen(*meals, citizens=citizens)
    env.load("""local env, at, kind = ...
        env.df.building_type.TradeDepot = env.df.building_type.TradeDepot or 77
        env.xyz2pos = env.xyz2pos or function(x, y, z) return {x = x, y = y, z = z} end
        env.dfhack.buildings.findAtTile = function(p)
          if p.x == at then return {getType = function() return env.df.building_type[kind] end} end
        end""")(env, at, kind)
    return env, w, clear, m


FLOOR = {"on_ground": True, "shop": None}


@test("lua: a sound stack about to rot on the depot's floor is set in a food pile; with no free tile it is left, never taken away")
def _():
    env, w, clear, m = depot((1, 28, 186, dict(FLOOR)), (2, 20, 40, {}))
    assert env.report().spoil == 0                                   # (no pile: nothing to ask for)
    r = clear(spoil=True)
    assert not w.gone[1] and m[1].x == 5, dict(r)
    w.pile(8, 9, True)
    assert env.report().spoil == 1
    r = clear(spoil=True)
    assert r.set_down == 1 and r.spoiled == 0 and not w.gone[1] and m[1].x == 8, dict(r)
    assert env.report().spoil == 0


@test("lua: left alone: on another floor, on a haul job, the merchants', rotten, not old enough")
def _():
    for rot, flags, kind in ((186, {}, "Workshop"), (186, {"in_job": True}, "TradeDepot"), (186, {"trader": True}, "TradeDepot"),
                             (186, {"rotten": True}, "TradeDepot"), (120, {}, "TradeDepot")):
        env, w, _clear, _m = depot((1, 28, rot, {**FLOOR, **flags}), (2, 20, 40, {}), kind=kind)
        w.pile(8, 9, True)
        assert env.report().spoil == 0, (rot, flags, kind)


@test("search tunnels under way do not hold back a fort's own rooms (War-hold, 12 miners, 36 tiles, one tunnel); other digging does")
def _():
    from test_119_nyearfour_ownworks import ask, fort
    from planner import Memory
    def said(dig, still=None):
        s = fort("War-hold", dig=dig, soldiers=54, barracks=4, usable=76)
        if still is not None:
            s["labor"]["explore_open"] = still
        return ask(s, Memory())[0]
    assert said(0) and said(36, 1) == said(0) and said(39, 2) == said(0), (said(0), said(36, 1), said(39, 2))
    assert said(36) is None and said(36, 0) is None and said(113, 1) is None


if __name__ == "__main__":
    finish()
