"""(0.106 wood) Logs in reach all year: planner_labor's second cutter and wood
floor, brain/features/f_wood.py, lua/ai-feat-wood.lua, and what changed in
lua/ai-labor.lua and lua/ai-forestry.lua. The state is D's, 1 Hematite 250
(5 Dec run): 7 dwarves, 0 logs, two axes, one cutter, 6 felling jobs open; it
stood like that until winter.

    python tests/test_106_wood.py
"""

from __future__ import annotations

import copy
import gzip
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402
import features  # noqa: E402
from planner import Memory, PLANNER_CONFIG, note_cycle, plan, record  # noqa: E402
from planner_labor import wood_need  # noqa: E402

D250 = json.loads(gzip.decompress((ROOT / "tests/fixtures/f106/states/d-y250-summer.json.gz").read_bytes()))
SECTION = {"open": 6, "taken": 0, "suspended": 0, "near_open": 0, "far_open": 4, "near_trees": 30, "trees_removed": 0,
           "focus": 0, "focus_stale": 0, "on": True, "mode": "OnlySelectedDoesThis", "soldier_cutters": 0, "cutters": [{"id": 5, "axe": True, "job": "GatherPlants"}],
           "axes": {"all": 2, "claimed": 0, "held": 1, "free": 1, "far": 0}}


def state(days=0, **w):
    s = copy.deepcopy(D250)
    s["wood"] = {**copy.deepcopy(SECTION), **w}
    s["date"]["tick"] += days * 1200
    s["wall_time"] = 1000.0 + days * 15
    return s


def props(s, m=None, **cfg):
    old = {k: PLANNER_CONFIG[k] for k in cfg}
    PLANNER_CONFIG.update(cfg)
    try:
        p, notes = plan(copy.deepcopy(s), m or Memory())
    finally:
        PLANNER_CONFIG.update(old)
    return p, notes


def acts(p, kind):
    return [x.action for x in p if x.action.get("type") == kind]


def cutters_asked(p):
    return [a["count"] for a in acts(p, "assign_labor") if a["job"] == "woodcutting"]


@test("the feature loads; its rules and section are known")
def _():
    features.load()
    assert not features.ERRORS and "wood" in features.active(PLANNER_CONFIG), features.ERRORS


@test("D, summer 250 (real): 0 logs, 2 axes, 1 cutter: a second cutter; none with the switch off (the old rule)")
def _():
    assert cutters_asked(props(D250)[0]) == [1]
    assert cutters_asked(props(D250, wood_on=False)[0]) == []


@test("the floor counts logs in reach only, and beds, fuel and a mood; off: every log, two a dwarf")
def _():
    s = copy.deepcopy(D250)
    s["stocks"]["wood"], s["supplies"]["wood_reach"] = 291, 25           # D, winter 254: behind the gates
    wood, floor = wood_need(s, 99, PLANNER_CONFIG)
    assert wood == 25 and floor >= 2 * 99 + 3, (wood, floor)
    assert wood_need(s, 99, dict(PLANNER_CONFIG, wood_on=False)) == (291, 198)
    s["buildings"]["furnaces"] = {"WoodFurnace": 1}
    s["supplies"]["fuel"] = 50
    rich = wood_need(s, 99, PLANNER_CONFIG)[1]
    s["supplies"]["fuel"] = 0
    assert wood_need(s, 99, PLANNER_CONFIG)[1] == rich + 10


@test("wood short: the cutters on felling alone, near trees marked; off: neither")
def _():
    p, _n = props(state())
    assert acts(p, "wood_focus") == [{"type": "wood_focus", "on": True}], acts(p, "wood_focus")
    assert acts(p, "fell_near") == [{"type": "fell_near", "count": 3}], acts(p, "fell_near")
    p, _n = props(state(), wood_on=False)
    assert not acts(p, "wood_focus") and not acts(p, "fell_near")


@test("enough near marks or no near tree: none made")
def _():
    assert not acts(props(state(near_open=3))[0], "fell_near") and not acts(props(state(near_trees=0))[0], "fell_near")


@test("the switch is told to the bridge from the rule that always runs; off gives focused cutters back")
def _():
    assert not acts(props(state())[0], "wood_opts")
    assert acts(props(state(on=False))[0], "wood_opts") == [{"type": "wood_opts", "on": True}]
    assert acts(props(state(), wood_on=False)[0], "wood_opts") == [{"type": "wood_opts", "on": False}]
    assert acts(props(state(on=False, focus=1), wood_on=False)[0], "wood_opts")       # one flag failed: again
    assert not acts(props(state(on=False), wood_on=False)[0], "wood_opts")


