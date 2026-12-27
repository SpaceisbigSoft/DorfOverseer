"""(0.118, the siege part read whole by Codex and Gemini) One test for each finding mended.

    python tests/test_118_siege_round2.py
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402
from lua_modules_util import hub_src  # noqa: E402


def borrow(name: str) -> NS:
    """Another test file's helpers without its tests."""
    f = ROOT / f"tests/{name}.py"
    tree = ast.parse(f.read_text(encoding="utf-8"))
    tree.body = [n for n in tree.body if not (isinstance(n, ast.FunctionDef) and n.name == "_")]
    space = {"__name__": name, "__file__": str(f)}
    exec(compile(tree, str(f), "exec"), space)  # noqa: S102
    return NS(**space)


F, M, H, A, S = (borrow(n) for n in ("test_111_muster_fight", "test_113_armies_together", "test_113_hole_mend", "test_106_arrivals", "test_siege"))


@test("call: one of two called to the same place comes in: his comrade's order stays; one whose order is gone is called again")
def _():
    L, C, g = F.world(F.FOE + "man(7, 1, -10, 4) man(7, 2, -20, 4)")
    C.set(True)
    assert g.own(7, 1)[0] == 1 and g.own(7, 2)[0] == 1 and g.own(7, 1)[1] == g.own(7, 2)[1]
    g.UNITS[1].x = 5
    g.beat()
    assert g.own(7, 1)[0] == 0 and g.own(7, 2)[0] == 1, "the comrade's went with his"
    L.execute("SQ[7].positions[2].orders:erase(0)")
    g.beat()
    assert g.own(7, 2)[0] == 1


@test("call: shut out with a kill order, he waits for the one who comes to him; one across a river is no company")
def _():
    L, C, g = F.world(F.FOE + "SHUT = true man(7, 1, -30, 4) man(8, 2, -10, 4)")
    C.set(True)
    L.execute("kill(8)")
    g.beat(300)
    assert g.own(8, 2) == (1, -10, 4), g.own(8, 2)
    foes = L.eval("{{x = -60, y = 4, z = 5}}")
    him, far = L.eval("{x = -30, y = 4, z = 5, kind = 'none'}"), L.eval("{{x = 5, y = 4, z = 5}}")
    G = L.eval("MODS['ai-gates']")
    t = C.target(G, him, 2, foes, far)
    assert t and (t[0] if isinstance(t, tuple) else t).x == -40, "to open ground: nobody with him"


@test("arrivals: the goblin a raid was written down by dies in the first beat: the next one has it, the gates are armed")
def _():
    L, W, unit = A.world(1000)
    W.arm()
    unit(id=1, citizen=True, x=70, y=149, z=170, busy=True)
    W.run(1100)
    L.execute("""local W = ... W.env.dfhack.units.isInvader = function(u) return u.raider == true end""", W)
    src = L.eval("function(W, n) return W.F[n] end")
    assert src(W, "look")
    # the episode by hand, as invaders_step writes it: told, the arming a beat away
    first = unit(id=20, raider=True, isDanger=True, isDead=True, x=30, y=149, z=170, name="goblin")
    other = unit(id=21, raider=True, isDanger=True, x=31, y=149, z=170, name="goblin")
    del first, other
    text = (ROOT / "lua" / "ai-feat-arrivals.lua").read_text(encoding="utf-8")
    body = text[text.index("local function next_of"):text.index("local function follow")]
    pick = L.execute("""local body, W = ...
        local e = setmetatable({df = W.env.df, invader = function(u) return u.raider == true end, is = function(n, u) return u[n] == true end}, {__index = _G})
        return assert(load(body .. ' return next_of', 'n', 't', e))()""", body, W)
    ep = L.eval("{id = 20, ids = {20, 21}}")
    assert pick(ep).id == 21
    W.units[len(W.units)].flags1.caged = True
    assert pick(ep) is None


@test("arrivals: no gate is shut on a far beast behind a squad that fights outside; for the others as before")
def _():
    L, W, _unit = A.world(1000)
    m = W.F.may_shut
    row = lambda **o: L.table_from([L.table_from(o)])  # noqa: E731
    assert m(row(d=8), 30, 0) is True and m(row(d=8, fights=True), 30, 0) is False
    assert m(row(d=8, fights=False), 108, 0) is False


@test("survey: a wall whose dug tile would touch outside floor slantwise is no post; the same wall away from it is")
def _():
    need_lua()
    lua, env, w = S.world()
    w.thick()
    rows = S.py(env.survey(w.G.GATES.entrances[1], w.inside, env.tile, lua.table())[1])
    before = {(c["x"], c["y"]) for c in rows["dig"]}
    assert (18, 9) in before, before
    w.set(17, 8, S.T(lua, {"shape": "FLOOR", "material": "STONE", "walk": True, "outside": True}))
    rows = S.py(env.survey(w.G.GATES.entrances[1], w.inside, env.tile, lua.table())[1])
    after = {(c["x"], c["y"]) for c in rows["dig"]}
    assert (18, 9) not in after and (16, 9) not in after and (24, 9) in after, after


