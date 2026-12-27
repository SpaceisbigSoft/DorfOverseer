"""(0.118 crafts, 9.3-9.5) Potash when a season turns, a trained dog's order off the list, the stones of the cart line counted.

    python tests/test_118_crafts_shown.py
"""

from __future__ import annotations

import sys
import types
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402


def borrowed(name):
    """The made-up fort of an older test file, without its tests."""
    src = (ROOT / "tests" / f"{name}.py").read_text(encoding="utf-8").replace("\nfinish()", "\n")
    m = types.ModuleType(name)
    m.__file__ = str(ROOT / "tests" / f"{name}.py")
    exec(compile(src.replace("from harness import test, finish", "test = lambda words: (lambda f: f)"), name, "exec"), m.__dict__)
    return m


T, L = borrowed("test_111_crafts_bees_potash"), borrowed("test_111_crafts_cartline")
from planner_core import PLANNER_CONFIG  # noqa: E402
import features  # noqa: E402
import planner_cartline as CL  # noqa: E402
import planner_potash as P  # noqa: E402
import planner_zoo as Z  # noqa: E402
import switches_off  # noqa: E402

DAY, SEASON = 1200, 84 * 1200


@test("potash: asked on the first day of autumn as in game 8, the flag is still there when winter begins, and three weeks more")
def _():
    lua, w = T.world()
    f = w.field(272, 3, 2)
    w.item("BAR", "POTASH:NONE", None, 2)
    w.tick = (257 * 336 + 168) * DAY
    assert T.act(lua, w, "potash", "potash_feed", "{plot = 272}").ok
    for day in (197, 203, 251, 252, 270):
        w.tick = (257 * 336 + day) * DAY
        assert w.potash.report().done is None and f.farm_flags.seasonal_fertilize, day
    w.tick = (257 * 336 + 274) * DAY
    assert w.potash.report().done is True and T.act(lua, w, "potash", "potash_done").fed is False


@test("potash: half of it in the field is not yet done; all of it is, and the report says it got it")
def _():
    lua, w = T.world()
    f = w.field(4, 3, 2)
    w.item("BAR", "POTASH:NONE", None, 2)
    T.act(lua, w, "potash", "potash_feed", "{plot = 4}")
    f.max_fertilization, f.current_fertilization = 2, 1
    assert w.potash.report().done is None and w.potash.report().got is True
    f.current_fertilization = 2
    w.tick = w.tick + SEASON                                              # (DF feeds it when the next one begins)
    assert w.potash.report().done is True
    assert T.act(lua, w, "potash", "potash_done").fed is True and w.potash.report().fed == 1


def on_day(s, day):
    """This report on that day of its summer (the 85th of the year is its first)."""
    s["date"] = dict(s["date"], tick=(84 + day) * DAY)
    return s


def fields(s, crops):
    for p in s["farms"]["plot_list"]:
        p["crops"], p["sown"] = crops.get(p["id"], ["", "", "", ""]), True
    return s


@test("potash: a field that grows nothing in the season to come is passed over for one that does (game 8's plot 272)")
def _():
    s = on_day(fields(T.rep(potash={"potash": 5}), {272: ["", "GRASS_TAIL_PIG", "", ""], 216: ["", "", "GRASS_TAIL_PIG", ""]}), 60)
    assert T.ask(P, s) == [{"type": "potash_feed", "plot": 216}]
    assert T.ask(P, s, potash_next_season_on=False) == [{"type": "potash_feed", "plot": 272}]
    none = on_day(fields(T.rep(potash={"potash": 5}), {272: ["", "GRASS_TAIL_PIG", "", ""]}), 60)
    assert T.ask(P, none) == []


