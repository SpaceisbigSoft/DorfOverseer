"""(0.109.1 moods) What the strange moods of 23-24 Dec 2026 died for: silk and raw green glass never asked
of the liaison, any glass counted and bought as green, and a mood's workshop suspended for ever over a
smoothing mark (DFHack's suspendmanager: "Waiting for carve/smooth/engrave").

    python tests/test_1091_moods.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, make_test, need_lua, test  # noqa: E402
import test_world as TW  # noqa: E402  (its fake meeting screen)

import planner_mood_kit as MK  # noqa: E402
import planner_moods as PM  # noqa: E402
from digest import normalize  # noqa: E402
from features import f_marks as FM  # noqa: E402
from lua_modules_util import module_src  # noqa: E402
from planner import PLANNER_CONFIG as CFG, Memory  # noqa: E402
from planner_core import abs_tick  # noqa: E402
from planner_world import _meeting_answer_rule  # noqa: E402

lua_test = make_test(before=need_lua)
DAY = 1200


def fort(**stock):
    s = normalize({"date": {"year": 253, "tick": 210000, "season": "autumn"}, "dwarves": {"total": 55, "adults": 50}})
    s["supplies"].update(sand_layers=[], sand_bags=0, sand_zones=0)
    s["mood_stock"] = dict({"silk": 0, "yarn": 5, "plant": 5, "leather": 9, "bars": 9, "logs": 9, "bones": 9, "rough": 9,
                            "cut": 9, "blocks": 9, "glass": 0}, **stock)
    return s


# --- the liaison ---------------------------------------------------------------------------

@test("reserve 0 and the liaison's Requests screen: silk and raw glass asked first, by the rule and by the main loop")
def _():
    s, m = fort(), Memory()
    MK.note_cycle(s, m, CFG)
    a = MK.liaison_action()
    assert a["type"] == "answer_meeting" and a["first"] == ["ClothSilk", "ThreadSilk", "Glass"], a
    s["world"] = {"meeting": {"open": True, "requests": True, "civ": "x", "topic": "ImportAgreement", "buttons": ["Done"]}}
    s["unattended"] = True
    props = []
    _meeting_answer_rule(s, CFG, props, [], m)
    assert props[0].action["first"] == a["first"] and {"ClothSilk", "Glass"} <= set(props[0].action["wishes"]), props
    s["mood_stock"].update(yarn=0, leather=1)
    assert {"ClothYarn", "Leather"} <= set(MK.liaison_first(s, CFG))


@test("the liaison: asked before the first cycle too; off with moods_liaison_on, with moods_on; a reserve of 0 stays off")
def _():
    MK._LIAISON["first"] = None
    assert "Glass" in MK.liaison_action()["first"]
    s = fort()
    for k in ("moods_liaison_on", "moods_on"):
        MK.note_cycle(s, Memory(), dict(CFG, **{k: False}))
        assert MK.liaison_action() == {"type": "answer_meeting", "barony": True}, k      # (0.110: a barony is taken)
    assert "Glass" not in MK.liaison_first(s, dict(CFG, reserve_green_glass=0))


@lua_test("the Requests screen: the moods' goods at 4, the usual wishes still at 2, the player's own kept, what isn't sold said")
def _():
    env, G = TW.world(TW.MEETING + r"""
