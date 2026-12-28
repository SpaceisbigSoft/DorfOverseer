"""(0.118y) Walls, traps, kill zones: what the outside reader found true, one test for each mend.

    python tests/test_118y_defence_readers.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import planner_defence as D  # noqa: E402
import test_109_canfight as CF  # noqa: E402
import test_killzones as KZ  # noqa: E402


@test("kill zone: no channel across the way when no other way out is open; the bridge lies flat; a lost mark is not set again then")
def _():
    need_lua()
    for round_ in (True, False):
        lua, env, w = KZ.world()
        KZ.fort(lua, w)
        KZ.entrance(lua, w)
        KZ.entrance(lua, w, eid=2, x=5, y=3)            # on the list, and shut or through the same stretch
        lua.execute("local env, yes = ... env.reqscript = function(n) assert(n == 'ai-defence-breach') "
                    "return {GAME = {way_out = function(t) assert(#t == 1 and t[1].x == 7) return yes and 'open' or 'shut' end}} end", env, round_)
        env.way_round = env.real_round or env.way_round
        r = KZ.py(env.build_killzone(1, 2, "mixed", True, False))
        assert r["ok"] and r["drawbridge"]["channel"] is round_, r
        assert bool(KZ.py(w.dug)) is round_ and (round_ or "no other way out" in r["channel_why"]), r
    lua, env, w = KZ.world()
    KZ.fort(lua, w)
    KZ.entrance(lua, w)
    KZ.entrance(lua, w, eid=2, x=5, y=3)
    assert KZ.py(env.build_killzone(1, 2, "mixed", True, False))["drawbridge"]["channel"] is True
    w.round = False
    r = KZ.py(env.build_killzone(1, 2, "mixed", True, False))      # (its mark gone, the floor still there)
    assert r["ok"] is False and r["waiting"] and len(KZ.py(w.dug)) == 1, r


@test("kill zones: one whose bridge the game refuses for weeks has its turn after the others, not before them for good")
def _():
    m = KZ.memory({"50,50,120": {"threats": 3}, "80,20,120": {"threats": 5}})
    s = KZ.state(KZ.section(KZ.row(), KZ.row(id=2, x=80, y=20, state="building", since=0,
                                             drawbridge={"stage": "channel", "step_ready": True, "since": 0, "x": 81, "y": 20})))
    assert KZ.builds(KZ.run(s, m)[0])[0]["entrance_id"] == 1, "the next zone waits for a bridge nobody can place"
    s["killzones"]["entrances"].pop(0)
    assert [a["entrance_id"] for a in KZ.builds(KZ.run(s, m)[0])] == [2], "nothing else to do: tried again"


def lua_two(g):
    """A second soldier beside the rig's one, in the next place of the same squad."""
    g.load(r"""
      local env = ENV
      local sq = env.df.squad.find(192)
      local M2 = {id = 8, pos = {x = 134, y = 101, z = 5}, mood = -1, job = {}}
      renew()
      local P1 = sq.positions[1]
      renew()
      local P2 = sq.positions[1]
      sq.positions = {P1, P2}
      local mu = env.reqscript('ai-feat-muster')
      mu.occupant = function(p) if p == P1 then return MAN end return M2 end
      mu.soldier_state = function(u) return {ready = u == MAN and READY1 == true} end
      function N(i) return #sq.positions[i].orders end""")()


@test("past the beast: two of a squad sent to one tile at one look: the one who has a weapon now is let go, the other keeps his order")
def _():
    g, look = CF.stage((110, 100), two=True)
    lua_two(g)
    look()
    assert (g.N(1), g.N(2)) == (1, 1)
    g.READY1 = True
    look(100)
    assert (g.N(1), g.N(2)) == (0, 1), (g.N(1), g.N(2))


@test("cage traps: a gate whose lane still wants traps is not booked as asked (the lane's rule takes the asking away): asked once the lane stands")
def _():
    import culture
    import test_110_defence_brain as B
    old = culture.profile_from
    culture.profile_from = lambda t, h=None: {"traps": "weapon"}
    try:
        s, c = B.caged()
        s["siege_lane"]["lanes"] = [{"id": 1, "x": 20, "y": 50, "z": 100, "free": 2, "state": "standing"}]

        def got():
            return [p.action["type"] for p in B.ask(D.works_rule, s, c)[0] if p.rule == "defence_cages"]
        assert got() == []
        s["siege_lane"]["lanes"][0]["free"] = 0
        c.now += 1200
        assert got() == ["place_traps"], "56 days lost for an order nobody was given"
    finally:
        culture.profile_from = old


finish()
