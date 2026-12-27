"""(0.112, 8.1) The works bench's new scenes: the pump stack and its power on the drawn map with machines, the forge's job
without fuel, the obsidian; and their judge (brain/scenario_works.py).

    python tests/test_112_power_bench.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402
for _p in (ROOT / "tests", ROOT / "brain"):
    sys.path.insert(0, str(_p))
try:
    import lupa.lua53  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)
sys.argv = sys.argv[:1]
import power_world as P  # noqa: E402
import scenario_bench  # noqa: E402,F401
import scenario_defs as SD  # noqa: E402
import scenario_works as SW  # noqa: E402
import test_111_brook_bench as BB  # noqa: E402

GAME = r"""
local b, W = ...
b.df.item_type.BLOCKS, b.df.item_type.PIPE_SECTION, b.df.item_type.TRAPCOMP, b.df.item_type.BAR = 6, 7, 8, 9
b.df.global.item_next_id = 100
W.items = setmetatable({}, {__index = function(t, k) local v = {}; rawset(t, k, v) return v end})
b.df.global.world = {items = {other = W.items}, raws = {itemdefs = {trapcomps = {{id = 'ITEM_TRAPCOMP_ENORMOUSCORKSCREW', subtype = 3}}}}}
b.dfhack.matinfo.decode = function(it) return {getToken = function() return it.mat end} end
W.forge = {jobs = {}, id = 77, type = 3}
b.df.job_type = {MakeCrafts = 1}
b.df.workshop_type = {[3] = 'MagmaForge'}
b.df.global.world.buildings = {other = {WORKSHOP_MAGMA_FORGE = {W.forge}, WORKSHOP_ANY = {W.forge}}}
b.df.global.world.manager_orders = {all = {}}
b.dfhack.job = {getWorker = function(j) return j.who end}
W.firsts = 0
local old = b.reqscript
b.reqscript = function(n)          -- (0.118e: the order goes the planner's way)
  if n == 'ai-bridge' then return {act_work_order = function(a)
    W.ordered, W.orders = a, (W.orders or 0) + 1
    b.df.global.world.manager_orders.all = {{id = 500 + W.orders, workshop_id = W.no_shop and -1 or 77, status = {validated = a.approve == true}}}
    return {ok = true, order_id = 500 + W.orders, at_magma = not W.no_shop and 77 or nil, magma_why = W.no_shop}
  end} end
  if n == 'ai-magma-orders' then return {pick = function() if W.no_shop then return nil, W.no_shop end return {id = 77}, 1 end,
    give = function(o) if W.no_shop then return {why = W.no_shop} end o.workshop_id = 77 return {shop = 77} end} end
  if n == 'ai-feat-donow' then return {want = function(c, l) W.firsts = W.firsts + #l end} end
  return old(n)
end
function W.item(kind, id, mat) local it = {id = id, mat = mat, flags = {forbid = false}}; table.insert(W.items[kind], it) return it end
"""


def bench(narrow=False):
    b = BB.Bench()
    P.with_machines(b.g)
    if narrow:                                     # (rock between the halls: a wide hall leaves the shaft no foot)
        for x in range(44, 71):
            for y in range(40, 61):
                if y not in (50, 44) and x not in (47, 57, 67):
                    b.g.set(x, y, 90, shape="WALL", material="STONE")
    b.g.lua.execute(GAME, b.b, b.W)
    return b


def play(b, kind, days, stop, also=()):
    for _ in range(days):
        for k in (kind, *also):
            if b.g.wk(k) is not None:
                b.g.step(k)
        b.W.work()
        for _ in range(12):
            b.W.advance(100)
        f = b.b.facts()
        if stop(f):
            break
    return b.b.facts()


def said(name, b, start, final=True):
    return SW.judged(BB.Tr(BB.plain(b.b.facts()), start, b.W.tick), SD.SCENARIOS[name]["rule"], final)


@test("bench: a pool under the fort, found under its own floor; the stack built and worked to 4/7: passed")
def _():
    b = bench()
    start = b.W.tick
    r = b.stage(kind="pump", high=1)
    assert r.ok and r.pool == 25, dict(r)
    f = play(b, "pump", 60, lambda f: f.stage == "done")
    out, why = said("works_pump", b, start)
    assert out == "pass", (why, BB.plain(f))
    assert not b.g.wet(90, BB.B.HALL)


@test("bench: the stack and then its power, a windmill where no river runs: running, power over need: passed; no wind: a fail that says so")
def _():
    for wind in (40, 0):
        b = bench(narrow=True)
        start = b.W.tick
        b.W.wind = wind
        r = b.stage(kind="pump", high=1, power=True)
        assert r.ok, dict(r)
        f = play(b, "pump", 90, lambda f: f.power and f.power.stage in ("running", "held") and b.W.tick - (f.power.running or b.W.tick) > 2400
                 and (wind or f.power.stage == "held"), also=("power",))
        out, why = said("works_power", b, start)
        assert out == ("pass" if wind else "fail") and ("40 power for" in why[0] if wind else "not turned" in why[0]), (wind, out, why, BB.plain(f))


@test("bench: with no rock for its shaft the power scene stages nothing")
def _():
    b = bench()
    before = b.g.wk("pump")
    r = b.stage(kind="pump", high=1, power=True)
    assert not r.ok and before is None and b.g.wk("pump") is None and "power" in r.error, dict(r)


@test("bench: one craft at the magma forge with all fuel forbidden: counted when made after, void while fuel lies free")
def _():
    b = bench()
    W = b.W
    old, coal = W.item("RING", 7, "INORGANIC:IRON"), W.item("BAR", 8, "COAL:CHARCOAL")
    iron = W.item("BAR", 9, "INORGANIC:IRON")
    b.W.magma_world()
    start = W.tick
    r = b.stage(kind="magma", forge=b.g.t(shops=b.g.lua.table_from(["MagmaForge"]), place="source"), job=True)
    assert r.ok, dict(r)
    b.g.wk = lambda kind, o=b.g.wk: o("magma:MagmaForge")
    b.play("magma", 60, lambda f: f.job)
    W.advance(300)
    assert coal.flags.forbid and not iron.flags.forbid and W.ordered.recipe == "metal_crafts" and W.ordered.magma == "MagmaForge" and old, BB.plain(b.b.facts())
    out = said("works_job", b, start, False)
    assert out is None, out
    new = W.item("BAR", 131, "COAL:CHARCOAL")                       # (0.117) burnt anew by a fort without fuel: forbidden as it comes
    W.advance(100)
    assert new.flags.forbid and not BB.plain(b.b.facts())["job"]["fuel"]
    W.forge.jobs = b.g.lua.eval("{{job_type = 1, flags = {working = true}}}")
    W.advance(100)
    W.item("AMULET", 130, "INORGANIC:IRON")
    W.advance(300)
    out, why = said("works_job", b, start)
    assert out == "pass" and "no fuel" in why[0], why
    j = BB.plain(b.b.facts())["job"]
    assert SW._job(BB.Tr({}, start, W.tick), {**j, "at_forge": None}, "x", True)[0] == "void"
    assert SW._job(BB.Tr({}, start, W.tick), {**j, "fuel": 2}, "x", True)[0] == "void"
    assert SW._job(BB.Tr({}, start, W.tick), {**j, "done": None}, "x", True)[0] == "fail"


@test("bench: obsidian laid down and what is made of it; the fort's own mist work only looked at")
def _():
    b = bench()
    start = b.W.tick
    old = b.W.item("FIGURINE", 20, "INORGANIC:GRANITE")
    r = b.stage(kind="goods")
    assert old.flags.forbid and r.forbidden == 1, dict(r)
    assert r.ok and r.parts == 30, dict(r)
    b.W.item("FIGURINE", 50, "INORGANIC:OBSIDIAN")
    b.W.advance(200)
    assert said("works_goods", b, start, False) is None and said("works_goods", b, start)[0] == "fail"
    b.W.item("FIGURINE", 150, "INORGANIC:OBSIDIAN")
    b.W.item("ROUGH", 151, "GLASS_GREEN")
    b.W.advance(200)
    out, why = said("works_goods", b, start)
    assert out == "pass" and "1 of glass" in why[0], why
    m = bench()
    assert m.stage(kind="mist").ok
    m.W.advance(200)
    assert said("works_mist", m, m.W.tick - 200)[0] == "void", said("works_mist", m, 0)


@test("moat: a plain bridge raises to no side (it was built as a drawbridge no lever worked); the other as before")
def _():
    for plain in (True, False):
        g = P.with_machines(BB.B.river())
        seen, r = g.run("moat", days=40, plain=plain)
        b = [b for b in g.W.all.values() if b.kind == "Bridge"][0]
        assert seen[-1] == "done" and b.built and b.text[:1] == "g" and (b.text.startswith("gs(") == plain), (plain, seen, b.text)


if __name__ == "__main__":
    finish()
