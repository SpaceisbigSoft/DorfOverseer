"""The fire watch lends the shelter its engine tiles and takes them back.

    python tests/test_119_operator.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))

from harness import finish, make_test, need_lua  # noqa: E402
from lua_modules_util import hub_src  # noqa: E402
from test_119_fire import WORLD as FIRE_WORLD  # noqa: E402

lua_test = make_test(before=need_lua)

HAND_WORLD = r"""
local H = module(hand_src, 'ai-thrower-hand')
W.H, W.clock, W.alarm, W.hand_on = H, 0, true, true
W.tiles = {[key(1, 1, 1)] = true, [key(5, 0, 1)] = true}
W.shelter = {id = 17}
function H.GAME.enabled() return W.hand_on end
function H.GAME.shelter() return W.alarm and W.shelter or nil end
function H.GAME.burrow(id) if id == W.shelter.id then return W.shelter end end
function H.GAME.home() return {group = 7} end
function H.GAME.positions() return {{x = 1, y = 1, z = 1}} end
function H.GAME.geometry()
    return {x = 5, y = 1, z = 1, dx = 1, dy = 0, x1 = 5, x2 = 5, y1 = 1, y2 = 1}
end
function H.GAME.tile_group(_, p)
    if p.x == 5 and p.y == 1 then return 0 end
    if p.x == 4 and p.y == 0 then return 8 end
    return 7
end
function H.GAME.assigned(_, p) return W.tiles[key(p.x, p.y, p.z)] == true end
function H.GAME.set(_, p, yes)
    if W.refuse_return and not yes then return false end
    W.tiles[key(p.x, p.y, p.z)] = yes
    return true
