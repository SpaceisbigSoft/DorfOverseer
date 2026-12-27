"""(0.118, 1.7) The archers' chain: what a level costs in bolts, the link that is short, the scene `archers` (brain/planner_bow_dose.py,
brain/scenario_archers.py, lua/ai-archers.lua).

    python tests/test_118_archers_dose.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402

_test, harness.test = harness.test, (lambda name: (lambda f: f))
import test_114_bolts_supply as BS  # noqa: E402
import test_115_wood_bolts as WB  # noqa: E402
harness.test = _test
from harness import finish, test  # noqa: E402

import planner_bolt_supply as S  # noqa: E402
import scenario_defs as SD  # noqa: E402
from planner import PLANNER_CONFIG as CFG  # noqa: E402


def season(looks, members=10):
    """looks: (day, bolts in all, those of them for the range, points a man, men at the target)."""
    m = SimpleNamespace(ext={})
    for day, units, free, xp, at in (*looks, (170, looks[-1][1], 0, looks[-1][3], 0)):
        s, _ = BS.fort_b(units=units, kept=units - free)
        s["date"] = dict(s["date"], year=257, tick=day * 1200)
        q = s["military"]["squads"][1]
        q.update(orders=0, power={"bow": 4.6}, range={"men": members, "xp": xp, "archer_xp": 0, "shooting": at, "drilling": 0} if xp is not None else None)
        S.note_shot(s, m, CFG)
    return S.journal_line(m)


@test("game 8's season, 162 bolts for ten in 35 days: 0.13 of a level due, 0.1 seen; the link is the supply")
def _():
    r = season([(132, 283, 73, 3100, 2), (150, 200, 28, 3170, 1), (167, 121, 28, 3220, 0)])
    assert r["shot_at_range"] == 162 and r["levels_due"] == 0.13 and r["link"] == "supply", r
    assert r["points_a_man"] == 120 and r["points_a_bolt"] == 7.4 and r["at_target"] == 1.0 and r["range_thin_pct"] == 67, r


@test("bolts there and not shot: shooting; shot and nothing learned: learning; enough of both: none; an older bridge: no points, no guess")
def _():
    assert season([(100, 500, 250, 3100, 0), (160, 480, 230, 3105, 0)])["link"] == "shooting"
    assert season([(100, 900, 600, 3100, 5), (160, 300, 60, 3150, 5)])["link"] == "learning"
    assert season([(100, 900, 600, 3100, 5), (160, 300, 60, 3560, 5)])["link"] is None
    r = season([(100, 900, 600, None, 0), (160, 300, 60, None, 0)])
    assert r["points_a_man"] is None and r["link"] is None and "at_target" not in r, r


@test("on trial: a War-hold with 204 logs and little ordered gives its range what lies there; as shipped 3 lots; never the last 60; not a peaceful fort")
def _():
    from switches_off import TRIAL
    assert CFG["gear_bolts_stock_on"] is False and "gear_bolts_stock_on" in TRIAL
    f = lambda wood, **k: WB.fort(wood, ordered=0, bolts=0, **k)  # noqa: E731
    assert WB.lots(*f(204)) == 3
    on = {"gear_bolts_stock_on": True}
    assert WB.lots(*f(204), **on) > 3
    s, g, m = f(204)
    WB.lots(s, g, m, **on)
    s["stocks"]["wood"] = 62
    assert WB.lots(s, g, m, **on) <= 3
    assert WB.lots(*f(204, militarism=0), **on) == WB.lots(*f(204, militarism=0))
    s, g, m = f(204)
    m.ext["bolt_practice"] = {"year": s["date"]["year"], "lots": 80}
    assert WB.lots(s, g, m, **on) == 0, "the year's cap stands"


LUA = r"""
local src = ...
local e = setmetatable({}, {__index = _G})
assert(load(src, 'ai-archers', 't', e))()
local G, X = e.GAME, {e = e, t = 0, soft = 100, who = {}, ranges = 1}
X.T = {interior_group = function() return 1 end, outside = function() return false end, group = function() return 1 end}
local function man(id) return {id = id, skills = {{rating = 4, ip = 100}, {rating = 1, ip = 0}, archer = {rating = 2, ip = 50}}} end
local men = {man(1), man(2), man(3), man(4), man(5)}
X.train = {flags = {use_training = true}, amount = 250, assigned = {71}}
X.res = {flags = {use_combat = true}, amount = 250, assigned = {70}}
X.sq = {id = 200, orders = {}, ammo = {ammunition = {X.res, X.train}}, units = 280}
X.men = men
local army = {fort_squad = function(id) return id == 200 and X.sq or nil end,
              squad_ammo = function(q) return {units = q.units, reserve_units = 250} end,
              assign_bolts = function() local n = math.min(X.made or 0, X.train.amount - (X.sq.units - 250)); X.sq.units = X.sq.units + n; return {ok = n > 0, bolts = n} end}