local d = df.global.game.main_interface.diplomacy
d.taking_requests = true
d.taking_requests_tablist = G.vec({0, 2, 5})
local prio = {}
prio[0] = G.vec({0, 0}); prio[2] = G.vec({0, 1}); prio[5] = G.vec({0})
d.environment.dipev.sell_requests = {priority = prio}
G.focus = 'dwarfmode/Diplomacy/Requests'
""")
    r = env.answer_meeting(TW.LUA.table_from({"first": TW.LUA.table_from(["ClothSilk", "Glass"])}))
    pr = getattr(env.df, "global").game.main_interface.diplomacy.environment.dipev.sell_requests.priority
    assert [pr[2][0], pr[2][1]] == [4, 1] and [pr[0][0], pr[0][1], pr[5][0]] == [2, 2, 2], r
    assert r.wishes_ticked == 4 and r.first == "ClothSilk", dict(r)


# --- the caravans ----------------------------------------------------------------------------

@test("a caravan and no mood: silk cloth and raw green glass are on the list, sand on the map or none")
def _():
    for sand in ([], ["SAND_TAN"]):
        s = fort()
        s["supplies"]["sand_layers"] = sand
        w = {x["key"]: x["count"] for x in MK.stock_wants(s, CFG)}
        assert w == {"CLOTH:SILK": 5, "ROUGH:GLASS:GREEN": 4}, w      # (0.110 1.12) 3 and 3 before: some are put by


@test("a mood's glass is asked by its own kind")
def _():
    s = fort()
    for mat, key in (("green glass", "ROUGH:GLASS:GREEN"), ("crystal glass", "ROUGH:GLASS:CRYSTAL"), ("glass", "ROUGH:GLASS")):
        s["moods"] = {"list": [{"unit_id": 1, "craft": True, "workshop": "GlassFurnace", "skill": "GLASSMAKER",
                                "missing": [{"item": "ROUGH", "material": mat, "quantity": 2, "avail": {"reach": 0}}]}]}
        assert PM.mood_trade_wants(s) == [{"key": key, "count": 2}], mat


def lua_fn(src, name, L, env=""):
    i = src.index("function " + name)
    return L.execute(env + "\n" + src[i:src.index("\nend", i) + 4] + f"\nreturn {name}")


@lua_test("the deal: ROUGH:GLASS:GREEN takes green glass only (A 253, 254, F 254: crystal bought for it); ROUGH:GLASS any")
def _():
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    match = lua_fn(module_src("ai-trade.lua"), "want_matches", L)
    c = lambda sub: L.table_from({"cat": "ROUGH:GLASS", "sub": sub})   # noqa: E731
    assert match("ROUGH:GLASS:GREEN", c("green")) and not match("ROUGH:GLASS:GREEN", c("crystal"))
    assert match("ROUGH:GLASS", c("crystal")) and not match("ROUGH", c("green"))
    assert not match("ROUGH:GLASS:GREEN", L.table_from({"cat": "ROUGH"}))
    assert match("CLOTH:SILK", L.table_from({"cat": "CLOTH", "sub": "silk"}))
    fib = lua_fn(module_src("ai-trade.lua"), "fibre_of", L, "df = {item_type = {[1] = 'ROUGH'}} "
                 "dfhack = {matinfo = {decode = function(i) return {getToken = function() return i.t end} end}} FIBRE_TYPES = {}")
    it = lambda t: L.execute(f"return {{t = '{t}', getType = function() return 1 end}}")   # noqa: E731
    assert fib(it("GLASS_CRYSTAL")) == "crystal" and fib(it("GLASS_GREEN:NONE")) == "green" and fib(it("INORGANIC:RUBY")) is None


# --- a building over a smoothing mark ----------------------------------------------------------

GAME = r"""
local src = ...
local G = {t = 100000, tiles = {}, removed = 0, asked = {}, site = {}, halted = false}
local env = setmetatable({}, {__index = _G})
local function key(x, y, z) return x .. ',' .. y .. ',' .. z end
G.key = key
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.LINKS = {}
local list = {all = {}, other = {FURNACE_ANY = {}, WORKSHOP_ANY = {}}}
env.df = {global = {world = {jobs = {list = {}}, buildings = list}},
  job_type = {[1] = 'ConstructBuilding', [2] = 'SmoothFloor', [3] = 'Dig'},
  furnace_type = {[3] = 'GlassFurnace'}, workshop_type = {[1] = 'Leatherworks'}, unit_labor = {[20] = 'LEATHER'}}
env.dfhack = {maps = {getTileFlags = function(p)
      local t = G.tiles[key(p.x, p.y, p.z)]
      if not t then t = {d = {smooth = 0, dig = 0}, o = {}}; G.tiles[key(p.x, p.y, p.z)] = t end
      return t.d, t.o end},
  job = {getWorker = function(j) return j.worker end,
         removeJob = function(j)          -- the worst case: DF puts the mark back
           G.removed = G.removed + 1
           local prev, l = env.df.global.world.jobs.list, env.df.global.world.jobs.list.next
           while l do if l.item == j then prev.next = l.next else prev = l end; l = l.next end
           G.tiles[key(j.pos.x, j.pos.y, j.pos.z)].d.smooth = 1 end},
  units = {isAdult = function() return true end}}