@test("potash: it lies ready until the second half of the season; made before that all the same")
def _():
    c = {216: ["GRASS_TAIL_PIG"] * 4}
    assert T.ask(P, on_day(fields(T.rep(potash={"potash": 5}), c), 5)) == []
    assert T.ask(P, on_day(fields(T.rep(potash={"potash": 5}), c), 43)) == [{"type": "potash_feed", "plot": 216}]
    assert T.ask(P, on_day(fields(T.rep(potash={}), c), 5))[0]["recipe"] == "make_ash"


def rules(mod, s, **kw):
    p = []
    mod.rule(s, NS(memory=NS(ext={"zoo": {}, "potash": {}, "cartline": {}}, crisis={}, culture=None), cfg={**PLANNER_CONFIG, **kw}, citizens=99,
                   traits={}, rules={}, now=0), p, [])
    return [(x.rule, x.action["type"]) for x in p]


@test("the signs the morning page counts: a field that got it, an animal trained, a hundred stones; each a rule of its own")
def _():
    assert rules(P, T.rep(potash={"plot": 4, "done": True, "got": True})) == [("potash_fed", "potash_done")]
    assert rules(P, T.rep(potash={"plot": 4, "done": True})) == [("potash_done", "potash_done")]
    zoo = dict(grounds=1, orders=2, stale=2, beasts=0, shown=0, asked=0)
    assert rules(Z, T.rep(zoo_watch=dict(zoo, trained=2)), zoo_catch_on=False) == [("zoo_trained", "zoo_training")]
    assert rules(Z, T.rep(zoo_watch=dict(zoo, trained=0)), zoo_catch_on=False) == [("zoo_training", "zoo_training")]
    line = {"stage": "runs", "carts": 1, "carts_free": 0}
    assert rules(CL, T.rep(cart_watch=dict(line, moved=104)), cartline_on=True) == [("cartline_moved", "cart_told")]
    for w in (dict(line, moved=99), dict(line, moved=104, told=True)):
        assert rules(CL, T.rep(cart_watch=w), cartline_on=True) == []
    assert rules(CL, T.rep(cart_watch=dict(line, moved=104))) == [], "off as shipped"
    for f, r in (("potash", "potash_fed"), ("zoo", "zoo_trained"), ("cartline", "cartline_moved")):
        assert r in features.FEATURES[f]["classes"] and f"{r}_cooldown_ticks" in PLANNER_CONFIG, r


@test("a long job may switch the cart line and the bees on: both are on trial, off as shipped")
def _():
    for n in ("cartline_on", "bees_on"):
        assert n in switches_off.TRIAL and PLANNER_CONFIG[n] is False
        assert n in (ROOT / "docs/unseen.md").read_text(encoding="utf-8"), n


ZOO = r"""
local src = ...
local W = {list = {}, units = {}}
local env = setmetatable({}, {__index = _G})
env.require = function() return {} end
env.reqscript = function() return {now_tick = function() return 1 end, site_get = function(_, d) return d end, units_active = function() return {} end} end
-- a vector of DF's: from 0, with erase
local function vec(t)
  local v = {n = #t}
  for i, x in ipairs(t) do v[i - 1] = x end
  v.erase = function(s, i) for k = i, s.n - 2 do s[k] = s[k + 1] end s[s.n - 1] = nil s.n = s.n - 1 end
  return setmetatable(v, {__len = function(s) return s.n end})
end
env.ipairs = function(t) if t.erase then return function(s, i) i = i + 1 if i < s.n then return i, s[i] end end, t, -1 end return ipairs(t) end
local function order(id, flags) return {animal_id = id, flags = flags, delete = function() end} end
W.list = vec({order(1, {any_trainer = true}), order(2, {any_trainer = true}), order(3, {any_trainer = true, train_war = true}), order(4, {any_trainer = true}), order(5, {any_trainer = true})})
local U = {[1] = {war = true, dom = true}, [2] = {hunt = true, dom = true}, [3] = {dom = true}, [4] = {dom = false}, [5] = {war = true, dom = false}}
env.df = {unit = {find = function(id) return U[id] end}, civzone_type = {AnimalTraining = 1},
  global = {plotinfo = {training = {training_assignments = W.list}}, world = {buildings = {other = {ANY_ZONE = {}}}}}}
env.dfhack = {units = {isDead = function() return false end, isActive = function() return true end, isWar = function(u) return u.war == true end,
  isHunter = function(u) return u.hunt == true end, isDomesticated = function(u) return u.dom end}}
W.env = env
assert(load(src, 'zoo', 't', env))()
return W
"""


