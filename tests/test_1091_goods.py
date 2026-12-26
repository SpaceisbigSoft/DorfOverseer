"""(0.109.1 goods) The night of 24 Dec: quires without a kiln;
books nobody carried; bolts put first when nearly out; the war reserve grown with the squad; shoes that fit.

    python tests/test_1091_goods.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test, need_lua  # noqa: E402

import features  # noqa: E402
import planner_bolts as PB  # noqa: E402
import planner_clothes as PC  # noqa: E402
import planner_paper as PP  # noqa: E402
import planner_quiet as PQ  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG as CFG, abs_tick  # noqa: E402
from planner_industry_stone import _kiln_rules  # noqa: E402
from planner_society import _comfort_rules  # noqa: E402

features.load()
from features import f_orders  # noqa: E402
DAY = 1200
RX = {"slurry": {"code": "S", "shops": ["Quern"], "inputs": 300}, "press": {"code": "P", "shops": ["ScrewPress"], "inputs": 0},
      "scroll": {"code": "R", "shops": ["Craftsdwarfs"]}, "codex": {"code": "B", "shops": ["Craftsdwarfs"]}}


def ctx(mem=None, **cfg):
    return SimpleNamespace(memory=mem or Memory(), cfg={**CFG, **cfg}, traits={}, citizens=98, rules={}, now=0)


def fort(sheets=2, stuck=0, piles=0, kiln=False, **paper):
    """F at 257 spring: gypsum, no kiln, two sheets in store."""
    return {"date": {"year": 257, "season": "spring", "tick": 60 * DAY}, "dwarves": {"total": 98}, "orders": [], "projects": {"open": []},
            "locations": {"list": [
                {"id": 2, "type": "HOSPITAL", "have": {"powder": 0}, "want": {"powder": 750}, "short": ["powder"]},
                {"id": 4, "type": "LIBRARY", "have": {"paper": 0}, "want": {"paper": 10}, "short": ["paper"], "books": 0}]},
            "supplies": {"gypsum": 12, "calcium_carbonate": 1, "sheets": sheets, "blank_quires": 0, "empty_bags": 24, "fuel": 57,
                         "buckets": 9, "hides": 0},
            "buildings": {"workshops": {"Craftsdwarfs": 8, "Tanners": 1, "Quern": 1, "ScrewPress": 1, "Kitchen": 1, "Still": 3},
                          "furnaces": {"Kiln": 1} if kiln else {"Smelter": 3}},
            "stocks": {"prepared_meals": 5000, "drink": 5000}, "farms": {"plots": 24},
            "paper": {"reactions": copy.deepcopy(RX), "sheets": sheets, "sheets_in_shops": stuck, "sheet_piles": piles,
                      "sheets_shop": "ScrewPress", "sheets_shop_id": 675, "quires_blank": 0, **paper}}


def paper(s, **cfg):
    p, n = [], []
    c = {**CFG, **cfg}
    _kiln_rules(s, c, p, n)
    PP._paper_rule(s, c, p, n, Memory())
    return p, n


@test("two sheets in store and no kiln: the quires are bound (F: not one in five years); with a kiln the kiln rule's alone")
def _():
    p, _n = paper(fort())
    assert [x.action["recipe"] for x in p if x.rule == "paper"] == ["make_quire"], [(x.rule, x.action) for x in p]
    assert next(x for x in p if x.rule == "paper").action["amount"] == 2
    assert any(x.rule == "kiln" and x.action.get("shops") == ["Kiln"] for x in p)
    s = fort(kiln=True)
    p, _n = paper(s)
    assert sum(x.action.get("recipe") == "make_quire" for x in p) <= 1
    s = fort()
    s["orders"] = [{"id": 1, "recipe": "make_quire", "amount_left": 2, "by_ai": True}]
    assert not [x for x in paper(s)[0] if x.action.get("recipe") == "make_quire"]


@test("a kiln placed and not built: no second level dug for it, and the quires still bound")
def _():
    s = fort()
    s["built_watch"] = {"n": 3, "list": [], "shops": {"Kiln": 2, "Leatherworks": 1}}
    p, n = paper(s)
    assert not [x for x in p if x.rule == "kiln"] and any("placed and not built yet" in x for x in n), n
    assert [x.action["recipe"] for x in p if x.rule == "paper"] == ["make_quire"]


@test("three sheets waiting in the press beside a sheet pile: the other seven are made; without a pile, or all ten there, not")
def _():
    from unittest import mock
    with mock.patch.object(PP, "food_per_dwarf", lambda s: 99), mock.patch("planner_farms.drink_below_target", lambda *a: False):
        slurry = [x.action["amount"] for x in paper(fort(3, 3, 1))[0] if x.action.get("recipe") == "make_slurry"]
        assert slurry == [min(7, int(CFG["paper_batch"]))], slurry
        for s, c in ((fort(3, 3, 0), {}), (fort(10, 10, 1), {}), (fort(3, 3, 1), {"paper_past_press_on": False})):
            assert not [x for x in paper(s, **c)[0] if x.action.get("recipe") == "make_slurry"]


@test("books and quires waiting to be carried: a few first; none waiting, the alarm, the switch off: not")
def _():
    s = fort(to_carry={"paper": 4, "books": 6})
    assert [x.action for x in paper(s)[0] if x.rule == "library_first"] == [{"type": "library_first"}]
    assert not [x for x in paper(s, library_first_on=False)[0] if x.rule == "library_first"]
    assert not [x for x in paper({**s, "civ_alert": True})[0] if x.rule == "library_first"]
    assert not [x for x in paper(fort(to_carry={"paper": 0, "books": 0}))[0] if x.rule == "library_first"]


@test("quiet: bolts, shoes and books count the renamed rules' work; a book on a reading table is a book")
def _():
    rules = {t["id"]: t["rules"] for t in PQ.TARGETS}
    assert "arms_bolts" in rules["bolts"] and {"homes_sew", "minds_cloth"} <= set(rules["shoes"])
    s = fort()
    assert PQ._books(s, CFG)
    s["locations"]["list"][1]["books_out"] = 6
    assert not PQ._books(s, CFG)


# --- bolts

def army(bolts, stands=1, members=10, recipe="wooden_bolts", **ammo):
    s = {"date": {"year": 257, "tick": 60 * DAY}, "dwarves": {"total": 98}, "settings": {"traits": {}}, "others_on_map": {}, "supplies": {"fuel": 60},
         "buildings": {"workshops": {"Bowyers": 1, "Craftsdwarfs": 8, "MetalsmithsForge": 1}, "furnaces": {}}, "needs": {"bones": 0},
         "orders": [{"id": 7, "recipe": recipe, "by_ai": True, "amount_left": 5, "amount_total": 5,
                     "jobs": {"n": 5, "working": 0, "suspended": 0, "at_id": 15, "holders": 20}}],
         "military": {"gear": {"bolts": bolts, "bars": {"IRON": 60}, "forges": 1},
                      "squads": [{"id": 3, "members": members, "ai_uniform": "crossbow",
                                  "ammo": {"wanted": 500, "reserve": 25, "raises": True, **ammo}}]}}
    m = Memory()
    m.order_watch = {"7": {"left": 5, "since": abs_tick(s) - stands * DAY, "by_ai": True}}
    return s, m


def hurried(s, m, **cfg):
    p = []
    f_orders.first_rule(s, ctx(m, **cfg), p, [])
    return [x.action["orders"] for x in p]


@test("bolts under a quarter: their job goes first after a day, not five; until half are there, then as any order")
def _():
    s, m = army(124)
    assert hurried(s, m) == [[7]] and not hurried(*army(126)) and not hurried(*army(124), bolts_low_on=False)
    s["military"]["gear"]["bolts"] = 249                          # low already: still low below half
    assert hurried(s, m) == [[7]]
    s["military"]["gear"]["bolts"] = 251
    assert not hurried(s, m)
    s["military"]["gear"]["bolts"] = 249
    assert not hurried(s, m)


@test("bolts under a quarter: another material beside an order that stands two days")
def _():
    def order(bolts, stands, **cfg):
        s, m = army(bolts, stands)
        p = []
        PB.bolts_order(s, s["military"]["gear"], {**CFG, "gear_bolts_on": False, **cfg}, p, m, 10, 500, True, 50)
        return [x.action["recipe"] for x in p]
    assert order(100, 3) == ["metal_bolts"], order(100, 3)
    assert order(100, 1) == [] and order(200, 3) == [] and order(100, 3, bolts_low_on=False) == []
    assert order(200, 8) == ["metal_bolts"]


@test("the combat-only bolts grow with the squad (B: 25 for ten soldiers); by one soldier, at the size already, an older bridge: not")
def _():
    def split(**kw):
        cfg = kw.pop("cfg", {})
        p = []
        PB.reserve_split(army(300, **kw)[0], {**CFG, "arrivals_birds_on": False, **cfg}, p)
        return [x.action["reserve"] for x in p]
    assert split() == [250] and split(reserve=0) == [250]
    assert split(reserve=250) == [] and split(reserve=225) == [] and split(raises=None) == []
    assert split(cfg={"bolts_reserve_grows_on": False}) == [] and split(members=4, reserve=125) == []


@test("lua: split_bolts raises a reserve that is there, out of the training entry; a smaller one is refused")
def _():
    need_lua()
    from test_r2_h4 import ammo_env
    lua, n, env, eq, sq7, sq8 = ammo_env()
    env.set_bolts(sq8, 500)
    env.assign_bolts(False, 20)
    assert env.split_bolts(8, 25, False).ok
    assert env.squad_ammo(sq8).raises and env.split_bolts(8, 100, True).training == 400
    r = env.split_bolts(8, 100, False)
    assert r.ok and r.reserve == 100 and r.training == 400, dict(r)
    a = env.squad_ammo(sq8)
    assert (a.specs, a.reserve, a.wanted, a.units) == (2, 100, 500, 120) and a.reserve_units >= 100, dict(a)
    assert env.split_bolts(8, 100, False).rejected and env.split_bolts(8, 50, False).rejected


# --- shoes

def bare(wearable=None, **cfg):
    s = {"date": {"year": 254, "tick": 1000}, "dwarves": {"total": 90}, "orders": [], "stocks": {"leather": 40, "cloth": 0},
         "buildings": {"workshops": {"Leatherworks": 1}}, "needs": {"clothing": {
             "citizens": 90, "without": {"shoes": 20}, "free_shoes": 53, "free_cups": 99,
             "free_shoes_detail": {"kinds": {"ITEM_SHOES_SHOES": 27, "ITEM_SHOES_SOCKS": 22}, "place": {"workshop": 1}}}}}
    if wearable:
        s["needs"]["clothing"]["wearable"] = {"shoes": wearable}
    p, n = [], []
    _comfort_rules(s, {**CFG, **cfg}, p, n)
    return [x.action["amount"] for x in p if x.action.get("recipe") == "leather_shoes"], n


@test("20 barefoot and 53 free shoes, 6 of them wearable: shoes for 17; an older bridge counts as before")
def _():
    few = {"stockpile": 4, "workshop": 2}
    assert bare(few)[0] == [min(17, CFG["shoes_batch"])], bare(few)
    got, n = bare({"stockpile": 40, "workshop": 0})
    assert got == [] and any("though 40 shoes lie free" in x for x in n), n
    assert bare(few, homes_wearable_on=False) == bare()
    cl = {"wearable": {"legs": few}, "free_clothes": {"legs": {"ITEM_PANTS_PANTS": 30}}}
    assert PC._free_pieces(cl, "legs", CFG) == 6 and PC._free_pieces(cl, "legs", {}) == 30


# --- the bridge

CARRY = r"""
local src = ...
local env = setmetatable({}, {__index = _G})
local W, head = {asked = {}, wall = {}}, {}
env.W = W
local function enum(t) local e = {}; for i, k in ipairs(t) do e[k], e[i] = i, k end; return e end
env.df = {global = {world = {jobs = {list = head}}}, job_type = enum{'StoreItemInLocation', 'StoreItemInStockpile'},
  item_type = enum{'BOOK', 'TOOL', 'GOBLET'}, improvement_type = {WRITING = 1}}