local mods = {
  ['ai-util'] = {abs_tick = function() return G.t end, site_get = function(k, d) return G.site[k] or d end,
                 site_put = function(k, v) G.site[k] = v return true end,
                 citizens = function() return G.folk or {} end},
  ['ai-status'] = {is_halted = function() return G.halted end},
  ['ai-labor'] = {job_labor = function() return 20 end},
  ['ai-feat-donow'] = {want = function(c, jobs) table.insert(G.asked, {c, jobs[1]}) return {first = 1, waiting = 0, already = 0} end},
  ['ai-feat-built'] = {unfinished = function(b) return not b.done end, kind_of = function(b) return b.kind end,
                       trap_of = function(b) return b.trap end}}
env.reqscript = function(n) return mods[n] or error('no script ' .. n) end
function G.addjob(j)
  env.df.global.world.jobs.list.next = {item = j, next = env.df.global.world.jobs.list.next}
  return j
end
function G.build(id, kind, x, y, w, o)
  local b = {id = id, kind = kind, type = o and o.type, trap = o and o.trap, mat_type = o and o.mat or 0,
             x1 = x, x2 = x + w - 1, y1 = y, y2 = y + w - 1, z = 1, centerx = x, centery = y,
             jobs = {{job_type = 1, flags = {suspend = true}, pos = {x = x, y = y, z = 1}}}}
  table.insert(list.all, b)
  if kind == 'Furnace' then table.insert(list.other.FURNACE_ANY, b) end
  if kind == 'Workshop' then table.insert(list.other.WORKSHOP_ANY, b) end
  return b
end
function G.mark(x, y, f)
  local d, o = env.dfhack.maps.getTileFlags({x = x, y = y, z = 1})
  if f == 'dig' then d.dig = 1 elseif f == 'track' then o.carve_track_north = true else d.smooth = 1 end