@test("focused already: an alarm ends it and no new cutter is added in one; a cutter gone from the work is given back")
def _():
    on = dict(focus=1, cutters=[{"id": 5, "axe": True, "focus": True}, {"id": 6, "axe": True}])
    assert acts(props(state(**on))[0], "wood_focus") == [{"type": "wood_focus", "on": True}]
    s = state(**on)
    s["civ_alert"] = True
    assert acts(props(s)[0], "wood_focus") == [{"type": "wood_focus", "on": False}]
    s["civ_alert"] = None
    assert not acts(props(s)[0], "wood_focus")
    on["cutters"][1]["focus"] = True
    assert not acts(props(state(**on))[0], "wood_focus")
    assert acts(props(state(focus_stale=1, **on))[0], "wood_focus") == [{"type": "wood_focus", "on": True}]


@test("a woodcutters' detail set to everybody: nobody is focused or taken off it")
def _():
    s = state(mode="EverybodyDoesThis", cutters=[{"id": 5, "axe": True}, {"id": 6, "unfit": "miner"}])
    p, _n = props(s)
    assert not acts(p, "wood_focus") and not acts(p, "wood_crew")


@test("cavern logging: never proposed in an alarm, nor past a door whose state was not read")
def _():
    import planner_forestry as PF
    s = state()
    s["forestry"] = {"surface": {"trees": 3}, "cavern": {"trees": 9, "reachable": 9}, "inside": {}, "ai_marked": 0,
                     "ai_marked_unsafe": 0}
    s["threats"] = {"openings": {"list": [{"building": "Door", "built": True}]}}
    s["supplies"]["wood_reach"] = 17
    def go():
        out = []
        PF._cavern_logging_rule(s, Memory(), dict(PLANNER_CONFIG), 7, out, [])
        return [x.rule for x in out]
    s["civ_alert"] = False
    assert go() == ["cavern_logging"], go()
    s["civ_alert"] = True
    assert go() == []
    s["civ_alert"] = False
    del s["threats"]["openings"]["list"][0]["built"]
    assert go() == []


@test("an alarm, or one that could not be read: no tree marked, nobody put on felling")
def _():
    for v in (True, None):
        s = state()
        s["civ_alert"] = v
        p, n = props(s)
        assert not acts(p, "fell_near") and not acts(p, "wood_focus"), v
        assert any("while the alarm is up or can't be read" in x for x in n)


@test("the elves' quota near: no tree marked")
def _():
    s = state()
    s["diplomacy"].update(elves=True, tree_cap=25, trees_removed=20)
    m = Memory()
    m.tree_year = {"year": s["date"]["year"], "base": 0}
    assert not acts(props(s, m)[0], "fell_near")
    s["diplomacy"]["trees_removed"] = 12                                  # room for 8, 6 of them marked already
    assert acts(props(s, m)[0], "fell_near") == [{"type": "fell_near", "count": 2}]
    m.tree_year = None                                                    # this year's count not known
    assert not acts(props(s, m)[0], "fell_near")


@test("a section that failed or is missing: the feature proposes nothing")
def _():
    for bad in ({"error": "x"}, {}, None):
        s = state()
        s["wood"] = bad
        p, _n = props(s)
        assert not acts(p, "fell_near") and not acts(p, "wood_focus") and not acts(p, "wood_crew")


@test("the stall clock: 14 days with nothing felled is said and one more cutter named; a felled tree resets it")
def _():
    m = Memory()
    note_cycle(state(0), m)
    note_cycle(state(13), m)
    p, n = props(state(13), m)
    assert not any("no tree felled in" in x for x in n)
    note_cycle(state(15), m)
    p, n = props(state(15), m)
    assert any("no tree felled in 15 days with 6 marked" in x and "GatherPlants" in x for x in n), n
    assert acts(p, "wood_crew") == [{"type": "wood_crew", "want": 2}], acts(p, "wood_crew")
    note_cycle(state(16, trees_removed=1), m)
    assert not any("no tree felled in" in x for x in props(state(16, trees_removed=1), m)[1])


