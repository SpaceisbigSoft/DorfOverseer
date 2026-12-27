"""(0.118e) An order that burns fuel goes to the magma shop of its kind (brain/planner_magma_orders.py, lua/ai-magma-orders.lua),
and works_job says where its order stood.

works_job, 27 Dec: the magma forge done on day 58, two fuel forges beside it, every coal forbidden: one iron craft on order,
an order of no shop, and nothing made in 32 days.

    python tests/test_118e_wjob_magma_orders.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402
for _p in (ROOT / "tests", ROOT / "brain"):
    sys.path.insert(0, str(_p))
try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)
sys.argv = sys.argv[:1]
import scenario_works as SW  # noqa: E402
import test_111_brook_bench as BB  # noqa: E402
import test_112_power_bench as PB  # noqa: E402
import test_order_loop as OL  # noqa: E402

IRON = "INORGANIC:IRON"


def with_magma(fuel=0, **shops):
    s = OL.fort()
    s["supplies"]["fuel"] = fuel
    s["buildings"]["workshops"].update({"MetalsmithsForge": 3, "MagmaForge": 1, **shops})
    for k in ("MagmaSmelter", "MagmaGlassFurnace", "MagmaKiln"):           # (the test fort has some)
        s["buildings"]["furnaces"].pop(k, None)
    return s


@test("brain: a metal order names the magma forge where one stands; fuel to spare: it may share; none: as before")
def _():
    a, h = OL.placed(with_magma(), OL.wo("crafts", "metal_crafts", IRON))
    assert a and a[0].get("magma") == "MagmaForge" and "share" not in a[0], (a, h)
    a, _h = OL.placed(with_magma(fuel=60), OL.wo("crafts", "metal_crafts", IRON))
    assert a[0]["magma"] == "MagmaForge" and a[0]["share"] is True, a
    s = with_magma(fuel=60)
    del s["buildings"]["workshops"]["MagmaForge"]
    a, _h = OL.placed(s, OL.wo("crafts", "metal_crafts", IRON))
    assert a and "magma" not in a[0], a


@test("brain: only work that burns fuel, only at its own kind of shop, and not with the switch off")
def _():
    from planner_magma_orders import at_magma
    s = with_magma()
    for r in ("wooden_bed", "make_charcoal", "smelt_ore", "collect_sand"):
        act = {"type": "work_order", "recipe": r, "amount": 1}
        assert at_magma(act, s, OL.CFG) == act, r
    s["buildings"].setdefault("furnaces", {})["MagmaSmelter"] = 1
    steel = {"type": "work_order", "recipe": "steel", "amount": 9}
    assert at_magma(steel, s, OL.CFG) == steel                               # every smelter is magma's: nothing burns, all may work
    s["buildings"]["furnaces"]["Smelter"] = 2
    assert at_magma(steel, s, OL.CFG)["magma"] == "MagmaSmelter"
    s["supplies"]["fuel"] = 60
    assert at_magma(steel, s, OL.CFG) == steel                               # a big order, and fuel to spare: several shops
    s["supplies"]["fuel"], s["_magma_aliased"], s["buildings"]["furnaces"]["Smelter"] = 0, True, 1
    assert at_magma(steel, s, OL.CFG) == steel                               # (the one "smelter" is the magma one)
    act = {"type": "work_order", "recipe": "metal_crafts", "material": IRON}
    assert at_magma(act, s, dict(OL.CFG, magma_orders_on=False)) == act


GAME = r"""
local src = ...
local env = setmetatable({}, {__index = _G})
env.dfhack_flags = {module = true}
env.df = {job_type = {[1] = 'MakeCrafts', [2] = 'DestroyBuilding'}}
assert(load(src, 'ai-magma-orders', 't', env))()
local w = {env = env, orders = {}, shops = {}, b = {}, depth = {}, groups = {[5] = true}}
local G = env.GAME
function G.shops() return w.shops end
function G.building(id) return w.b[id] end
function G.orders() return w.orders end
function G.groups() return w.groups end
function G.group(x, y, z) return w.group or 5 end
function G.tile(x, y, z) return {liquid = true, magma = true, depth = w.depth[z] or 0} end
function w.add(id, z, kind)
  table.insert(w.shops, {id = id, kind = kind or 'MagmaForge', x1 = 1, y1 = 1, x2 = 3, y2 = 3, z = z})
  w.b[id] = {jobs = {}, stage = 3, getBuildStage = function(s) return s.stage end, getMaxBuildStage = function() return 3 end}
  w.depth[z - 1] = 5