G.now = function() return X.t end
G.men = function() return men end
G.skills = function(u) return u.skills end
G.carries = function(u, ids) return ids[u.id == 3 and 71 or 70] == true end
G.training = function() X.reads = (X.reads or 0) + 1; return X.who end
G.army = function() return army end
G.squads = function() return {X.sq} end
G.ranges = function() return X.ranges end
G.soft = function() return X.soft end
G.make = function(_, stacks) X.made = stacks * 25; X.soft = X.soft + X.made; return X.made end
G.targets = function() return 4 end
G.routine = function() return 'Constant training' end
G.doing = function() return 'idle' end
G.look_again = function() end
G.quiver = function() return {} end
G.begin = function(op, scene, beat, fn) X.scene, X.look = scene, fn; X.run = {scene = scene}; return X.run end
return X
"""


def world():
    import lupa.lua53 as L
    lua = L.LuaRuntime(unpack_returned_tuples=True)
    return lua, lua.execute(LUA, (ROOT / "lua/ai-archers.lua").read_text(encoding="utf-8"))


@test("lua: points out of level and rest, the best weapon's; who carries practice bolts, not the fight's; the trainings read once a tick")
def _():
    lua, X = world()
    X.who[1], X.who[2] = "RangedPractice", "Sparring"
    r = X.e.row(X.sq)
    assert (r.men, r.xp, r.archer_xp, r.shooting, r.drilling, r.stocked) == (5, 2700, 1150, 1, 1, 1), dict(r)       # 4 levels: 500+600+700+800
    X.e.row(X.sq)
    assert X.reads == 1


def play(X, used, points, at=2, days=30):
    n = 0
    for _ in range(days * 12):
        n += 1
        X.t += 100
        X.soft = 900 - used * n / (days * 12)
        for i in range(1, 6):
            X.who[i] = "RangedPractice" if i <= at else None
            X.men[i].skills[1].ip = 100 + points * n / (days * 12)
        X.look(X.run, X.scene)
    tr = SimpleNamespace(rule=SD.SCENARIOS["archers"]["rule"], last={"scene": {"op": "archers", "scene": dict(X.scene.items())}}, day=lambda *a: days, now=X.t)
    return SD.KINDS["archers"](tr, tr.rule, True)


@test("the scene whole: 800 bolts onto the range's list; shot and learned: pass; few shot, never at the target, not learned: three fails; the list set back")
def _():
    lua, X = world()
    assert X.e.stage(lua.table(), True, None).dry_run and X.soft == 100 and X.train.amount == 250
    r = X.e.stage(lua.table(), False, X.T)
    assert r.ok and r.given == 800 and r.first == 830 and X.train.amount == 830, dict(r)
    got = play(X, 400, 600)
    assert got[0] == "pass" and "80 a man" in got[1][0] and "1.0 with practice bolts" in got[1][0], got
    X.run.unmake()
    assert X.train.amount == 250
    for used, points, at, word in ((60, 90, 1, "few shot"), (0, 0, 0, "never at the target"), (400, 100, 3, "not learned")):
        lua, X = world()
        X.e.stage(lua.table(), False, X.T)
        got = play(X, used, points, at)
        assert got[0] == "fail" and word in got[1][0], got
    lua, X = world()
    X.ranges = 0
    assert X.e.stage(lua.table(), False, X.T).rejected
    lua, X = world()
    X.e.stage(lua.table(), False, X.T)
    X.sq.orders = lua.table_from([1])
    assert play(X, 400, 600)[0] == "void", "under orders"


@test("lua: on Constant training DF names nobody by place: duty read from the month's own hand-out")
def _():
    import test_item14_ranged_report as T
    lua, env, sq8 = T.setup("""
        local mo = sq8.schedule.routine[1].month[2]
        mo.orders[0].positions = {[0] = false, [1] = false}
        mo.order_assignments = setmetatable({[0] = {assigned_order_idx = 0}, [1] = {assigned_order_idx = -1}}, {__len = function() return 2 end})""")
    why = dict(env.ranged_report().why)
    assert why.get("duty train") == 1 and why.get("duty none") == 1, why


@test("the bench plays it: pass, fail and void in the made-up game; its op on a marked copy alone")
def _():
    from test_106_scenario import lua_world
    import scenario_bench as SB
    import scenario_fake as SF
    assert "'ai-archers'" in (ROOT / "lua/ai-bridge.lua").read_text(encoding="utf-8")
    r = lua_world(None)[0]("archers", args={})
    assert r["ok"] is False and "no scenario mark" in r["error"], r
    for want in ("pass", "fail", "void"):
        slot = SF.FakeSlot("archers", want)
        r = SB.Play(slot, "archers", clock=slot.clock, sleep=slot.sleep, log=lambda *a: None).run()
        assert r["outcome"] == want and not r.get("trouble"), (want, r["reasons"], r.get("trouble"))


if __name__ == "__main__":
    finish()