@test("an alarm's days don't count as a stall")
def _():
    m = Memory()
    note_cycle(state(0), m)
    s = state(20)
    s["civ_alert"] = True
    note_cycle(s, m)
    note_cycle(state(40), m)                                              # 20 days nobody looked, after an alarm
    assert not any("no tree felled in" in x for x in props(state(40), m)[1])
    note_cycle(state(55), m)
    assert any("no tree felled in 15 days" in x for x in props(state(55), m)[1])
    note_cycle(state(56, trees_removed=None), m)
    assert "at" not in m.ext["wood"]
    assert not any("no tree felled in" in x for x in props(state(56, trees_removed=None), m)[1])


@test("a cutter who is a miner too is replaced at once")
def _():
    p, _n = props(state(cutters=[{"id": 5, "axe": False, "unfit": "miner"}]))
    assert acts(p, "wood_crew") and "miner" in [x for x in p if x.rule == "wood_crew"][0].reason
    assert not acts(p, "wood_focus")                                      # nobody fit to put on it


@test("the focus ends with the wood in, with no tree marked, and after 28 days without a tree (then it rests)")
def _():
    on = dict(focus=1, cutters=[{"id": 5, "axe": True, "focus": True}])
    s = state(**on)
    s["supplies"]["wood_reach"] = 40
    assert not acts(props(s)[0], "wood_focus")                            # over the floor, under 1.5 of it: stays
    s["supplies"]["wood_reach"] = 200
    assert acts(props(s)[0], "wood_focus") == [{"type": "wood_focus", "on": False}]
    assert acts(props(state(open=0, **on), arrivals_birds_on=False)[0], "wood_focus") == [{"type": "wood_focus", "on": False}]
    m = Memory()
    note_cycle(state(0, **on), m)
    note_cycle(state(29, **on), m)
    p = [x for x in props(state(29, **on), m)[0] if x.rule == "wood_focus"]
    assert p and p[0].action["on"] is False and "no tree felled in 28 days" in p[0].reason, p
    record([(p[0], {"ok": True})], state(29, **on), m)
    note_cycle(state(40), m)
    assert not acts(props(state(40), m)[0], "wood_focus")
    note_cycle(state(60), m)
    assert acts(props(state(60), m)[0], "wood_focus") == [{"type": "wood_focus", "on": True}]


@test("fewer than two axes for the cutters: forged when there is a forge and bars, else said; unread: nothing")
def _():
    ax = {"all": 9, "claimed": 8, "held": 1, "free": 0, "far": 0}
    s = state(axes=ax)
    p, n = props(s)
    assert not [x for x in p if x.rule == "wood_axe"] and any("as soon as there is a forge" in x for x in n)
    s["buildings"].setdefault("workshops", {})["MetalsmithsForge"] = 1
    s.setdefault("military", {}).setdefault("gear", {})["bars"] = {"IRON": 5}
    p = [x for x in props(s)[0] if x.rule == "wood_axe"]
    assert p and p[0].action["recipe"] == "metal_battle_axe" and p[0].action["amount"] == 1, p
    s["wood"]["axes"]["unread"] = True
    assert not [x for x in props(s)[0] if x.rule == "wood_axe"]


# --- the game's half -------------------------------------------------------------------

need_lua()
from lupa.lua53 import LuaRuntime  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