end
function H.GAME.worker() return W.operator end
local save = H.GAME.save
function H.GAME.save(d) return not W.refuse_hand_save and save(d) end
function W.F.GAME.now() return W.clock end
local beat = W.beat
function W.beat() W.clock = W.clock + 50; beat() end
function W.tile(x, y) return W.tiles[key(x, y, 1)] == true end
function W.hand_record() return W.site[H.KEY] end
"""

WORLD = FIRE_WORLD.replace(
    "local siege_src, gates_src, fire_src = ...",
    "local siege_src, gates_src, fire_src, hand_src = ...",
).replace("\nreturn W\n", HAND_WORLD + "\nreturn W\n")


def world():
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    w = lua.execute(
        WORLD,
        hub_src("ai-siege.lua"),
        (ROOT / "lua" / "ai-gates-watch.lua").read_text(encoding="utf-8"),
        (ROOT / "lua" / "ai-thrower-fire.lua").read_text(encoding="utf-8"),
        (ROOT / "lua" / "ai-thrower-hand.lua").read_text(encoding="utf-8"),
    )
    w.known_halt()
    w.raid()
    w.F.ensure()
    return lua, w


@lua_test("operator: the alarm only borrows the job tile and reachable floor on our side")
def _():
    _, w = world()
    w.beat()
    assert w.mode() == 3 and w.tile(5, 1) and w.tile(4, 1)
    assert w.tile(5, 0) and not w.tile(4, 0) and not w.tile(6, 1)
    assert w.hand_record().burrow == 17

    w.alarm = False
    w.beat()
    assert w.mode() == 3 and not w.tile(5, 1) and not w.tile(4, 1)
    assert w.tile(5, 0) and w.hand_record().burrow is None

    w.alarm = True
    w.beat()
    assert w.tile(5, 1)
    w.hand_on = False
    w.beat()
    assert w.mode() == 3 and not w.tile(5, 1) and w.tile(5, 0)


@lua_test("operator: record before drawing, retry a failed return, and clear on the first look after load")
def _():
    _, w = world()
    w.refuse_hand_save = True
    w.beat()
    assert w.mode() == 3 and not w.tile(5, 1) and w.hand_record() is None
    w.refuse_hand_save = False
    w.beat()
    assert w.tile(5, 1)

    w.refuse_return = True
    w.bridge.gate_flags.lowering = True
    w.beat()
    assert w.mode() == 1 and w.tile(5, 1) and w.hand_record().burrow == 17
    w.refuse_return = False
    w.beat()
    assert not w.tile(5, 1) and w.hand_record().burrow is None

    w.bridge.gate_flags.lowering = False
    w.beat()
    assert w.tile(5, 1)
    w.F.unload()
    w.F.ensure()
    assert w.mode() == 1 and not w.tile(5, 1) and w.tile(5, 0)
    assert w.hand_record().burrow is None


@lua_test("operator: six hundred ticks without arrival, then a worker on the way and at the engine")
def _():
    lua, w = world()
    w.beat()
    for _ in range(11):
        w.beat()
    assert w.F.report()[1].worker_status is None
    w.beat()
    assert w.F.report()[1].worker_status == "nobody comes"

    w.operator = lua.table_from({"id": 42, "job": "Fire", "x": 2, "y": 1, "z": 1})
    w.beat()
    row = w.F.report()[1]
    assert (row.worker, row.worker_steps, row.operator_looks) == (42, 2, 0)
    w.operator.x = 4
    w.bolts = 99
    w.beat()
    row = w.F.report()[1]
    assert (row.worker, row.worker_steps, row.operator_looks, row.worker_status) == (42, 0, 1, "at the engine")
    assert row.bolts_gone == 2


@lua_test("thrower_fire: the first failed link and the evidence needed to pass")
def _():
    from scenario_thrower import KINDS, SCENARIOS

    spec = SCENARIOS["thrower_fire"]
    assert spec["days"] == 6 and spec["stage"] == ("thrower_fire", {"count": 20})
    s = {"over": 7200, "looks_firing": 0, "reason": "some of ours are outside"}
    tr = SimpleNamespace(last={"scene": {"op": "thrower_fire", "scene": s}})
    judge = KINDS["thrower_fire"]

    assert judge(tr, spec["rule"], False) is None
    assert judge(tr, spec["rule"], True)[1][0] == "never set to fire. some of ours are outside"
    s.update(looks_firing=10)
    assert judge(tr, spec["rule"], True)[1][0] == "nobody came"
    s.update(operator_looks=7, ammo_pairs=9)
    assert judge(tr, spec["rule"], True)[1][0] == "no bolt left it at the watched looks"
    s.update(bolts_gone=2, invaders_dead=1, dead_without_squads=1)
    assert judge(tr, spec["rule"], True)[0] == "void"
    s.update(shots=2, bolt_kills=0, own_bolt_hurt=0, own_bolt_dead=0)
    assert judge(tr, spec["rule"], True)[1][0] == "shot but nobody hit fatally"
    s.update(bolt_kills=1)
    assert judge(tr, spec["rule"], True)[0] == "pass"
    s.update(own_bolt_hurt=1)
    assert judge(tr, spec["rule"], True)[0] == "fail"


@lua_test("thrower_fire: passes as very likely by bolts only with enough bolts, line death, no squads and no traps")
def _():
    from scenario_thrower import KINDS, SCENARIOS

    spec = SCENARIOS["thrower_fire"]
    judge = KINDS["thrower_fire"]
    base = {
        "over": 7200, "looks_firing": 10, "operator_looks": 7, "ammo_pairs": 9,
        "bolts_gone": 5, "invaders_dead": 1, "dead_without_squads": 1,
        "dead_in_line": 1, "dead_line_no_squads": 1,
        "squads_out_looks": 0, "squads_unread": 0, "dead_squads_unread": 0,
        "traps_in_line": 0, "traps_unread": 0,
    }

    def run(**extra):
        tr = SimpleNamespace(last={"scene": {"op": "thrower_fire", "scene": {**base, **extra}}})
        return judge(tr, spec["rule"], True)

    verdict, rows = run()
    assert verdict == "pass" and "very likely by bolts" in rows[0]
    assert run(bolts_gone=4)[0] == "void"
    assert run(dead_line_no_squads=0)[0] == "void"
    assert run(squads_out_looks=1)[0] == "void"
    assert run(traps_in_line=1)[0] == "void"
    assert run(traps_in_line=None)[0] == "void"
    assert run(traps_unread=1)[0] == "void"


if __name__ == "__main__":
    finish()
