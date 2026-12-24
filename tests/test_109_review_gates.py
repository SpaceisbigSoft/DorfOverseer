"""(0.109, round 2 review) The call to the gate, the shelter's patch and the brief opening together.

    python tests/test_109_review_gates.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

harness.finish = lambda *a: None
import test_109_shutout_replay as TR  # noqa: E402
import test_109_x2_shutout as TX  # noqa: E402
import test_k52_dry_shelter as TK  # noqa: E402
harness.finish = finish

TG, TB, t = TX.TG, TR.TB, TX.t
LUA = TG.LUA
FAR = t({"great": 58, "great_needs": 60})


def called():
    """One called to the gate, the fort's own shelter drawn at 100-104,100,170."""
    E, G, F, C = TX.shut_out(308)
    LUA.execute("""local E = ...
        for x = 100, 104 do SHELTER[x .. ',100,170'] = true; E.G.groups[x .. ',100,170'] = 1702
          E.GATES.inside[E.key(x, 100, 170)] = true end""", E)
    return E, G, F, C, E.GATES.entrances[1]


def fort():
    return [p for p in TX.shelter() if p[2] == 170 and p[1] == 100]


def at_gate():
    return [p for p in TX.shelter() if p[2] == 171 and abs(p[0] - 108) <= 7 and p[1] != 149]


def ncalls(C):
    return len(list(C.CALLS.keys()))


@test("the call over with the gate open (one walk group in and out): the gate's ground leaves the shelter, the fort stays in it")
def _():
    E, G, F, C, e = called()
    assert ncalls(C) == 1 and at_gate() and len(fort()) == 5
    LUA.execute("local E = ...; E.dfhack.maps.getWalkableGroup = function() return 5151 end", E)
    C.sweep(t({}))
    assert ncalls(C) == 0 and len(fort()) == 5 and at_gate() == [], (fort(), at_gate()[:4])


@test("the alarm over before the call is: the gate's ground is out of the shelter, which the next alarm may use as it is")
def _():
    E, G, F, C, e = called()
    LUA.execute("local E = ...; E.df.global.plotinfo.alerts.civ_alert_idx = 0", E)
    C.sweep(t({}))
    assert len(fort()) == 5 and at_gate() == [], at_gate()[:4]


@test("one shut out reads in the fort's own walk group (the gate still on its way shut): no call, the shelter untouched")
def _():
    E, G, F, C, e = called()
    C.sweep(t({}))
    LUA.execute("""local E = ...
        for x = 100, 104 do E.G.groups[x .. ',100,170'] = 5151 end
        local old = E.stranded_citizens
        E.stranded_citizens = function() local r = old() r.interior = {group = 5151} return r end""", E)
    before = TX.shelter()
    C.step(E, e, t({"nobody_at_gate": True}))
    assert ncalls(C) == 0 and TX.shelter() == before and len(fort()) == 5


@test("the call goes to those of another walk group: the first ones' patch at the gate is taken out")
def _():
    E, G, F, C, e = called()
    LUA.execute("""local E = ...
        E.dfhack.maps.getWalkableGroup = function(p) return p.z == 170 and 1702 or p.x < 105 and 9000 or 5151 end
        E.stranded_citizens = function() return {list = {{id = 2, x = 90, y = 149, z = 171, group = 9000, by_ai = true,
                                                          entrance = {id = 1}}}} end""", E)
    C.step(E, e, t({"nobody_at_gate": True}))
    got = at_gate()
    assert ncalls(C) == 1 and got and all(x < 105 for x, _y, _z in got), got[-4:]


@test("DF numbers its walk groups anew: the called one still has the gate's ground")
def _():
    E, G, F, C, e = called()
    LUA.execute("local E = ...; E.dfhack.maps.getWalkableGroup = function(p) return p.z == 170 and 1702 or 6000 end", E)
    assert C.patch(t({"id": 4}), 1, 6000) and not C.patch(t({"id": 4}), 1, 5151)


@test("between the two distances (70% of the one asked) the call stands however long it lasts")
def _():
    E, G, F, C, e = called()
    for _i in range(16):
        G.t += 50                                 # (time alone: the waiter's own looks aside)
        E.df["global"].cur_year_tick = G.t
        C.step(E, e, t({"great": 42, "great_needs": 60}))
    assert C.has(1)