end
function w.order(shop) local o = {workshop_id = shop or -1}; table.insert(w.orders, o) return o end
return w
"""


def world():
    return LuaRuntime(unpack_returned_tuples=True).execute(GAME, (ROOT / "lua/ai-magma-orders.lua").read_text(encoding="utf-8"))


@test("bridge: the order becomes the magma forge's own; of two forges the one with fewer orders; with fuel to spare not past three")
def _():
    w = world()
    w.add(77, 10)
    w.add(60, 10, "MagmaSmelter")
    o = w.order()
    assert w.env.give(o, "MagmaForge", False).shop == 77 and o.workshop_id == 77
    w.add(78, 20)
    o = w.order()
    assert w.env.give(o, "MagmaForge", False).shop == 78 and o.workshop_id == 78
    for _i in range(4):
        w.env.give(w.order(), "MagmaForge", False)
    o = w.order()
    r = w.env.give(o, "MagmaForge", True)
    assert r.shop is None and "enough" in r.why and o.workshop_id == -1
    assert w.env.give(o, "MagmaForge", False).shop


@test("bridge: a forge without 4/7 of magma, unbuilt, being taken down or out of reach gets no order: it stays anyone's, and says why")
def _():
    for spoil, word in ((lambda w: w.depth.__setitem__(9, 3), "3/7"), (lambda w: setattr(w.b[77], "stage", 1), "not built"),
                        (lambda w: setattr(w, "group", 8), "reach"),
                        (lambda w: w.b[77].jobs.__setitem__(1, w.env.GAME and {"job_type": 2}), "taken down")):
        w = world()
        w.add(77, 10)
        spoil(w)
        o = w.order()
        r = w.env.give(o, "MagmaForge", False)
        assert r.shop is None and word in r.why and o.workshop_id == -1, (word, r.why)


@test("bridge: act_work_order hands the order over and says to which shop")
def _():
    src = (ROOT / "lua/ai-bridge-orders.lua").read_text(encoding="utf-8")
    body = src[src.index("function act_work_order"):]
    assert "reqscript('ai-magma-orders').give(all[#all - 1], a.magma, a.share == true)" in body and "at_magma = at_magma" in body
    assert "'ai-magma-orders'" in (ROOT / "lua/ai-bridge.lua").read_text(encoding="utf-8")


def job_run(why=None):
    b = PB.bench()
    b.W.magma_world()
    b.W.no_shop = why
    b.W.item("BAR", 9, IRON)
    start = b.W.tick
    assert b.stage(kind="magma", forge=b.g.t(shops=b.g.lua.table_from(["MagmaForge"]), place="source"), job=True).ok
    b.g.wk = lambda kind, o=b.g.wk: o("magma:MagmaForge")
    b.play("magma", 60, lambda f: f.job)
    b.W.advance(300)
    return b, start


@test("works_job: the order goes the planner's way, approved and the magma forge's; its waiting job goes first; a fail says where it stood")
def _():
    b, start = job_run()
    assert b.W.ordered.approve is True and b.W.ordered.magma == "MagmaForge"
    b.W.forge.jobs = b.g.lua.eval("{{job_type = 1, order_id = 501, flags = {}}}")
    b.W.advance(200)
    assert b.W.firsts > 0
    out, why = PB.said("works_job", b, start)
    assert out == "fail" and "the order approved, given to shop 77" in why[0] and "its job at MagmaForge 77, nobody on it" in why[0] \
        and "1 iron bar(s) free" in why[0], why


@test("works_job: a forge that can't work yet is named, and gets the order once it can")
def _():
    b, start = job_run("its magma stands 2/7")
    out, why = PB.said("works_job", b, start)
    assert out == "fail" and "given to no shop (its magma stands 2/7)" in why[0], why
    b.W.no_shop = None
    b.W.advance(200)
    assert BB.plain(b.b.facts())["job"]["shop"] == 77


@test("works_job: an order taken off before its piece was made is placed again, a day later at the soonest")
def _():
    b, _start = job_run()
    b.b.df["global"].world.manager_orders.all = b.g.lua.table_from([])
    placed = b.b.facts().job.placed
    assert b.W.orders == 1
    while b.W.tick - placed < 1100:
        b.W.advance(50)
    assert b.W.orders == 1 or b.b.facts().job.placed - placed > 1200
    for _i in range(6):
        b.W.advance(50)
    assert b.W.orders == 2 and BB.plain(b.b.facts())["job"]["times"] == 2


@test("judge: an older run without the look keeps its short words")
def _():
    assert SW._job(BB.Tr({}, 0, 12000), {"asked": 1}, "x", True) == ("fail", ["x; no piece was made at it in 10 days"])


if __name__ == "__main__":
    finish()