function W.add(id, kind, tool, x, job, worker)
  local it = {subtype = tool and {id = tool} or nil, improvements = {}, x = x}
  function it:getType() return env.df.item_type[kind] end
  if not tool then setmetatable(it, {__index = function(_, k)         -- (0.113) as DFHack: only the kinds that have a subtype may be asked
    if k == 'subtype' then error('Cannot read field item_bookst.subtype: not found.') end end}) end
  local j = {id = id, job_type = env.df.job_type[job or 'StoreItemInLocation'], items = {[0] = {item = it}}, worker = worker, flags = {}}
  local p = head
  while p.next do p = p.next end
  p.next = {item = j}
end
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.dfhack = {onStateChange = {}, job = {getWorker = function(j) return j.worker end},
  items = {getPosition = function(it) return it.x, 1, 1 end}, maps = {getWalkableGroup = function(p) return p.x > 50 and 9 or 1 end}}
env.reqscript = function(n) return ({['ai-util'] = {}, ['ai-builder'] = {citizen_groups = function() return {[1] = true} end},
  ['ai-feat-donow'] = {want = function(class, jobs, o)
    W.class, W.whole = class, o.whole
    if not o.dry then W.asked = {} for i, j in ipairs(jobs) do W.asked[i] = j.id end end
    return {first = #jobs, waiting = 0} end}})[n] or {} end
assert(load(src, 'ai-paper', 't', env))()
return env
"""


@test("lua: quires before books, three at a time, within reach only, and the others at the next call")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env = lua.execute(CARRY, (ROOT / "lua" / "ai-paper.lua").read_text(encoding="utf-8"))
    W = env.W
    for a in ((1, "GOBLET", None, 5), (2, "BOOK", None, 5), (3, "BOOK", None, 99), (4, "TOOL", "ITEM_TOOL_QUIRE", 5),
              (5, "BOOK", None, 5), (6, "BOOK", None, 5), (7, "TOOL", "ITEM_TOOL_QUIRE", 5, "StoreItemInStockpile"),
              (8, "BOOK", None, 5, None, True)):
        W.add(*a)
    p, b = env.library_jobs()
    assert (len(p), len(b)) == (1, 4)
    assert env.library_first(lua.table_from({"dry_run": True})).asked == 3 and len(W.asked) == 0
    assert env.library_first(lua.table_from({})).ok and list(W.asked.values()) == [4, 2, 5] and W["class"] == "library" and W.whole
    env.library_first(lua.table_from({}))
    assert list(W.asked.values())[0] == 6                       # the one not asked for yet
    donow = (ROOT / "lua" / "ai-feat-donow.lua").read_text(encoding="utf-8")
    assert "library = {rank = 8" in donow


@test("lua: built_watch counts the workshops and furnaces that wait, by kind")
def _():
    need_lua()
    from test_109_partsfirst import game
    lua, env, W = game(0)
    lua.globals().E = env
    lua.execute("""
      for _, k in ipairs{'Workshop', 'Furnace'} do local t = E.df.building_type; t[k] = #t + 1; t[#t + 1] = k end
      E.df.furnace_type = {[5] = 'Kiln'}
      local rq = E.reqscript
      E.reqscript = function(n) return n == 'ai-paper' and {shop_name = function(b) return b.shop end} or rq(n) end""")
    W.add(60, "Furnace", 10, None)
    W.add(61, "Furnace", 20, None)
    W.add(62, "Workshop", 30, None).shop = "Leatherworks"
    W.add(63, "Door", 40, None)
    env.df.building.find(60).type, env.df.building.find(61).type = 5, 5
    assert dict(env.watch().shops) == {"Kiln": 2, "Leatherworks": 1}


@test("lua: what counts as wearable: dwarven shoes on a stockpile or at the bench, not socks, boots, a goblin's or those lying about")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua" / "ai-society-needs.lua").read_text(encoding="utf-8")
    cut = src[src.index("NOT_WORN = {"):src.index("local WORN_MODE")]
    lua = LuaRuntime(unpack_returned_tuples=True)
    n = lua.execute(r"""
      df = {building_type = {Workshop = 1, Stockpile = 2}, global = {plotinfo = {race_id = 7}, world = {items = {other = {SHOES = {}}}}}}
      U = {abs_tick = function() return 1000 end}
      xyz2pos = function(x, y, z) return {x = x} end
      local function b(t) return t and {getType = function() return t end} or nil end
      dfhack = {items = {getHolderBuilding = function(it) return b(it.at == 'shop' and 1 or nil) end,
                         getPosition = function(it) return it.at == 'pile' and 1 or it.at == 'far' and 3 or 2, 0, 0 end},
                buildings = {findAtTile = function(p) return b((p.x == 1 or p.x == 3) and 2 or nil) end},
                maps = {getWalkableGroup = function(p) return p.x == 3 and 9 or 1 end}}
      local function add(id, race, at, wear, flag)
        table.insert(df.global.world.items.other.SHOES, {id = #df.global.world.items.other.SHOES + 1, subtype = {id = 'ITEM_SHOES_' .. id}, maker_race = race, at = at,
                                                        wear = wear or 0, flags = flag and {[flag] = true} or {}}) end
      """ + cut + r"""
      add('SHOES', 7, 'pile') add('SHOES', 7, 'pile', 1) add('SHOES', 7, 'shop')
      add('SOCKS', 7, 'pile') add('BOOTS', 7, 'pile') add('SHOES', 8, 'pile') add('SHOES', 7, 'floor') add('SHOES', 7, 'far')
      add('SHOES', 7, 'pile', 2) add('SHOES', 7, 'pile', 0, 'owned')
      return wearable_count('SHOES', {[1] = true})""")
    assert (n.stockpile, n.workshop) == (2, 1), (n.stockpile, n.workshop)


# --- (0.109.1 review) places at "do now"

def ledger(workers):
    from test_109_donow import Fort, on
    return Fort(workers), on


@test("lua: the library's hauls take only the places left: never one from a mood, a shop or an order, stale or not")
def _():
    need_lua()
    f, on = ledger(23)
    m, sh, o, lib = f.jobs(3), f.jobs(2), f.jobs(1), f.jobs(9)
    f.ask("moods", m), f.ask("shops", sh), f.ask("orders", o)
    for d in range(0, 7):
        if d % 2 == 0:
            k = d // 2 % 3
            f.ask("library", lib[3 * k:3 * k + 3], whole=True)
        assert (on(m), on(sh), on(o), on(lib)) == (3, 2, 1, 0), (d, on(m), on(sh), on(o), on(lib))
        f.later(DAY)
    f.finish(*m, *sh)
    f.later(DAY)
    assert on(lib) == 3


@test("lua: the ledger off (orders_donow_on false): the library's flags come off and none is set, which nobody would take off")
def _():
    need_lua()
    f, on = ledger(23)
    lib = f.jobs(9)
    f.ask("library", lib[:3], whole=True)
    assert on(lib) == 3 and f.D.FEATURE.actions.donow_mode(f.L.table_from({"on": False})).ok and on(lib) == 0
    f.ask("library", lib[3:6], whole=True)
    assert on(lib) == 0
    assert not [x for x in paper(fort(to_carry={"paper": 4, "books": 6}), orders_donow_on=False)[0] if x.rule == "library_first"]


@test("lua: meals go before the archers' fortifications; the brain names them, the bridge keeps the rest as orders")
def _():
    need_lua()
    f, on = ledger(12)
    posts, food = f.jobs(8), f.jobs(1)
    f.ask("posts", posts)
    assert on(posts) == 3
    f.ask("food", food)
    f.later(DAY)
    assert (on(food), on(posts)) == (1, 2)
    from lupa.lua53 import LuaRuntime
    env = LuaRuntime(unpack_returned_tuples=True).execute(r"""
      local env = setmetatable({}, {__index = _G})
      env.asked = {}
      local function job(id) return {order_id = id, flags = {}} end
      env.df = {global = {world = {jobs = {list = {next = {item = job(1), next = {item = job(2)}}}}}}}
      env.dfhack = {job = {getWorker = function() end}}
      env.reqscript = function(n) return ({['ai-bridge'] = {ai_orders = function() return {ids = {['1'] = true, ['2'] = true}} end},
        ['ai-feat-donow'] = {want = function(c, jobs) for _, j in ipairs(jobs) do env.asked[j.order_id] = c end
          return {first = #jobs, waiting = 0, already = 0} end}})[n] or {} end
      assert(load(..., 'ai-feat-gear', 't', env))()
      env.r = env.FEATURE.actions.orders_first({type = 'orders_first', orders = {1, 2}, food = {2}})
      return env""", (ROOT / "lua" / "ai-feat-gear.lua").read_text(encoding="utf-8"))
    assert dict(env.asked) == {1: "orders", 2: "food"} and env.r.ok and env.r.first == 2


def firsts(rows, days, bolts=60):
    """The orders put first day by day, as f_orders marks them: {recipe: day}."""
    s, m = army(bolts)
    s["stocks"] = {"drink": 0, "prepared_meals": 0}
    s["dead"] = {"unburied": 1}
    s["orders"] = [{"id": i, "recipe": r, "by_ai": True, "amount_left": 2, "amount_total": 2,
                    "jobs": {"n": 1, "working": 0, "suspended": 0, "at_id": i, "holders": 9}} for i, r in enumerate(rows, 1)]
    m.order_watch = {str(o["id"]): {"left": 2, "since": abs_tick(s), "by_ai": True} for o in s["orders"]}
    out = {}
    for d in range(days + 1):
        p = []
        f_orders.first_rule(s, ctx(m), p, [])
        for x in p:
            for i in x.action["orders"]:
                o = s["orders"][i - 1]
                o["jobs"]["first"] = 1
                out[o["recipe"]] = (d, o["id"] in x.action.get("food", []))
            f_orders.record(x.action, {"ok": True}, m, abs_tick(s))
        s["date"]["tick"] += DAY
    return out


@test("bolts take one place at most, and none that drink, meals or a coffin need: those go first on day 5 as without them")
def _():
    from unittest import mock
    with mock.patch.object(f_orders, "supply_order_kept", lambda s, r, c: True):
        got = firsts(["metal_bolts", "wooden_bolts", "brew_drink", "prepare_fine_meal", "stone_coffin"], 12)
        assert [k for k in got if k.endswith("bolts")] == ["metal_bolts"], got
        assert got["brew_drink"] == (5, True) and got["prepare_fine_meal"] == (5, True), got
        got = firsts(["wooden_barrel", "metal_bolts", "stone_coffin"], 6)
        assert got["stone_coffin"][0] == 5, got


@test("the crossbows leave bolt_wood_keep logs: 12 logs, 2 lots; 10 logs, none of wood")
def _():
    def wood(n):
        s, m = army(60)
        s["orders"], s["military"]["gear"]["bars"], p = [], {}, []
        PB.bolts_order(s, s["military"]["gear"], {**CFG, "gear_bolts_on": False}, p, m, 10, 500, True, n)
        return [(x.action["recipe"], x.action["amount"]) for x in p]
    keep = CFG.get("bolt_wood_keep", 10)
    assert wood(keep + 2) == [("wooden_bolts", 8)] and wood(4) == [] == wood(1), "none in store (0.110 1.11): all but 4 logs"
    CFG["arrivals_birds_on"] = False
    try:
        old = [wood(n) for n in (keep + 2, keep, 1)]
    finally:
        CFG["arrivals_birds_on"] = True
    assert old == [[("wooden_bolts", 2)], [], []]


@test("lua: shoes in a bin on a stockpile count, in a bin elsewhere or on a dwarf not; those a week at the bench no more")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua" / "ai-society-needs.lua").read_text(encoding="utf-8")
    cut = src[src.index("NOT_WORN = {"):src.index("local WORN_MODE")]
    n = LuaRuntime(unpack_returned_tuples=True).execute(r"""
      df = {building_type = {Workshop = 1, Stockpile = 2}, global = {plotinfo = {race_id = 7}, world = {items = {other = {SHOES = {}}}}}}
      NOW = 1000
      U = {abs_tick = function() return NOW end}
      xyz2pos = function(x, y, z) return {x = x} end
      local function b(t) return t and {getType = function() return t end} or nil end
      dfhack = {items = {getHolderBuilding = function(it) return b(it.at == 'shop' and 1 or nil) end,
                         getContainer = function(it) return it.bin end, getHolderUnit = function(it) return it.unit end,
                         getPosition = function(it) return (it.bin or it).at == 'pile' and 1 or 2, 0, 0 end},
                buildings = {findAtTile = function(p) return b(p.x == 1 and 2 or nil) end},
                maps = {getWalkableGroup = function() return 1 end}}
      local function add(id, t)
        t.id, t.subtype, t.maker_race, t.wear, t.flags = id, {id = 'ITEM_SHOES_SHOES'}, 7, 0, {in_inventory = (t.bin or t.unit) and true or nil}
        table.insert(df.global.world.items.other.SHOES, t) end
      """ + cut + r"""
      local bin = {at = 'pile', flags = {}}
      add(1, {bin = bin}) add(2, {bin = {at = 'floor', flags = {}}}) add(3, {unit = {}}) add(4, {bin = {at = 'pile', flags = {forbid = true}}})
      add(5, {at = 'shop'})
      local a = wearable_count('SHOES')
      NOW = NOW + 6 * 1200
      add(6, {at = 'shop'})
      local c = wearable_count('SHOES')
      NOW = NOW + 2 * 1200
      local e = wearable_count('SHOES')
      return {a.stockpile, a.workshop, c.workshop, e.stockpile, e.workshop}""")
    assert list(n.values()) == [1, 1, 2, 1, 1], list(n.values())


@test("lua: a kiln nobody can reach, or 84 days unbuilt, holds no new one back")
def _():
    need_lua()
    from test_109_partsfirst import game
    lua, env, W = game(0)
    lua.globals().E = env
    lua.execute("""
      local t = E.df.building_type; t.Furnace = #t + 1; t[#t + 1] = 'Furnace'
      E.df.furnace_type = {[5] = 'Kiln'}
      E.dfhack.maps.getWalkableGroup = function(p) return p.x > 50 and 9 or 1 end""")
    W.add(60, "Furnace", 10, None)
    W.add(61, "Furnace", 90, None)
    env.df.building.find(60).type, env.df.building.find(61).type = 5, 5
    assert dict(env.watch().shops) == {"Kiln": 1}
    env.df["global"].cur_year_tick = 84 * DAY
    assert env.watch().shops is None


if __name__ == "__main__":
    finish()
