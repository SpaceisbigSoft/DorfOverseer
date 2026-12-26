"""(0.113 brew) "No empty barrels": what the 52 notes of forts A, B, C, F said, and what the state says at DF's own cancel.

    python tests/test_113_brew_vessels.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402
import harness  # noqa: E402

_keep, _end = list(harness.RESULTS), harness.finish
harness.finish = lambda: None
import test_111_crafts_table as C  # noqa: E402
harness.finish = _end
harness.RESULTS[:] = _keep

import planner_farms as PF  # noqa: E402
from planner import plan  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory  # noqa: E402
from effects import table_barrels as E  # noqa: E402
from test_planner import fort  # noqa: E402

OFF = {**PLANNER_CONFIG, "farms_vessels_on": False}


def f_250(empty, left, holding=None, recipe="brew_drink_from_fruit"):
    """F, 11 Malachite 250: 32 drinks of 108, 4 empty barrels, 4 brews ordered; the next cycle's note said "none"."""
    s = fort(stocks__drink=5, supplies__empty_barrels=empty, supplies__empty_pots=0)
    s["supplies"].update(brewable_plants=60, brewable_growths=0)
    s["orders"].append({"id": 71, "recipe": recipe, "amount_left": left, "amount_total": left, "by_ai": True, "active": True,
                        "validated": True, "jobs": {"n": left, "suspended": 0, "working": 0}})
    s["farms_watch"] = {"brew_holding": holding} if holding else {}
    return s


def drinks(s, cfg=None):
    props, notes = plan(s, Memory(), **({"cfg": cfg} if cfg else {}))[:2]
    return [p.action["amount"] for p in props if p.rule == "drink"], " | ".join(n for n in notes if "below the target" in n)


@test("four empty barrels, four brews ordered: the note says they are spoken for, not that there are none")
def _():
    got, note = drinks(f_250(4, 4))
    assert not got and "each of the 4 empty barrels and pots has its brew ordered" in note and "no empty" not in note, (got, note)
    got, note = drinks(f_250(0, 4))
    assert not got and "there are no empty barrels or pots" in note, (got, note)
    assert PF.vessels_spoken_for(f_250(4, 4), OFF) == ""


@test("a brew at the still has its barrel already: it is not taken off the empty ones again")
def _():
    s = f_250(4, 4, {"71": 3, "99": 5})            # three of ours under way, five of another's order
    assert PF.brews_unserved(s, PLANNER_CONFIG) == 1 and PF.brew_jobs_open(s) == 4
    assert PF.brews_unserved(s, OFF) == 4 and PF.brews_unserved(f_250(4, 4), PLANNER_CONFIG) == 4
    assert PF.brews_unserved(f_250(4, 2, {"71": 3}), PLANNER_CONFIG) == 0
    got, note = drinks(s)
    assert got == [3], (got, note)


@test("effects: the cancels told apart; an older bridge says nothing")
def _():
    r = {"farms_watch": {"no_vessel": {"open": 2, "claimed_only": 5, "took_claimed": 1}}}
    assert (E.refused_open(r), E.refused_claimed(r), E.took_claimed(r)) == (2, 5, 1)
    assert E.refused_open({}) is None and E.refused_claimed({"farms_watch": {}}) is None