FAKE = re.search(r'^FAKE = r"""(.*?)^"""', (ROOT / "tests/test_item10.py").read_text(encoding="utf-8"), re.S | re.M).group(1)
SETUP = r"""
local env, W, forestry_src, labor_src, feat_src, load_env = ...
local df, dfh = env.df, env.dfhack
W.walk_z[10] = true
for k, v in pairs({MINE = 20, CUTWOOD = 21, HUNT = 22}) do df.unit_labor[k] = v; df.unit_labor[v] = k end
df.job_type = {FellTree = 1, GatherPlants = 2, [1] = 'FellTree', [2] = 'GatherPlants'}
df.job_skill.AXE = 38
df.mood_type = {[-1] = 'None', [5] = 'Melancholy'}
df.global.plotinfo.trees_removed = 3
df.global.plotinfo.alerts = {civ_alert_idx = 0}
df.unit_labor._last_item = 22
W.site['ai-overseer/wood_opts'] = {on = true}
df.work_detail_mode = {[1] = 'EverybodyDoesThis', [3] = 'OnlySelectedDoesThis'}
W.detail = {name = 'Woodcutters', icon = -1, flags = {mode = 3}, allowed_labors = {[21] = true}, assigned_units = {}}
df.global.plotinfo.labor_info = {work_details = {W.detail}}
df.work_detail_icon_type = {}
df.global.plotinfo.equipment = {items_assigned = {WEAPON = {902}}, work_weapons = {901}}
local head, last = {}, nil
df.global.world.jobs = {list = head}
last = head
function W.job(x, y, worker) last.next = {item = {job_type = 1, pos = {x = x, y = y, z = 10}, flags = {suspend = false}, worker = worker}} last = last.next end
function W.last_job() return last.item end
df.global.world.items.other.WEAPON = {}
function W.axe(id, sub, holder)
  local d = {id = sub or 'ITEM_WEAPON_AXE_BATTLE', skill_melee = 38, minimum_size = sub == 'ITEM_WEAPON_AXE_GREAT' and 62500 or 42500}
  local it = {id = id, subtype = d, flags = {}, holder = holder}
  table.insert(df.global.world.items.other.WEAPON, it)
  return it
end
dfh.items.getHolderUnit = function(it) return it.holder end
dfh.items.getPosition = function() return 5, 5, 10 end
dfh.job = {getWorker = function(j) return j.worker end}
dfh.units.isChild = function() return false end
dfh.units.isBaby = function() return false end
dfh.units.getNoblePositions = function() return {} end
function W.dwarf(id, labors, squad)
  local u = W.citizen(id, {}, labors, {x = 5, y = 5, z = 10})
  u.military = {squad_id = squad or -1}; u.flags4 = {only_do_assigned_jobs = false}; u.flags1 = {caged = false, chained = false}
  u.mood = -1; u.inventory = {}; u.job = {}; u.social_activities = {}
  return u
end
df.unit = {find = function(id) for _, u in ipairs(W.units) do if u.id == id then return u end end end}
W.mods = {}
local old = env.reqscript
env.reqscript = function(n)
  if n == 'ai-builder' then return {surface_anchors = function() return {{x = 5, y = 5, z = 10}} end, registry_report = function() return {} end,
                                    clearing_spots = function() return {} end} end
  return W.mods[n] or old(n)
end
for n, src in pairs({['ai-forestry'] = forestry_src, ['ai-labor'] = labor_src, ['ai-feat-wood'] = feat_src}) do
  local e = setmetatable({}, {__index = env})
  assert(load(src, n, 't', e))()
  W.mods[n] = e
end
W.mods['ai-labor'].report_citizens = nil
return W.mods['ai-feat-wood'], W.mods['ai-labor'], W.mods['ai-forestry']
"""


def fort():
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, w = lua.execute(FAKE, module_src("ai-forestry.lua"))
    raw = [(ROOT / "lua" / f).read_text(encoding="utf-8") for f in ("ai-forestry.lua", "ai-labor.lua", "ai-feat-wood.lua")]
    feat, labor, forestry = lua.execute(SETUP, env, w, *raw)
    w.tile(5, 5, 10, lua.table_from({"outside": True}))
    return lua, env, w, feat, labor, forestry


def tree(lua, w, x, y=5, **o):
    return w.tree(x, y, 10, lua.table_from({"outside": True, **o}))


def call(lua, fn, **a):
    return fn(lua.table_from(a))


@test("lua: the nearest reachable trees are marked, not the grove's, not near a danger; a dry run marks none")
def _():
    lua, env, w, feat, _l, _f = fort()
    w.dwarf(1, lua.table_from([]))
    for x in (40, 20, 12, 200):
        tree(lua, w, x)
    w.site["ai-overseer/forestry"] = lua.eval("{marked = {}, grove = {x1 = 10, y1 = 1, x2 = 14, y2 = 9, z = 10}}")
    r = call(lua, feat.fell_near, count=2, dry_run=True)
    assert r.ok and list(r.trees.values()) == ["20,5,10", "40,5,10"] and w.tiles["20,5,10"].dig == "No", dict(r)
    r = call(lua, feat.fell_near, count=1)
    assert r.ok and w.tiles["20,5,10"].dig == "Default" and w.tiles["12,5,10"].dig == "No", dict(r)
    w.dangers[1] = lua.eval("{x = 45, y = 5, z = 10}")
    r = call(lua, feat.fell_near, count=1)
    assert not r.ok and "near a danger" in r.error, dict(r)