end
function G.smooth(x, y) return env.dfhack.maps.getTileFlags({x = x, y = y, z = 1}).smooth end
assert(load(src, 'ai-feat-marks', 't', env))()
return G, env
"""


def game():
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    G, M = L.execute(GAME, (ROOT / "lua" / "ai-feat-marks.lua").read_text(encoding="utf-8"))
    return NS(L=L, G=G, M=M, o=lambda **k: L.table_from(k))


def look(g, days=1):
    for _ in range(days):
        g.G.t += DAY
        g.M.ensure()


@lua_test("F's glass furnace (298 days suspended over a smoothing mark): the mark goes after a day; a bed's after 14")
def _():
    g = game()
    g.G.build(471, "Furnace", 10, 10, 3, g.o(type=3))
    g.G.build(515, "Trap", 30, 30, 1, g.o(trap="Lever"))
    g.G.build(539, "Bed", 20, 20, 1)
    for x, y in ((11, 12), (30, 30), (20, 20), (50, 50)):
        g.G.mark(x, y)
    look(g)
    assert g.G.smooth(11, 12) == 1 and g.M.report().waiting == 3
    look(g)
    assert g.G.smooth(11, 12) == 0 == g.G.smooth(30, 30) and g.G.smooth(20, 20) == 1, "the furnace and the lever at once"
    look(g, 12)
    assert g.G.smooth(20, 20) == 1
    look(g)
    assert g.G.smooth(20, 20) == 0 and g.G.smooth(50, 50) == 1 and g.M.report().cleared == 3


@lua_test("left alone: a wall, one waiting for parts, one not suspended, a dig or track mark, a dwarf smoothing there; halted; off")
def _():
    def case(kind="Bed", opts=None, extra=None):
        g = game()
        b = g.G.build(1, kind, 5, 5, 1, g.o(**(opts or {})))
        g.G.mark(5, 5)
        if extra:
            extra(g, b)
        look(g, 40)
        return g.G.smooth(5, 5)
    smoother = lambda g, b: g.G.addjob(g.L.execute(   # noqa: E731
        "return {job_type = 2, pos = {x = 5, y = 5, z = 1}, worker = {}}"))
    assert case() == 0
    assert case("Construction") == 1 and case(opts={"mat": -1}) == 1
    assert case(extra=lambda g, b: setattr(b.jobs[1].flags, "suspend", False)) == 1
    assert case(extra=lambda g, b: g.G.mark(5, 5, "dig")) == 1 and case(extra=lambda g, b: g.G.mark(5, 5, "track")) == 1
    assert case(extra=smoother) == 1
    assert case(extra=lambda g, b: setattr(g.G, "halted", True)) == 1
    assert case(extra=lambda g, b: g.M.mode(g.o(on=False))) == 1


@lua_test("a smoothing job nobody is on goes with its mark, though DF puts the mark back")
def _():
    g = game()
    g.G.build(1, "Workshop", 5, 5, 3, g.o(type=1))
    g.G.mark(6, 6)
    g.G.addjob(g.L.execute("return {job_type = 2, pos = {x = 6, y = 6, z = 1}}"))
    look(g, 2)
    assert g.G.removed == 1 and g.G.smooth(6, 6) == 0


@lua_test("shop_hurry: the mood's furnace let go and first; nobody with the labour said; parts, a builder and none said")
def _():
    g = game()
    b = g.G.build(471, "Furnace", 10, 10, 3, g.o(type=3))
    g.G.mark(11, 11)
    r = g.M.hurry(g.o(kind="GlassFurnace", dry_run=True))
    assert r.ok and r.marked and g.G.smooth(11, 11) == 1 and len(g.G.asked) == 0
    r = g.M.hurry(g.o(kind="GlassFurnace"))
    assert r.ok and r.let_go and r.first and b.jobs[1].flags.suspend is False and g.G.smooth(11, 11) == 0, dict(r)
    assert g.G.asked[1][1] == "shops" and r.labour is None
    b.jobs[1].worker = g.o()
    assert g.M.hurry(g.o(kind="GlassFurnace")).waiting
    assert "no Jewelers waits" in g.M.hurry(g.o(kind="Jewelers")).error
    w = g.G.build(477, "Workshop", 20, 20, 3, g.o(type=1, mat=-1))
    g.G.mark(20, 20)
    r = g.M.hurry(g.o(kind="Leatherworks"))
    assert r.ok and r.parts and not r.let_go and w.jobs[1].flags.suspend and r.holders == 0 and r.labour == "LEATHER", dict(r)


def mood_fort():
    s = fort()
    s["moods"] = {"list": [{"unit_id": 9, "name": "Tulon", "mood": "Fey", "craft": True, "skill": "GLASSMAKER", "missing": []}]}
    s["built_watch"] = {"list": [{"id": 471, "kind": "Furnace", "days": 3, "suspended": True}]}
    return s


def ctx(m, **cfg):
    return NS(cfg=dict(CFG, **cfg), memory=m, traits={}, citizens=55, rules={}, now=0)


@test("a mood and its furnace placed, unbuilt: hurried at once, again after a day, the labour given; none once it stands")
def _():
    s, m, props = mood_fort(), Memory(), []
    m.mood_help = {"shop_placed": {"GlassFurnace": abs_tick(s)}}
    FM.hurry_rule(s, ctx(m), props, [])
    assert [p.action for p in props] == [{"type": "shop_hurry", "kind": "GlassFurnace"}] and props[0].rule == "mood", props
    assert props[0].priority == 0
    m.ext["marks"] = {}
    FM.record(props[0].action, {"ok": True, "labour": "GLASSMAKER", "holders": 0}, m, abs_tick(s))
    props = []
    FM.hurry_rule(s, ctx(m), props, [])
    assert [p.action["type"] for p in props] == ["assign_labor"], props
    FM.record(props[0].action, {"ok": True}, m, abs_tick(s))
    s["date"]["tick"] += DAY
    props = []
    FM.hurry_rule(s, ctx(m), props, [])
    assert [p.action["type"] for p in props] == ["shop_hurry"], props
    s["buildings"]["furnaces"] = {"GlassFurnace": 1}
    props = []
    FM.hurry_rule(s, ctx(m), props, [])
    assert not props
    s = mood_fort()
    s["moods"] = {"list": []}
    FM.hurry_rule(s, ctx(m), props, [])
    assert not props


@test("plan(): the hurry goes out in a full cycle; marks_on off: nothing, and the bridge told")
def _():
    from planner import plan
    from test_world import BASE
    s, m = copy.deepcopy(BASE), Memory()
    s.update({k: mood_fort()[k] for k in ("moods", "built_watch")})
    s["buildings"]["furnaces"].pop("MagmaGlassFurnace")
    m.mood_help = {"shop_placed": {"GlassFurnace": abs_tick(s)}}
    s["marks"] = {"mode": True}
    acts = [p.action for p in plan(s, m)[0]]
    assert {"type": "shop_hurry", "kind": "GlassFurnace"} in acts, acts
    acts = [p.action for p in plan(s, m, dict(CFG, marks_on=False))[0]]
    assert not [a for a in acts if a["type"] == "shop_hurry"] and {"type": "marks_mode", "on": False} in acts, acts


finish()
