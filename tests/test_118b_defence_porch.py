"""(0.118, second round, defence) What went wrong between the lanes: the gates count the tunnel before a gate moved in behind its
opening as outside, the squads' gathering place and the call home took it for inside; and beast-folk at a dead dog held the alarm.

    python3 tests/test_118b_defence_porch.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import test_111_muster_fight as F  # noqa: E402
import test_113_armies_together as A3  # noqa: E402
import test_118_care_folk as CF  # noqa: E402

# the gate stands at x 10 of the hall x 0..20: x 0..9 lies before it, on the map of the inside
PORCH = """
local G = MODS['ai-gates']
local e, p = G.GATES.entrances[1], {}
for x = 0, 9 do for y = 0, 8 do p[G.key(x, y, 5)] = true end end
e.porch = p
"""
DOOR = PORCH + "MODS['ai-muster-call'].df.building.find = function(id) return id == 50 and {x1 = 10, x2 = 10, y1 = 0, y2 = 8, z = 5} end\n"
NONE_NEAR = "MODS['ai-past-beast'].instead = function() return nil end\n"


@test("lua: the gathering place lies behind the gate, not in the tunnel before it: there they held the gate open, or were shut out")
def _():
    _L, C, _g = F.world(DOOR)
    p = C.posts()["1"]
    assert p.x >= 14 and p.steps >= 4, dict(p)


@test("lua: called in, he keeps his order through the tunnel till he is past the gate, the enemy at the opening behind him")
def _():
    L, C, g = F.world(F.FOE + DOOR + "man(7, 1, -10, 4) kill(7)")
    C.set(True)
    p = C.posts()["1"]
    assert g.own(7, 1) == (1, p.x, p.y), g.own(7, 1)
    g.UNITS[1].x = 5
    L.execute("FOES[1].pos.x = -1")
    g.beat(300)
    assert g.own(7, 1) == (1, p.x, p.y), "in the tunnel: not in yet, or he turns round at the enemy alone"
    assert C.where().squads["7"].out == 1
    g.UNITS[1].x = 14
    g.beat(300)
    assert g.own(7, 1)[0] == 0 and C.report().came_in == 1


@test("lua: the last enemy in the tunnel before the gate is outside still: the call goes on")
def _():
    _L, C, _g = F.world("FOES = {{id = 900, pos = {x = 5, y = 4, z = 5}, invader = true}}\n" + DOOR + "man(7, 1, -30, 4)")
    assert C.set(True).on is True and C.report().on is True


@test("lua: two shut out on a kill order, one enemy within 12 tiles of him they come to: he fights, as one alone does")
def _():
    L, C, _g = F.world(NONE_NEAR)
    G = L.eval("MODS['ai-gates']")
    L.execute("SHUT = true")
    him = L.eval("{x = -10, y = 4, z = 5, kind = 'kill'}")
    mates = L.eval("{{x = -18, y = 4, z = 5}}")

    def goes(x):
        t = C.target(G, him, 2, L.eval("{{x = %d, y = 4, z = 5}}" % x), mates, True)
        return t[0] if isinstance(t, tuple) else t
    assert goes(-60).x == -10 and goes(-20) is None


@test("lua: the party at the gate: an enemy in the tunnel before it is not inside the fort")
def _():
    def why(more):
        L, A, _g = A3.world(A3.MEN + A3.GOBLINS + "send(1) send(2) GOBS[900].x = 5 " + more)
        A.set(L.table(1, 2), L.table(x=60, y=4, z=5))
        return A.report().parties[1].why
    assert why("") == "an enemy is inside"                      # (no tunnel: he is)
    assert why(PORCH) != "an enemy is inside"


@test("lua: told to stand a moment ago, an enemy comes within 12 tiles: he fights at the next look; stands again at twice that, not at 13")
def _():
    L, C, g = F.world(F.FOE + NONE_NEAR + "SHUT = true man(7, 1, -10, 4) kill(7)")
    C.set(True)
    assert g.own(7, 1)[0] == 1
    for x, n in ((-20, 0), (-24, 0), (-40, 1)):
        L.execute(f"FOES[1].pos.x = {x}")
        g.beat()
        assert g.own(7, 1)[0] == n, (x, g.own(7, 1))


@test("lua: the caverns' seal: a door whose lever was pulled and that stands open is no door that holds")
def _():
    import test_118_weres_outside as WO
    w = WO.S.World()
    w.seal([], pulled=w.lua.table_from({"1267": 118}))
    w.G.blds[1267].door_flags.closed = False
    assert w.F.act_keep(w.lua.table_from({"on": True})).holds is False
    w.G.blds[1267].door_flags.closed = True
    assert w.F.act_keep(w.lua.table_from({"on": True})).holds is True


@test("one squad has its spears: Militarism 55 chooses maces for the second, not the first one's kind again")
def _():
    import planner_squad_arms as SA
    from planner import Memory
    m = Memory()
    SA.gear_mem(m)["kind_begun"] = "spear"
    SA.book_kind({"type": "set_uniform_weapon", "squad_id": 1, "kind": "spear"}, {"ok": True}, m, 0)
    s = {"army": {"squads": [{"id": 2, "arms": {}}]}}
    got = SA.choose(s, {}, [{"id": 2, "members": 10}], {1: "spear"}, "axe", 55, SA.gear_mem(m).get("kind_begun"))
    assert got and got[1] == "mace", got


@test("lua: a citizen turned beast who waits in the tunnel before the shut gate keeps it shut, as one on the open ground does")
def _():
    src = (ROOT / "lua" / "ai-gates-save.lua").read_text(encoding="utf-8")
    body = src[src.index("local function odd_outside()"):src.index("local function dangers_read()")]
    need_lua()
    from lupa import lua53
    odd = lua53.LuaRuntime().execute("""local body = ...
        local u = {id = 1, pos = {x = 5, y = 4, z = 5}, race = 1, enemy = {normal_race = 2}}
        local env = setmetatable({key = function(x) return x end, reqscript = function() return {kept_ids = function() return {} end} end,
            GATES = {inside = {[5] = true, [15] = true}, entrances = {{porch = {[5] = true}}}},
            dfhack = {units = {getCitizens = function() return {u} end, isCrazed = function() return false end}}}, {__index = _G})
        env.ours = function() return env.dfhack.units.getCitizens(true) end   -- the hub's (ai-gates.lua) fallback
        local f = assert(load(body .. ' return odd_outside', 'o', 't', env))()
        return function(x) u.pos.x = x return f() end""", body)
    assert odd(5) is True and odd(15) is False and odd(-3) is True


@test("lua: beast-folk beside a dog that is dead are at no grips: no alarm, and an alarm's day does not begin anew")
def _():
    g = CF.Game()
    g.man(1, 160)
    dog = g.W.unit(g.L.table_from({"id": 5, "x": 100, "y": 100, "z": 170, "isTame": True, "isFortControlled": True}))
    c = [g.coyote(10 + i) for i in range(3)]
    g.W.fight(c[0], dog)
    g.W.run(1200)
    assert g.W.K.hostile(c[2])
    dog.isDead = True
    g.W.run(3600)
    assert not g.W.K.hostile(c[2]) and not g.rows()


if __name__ == "__main__":
    need_lua()
    finish()
