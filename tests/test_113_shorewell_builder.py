"""(0.113 shorewell) One builder called to what nobody builds: lua/ai-feat-lone_builder.lua, features/f_lone_builder.py; and what
keeps a dwarf from a site: ai-feat-built kept_from, ai-leash reasons.

    python tests/test_113_shorewell_builder.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import features  # noqa: E402
import planner_built as pb  # noqa: E402
from effects import shorewell_lone_builder as EF  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402

features.load()
from features import f_finished as FF, f_lone_builder as F  # noqa: E402

DAY = 1200
WORLD = r"""
local src = ...
local W = {now = 1000, saved = {}, tiles = {}, inn = {}, timers = {}, shut = false, alarm = false, danger = 0, halted = false, near = {}, arr = {}, left = {}}
local env = setmetatable({}, {__index = _G})
local U = {abs_tick = function() return W.now end, site_get = function(k, d) return W.saved[k] or d end,
           site_put = function(k, v) if W.nosave then return false end W.saved[k] = v return true end,
           name_of_raw = function(u) return 'dwarf ' .. u.id end}
env.reqscript = function(n)
  if n == 'ai-util' then return U end
  if n == 'ai-threats' then return {were_cursed = function() return false end} end
  error('no ' .. n) end
env.df = {job_type = {[1] = 'ConstructBuilding'}, building_type = {[7] = 'Well'}}
env.dfhack = {df2utf = function(s) return s end, units = {isDead = function(u) return u.dead == true end, isSane = function() return true end,
  isAdult = function(u) return not u.baby end, isBaby = function(u) return u.baby == true end, getNoblePositions = function(u) return u.posts end}}
assert(load(src, 'lone', 't', env))()
local G = env.GAME
W.site = {id = 5, x1 = 10, x2 = 10, y1 = 10, y2 = 10, z = 3, centerx = 10, centery = 10, stage = 0,
  jobs = {{job_type = 1, flags = {suspend = false}, items = {{item = {x = 30, y = 30, z = 1}}, {item = {x = 31, y = 30, z = 1}}}}}}
function W.site:getBuildStage() return self.stage end
function W.site:getMaxBuildStage() return 1 end
function W.site:getType() return 7 end
W.units = {}
function W.unit(id, x)
  local u = {id = id, pos = {x = x, y = 10, z = 3}, mood = -1, military = {squad_id = -1}, flags1 = {}, flags4 = {}, counters = {unconscious = 0},
    counters2 = {thirst_timer = 0, hunger_timer = 0, sleepiness_timer = 0}, job = {}, social_activities = {}, occupations = {}, burrows = {}, status = {labors = {}},
    relationship_ids = {Mother = -1}}
  table.insert(W.units, u) return u end
G.halted = function() return W.halted end
G.alarm = function() return W.alarm end
G.dangers = function() return W.danger, 0 end
G.shut = function() return W.shut end
G.moon = function() return W.moon == true end
G.near = function() return W.near, W.arr end
G.leave_near = function(u) W.left[u.id] = true end
G.building = function(id) return id == 5 and not W.gone and W.site or nil end
G.unit = function(id) for _, u in ipairs(W.units) do if u.id == id then return u end end end
G.units = function() return W.units end
G.group = function(x) return x < 100 and 1 or 2 end
G.item_pos = function(it) return it.x, it.y, it.z end
G.held = function(it) return it.held == true end
G.worker = function(j) return j.worker end
G.labour = function() return -1 end
W.burrow = {id = 77, units = {}}
G.burrow = function(make) if make then W.made = true end return W.made and W.burrow or nil end
G.clear = function() W.tiles = {} end
G.tile = function(b, x, y, z) if W.break_tiles then error('x') end W.tiles[x .. ',' .. y .. ',' .. z] = true end
G.join = function(b, u, on) if on and W.break_join then error('no') end
  W.inn[u.id] = on or nil local l = {} for id in pairs(W.inn) do table.insert(l, id) end b.units = l end