if C.T106.LuaRuntime is not None:
    def world():
        lua, W = C.T106.world()
        lua.execute("""local W = ...
          local env = W.env
          env.citizen_groups = function() return {[1] = true} end
          env.walk_group = function(x) return x == 999 and 2 or 1 end
          env.dfhack.items.getContainedItems = function(it) return it.has or {} end
          env.dfhack.df2utf = function(t) return t end
          env.dfhack.units.getReadableName = function(u) return u.name end
          env.df.item_type[3] = 'BARREL'
          function W.b(x, flags, has) return {id = x, flags = flags or {}, has = has, pos = {x = x, y = 1, z = 1},
              getType = function() return 3 end} end
          local g = env.df.global
          g.world.items.other.TOOL = {}
          g.world.buildings.other = {STOCKPILE = {{storage = {container_item_id = {2, 3, 77}}}}}
          g.plotinfo.stockpile = {reserved_barrels = 9}
          g.world.status = {reports = setmetatable({}, {__len = function(t) return t.n or 0 end})}
          function W.say(id, text) local r = g.world.status.reports
            r[r.n or 0] = {id = id, text = text, year = g.cur_year, time = g.cur_year_tick - 20, pos = {x = 1, y = 1, z = 1}}
            r.n = (r.n or 0) + 1 end
          W.units = {{id = 41, name = 'Kogan Logemkol, Craftsdwarf', pos = {x = 1, y = 1, z = 1}, burrows = {}, job = {}}}""", W)
        W.still(1)
        return lua, W

    MSG = "Kogan Logemkol, Craftsdwarf cancels Brew drink from plant: Needs empty food storage item."

    @test("bridge: at DF's cancel the barrels are counted by what keeps them from the brewer")
    def _():
        lua, W = world()
        put = lambda src: lua.execute("local W = ...; local b = W.b; W.env.df.global.world.items.other.BARREL = " + src, W)
        put("{b(2), b(3), b(4, {in_job = true}), b(5, {forbid = true}), b(999), b(6, {}, {1})}")
        W.say(1, MSG)
        W.feat.watch_brews()                                  # the first look: what was said before is not counted
        assert W.feat.report().no_vessel.n == 0
        W.say(2, "Kogan Logemkol, Craftsdwarf cancels Brew drink from fruit: Needs unrotten fermentable leaf or fruit.")
        W.say(3, MSG)
        W.feat.watch_brews()
        v = W.feat.report().no_vessel
        r = v.rows[1]
        assert (v.n, v.open, v.claimed_only, v.none) == (1, 0, 1, 0)
        assert (r.open, r.claimed, r.job, r.barred, r.away, r.who, r.late, r.reserved) == (0, 2, 1, 1, 1, 41, 20, 9)
        W.feat.watch_brews()
        assert W.feat.report().no_vessel.n == 1               # the same line once
        # one nobody claims; but the brewer's burrow does not hold it
        put("{b(2), b(8)}")
        W.env.df["global"].cur_year_tick += 400
        W.say(4, MSG)
        W.feat.watch_brews()
        v = W.feat.report().no_vessel
        assert v.open == 1 and v.rows[1].open == 1 and v.rows[1].claimed == 1
        lua.execute("local W = ...; W.units[1].burrows = {1}; W.assigned['2,1,1'] = true", W)
        W.env.df["global"].cur_year_tick += 400
        W.say(5, MSG)
        W.feat.watch_brews()
        v = W.feat.report().no_vessel
        assert v.claimed_only == 2 and v.rows[1].burrow == 1 and v.rows[1].burrows == 1

    @test("bridge: a brew that took a barrel a pile held is told from one that took a free one; its order is named")
    def _():
        lua, W = world()
        W.feat.watch_brews()
        lua.execute("""local W = ...
          local j = W.env.df.global.world.buildings.all[1].jobs[1]
          j.order_id = 71
          j.items = {{item = W.b(2, {in_job = true})}}""", W)
        W.feat.watch_brews()
        W.feat.watch_brews()
        r = W.feat.report()
        assert (r.no_vessel.took, r.no_vessel.took_claimed) == (1, 1) and r.brew_holding["71"] == 1
        assert r.brew_jobs == 1

    @test("bridge: the plant or fruit before the barrel in the job's list, which has no such subtype, hides it no more")
    def _():
        lua, W = world()
        lua.execute("""local W = ...
          local env = W.env
          for i, k in pairs({[8] = 'PLANT', [9] = 'PLANT_GROWTH', [10] = 'TOOL'}) do env.df.item_type[i] = k end
          local function item(id, t, subtype)
            local it = {id = id, flags = {in_job = true}, getType = function() return t end, pos = {x = 1, y = 1, z = 1}, subtype = subtype}
            return {item = t ~= 8 and it or setmetatable(it, {__index = function(_, k)
              if k == 'subtype' then error('Cannot read field item_plantst.subtype: not found.') end end})} end
          local jobs = env.df.global.world.buildings.all[1].jobs
          local function brew(order, ...) local j = {} for k, v in pairs(jobs[1]) do j[k] = v end
            j.order_id, j.items = order, {...} return j end
          jobs[1], jobs[2], jobs[3], jobs[4] = brew(71, item(1, 8), item(2, 3)), brew(72, item(3, 9, 0), item(4, 3)),
            brew(73, item(5, 8), item(6, 10, {id = 'ITEM_TOOL_LARGE_POT'})), brew(74, item(7, 8), item(8, 10, {id = 'ITEM_TOOL_JUG'}))""", W)
        assert dict(W.feat.report().brew_holding) == {"71": 1, "72": 1, "73": 1}


if __name__ == "__main__":
    finish()
