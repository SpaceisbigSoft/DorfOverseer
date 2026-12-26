"""(0.118b, people) What went wrong between the lanes: DF's petition orders, the peoples met, the small fort's burrow.

    python tests/test_118b_people_joined.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import planner_petition_code as PC  # noqa: E402
import planner_visitors as V  # noqa: E402
from planner import PLANNER_CONFIG as CFG  # noqa: E402
from test_118_openfort_petition_code import Game, code  # noqa: E402

VAMPIRE = {"marked": [{"id": 5, "name": "Rusna", "kinds": ["vampire"]}], "marked_n": 1, "residents": {}}


def in_danger(fn):
    old, V._petition_danger = V._petition_danger, lambda s, cfg: True
    try:
        return fn()
    finally:
        V._petition_danger = old


@test("a danger about: accepting is still taken back (a vampire guest), and never begun")
def _():
    g = Game()
    g.run(12)
    assert g.s["petitions"]["orders"]["performer"] == 2
    g.s["guests"] = VAMPIRE
    in_danger(lambda: g.run(2))
    assert set(g.s["petitions"]["orders"].values()) == {1}, g.s["petitions"]["orders"]
    g = Game()
    in_danger(lambda: g.run(3))
    assert set(g.s["petitions"]["orders"].values()) == {1}, g.s["petitions"]["orders"]


@test("a resident more by the player's own hand does not make a refusing number the accepting one for good")
def _():
    g = Game(yes=0, no=2, every=0)
    g.run(3)
    g.s["petitions"]["residents_n"] = 1
    g.run(1)
    g.every = 10
    p = g.run(60)
    assert p["orders"]["performer"] == 0 and code(g)["proof"] == "taken" and p["residents_n"] >= 2, (p["orders"], code(g))


@test("without DF's agreements to read, a resident more still keeps the number: no change every season")
def _():
    g = Game(yes=2, no=0, tells=False)
    g.run(12)
    g.every = 0
    p = g.run(260)
    assert p["orders"]["performer"] == 2 and p["residents_n"] >= 1, (p["orders"], code(g))


@test("no number accepts: not asked for each cycle in vain")
def _():
    g = Game(yes=None, no=None)
    g.run(80)
    assert code(g)["yes"] is None
    n = sum(1 for _ in range(20) for q in g.step() if q.action["type"] == "petition_orders")
    assert n == 0, n


@test("visitors switched off as the number changes: whatever the AI set but `ask` goes back to it")
def _():
    g = Game()
    g.run(2)
    g.m.petition_orders["code"].update(yes=0, since=None)
    g.s["settings"].setdefault("rules", {})
    old, V.player_rules = V.player_rules, lambda s: {**old(s), "accept_visitors": False}
    try:
        g.step()
    finally:
        V.player_rules = old
    assert set(g.s["petitions"]["orders"].values()) == {1}, g.s["petitions"]["orders"]


@test("a people met long ago is asked to trade again, as one DF said it of; one met lately is asked for more")
def _():
    import planner_peoples as P
    from planner import Memory, abs_tick
    s = {"date": {"year": 260, "tick": 1000}, "year": 260, "year_tick": 1000, "missions": {}, "settings": {}}
    now, year = abs_tick(s), 403200
    rows = [{"id": 7, "owner_civ": 3, "relation": "Peace", "type": "Town", "dist": 9}]

    def goal(ago):
        m = Memory()
        m.world_seen = {"contacts": {"sites": {"7": {"st": "made", "c": 3, "t": now - ago}}}}
        e = P.errand(s, m, CFG, rows, lambda g: set(), False, {})
        return e and e["goal"]
    assert goal(year // 2) == "improve_trade", goal(year // 2)
    assert goal(3 * year) == "open_trade", goal(3 * year)


@test("a small fort whose type has no friends' places keeps the whole quarter for the miserable")
def _():
    import planner_friends as F
    import planner_society as S
    s = {"date": {"year": 252, "tick": 1000}, "year": 252, "year_tick": 1000, "dwarves": {"total": 28, "stress": {"miserable": 6}},
         "needs": {"needs": {"BeWithFriends": {"badly": 14}}, "stressed": []}, "society": {"recreation": {"members": 1}},
         "others_on_map": {"threats": [], "threats_that_can_reach_dwarves": 0}, "settings": {}, "military": {"squads": []},
         "locations": {"list": [{"id": 1, "type": "INN_TAVERN", "zones": [1]}]}, "buildings": {}}

    def places(yes):
        old, F.wanted = F.wanted, lambda s, cfg: yes
        try:
            props = []
            S._recreation_rule(s, CFG, [{"id": i, "stress": "miserable"} for i in range(6)], props)
        finally:
            F.wanted = old
        return next(p.action for p in props if p.action["type"] == "recreation")
    with_, without = places(True), places(False)
    assert with_["friends"] == 3 and with_["max"] == 4, with_
    assert without["max"] == 7, without


@test("a shelter that stays dry is drawn anew once a day for the weather, not at every call")
def _():
    import test_118_care_whole as W
    W.lua_only()
    lua, env, _got = W.F3.shelter()
    lua.execute("""local env = ...
        STORE, CALLS = {}, 0
        env.dfhack.persistent.getSiteData = function(k, d) return STORE[k] or d end
        env.dfhack.persistent.saveSiteData = function(k, v) STORE[k] = v end
        env.df.global.cur_year, env.df.global.cur_year_tick = 100, 5000
        env.picked_levels = function() return {[162] = true} end
        env.fill_shelter = function(b, only)
            CALLS = CALLS + 1
            for x = 96, 99 do env.dfhack.burrows.setAssignedBlockTile(b, {map_pos = {x = 96, y = 144, z = 164}}, x - 96, 0, true) end
            return 4, {drink_units = DRY and 0 or 50, well_tiles = 0, no_water = DRY and true or nil, civs = 2}
        end""", env)
    env.shelter_for_keep_in(True)
    lua.execute("local env = ...; DRY = true; env.df.global.cur_year_tick = 9000", env)
    assert env.shelter_for_keep_in(False).no_water
    n = lua.eval("CALLS")
    for tick in (9100, 9500):
        lua.execute("local env, t = ...; env.df.global.cur_year_tick = t", env, tick)
        assert env.shelter_for_keep_in(False).no_water
    assert lua.eval("CALLS") == n, (n, lua.eval("CALLS"))
    lua.execute("local env = ...; DRY = nil; env.df.global.cur_year_tick = 19000", env)
    r = env.shelter_for_keep_in(False)
    assert r.redrawn and not r.no_water, dict(r)


if __name__ == "__main__":
    finish()