@test("hole: the other way out goes while the last wall is ordered: that wall comes off, by the watch and by the brain's asking")
def _():
    w = H.hole()
    assert w.act("defence_mend", fast=True)["ok"]
    H.look(w, 2)
    assert len(list(w.W.orders.values())) == 1
    w.lua.execute("W.BR.GAME.way_out = function() return nil end")
    H.look(w, 8)
    assert len(list(w.W.orders.values())) == 0 and not w.report()["breach"].get("open")
    w = H.hole()
    w.act("defence_mend", fast=True)
    w.lua.execute("W.BR.GAME.way_out = function() return nil end")
    assert w.act("defence_mend", fast=True).get("given_up")
    assert len(list(w.W.orders.values())) == 0


@test("hole: a second one cut in the same siege is written down too, and has its turn when the first is walled")
def _():
    w = H.World()
    H.look(w)
    H.shut(w)
    w.W.foe(5, 30, 100)
    H.look(w, 2)
    w.W.set(20, 30, 44, 44, 100, "FLOOR")
    w.W.changed()
    H.look(w)
    b = w.report()["breach"]
    assert b["open"]["y"] == 44 and "more" not in b["open"], b
    w.lua.globals().W = w.W
    w.lua.execute("""W.BR.GAME.cuts = function() return {{x = 20, y = 56, z = 100}} end
                     W.BR.GAME.solid = function(p) return W.raw(p.x, p.y, p.z).shape == 'WALL' end""")
    H.look(w)
    w.W.set(20, 30, 56, 56, 100, "FLOOR")
    w.W.changed()
    H.look(w, 15)
    assert w.report()["breach"]["open"]["more"] == 1, w.report()["breach"]
    w.W.foe()
    H.look(w, 2)
    assert w.act("defence_mend")["ok"]
    w.W.work()
    H.look(w, 1)
    w.act("defence_mend")
    b = w.report()["breach"]
    assert b["open"] and b["open"]["y"] == 56, b


@test("march: one sent back bleeding is not let out again after three days, the kill order still standing")
def _():
    near = "for i = 0, 3 do man(1, 10 + i, 3 + i, 4) end gob(900, -30, 4) send(1)\n"
    L, C, g = M.world(near)
    C.set(L.table(1), L.table(x=6, y=4, z=5))
    g.play(120, None, False)
    L.execute("UNITS[10].bleeds = true")
    g.play(60, None, False)
    assert C.report().hurt == 1 and g.own(1, 10)[0] == 1
    L.execute("NOW = NOW + 3 * 1200 + 100")
    g.play(60, None, False)
    assert g.own(1, 10)[0] == 1, "his order went at three days"


@test("gathered: seven recruits at the spot and three fighters on their way is not together; an older bridge as before")
def _():
    import planner_muster as PM
    from planner_core import PLANNER_CONFIG
    at = {"x": 1, "y": 2, "z": 3}
    q = [{"id": 7, "stationed": dict(at)}]
    row = {"n": 10, "near": 7, "ready": 3}
    there = lambda **k: PM._there({"muster": {"squads": {"7": dict(row, **k)}}}, q, PLANNER_CONFIG, at)  # noqa: E731
    assert there() is True and there(ready_near=0) is False and there(near=10, ready_near=3) is True
    assert there(ready=0, ready_near=0) is True, "all still at their gear: by heads"


@test("they cut here: forgotten a day after the last reading, not kept for ever while the section can't be read")
def _():
    import planner_siegecraft as C
    c = borrow("test_112_siege_craft")
    ctx, s = c.Ctx(), c.dug()
    c.cycle(s, ctx)
    assert C.dig_at(ctx.memory, ctx.cfg)
    for t, there in ((1000 + 600, True), (1000 + 1300, False)):
        s = c.dug(t=t)
        s["defence"] = {"error": "x"}
        C.note(s, ctx.memory, ctx.cfg)
        assert bool(C.dig_at(ctx.memory, ctx.cfg)) is there, t


@test("a ballista of ours is kept loaded as the bolt thrower is")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    T = borrow("test_114_thrower_guard")
    L = LuaRuntime(unpack_returned_tuples=True)
    env, W = L.execute(T.ENGINES, hub_src("ai-siege.lua"))
    env.df.siegeengine_type["Ballista"] = 1
    W.B[5].type = 1
    assert env.engines_use(True, False) == 1 and W.B[5].action == 1


if __name__ == "__main__":
    finish()
