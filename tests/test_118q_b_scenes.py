"""(0.118q) What the outside readers found in the evening's 0.118: the depot's click, the beast's place, the works' scenes.

    python tests/test_118q_b_scenes.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for _p in (ROOT / "tools", ROOT / "tests", ROOT / "brain"):
    sys.path.insert(0, str(_p))
from harness import finish, need_lua, test  # noqa: E402

need_lua()


def load(name):
    """Another test file's rig, its tests not run."""
    import harness
    real, harness.test = harness.test, lambda *_a, **_k: lambda fn: fn
    try:
        return __import__(name)
    finally:
        harness.test = real


S, PR = load("test_118d_years3_sheet"), load("test_118i_prey_room")
WJ, BB = load("test_118e_wjob_magma_orders"), load("test_111_brook_bench")
import scenario_defs as SD  # noqa: E402
import scenario_works as SW  # noqa: E402

H = S.H


@test("depot: a place the player showed, the sheet never drawn: given up after OPEN_LOOKS looks, not clicked on the map")
def _():
    lua, env, B = H.depot_env()
    B.share(H.KEY, "Depot", lua.table_from({"anchor": "right-top", "rx": 76, "ty": 15}))
    S.map_only(lua, env)
    assert env.open_screen(False, None).clicking
    step, n = S.run_last(lua), 1
    while step(env) == 1:
        n += 1
        assert n < 40
    lo = env.LAST_OPEN
    assert n == env.OPEN_LOOKS and len(H.lst(env.CLICKS)) == 0 and not lo.clicked and lo.tries == 1, dict(lo)


@test("the beast's place: one of ours whose tile can't be read (off the map) does not hide the others")
def _():
    lua, W = PR.drawn()
    pos = PR.pos
    lua.execute("""local W, own = ...
        W.mods['ai-bait'] = {GAME = {anchors = function() return {{x = 102, y = 84, z = 100}} end}}
        local env = W.env
        env.df.global = {world = {units = {active = own}}}
        env.dfhack.units.isAlive = function() return true end
        env.dfhack.units.isCitizen = function() return true end
        env.dfhack.units.isTame = function() return false end
        env.dfhack.maps.getTileFlags = function(x) if x < 0 then return nil end return {outside = true} end""", W,
                lua.table_from([lua.table_from({"flags1": lua.table(), "pos": pos(lua, x, y)})
                                for x, y in ((98, 84), (-30000, -30000), (88, 100), (100, 100))]))
    p = W.mods["ai-scenario-prey"].spot(lua.table_from({"prey_at": pos(lua, 100, 100)}), 1)
    at = lambda x, y: max(abs(p.x - x), abs(p.y - y))       # noqa: E731
    assert at(98, 84) > at(100, 100) and at(88, 100) > at(100, 100), dict(p)


@test("works: a farm room given up is no pass, half its floor under plots or not")
def _():
    for name in ("works_irrigation", "works_step"):
        for stage in ("held", "retired"):
            told = {"kind": "irrigation", "stage": stage, "stages": {"drying": 100}, "gate": "closed", "hurt": 0, "why": "liquid got out",
                    "field": {"tiles": 24, "wet": 4, "planted": 14}}
            out = SW.judged(BB.Tr(told, 0, 72000), SD.SCENARIOS[name]["rule"], False)
            assert out and out[0] == "fail" and "liquid got out" in out[1][0], (name, stage, out)


@test("works_job: the order gone from the list and its job still at the forge: no second one beside it")
def _():
    b, _start = WJ.job_run()
    b.b.df["global"].world.manager_orders.all = b.g.lua.table_from([])
    b.W.forge.jobs = b.g.lua.eval("{{job_type = 1, order_id = 501, flags = {}}}")
    for _i in range(40):
        b.W.advance(50)
    assert b.W.orders == 1, b.W.orders
    b.W.forge.jobs = b.g.lua.eval("{}")
    for _i in range(4):
        b.W.advance(50)
    assert b.W.orders == 2, b.W.orders


if __name__ == "__main__":
    finish()