@test("lua: an alarm in the game now, or one that can't be read, stops marking and focus; giving back still goes")
def _():
    lua, env, w, feat, _l, _f = fort()
    w.dwarf(1, lua.table_from(["CUTWOOD"]))
    tree(lua, w, 20)
    p = env.df["global"].plotinfo
    for bad in ("{civ_alert_idx = 1}", "nil"):
        p.alerts = lua.eval(bad)
        assert not call(lua, feat.fell_near, count=1).ok and not call(lua, feat.focus, on=True).ok
        assert call(lua, feat.focus, on=False).ok
    p.alerts = lua.eval("{civ_alert_idx = 0}")
    assert call(lua, feat.fell_near, count=1).ok


@test("lua: a hundred trees nobody can walk to don't hide one behind them; suspended jobs don't fill the near ones")
def _():
    lua, env, w, feat, _l, forestry = fort()
    w.dwarf(1, lua.table_from(["CUTWOOD"]))
    for i in range(100):
        tree(lua, w, 7 + i % 20, 10 + 3 * (i // 20))
    tree(lua, w, 40, 5)
    forestry.tree_reachable = lua.eval("function(_, x) return x == 40 end")
    w.job(40, 5, None)
    assert feat.report().near_trees == 1 and feat.report().near_open == 1
    lua.execute("local w = ...; w.last_job().flags.suspend = true", w)
    assert feat.report().near_open == 0


@test("lua: a tree with an open felling job (its tile's mark cleared by DF) is not picked again: the next one is marked")
def _():
    lua, env, w, feat, _l, forestry = fort()
    w.dwarf(1, lua.table_from(["CUTWOOD"]))
    for x in (12, 14, 20):
        tree(lua, w, x)
    lua.execute("""local env, w = ...                    -- Designations.cpp, 53.17-r1: a mark or a job on the tile
      local D, plain = env.dfhack.designations, env.dfhack.designations.markPlant
      function D.canMarkPlant(p)
        if w.tiles[('%d,%d,%d'):format(p.pos.x, p.pos.y, p.pos.z)].dig ~= 'No' then return false end
        local l = env.df.global.world.jobs.list.next
        while l do if l.item.pos.x == p.pos.x and l.item.pos.y == p.pos.y then return false end l = l.next end
        return true
      end
      function D.markPlant(p) if not D.canMarkPlant(p) then return false end plain(p) return true end""", env, w)
    w.job(12, 5, None)
    w.job(14, 5, None)
    assert feat.report().near_open == 2 and feat.report().near_trees == 1
    r = call(lua, feat.fell_near, count=1)
    assert r.ok and list(r.trees.values()) == ["20,5,10"], dict(r)
    r = call(lua, feat.fell_near, count=1)
    assert not r.ok and "no unmarked tree" in r.error, dict(r)


@test("lua: cavern logging goes past the nearest trees when they take no mark")
def _():
    lua, env, w, _feat, _l, forestry = fort()
    w.dwarf(1, lua.table_from([]))
    for x in (12, 14, 20):
        tree(lua, w, x, subterranean=True, outside=False)
    lua.execute("""local env = ...
      local D, plain = env.dfhack.designations, env.dfhack.designations.markPlant
      function D.markPlant(p) if p.pos.x < 20 then return false end plain(p) return true end""", env)
    r = forestry.cavern_logging(1, False)
    assert r.ok and r.marked == 1 and w.tiles["20,5,10"].dig == "Default", dict(r)


@test("lua: focus marks only the fit cutters and gives back only those")
def _():
    lua, env, w, feat, _l, _f = fort()
    a, b, c = w.dwarf(1, lua.table_from(["CUTWOOD"])), w.dwarf(2, lua.table_from(["CUTWOOD", "MINE"])), \
        w.dwarf(3, lua.table_from(["CUTWOOD"]))
    c.flags4.only_do_assigned_jobs = True                                 # the player's own
    r = call(lua, feat.focus, on=True)
    assert r.ok and a.flags4.only_do_assigned_jobs and not b.flags4.only_do_assigned_jobs, dict(r)
    assert feat.report().focus == 1
    assert call(lua, feat.focus, on=False).ok
    assert not a.flags4.only_do_assigned_jobs and c.flags4.only_do_assigned_jobs
    assert not call(lua, feat.focus, on="yes").ok
    assert call(lua, feat.focus, on=True).ok
    a.status.labors[21] = None                                            # he mines now
    assert feat.report().focus_stale == 1
    w.dwarf(4, lua.table_from(["CUTWOOD"]))
    assert call(lua, feat.focus, on=True).ok and not a.flags4.only_do_assigned_jobs and feat.report().focus_stale == 0
    r = call(lua, feat.opts, on=False)
    assert r.ok and feat.report().focus == 0 and feat.report().on is False
    w.detail.flags.mode = 1
    assert not call(lua, feat.focus, on=True).ok                          # everybody cuts: nobody marked


@test("lua: a cutter whose labours another rule recomputed while he was marked gets everybody's work back with the mark")
def _():
    lua, env, w, feat, labor, _f = fort()
    lua.execute("""
      local env, W = ...
      local df = env.df
      df.unit_labor.PLANT = df.unit_labor.PLANT or 19
      df.unit_labor[df.unit_labor.PLANT] = 'PLANT'
      W.PLANT = df.unit_labor.PLANT
      df.work_detail_mode.EverybodyDoesThis, df.work_detail_mode.OnlySelectedDoesThis = 1, 3
      W.detail.assigned_units = {1}
      table.insert(df.global.plotinfo.labor_info.work_details,
                   {name = 'Planters', icon = -1, flags = {mode = 3}, allowed_labors = {[W.PLANT] = true}, assigned_units = {}})
      -- the game: "everybody" but for a marked one; "only selected": the members
      env.dfhack.units.setAutomaticProfessions = function(u)
        u.status.labors = {}
        for _, d in ipairs(df.global.plotinfo.labor_info.work_details) do
          local on = d.flags.mode == 1 and not u.flags4.only_do_assigned_jobs
          for _, id in ipairs(d.assigned_units) do if d.flags.mode == 3 and id == u.id then on = true end end
          if on then for l in pairs(d.allowed_labors) do u.status.labors[l] = true end end
        end
      end
      W.site['ai-overseer/narrowed'] = {farming = true}""", env, w)
    a = w.dwarf(1, lua.table_from(["CUTWOOD", "PLANT"]))
    assert call(lua, feat.focus, on=True).ok
    r = labor.widen("farming", False)                                     # the free-time rule: everybody plants again
    assert r.ok, dict(r)
    assert a.status.labors[21] and not a.status.labors[w.PLANT]           # (on felling alone: as meant)
    assert call(lua, feat.focus, on=False).ok
    assert a.status.labors[21] and a.status.labors[w.PLANT], "left with felling alone for good"


@test("lua: the report: jobs open, taken and near; axes held, claimed, free; no training or great axe")
def _():
    lua, env, w, feat, labor, _f = fort()
    a = w.dwarf(1, lua.table_from(["CUTWOOD"]))
    w.dwarf(4, lua.table_from(["CUTWOOD"]), 7)
    tree(lua, w, 20)
    tree(lua, w, 30)
    w.job(30, 5, None)
    w.job(200, 5, a)
    ax = w.axe(901, None, a)
    a.inventory = lua.table_from([lua.table_from({"item": ax})])
    w.axe(902), w.axe(903), w.axe(904, "ITEM_WEAPON_AXE_TRAINING"), w.axe(905, "ITEM_WEAPON_AXE_GREAT")
    r = feat.report()
    assert (r.open, r.taken, r.near_open, r.far_open, r.near_trees, r.trees_removed) == (2, 1, 1, 1, 2, 3), dict(r)
    assert (r.axes.all, r.axes.held, r.axes.claimed, r.axes.free) == (3, 1, 1, 1), dict(r.axes)
    assert len(r.cutters) == 1 and r.cutters[1].axe is True and r.soldier_cutters == 1


@test("lua: a grove with a few boulders in it is kept (A, B, E, F had none in five years); a building still bars it")
def _():
    for spoil, on, ok in (("shape = 'BOULDER'", True, True), ("shape = 'BOULDER'", False, False),
                          ("building = 'Building'", True, False)):
        lua, env, w, feat, _l, forestry = fort()
        w.site["ai-overseer/wood_opts"] = lua.table_from({"on": on})
        for x in range(10, 40):
            for y in range(0, 12):
                w.tile(x, y, 10, lua.table_from({"outside": True}))
        for x in (24, 25, 26):
            w.sapling(x, 5, 10)
        for y in (3, 7):
            w.tile(25, y, 10, lua.eval("{outside = true, %s}" % spoil))
        r = forestry.keep_grove(True)
        assert bool(r.ok) is ok, (spoil, dict(r))


if __name__ == "__main__":
    finish()