G.near_burrow = function() return {id = 50} end
G.later = function(fn) table.insert(W.timers, fn) return #W.timers end
G.alive = function(t) return not W.dead_timer end
G.stop = function() end
function W.run(ticks) for i = 1, ticks // 50 do W.now = W.now + 50 local fn = table.remove(W.timers) if fn then fn() end end end
env.W = W
return env
"""


def world():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env = lua.execute(WORLD, (ROOT / "lua" / "ai-feat-lone_builder.lua").read_text(encoding="utf-8"))
    W = env.W
    W.unit(1, 40)
    W.unit(2, 15)
    return lua, env, W, lambda **a: env.act(lua.table_from(a))


@test("lua: the nearest free dwarf, in a burrow of the site and its parts alone; let out when it stands")
def _():
    lua, env, W, act = world()
    assert act(id=5, dry_run=True).unit == 2 and not W.made and not len(W.timers)
    r = act(id=5)
    assert r.ok and r.unit == 2 and W.inn[2] and not W.inn[1] and W.left[2], dict(r)
    t = set(W.tiles)
    assert {"9,9,3", "10,10,3", "11,11,3", "30,30,1", "32,31,1"} <= t and len(t) == 9 + 12, t
    assert not act(id=5).ok
    W.run(500)
    assert W.inn[2] and env.section().now.unit == 2
    W.site.stage = 1
    W.run(50)
    s = env.section()
    assert not W.inn[2] and not len(W.tiles) and s.now is None and s.last.built and s.built == 1 and s.last.why == "built", dict(s.last)


@test("lua: out within 50 ticks of an alarm, a danger, a gate, the moon, a halt, a read that fails; two days at the most")
def _():
    for how in ("W.alarm = true", "W.danger = 1", "W.shut = true", "W.shut = nil", "W.halted = true", "W.moon = true", "W.gone = true",
                "W.units[2].counters2.thirst_timer = 30000", "W.units[2].military.squad_id = 4", "W.units[2].health = {flags = {needs_healthcare = true}}",
                "W.site.jobs[1].worker = {id = 1}", "W.near = {on = true, radius = 25}", "GAME.dangers = function() error('x') end",
                "W.site.jobs = nil"):
        lua, env, W, act = world()
        assert act(id=5).ok
        lua.execute("local env, s = ... assert(load(s, 's', 't', env))()", env, how)
        W.run(50)
        assert not W.inn[2] and env.section().now is None and not len(W.tiles), how
    lua, env, W, act = world()
    assert act(id=5).ok
    W.run(2350)
    assert W.inn[2]
    W.run(100)
    assert not W.inn[2] and "two days" in env.section().last.why


@test("lua: nobody is called in danger, for a job taken or held up, from another walk group, or who is not free; a fault leaves nobody in it")
def _():
    lua, env, W, act = world()
    for how, back in (("alarm = true", "alarm = false"), ("danger = 2", "danger = 0"), ("shut = true", "shut = false"),
                      ("near = {on = true, radius = 25}", "near = {}"), ("site.jobs[1].flags.suspend = true", "site.jobs[1].flags.suspend = false"),
                      ("site.jobs[1].worker = {id = 9}", "site.jobs[1].worker = nil"), ("site.jobs[1].items[1].item.x = 200", "site.jobs[1].items[1].item.x = 30"),
                      ("site.jobs[1].items[1].item.held = true", "site.jobs[1].items[1].item.held = nil")):
        lua.execute(f"local W = ... W.{how}", W)
        assert not act(id=5).ok and not len(W.timers) and not W.made, how
        lua.execute(f"local W = ... W.{back}", W)
    # the work leash alone is no danger
    lua.execute("local W = ... W.near = {on = true, radius = 30} W.arr = {leash = {on = true, radius = 30}}", W)
    assert act(id=5, dry_run=True).unit == 2
    babe = W.unit(3, 15)
    babe.baby, babe.relationship_ids.Mother = True, 2
    assert act(id=5, dry_run=True).unit == 1
    W.units[1].burrows = lua.table_from([50, 60])
    assert "no free dwarf" in act(id=5).error
    W.units[1].burrows = lua.table_from([50])
    W.break_join = True
    r = act(id=5)
    assert not r.ok and "set up" in r.error and env.section().now is None and not len(W.tiles), dict(r)


@test("lua: loaded with one still called: let out; a dead watch starts again; called off by the switch")
def _():
    lua, env, W, act = world()
    assert act(id=5).ok
    W.dead_timer = True
    n = len(W.timers)
    env.ensure()
    assert len(W.timers) == n + 1
    env.loaded()
    assert not W.inn[2] and env.section().last.why == "the game was loaded"
    assert act(id=5).ok and act(stop=True).ok and not W.inn[2] and not act(stop=True).ok


def report(rows, **kw):
    return {"built_watch": {"n": len(rows), "list": rows}, "lone_builder": {"calls": 0}, **kw}


WELL = {"id": 1403, "kind": "Well", "days": 97, "reach": True, "x": 68, "y": 123, "e": 42}


def ask(s, mem=None, now=10 ** 6, **cfg):
    mem = mem or SimpleNamespace(ext={"lone_builder": {}})
    p, n = [], []
    F.lone_builder_rule(s, SimpleNamespace(cfg={**PLANNER_CONFIG, **cfg}, memory=mem, now=now), p, n)
    return [x.action for x in p], n, mem


@test("brain: fort B's well of 97 days: one is called; tried three times, then a month's rest; what more hands can't mend is left")
def _():
    from switches_off import TRIAL
    assert PLANNER_CONFIG["lone_builder_on"] is False and "lone_builder_on" in TRIAL
    a, _, m = ask(report([{"id": 2, "kind": "Workshop", "days": 300, "reach": True}, WELL]))
    assert a == [{"type": "lone_builder", "id": 1403}]
    for r in ({"days": 5}, {"worker": True}, {"reach": False}, {"kept": "site"}, {"planned": True}, {"suspended": True}, {"kind": "Statue"},
              {"kind": "Door"}, {"back": 2, "back_why": "dangerous terrain"}):
        assert ask(report([{**WELL, **r}]))[0] == [], r
    assert ask(report([WELL], civ_alert=True))[0] == [] and ask(report([WELL], near_gates={"on": True}))[0] == []
    now, days = 10 ** 6, []
    for d in range(60):
        a, _, m = ask(report([WELL]), m, now + d * DAY)
        if a:
            days.append(d)
            F.record(a[0], {"ok": True}, m, now + d * DAY)
    assert days == [0, 3, 6, 34, 37, 40], days
    F.record({"type": "lone_builder", "id": 9}, {"ok": False, "rejected": True}, m, now)
    assert "9" not in m.ext["lone_builder"]["tried"]


@test("brain: off lets out whoever is called; the journal once a call; the effect by the map")
def _():
    s = report([WELL])
    s["lone_builder"].update(now={"unit": 2, "kind": "Well"}, last={"building": 5, "kind": "Well", "tick": 9, "why": "built", "built": True, "ticks": 700})
    p, m = [], SimpleNamespace(ext={})
    F.off(s, None, p, [])
    assert p[0].action == {"type": "lone_builder", "stop": True}
    assert len(F.journal(s, m)) == 1 and F.journal(s, m) == []
    a = {"type": "lone_builder", "id": 1403}
    assert EF.stands({}, s, a, {}) is False and EF.stands({}, report([]), a, {}) is True and EF.stands({}, {}, a, {}) is None
    gone = report([])
    gone["built_watch"]["gone"] = [{"id": 1403}]
    assert EF.stands({}, gone, a, {}) is False and EF.waiting(s) == 1


@test("a site past the near-gates burrow is told so (game 2: 47 held within 25 tiles, the well 42 out), and not asked first")
def _():
    assert "near-gates burrow" in pb.blocker({**WELL, "kept": "site"})[1] and "2 of its parts" in pb.blocker({**WELL, "kept": "parts", "kept_parts": 2})[1]
    s = {"finished": {"mode": True, "pieces": {}}, "built_watch": {"n": 1, "list": [{**WELL, "kept": "site"}]}}
    assert FF.unbuilt(s)[0]["held"] is True
    need_lua()
    import test_106_built as TB
    lua, env, W = TB.lua_watch()
    b = W.add(1, "Bed", 10)
    lua.execute("""local env, b = ... env.dfhack.burrows = {isAssignedTile = function(bw, p) return p.x < bw.most end}
      env.dfhack.items = {getPosition = function(it) return it.x, 5, 3 end} b.jobs[1].items = {{item = {x = 5}}, {item = {x = 40}}}""", env, b)
    j = b.jobs[1]
    assert env.kept_from(b, j, lua.table_from({"most": 8})) == "site"
    assert tuple(env.kept_from(b, j, lua.table_from({"most": 20}))) == ("parts", 1)
    assert env.kept_from(b, j, lua.table_from({"most": 50})) is None
    old = env.reqscript
    lua.execute("""local env = ... local was = env.reqscript
      env.reqscript = function(n) if n == 'ai-near-gates' then return {STATE_KEY = 'ng', BURROW_NAME = 'x'} end
        if n == 'ai-society' then return {find_burrow = function() return {most = 8} end} end return was(n) end""", env)
    assert old and list(env.watch().list.values())[0].kept is None
    W.saved.ng = lua.table_from({"on": True, "members": lua.table_from({"7": True})})
    assert list(env.watch().list.values())[0].kept == "site"


@test("the work leash takes in a site's parts let fall past it, not the site alone (else no member could take the job again)")
def _():
    need_lua()
    import test_106_arrivals as TA
    L, W, unit = TA.world(1000)
    unit(id=1, citizen=True, x=108, y=149, z=170)
    W.env.dfhack.maps.getTileFlags = L.eval("function(p) local o = p.z >= 160 return {outside = o, light = o} end")
    W.env.df["global"].world.buildings.all[1] = L.eval("""{x1 = 200, x2 = 200, y1 = 149, y2 = 149, z = 170, getType = function() return 9 end,
      getBuildStage = function() return 0 end, getMaxBuildStage = function() return 3 end,
      jobs = {{items = {{item = {pos = {x = 180, y = 149, z = 170}}}, {item = {pos = {x = 110, y = 149, z = 150}}}}}}}""")
    W.arm()
    r = W.F.FEATURE.actions.arrivals_leash(L.table_from({"on": True, "radius": 40}))
    assert r.reasons == 2 and W.tiles["200,149,170"] and W.tiles["180,149,170"] and not W.tiles["190,149,170"], dict(r)


if __name__ == "__main__":
    finish()
