"""(0.115, game 6) The cavern seal's door 1426: "it parts nothing, another way leads round it" for weeks, and in the same log
found open 16 times, locked again, and three times "NEEDS YOU: a wall in its place would hold".

    python tests/test_115_sixrest_seal.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402

DAY = 1200


def world(on=False):
    """B's door: in the hall itself, the hall's floor on both its sides, a lock on it."""
    from test_110_beasts_seal import World
    w = World()
    w.G.door(1426, 15, 22)
    w.seal([1426])
    w.F.found_open(1426)
    w.lua.globals().E = w.E
    w.lua.execute("""
        local old = E.F.reqscript
        E.F.reqscript = function(n)
            if n == 'ai-cavern-apart' then return {on = function() return false end, release = function(id)
                local ids = E.G.td.sealed['all caverns'].ids
                for i = #ids, 1, -1 do if ids[i] == id then table.remove(ids, i) end end
                E.G.blds[id].door_flags.forbidden = false
                return true end} end
            return old(n)
        end""")
    if on:
        w.F.act_keep(w.lua.table_from({"on": True, "round": True}))
    return w


@test("lua: a door known to part nothing stays `round` when it is found open; as shipped the lock is not given up")
def _():
    need_lua()
    w = world()
    assert w.look()[0]["state"] == "round"
    w.G.blds[1426].door_flags.forbidden = False
    r = w.look()[0]
    assert r["state"] == "round" and r["locked"] is False, r
    w.G.blds[1426].door_flags.forbidden = True
    for _n in range(20):
        w.G.t += 300
        w.look()
    assert w.G.blds[1426].door_flags.forbidden is True and w.F.frees(15, 22, 5) is False
    # the way round it walled up: it parts something again, and an open lock is `open`
    w.G.floor(10, 20, 22, 22)
    for x in (*range(10, 15), *range(16, 21)):
        w.G.tiles[f"{x},22,5"] = "WALL"
    w.G.t += 300
    assert w.look()[0]["state"] != "round"
    w.G.blds[1426].door_flags.forbidden = False
    assert w.look()[0]["state"] == "open"


@test("lua: never read for a day after the lock alone: a door found open that nobody has read yet is `open`; a fresh lock's word is not kept")
def _():
    need_lua()
    w = world()
    w.lua.execute("local r = E.F.reqscript; E.F.reqscript = function(n) local m = r(n) "
                  "if n == 'ai-util' then m.door_last = function() return {tick = E.G.t - 10} end end return m end")
    assert w.look()[0]["state"] == "round"
    w.G.blds[1426].door_flags.forbidden = False
    assert w.look()[0]["state"] == "open"


@test("lua, on trial: a day of it and the seal lets the door go, not with a beast that can walk in; judged anew after four weeks")
def _():
    need_lua()
    w = world(on=True)
    for n in range(4):
        assert w.G.blds[1426].door_flags.forbidden is True, n
        w.G.t += 300
        w.look()
    assert w.G.blds[1426].door_flags.forbidden is False and w.F.frees(15, 22, 5) is True
    w.G.t += 28 * DAY
    assert w.F.frees(15, 22, 5) is False
    w = world(on=True)
    w.G.units[5] = w.lua.table_from({"name": "Alu", "pos": w.lua.table_from({"x": 12, "y": 21, "z": 5})})
    w.G.td.seal_plan = w.lua.table_from({"beast_ids": w.lua.table_from([5])})
    for n in range(10):
        w.G.t += 300
        w.look()
    assert w.G.blds[1426].door_flags.forbidden is True


@test("lua: the seal passes over a door that parts nothing")
def _():
    src = (ROOT / "lua" / "ai-threats-survey.lua").read_text(encoding="utf-8")
    need_lua()
    from lupa.lua53 import LuaRuntime
    body = src[src.index("function seal_lockable"):src.index("-- (0.105.26 seal fix) What the seal holds")]
    ask = LuaRuntime(unpack_returned_tuples=True).execute(r"""
local env = setmetatable({}, {__index = _G})
env.reqscript = function(n) if n == 'ai-feat-seal' then return {frees = function(x) return x == 114 end} end error('no ' .. n) end
assert(load(..., 's', 't', env))()
return function(x) return env.seal_lockable({x = x, y = 131, z = 160}, {building = 'Door'}) end""", body)
    got = ask(114)
    assert got[0] is False and got[3] == "skip", got
    assert ask(115) is True


def told(state, known=None):
    from planner_core import Memory, PLANNER_CONFIG
    import planner_seal_doors as D
    s = {"map": {"elevation_offset": -129},
         "threats": {"seal_doors": {"list": [{"id": 1426, "x": 114, "y": 131, "z": 160, "why": "found open", "shut": False, "built": True}]}},
         "seal_walls": {"walls": 0, "rows": [{"door": 1426, "state": state, "known": known}]}}
    ctx = type("C", (), {"cfg": dict(PLANNER_CONFIG), "memory": Memory()})()
    notes: list = []
    D.not_shut(s, ctx, [], notes)
    return notes


@test("planner: no NEEDS YOU for a door that parts nothing; any other that will not stay locked is told as before")
def _():
    from planner_core import NEEDS_YOU
    n, = told("round", True)
    assert not n.startswith(NEEDS_YOU) and "parts nothing" in n, n
    n, = told("open")
    assert n.startswith(NEEDS_YOU), n


@test("planner: the trial switch reaches the game with seal_keep, once; as shipped the call is as it was")
def _():
    from test_110_beasts_seal import Ctx, ask, fort
    import planner_seal_proof as S
    sec = {"on": True, "sealed": True, "walls": 0, "built": 0, "kept": True, "rows": [{"door": 1426, "state": "round", "why": "x"}]}
    ctx = Ctx()
    a, = ask(S.keep_rule, fort(sec), ctx)[0]
    assert "round" not in a
    ctx.cfg = dict(ctx.cfg, seal_round_on=True)
    a, = ask(S.keep_rule, fort(sec), ctx)[0]
    assert a["round"] is True
    S.record(a, {"ok": True}, ctx.memory, 1)
    assert not ask(S.keep_rule, fort(dict(sec, round_on=True)), ctx)[0]


if __name__ == "__main__":
    raise SystemExit(finish())