@test("one five levels up the slope is called; a beast five levels up, nearer the gate than she is, keeps her where she is")
def _():
    for pz, bx, bz, want in ((176, 308, 171, 1), (171, 128, 176, 0)):
        E, G, F, C, e = called()
        C.sweep(t({}))
        F.ST.wait = t({})
        LUA.execute("""local E = ...
            E.dfhack.maps.getWalkableGroup = function(p) return p.z == 170 and 1702 or 5151 end""", E)
        G.citizens[1].pos.z = pz
        G.units[1].pos.x, G.units[1].pos.z = bx, bz
        C.step(E, e, FAR)
        assert ncalls(C) == want, (pz, bx, bz)


@test("every tile one is called to before a 3x3 bridge counts as at the gate")
def _():
    E, G, F, env = TR.stage()
    g, b = E.GATES.entrances[1].outer[1], G.blds[88]
    for o in (g, b):
        o.x1, o.x2, o.y1, o.y2 = 112, 114, 148, 150
    rows = [(r.x, r.y) for r in env.ground(E, E.GATES.entrances[1], 5151).values()]
    assert rows
    for x, y in rows:
        G.citizens[1].pos = TR.t({"x": x, "y": y, "z": 171})
        assert list(F.waiting_at(E, E.GATES.entrances[1]).values()) == [1], (x, y)


@test("open for one kept off by the bridge alone, a flier that had a way all along is judged by its own distance: shut under 120")
def _():
    E, G, F, env = TR.stage()
    G.citizens[1].pos = TR.t({"x": 115, "y": 149, "z": 171})
    G.units[1].pos = TR.t({"x": 182, "y": 149, "z": 171})
    TB._g["beast"](G, 300, 149, flier=True, i=2)
    for i, x in ((901, 182), (902, 300)):
        F.ST.seen[i] = TR.t({"x": x, "y": 149, "z": 171, "t": G.t, "tpt": 6.3 if i == 901 else 5})
    assert E.open_entrance(1).ok
    G.advance(10)
    assert F.ST.pulse.phase == "open", F.ST.pulse.why
    G.units[2].pos.x = 215                                    # 100 off; asked of it: 180, shut under 120
    G.advance(12)
    assert F.ST.pulse.phase == "shut"


@test("an entrance with 70 tiles of inside line: a beast 40 off on the outside's ground has a way here, the gate stays shut")
def _():
    E, G, F = TG.rig()
    LUA.execute("""local E = ...
        local e = E.GATES.entrances[1]
        e.inside_list = {}
        for x = 1, 70 do e.inside_list[x] = E.key(x, 20, 170); E.G.groups[x .. ',20,170'] = 1702 end""", E)
    TG.beast(G, 148)
    r = E.open_entrance(1, True)
    assert not r.ok and "40 tiles from this entrance" in r.error, dict(r)


@test("the gate just opened for the one called: the shelter drawn again has no patch at the gate (she stood there, the gate open)")
def _():
    need_lua()
    for let, want in ((False, ["20,20,167"]), (True, [])):
        lua = TK.LuaRuntime(unpack_returned_tuples=True)
        env, got, df = lua.execute(TK.TS.SHELTER_FAKE, TK.TS.module_src("ai-society.lua"))
        lua.execute(r"""local env, let = ...
            SET = {}
            env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
            local blk = {map_pos = {x = 0, y = 0, z = 152}}
            env.dfhack.burrows.listBlocks = function(b) return {blk} end
            env.dfhack.burrows.isAssignedBlockTile = function(b, k, x, y) return x == 0 and y == 0 end
            env.dfhack.burrows.setAssignedTile = function(b, p, on) SET[p.x .. ',' .. p.y .. ',' .. p.z] = on end
            env.dfhack.maps = {isValidTilePos = function() return true end,
              getWalkableGroup = function(p) return p.z == 152 and 1 or p.z == 167 and 2 or 0 end}
            env.dfhack.units.getCitizens = function() return {{id = 8, pos = {x = 50, y = 50, z = 167}}} end
            local rq = env.reqscript
            env.reqscript = function(n)
              if n == 'ai-gates' then return {GATES = {let_in = let and {[8] = env.U.abs_tick() + 600} or {}}} end
              if n == 'ai-gate-call' then
                return {has = function(id) return id == 8 end, patch = function() SET['20,20,167'] = true return 1 end}
              end
              return rq(n)
            end
            env.U = env.U or {}
            local U = env.SOCIETY_PART_LOCALS.U
            U.abs_tick = function() return 1000 end
            env.U = U
            env.cover_cut_off({id = 1})""", env, let)
        got = sorted(lua.eval("SET").keys())
        assert got == want, (let, got[:5])


if __name__ == "__main__":
    finish()
