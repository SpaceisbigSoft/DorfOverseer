"""(0.111 mend) What went wrong between the fight's branches, from the outside review of 25 Dec.

    python tests/test_111_mend_fight.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

harness.finish = lambda *a: None                    # (these files end in a bare finish(): only their helpers here)
import test_1093_fight_record as R  # noqa: E402
import test_110_army_odds as O  # noqa: E402
import test_111_crafts_cartline as CL  # noqa: E402
import test_111_lurkers_vampire as V  # noqa: E402
import test_111_muster_fight as MF  # noqa: E402
import test_military as TM  # noqa: E402
harness.finish = finish
import planner_killzone as KZ  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal  # noqa: E402

CFG = dict(PLANNER_CONFIG)


@test("3 lua: a squad set to carry no water (sq.supplies, as DF has it) gets no flask")
def _():
    need_lua()
    lua, _n, env, eq, sq7, sq8 = TM.army()
    lua.execute("""local env, eq, sq8, src = ...
        local function vec(t) return setmetatable(t, getmetatable(eq.items_assigned.WEAPON)) end
        local list = {}
        for i = 1, 8 do list[i - 1] = {id = 90 + i, flags = {}} end
        env.df.global.world.items.other.FLASK = vec(list)
        eq.items_unassigned.FLASK, eq.items_assigned.FLASK = vec({[0] = 91, 92, 93, 94, 95, 96, 97, 98}), vec({})
        local old = env.dfhack.items.getPosition
        env.dfhack.items.getPosition = function(it) if it.id > 90 and it.id < 99 then return 1, 0, 0 end return old(it) end
        local raw = {supplies = {carry_water = 0, carry_food = 2}}
        setmetatable(sq8, {__index = function(_, k) if k == 'carry_water' then error('no field carry_water') end return raw[k] end})
        local soldiers = setmetatable({}, {__index = env})
        soldiers.reqscript = env.reqscript
        assert(load(src, 'ai-soldiers', 't', soldiers))()
        local req = env.reqscript
        env.reqscript = function(n) if n == 'ai-soldiers' then return soldiers end return req(n) end""",
                env, eq, sq8, (ROOT / "lua" / "ai-soldiers.lua").read_text(encoding="utf-8"))
    r = env.assign_flasks(False, 10)
    assert r.ok and sq7.positions[0].equipment.flask != -1, dict(r)
    assert sq8.positions[0].equipment.flask == -1, "set to carry none"


@test("4: a fight lost inside the fort, the squads never out: a lesson; the same with the enemies outside: none")
def _():
    def lost(within):
        m, ids = Memory(), list(range(1, 6))
        where = {"muster": {"where": {str(q): {"n": 10, "out": 0} for q in O.SQUADS}},
                 "entrances": {"intruders_inside": ids if within else []}}
        s = dict(O.fort(1000, 5, O.even()), **where)
        R.cycle(m, s, [(q, ids) for q in O.SQUADS], cfg=CFG)
        ev = [R.death(900 + i, killer=5, hostile=False, killer_kind=None) for i in range(12)]
        e = R.cycle(m, dict(O.fort(1300, 5, O.even(), out=O.SQUADS), **where), events=ev, cfg=CFG)
        e += R.cycle(m, dict(O.fort(1400 + O.DAY, 5, O.even()), **where), cfg=CFG)
        e += R.cycle(m, dict(O.fort(1500 + 3 * O.DAY, 5, O.even()), **where), cfg=CFG)
        return e[0]
    e = lost(True)
    assert "never_out" not in e and "judged" in e and "learned" in e, e
    assert lost(False).get("never_out") is True


TWO_GATES = r"""
local G = MODS['ai-gates'].GATES
for x = 0, 20 do for y = 20, 28 do if x > 0 or y == 24 then G.inside[x .. ',' .. y .. ',5'] = true end end end
table.insert(G.entrances, {id = 2, kind = 'surface', x = 0, y = 24, z = 5, inside = {['0,24,5'] = true}, outs = {['-1,24,5'] = true}, equipment = {}})
G.closed, G.opening = {[1] = true}, {}
"""


@test("5 lua: one outside goes to the open gate, not to the nearer one that is shut; with none open, as before")
def _():
    lua, C, g = MF.world(MF.FOE + "man(7, 1, -10, 4)" + TWO_GATES)
    C.set(True)
    assert g.own(7, 1)[0] == 1 and g.own(7, 1)[2] >= 20, g.own(7, 1)
    lua, C, g = MF.world(MF.FOE + "man(7, 1, -10, 4)" + TWO_GATES + "G = MODS['ai-gates'].GATES G.closed[2] = true")
    C.set(True)
    assert g.own(7, 1)[2] <= 8, g.own(7, 1)
    lua, C, g = MF.world(MF.FOE + "man(7, 1, -10, 4)" + TWO_GATES + "MODS['ai-gates'].GATES.opening[1] = true")
    C.set(True)
    assert g.own(7, 1)[2] <= 8, "being opened"


@test("6: no way to the map's edge: the step counts as tried, and a day later he is taken back; a dry run writes nothing")
def _():
    lua, W, step = V.world()
    W.L.sent(W.u)
    W.u.citizen = False
    assert step(step="walk")["ok"]
    W.no_edge = True
    row = lambda: dict(W.L.leaving(lambda u: "Inod")[1].items())  # noqa: E731
    W.L.step(lua.table_from({"unit_id": 9, "step": "edge"}), True)
    assert row()["step"] == "walk"
    assert step(step="edge")["rejected"] is True and W.u.pos.x == 50
    W.tick = W.tick + 1300
    acts, notes = V.steps(row())
    assert [a["step"] for a in acts] == ["take_back"] and "no way to the map's edge" in notes[0], (acts, notes)


@test("7 lua: the call finds a sortie under way: nobody is called off it; a lone one of a squad just sent still comes in")
def _():
    _l, C, g = MF.world(MF.FOE + "man(7, 1, -10, 4) man(7, 2, -30, 4) man(7, 3, -45, 4) man(7, 4, 9, 4) kill(7) man(8, 5, -12, 6)")
    C.set(True)
    assert [g.own(7, i)[0] for i in (1, 2, 3)] == [0, 0, 0] and g.own(8, 5)[0] == 1
    _l, C, g = MF.world(MF.FOE + "man(7, 1, -10, 4) for i = 2, 5 do man(7, i, 9, 4) end kill(7)")
    C.set(True)
    assert g.own(7, 1)[0] == 1


@test("9: a track stop still being built is no failed step")
def _():
    lua, w = CL.world()
    for _i in range(3):
        CL.step(lua, w)
        w.work()
    r = CL.step(lua, w)
    assert r.rejected and "not built yet" in r.error, dict(r)
    m = Memory()
    m.ext = {"cartline": {"fails": 1}}
    CL.C.record({"type": "cart_step"}, dict(r.items()), m, 5000)
    assert m.ext["cartline"] == {"fails": 1, "t": 5000}
    CL.C.record({"type": "cart_step"}, {"ok": False}, m, 6000)
    assert m.ext["cartline"] == {"fails": 2, "t": 6000}


@test("10: mechanisms asked for in this cycle already: the kill zone doesn't ask again")
def _():
    kz = {"entrances": [{"id": 1, "x": 50, "y": 50, "z": 100, "drawbridge": {"id": 5, "x": 50, "y": 50, "z": 100, "built": True, "linked": False}}]}
    s = {"date": {"year": 250, "tick": 1000}, "orders": [],
         "entrances": {"free_levers": [{"id": 9, "x": 90, "y": 50, "z": 100}], "free_mechanisms": 1}}
    out = [Proposal("mechanisms", {"type": "work_order", "recipe": "mechanisms", "amount": 1}, "the gate's", 5)]
    KZ._link_rule(s, kz, out, Memory(), CFG)
    assert len(out) == 1
    out = []
    KZ._link_rule(s, kz, out, Memory(), CFG)
    assert len(out) == 1


PATHS = r"""
local src = ...
local env = setmetatable({}, {__index = _G})
env.reqscript = function() return {} end
env.dfhack = {}
local at = src:find('function crossing', 1, true)
local stop = src:find('\nend\n', at, true)
assert(load('CROSS_STEPS = 14\n' .. src:sub(at, stop + 4), 'crossing', 't', env))()
local function vec(t) return setmetatable({}, {__len = function() return #t end, __index = function(_, i) return t[i + 1] end}) end
return function(first, n)          -- he walks east from `first`, n steps; the bridge at x 100
    local x, y, z = {}, {}, {}
    for i = 1, n do x[i], y[i], z[i] = first + i - 1, 5, 5 end
    return env.crossing({{path = {path = {x = vec(x), y = vec(y), z = vec(z)}}}}, {x1 = 100, x2 = 101, y1 = 5, y2 = 5, z = 5}, function() return true end)
end
"""


@test("1, 2 lua: DF's path has the next step first (DFHack's siege-engine and RemoteFortressReader read it so): kept as it is")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    cross = LuaRuntime(unpack_returned_tuples=True).execute(PATHS, (ROOT / "lua" / "ai-defence-works.lua").read_text(encoding="utf-8"))
    assert cross(95, 60) is True, "5 steps before the bridge, 50 to go behind it"
    assert cross(50, 52) is False, "50 steps before it"


finish()
