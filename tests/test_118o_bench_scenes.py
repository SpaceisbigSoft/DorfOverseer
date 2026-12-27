"""(0.118o, the bench read by Codex and Gemini after the night's mends) One test for each finding mended, the game's side.

    python tests/test_118o_bench_scenes.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
try:
    import lupa.lua53  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)
from test_110_gauntlet_lua import borrow  # noqa: E402
import test_111_brook_bench as BB  # noqa: E402
import test_112_power_bench as PB  # noqa: E402
import test_118_scenes2_brook as KB  # noqa: E402


@test("works_power: no shaft fits anywhere: the time is looked at all the same, and the refusal says it ran out")
def _():
    b = PB.bench()
    for x in range(10, 100):                         # a hall over everything: no rock up to the ground
        for y in range(10, 90):
            b.g.set(x, y, 93, shape="FLOOR")
    b.b.SECONDS = 0
    r = b.stage(True, kind="pump", high=1, power=True)
    assert r.rejected and "the time ran out" in r.error, dict(r)


@test("works_irrigation: the second and the third net look east of the fort as well as west of it")
def _():
    b = BB.Bench()
    b.W.citizens = b.g.rows([{"x": 60, "y": 50, "z": 90}])
    read = b.g.lua.execute("""local env = ...; local old, R = env.T, {}
        env.T = function(x, y, z) local t = old(x, y, z); if z == 88 then R[#R + 1] = {x = x + 1, y = y + 1}; t = {shape = 'WALL', material = 'STONE', aquifer = true} end return t end
        return R""", b.g.env)
    assert b.stage(True, kind="irrigation").rejected
    aside = {(c.x - 60, c.y - 50) for c in read.values() if (c.x - 60) % 3}
    east, west = (sum(1 for x, y in aside if s * x >= 9 and abs(y) <= 6) for s in (1, -1))
    assert west and east >= west / 2, (east, west)


@test("works_step, works_power: a search whose time runs out goes on at the next asking where it broke off; a place found is found again")
def _():
    b = BB.Bench()
    b.W.citizens = b.g.rows([{"x": 60, "y": 50, "z": 90}])
    clock = b.g.lua.execute("""local b, env = ...; local t, n, R = 0, 0, {}
        b.os = {clock = function() t = t + 0.02 return t end}       -- (400 places an asking)
        local old = env.T
        env.T = function(x, y, z) local t = old(x, y, z); if z <= 90 and z ~= 90 then t = {shape = 'WALL', material = 'STONE', aquifer = true} end
            if z == 88 then R[#R + 1] = (x + 1 - 60) % 3 end return t end
        return {read = function() local s = {}; for _, v in ipairs(R) do s[v] = true end; R = {} return (s[0] and '0' or '') .. (s[1] and '1' or '') .. (s[2] and '2' or '') end}""", b.b, b.g.env)
    nets = []
    for _i in range(4):
        r = b.stage(True, kind="irrigation")
        assert r.rejected, dict(r)
        nets.append(clock.read())
    assert "2" in "".join(nets[:3]) and "1" in "".join(nets[:3]), (nets, r.error)


@test("works_forge: the pool that could not be told to the hazards ends the staging with the reason")
def _():
    b = BB.Bench()
    b.W.magma_world()
    old = b.b.reqscript
    boom = b.g.lua.eval("{known_magma = function() error('no such state') end}")
    b.b.reqscript = lambda n: boom if n == "ai-hazards" else old(n)
    r = b.stage(kind="magma", forge=b.g.t(shops=b.g.lua.table_from(["MagmaForge"]), place="source"))
    assert not r.ok and "no such state" in (r.error or ""), dict(r)


@test("cistern_brook: a level that takes longer than one asking is gone on with, not begun anew")
def _():
    f = KB.Fort()
    try:
        e, G = f.X.e, f.X.G
        G.folk = lambda: KB.BL.eval("{{x = 60, y = 60, z = 80}}")
        G.tile = lambda x, y, z: KB.T({"shape": "WALL" if x >= 96 else "FLOOR", "material": "STONE"})
        e.os = KB.BL.eval("(function() local t = 0; return {clock = function() t = t + 0.01 return t end} end)()")
        said = []
        for _i in range(8):                          # (400 places an asking, 2,100 on the level)
            r = f.X.stage(True)
            if r.ok:
                break
            said.append(r.error)
        assert r.ok and r.spot.x >= 97 and said and "the time ran out" in said[0], (dict(r), len(said))
    finally:
        f.end()


def thrower(fed):
    T = borrow("test_118o_thrower_chain")
    W = T["world"]("function(it) return GO and it.id == GO end")
    W.man()
    W.S.GAME.fed = lambda _id: W.L.globals().FED
    assert W.S.stage(W.L.table_from({}), False, W.T).ok
    W.play(0.05)
    a, b = W.stack(25), W.stack(25)
    W.L.globals().FED = a.id
    fed(W, a, b)
    return W.run.scene


def on_job(W, it):
    W.b.jobs[1]["items"] = W.L.table_from([W.L.table_from({"item": it})])
    W.play(0.05)


@test("thrower: the reserve's own stack is known as it even though the reserve went on to the next one while it was carried")
def _():
    def went_on(W, a, b):
        on_job(W, a)
        W.L.globals().FED = b.id
        W.play(0.2)
        W.L.globals().GO = a.id
        W.play(0.05)
    s = thrower(went_on)
    assert s.loaded_at and s.took_fed is True, dict(s.items())


@test("thrower: a stack kept for it once and let go again is no work of the reserve's when it is loaded later")
def _():
    def let_go(W, a, _b):
        W.play(0.1)
        W.L.globals().FED = None
        W.play(0.5)
        W.L.globals().GO = a.id
        W.play(0.05)
    s = thrower(let_go)
    assert s.loaded_at and not s.took_fed, dict(s.items())


if __name__ == "__main__":
    finish()