@test("zoo: the orders DF left behind for a trained war dog and hunting dog go; one in training, a wild beast's and a tamed one's stay")
def _():
    lua = T.LuaRuntime(unpack_returned_tuples=True)
    w = lua.execute(ZOO, (ROOT / "lua/ai-feat-zoo.lua").read_text(encoding="utf-8"))
    r = w.env.report()
    assert (r.orders, r.stale, r.trained) == (5, 2, 2), dict(r)
    out = w.env.training(lua.eval("{tidy = true}"))
    assert out.ok and out.cleared == 2 and out.trained == 2 and [w.list[i].animal_id for i in range(3)] == [3, 4, 5]


@test("cart line: a stone counts once it has left the cart above the loading level, or was cut up there; never one left below")
def _():
    lua, w = L.world()
    go = lua.eval("""function(f, d, cart, at) return f(d, cart, function(id) local v = at[tostring(id)] if v == 'gone' then return nil end return v end, 1) end""")
    d = lua.eval("{}")
    t = lambda cart, at: go(w.feat.tally, d, lua.table_from(cart), lua.table_from(at))  # noqa: E731
    assert t([7, 8, 9], {}) == 0
    assert t([7, 8, 9], {"7": "cart", "8": "cart", "9": "cart"}) == 0, "on its way"
    assert t([], {"7": 5, "8": "gone", "9": 1}) == 2 and len(dict(d.aboard)) == 0
    assert t([10], {}) == 2 and t([], {"10": 5}) == 3


@test("cart line: the daily report reads the cart itself and keeps the count with the fort")
def _():
    lua, w = L.world()
    lua.execute("""local W = ...
      local env, items = W.env, {}
      env.df.item_type[4] = 'BOULDER'
      for id = 1, 3 do items[id] = {id = id, z = 1, inside = true, getType = function() return 4 end} end
      items[50] = {id = 50, getType = function() return 3 end}
      env.df.item.find = function(id) return items[id] end
      env.dfhack.items = {getPosition = function(it) return 9, 0, it.z end, getContainedItems = function()
        local out = {} for id = 1, 3 do if items[id] and items[id].inside then table.insert(out, items[id]) end end return out end}
      W.vehicles[1] = {id = 8, item_id = 50, route_id = 5}
      local ids, stops = {[0] = 8}, {[0] = 0}
      setmetatable(ids, {__len = function() return 1 end})
      W.hauling.routes:insert('#', {id = 5, vehicle_ids = ids, vehicle_stops = stops})
      W.site['ai-overseer/cartline'] = {stage = 'runs', route = 5, c = {rise = 4, tiles = {}, from = {x = 3, y = 0, z = 1}, to = {x = 16, y = 0, z = 5}, tip = {x = 17, y = 0}}}
      W.up = function() for id = 1, 3 do items[id].inside, items[id].z = false, 5 end items[3] = nil end""", w)
    r = w.feat.report()
    assert (r.moved, r.moved_error) == (0, None), dict(r)
    w.up()
    w.tick = w.tick + 1300
    r = w.feat.report()
    assert (r.moved, r.moved_error) == (3, None), dict(r)
    assert w.site["ai-overseer/cartline"].moved == 3


@test("cart line: the hundredth stone is told once")
def _():
    lua, w = L.world()
    a = w.feat.FEATURE.actions.cart_told
    assert a(lua.eval("{dry_run = true}")).ok and a(lua.eval("{}")).ok and a(lua.eval("{}")).rejected


if __name__ == "__main__":
    finish()
