"""(0.118, 3.6 and 1.10) Clothes for whoever in no squad goes bare; why goods stay in the shops; one count of the bars, cloth and thread a
job gets. Numbers of fort B, games 7 and 8 (26 Dec).

    python tests/test_118_clothes_count.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import planner_squad_life as L  # noqa: E402
import planner_stock_word as W  # noqa: E402
from planner import note_cycle  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG  # noqa: E402

DAY = 1200


def bare(civil, squad=None, own=0, legs=94, **more):
    s = {"date": {"year": 257, "tick": 100 * DAY}, "civ_alert": False,
         "needs": {"clothing": {"citizens": 99, "without": {"shoes": 0, "legs": 10, "body": 0},
                                "bare": {"civil": {"shoes": 0, "legs": 0, "body": 0, **civil}, "squad": squad or {}, "own": own},
                                "wearable": {"legs": {"stockpile": legs, "workshop": 0}, "shoes": {"stockpile": 0, "workshop": 0}}}}}
    s.update(more)
    return s


def clothes(s, **cfg):
    out = []
    L.clothes_rule(s, NS(cfg={**PLANNER_CONFIG, **cfg}, memory=Memory()), out, [])
    return out


@test("bare civilians beside 94 trousers get them, as shipped; soldiers alone, no stock, an alarm or the switch off: nothing")
def _():
    got = clothes(bare({"legs": 10}))
    assert [p.action for p in got] == [{"type": "clothes_home"}] and "10 in no squad go without trousers beside 94" in got[0].reason, got
    assert not clothes(bare({}, {"legs": 10}))                    # (theirs is stores_dress)
    assert not clothes(bare({"legs": 10}, legs=0))
    assert not clothes(bare({"shoes": 3}))                        # 94 trousers are no shoes
    assert clothes(bare({"shoes": 3}, own=2))                     # their own lie in the cabinet
    assert not clothes(bare({"legs": 10}, civ_alert=True))
    assert not clothes(bare({"legs": 10}), gear_life_clothes_on=False)


WORLD = r"""
local soldiers, piles, word = ...
local owner, SITE = {}, {}
local env = setmetatable({}, {__index = _G})
local T = {SHOES = 1, PANTS = 2, ARMOR = 3, BIN = 4, AMULET = 5, BAR = 6}
local names = {}; for k, v in pairs(T) do names[v], names[k] = k, v end
local all, units = {}, {}
local other = setmetatable({}, {__index = function(t, k) t[k] = {} return t[k] end})
local function item(id, kind, o)
    o = o or {}
    local it = {id = id, x = o.x or 1, flags = o.flags or {on_ground = true}, wear = o.wear or 0, maker_race = 5, age = o.age or 0,
        subtype = {armorlevel = o.lvl or 0, id = o.sub or 'ITEM_X'}, holder = o.holder, box = o.box, inside = o.inside or {}, mat = o.mat,
        getType = function() return T[kind] end, getSubtype = function() return 0 end, getStackSize = function() return 1 end,
        getMaterial = function() return 0 end, getMaterialIndex = function() return o.mat or 0 end, general_refs = {}, specific_refs = {}}
    table.insert(other[kind], it); all[id] = it
    return it
end
local function man(id, squad, worn, owned)
    local inv = {}
    for _, i in ipairs(worn or {}) do table.insert(inv, {mode = 2, item = all[i]}) end
    units[id] = {id = id, race = 5, inventory = inv, owned_items = owned or {}, military = {squad_id = squad or -1}, uniform = {pickup_flags = {update = false}}}
end
env.item, env.man, env.units, env.owner, env.other = item, man, units, owner, other
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.df = {global = {cur_year_tick = 0, world = {items = {other = other}, buildings = {other = {STOCKPILE = {}}}}},
    unit = {find = function(i) return units[i] end}, item = {find = function(i) return all[i] end},
    inv_item_role_type = {Worn = 2}, item_type = names, building_type = {Workshop = 1, Stockpile = 2}, squad_order_type = {}}
env.away = {}                                                -- tiles (x) outside the work burrow
env.dfhack = {burrows = {isAssignedTile = function(_, p) return not env.away[p.x] end},
    units = {isCitizen = function() return true end, isBaby = function() return false end, getPosition = function() return 1, 1, 1 end},
    maps = {getWalkableGroup = function(p) return p.x > 50 and 9 or 1 end,
        getTileFlags = function(x) return {outside = false, flow_size = 0}, {item = env.full and env.full[x]} end},
    buildings = {containsTile = function() return true end, getStockpileContents = function(sp) return sp.has or {} end,
        findAtTile = function(p) for _, sp in ipairs(env.df.global.world.buildings.other.STOCKPILE) do if p.x >= sp.x1 and p.x <= sp.x2 then return sp end end end},
    matinfo = {decode = function(_, i) return ({[7] = {inorganic = {id = 'ZINC'}, material = {flags = {IS_METAL = true}}}})[i] end},
    items = {isSquadEquipment = function() return false end, getPosition = function(it) return it.x, 1, 1 end, getContainer = function(it) return it.box end,
        getHolderBuilding = function(it) return it.holder end, getContainedItems = function(b) return b.inside end,
        setOwner = function(it, u) owner[it.id] = u.id; it.flags.owned = true return true end}}
env.reqscript = function(n)
    if n == 'ai-util' then return {site_get = function(k, d) return SITE[k] or d end, site_put = function(k, v) SITE[k] = v end, abs_tick = function() return env.now or 5000 end,
        report_citizens = function() local l = {} for _, u in pairs(units) do table.insert(l, u) end table.sort(l, function(a, b) return a.id < b.id end) return l end,
        item_free = function(it, ok) return not (it.flags.forbid or it.flags.in_job and not (ok and ok.in_job)) end} end
    if n == 'ai-bridge' then return {main_walk_groups = function() return {[1] = true} end} end
    if n == 'ai-society' then return {find_burrow = function() return {id = 3, units = {1}} end} end
    if n == 'ai-near-gates' then return {BURROW_NAME = 'x'} end
    error('no ' .. n)
end
local function load_in(src) local e = setmetatable({}, {__index = env}); assert(load(src, 'x', 't', e))() return e end
return env, load_in(soldiers), load_in(piles), load_in(word)
"""


def world():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = [(ROOT / "lua" / f"{n}.lua").read_text(encoding="utf-8") for n in ("ai-soldiers", "ai-goods-piles", "ai-stock-word")]
    return (lua, *lua.execute(WORLD, *src))


@test("lua: a bare civilian owns free trousers and looks for them; socks are no shoes; his own in his walk: told once a week, given none")
def _():
    lua, env, S, _p, _w = world()
    lua.globals().E = env
    lua.execute("""
        E.item(1, 'PANTS'); E.item(2, 'PANTS'); E.item(3, 'ARMOR', {flags = {}}); E.item(4, 'SHOES', {sub = 'ITEM_SHOES_SOCKS', flags = {}})
        E.item(5, 'PANTS', {flags = {owned = true}}); E.item(6, 'PANTS', {x = 99, flags = {owned = true}})
        E.item(7, 'SHOES', {sub = 'ITEM_SHOES_SOCKS'}); E.item(8, 'SHOES'); E.item(9, 'SHOES')
        E.man(10, -1, {3, 4}); E.man(11, 100, {}); E.man(12, -1, {3, 8, 9}, {5})
    """)
    env["other"]["SHOES"][3].flags.owned = env["other"]["SHOES"][4].flags.owned = True          # (12 wears those two)
    row = lua.eval("{civil = {}, squad = {}, own = 0}")
    S.bare_row(row, env.units[12], lua.table_from({"SHOES": True, "ARMOR": True}))
    S.bare_row(row, env.units[11], lua.table_from({"SHOES": True, "ARMOR": True}))
    assert row.civil.legs == 1 and row.squad.legs == 1 and row.own == 1
    r = S.clothes(lua.table_from({}))
    assert [(g.unit_id, g.item_id) for g in r.given.values()] == [(10, 1)] and r.told == 1, [dict(g) for g in r.given.values()]
    assert env.units[10].uniform.pickup_flags.update and env.units[12].uniform.pickup_flags.update and not env.units[11].uniform.pickup_flags.update
    env.units[10].owned_items = lua.table_from([1])
    assert S.clothes(lua.table_from({})).rejected                 # both were told a moment ago
    env.now = 5000 + 8 * DAY
    assert S.clothes(lua.table_from({})).told == 2
    env.units[12].owned_items = lua.table_from([6])               # his own lie where he can't walk: a free pair
    assert [g.item_id for g in S.clothes(lua.table_from({})).given.values()] == [2]


@test("lua: the goods piles row by row, what no open pile takes, and the bins the leashed can't be sent to")
def _():
    lua, env, _s, P, _w = world()
    lua.globals().E = env
    lua.execute("""
        local shop = {getType = function() return 1 end}
        E.item(1, 'AMULET', {holder = shop, age = 3600, flags = {}}); E.item(2, 'PANTS', {holder = shop, flags = {in_job = true}})
        E.item(3, 'PANTS', {holder = shop, lvl = 2, flags = {}})
        local bin = E.item(4, 'BIN', {x = 12, inside = {1, 2, 3}})
        local function pile(id, x1, x2, o)
            return {id = id, x1 = x1, x2 = x2, y1 = 1, y2 = 1, z = 1, storage = {max_bins = 3}, stockpile_flag = {use_links_only = o.only or false},
                    settings = {flags = {finished_goods = true}, finished_goods = {type = o.type}}, has = o.has, getType = function() return 2 end}
        end
        E.df.global.world.buildings.other.STOCKPILE = {pile(1, 10, 12, {type = {[2] = true}, has = {bin}}), pile(2, 60, 61, {type = {[2] = true, [5] = true}})}
        E.full, E.away = {[10] = true}, {[12] = true}
    """)
    r = P.report()
    a, b = r.piles[1], r.piles[2]
    assert (a.tiles, a.free, a.bins, a.boxed, a.out, a.lit, a.far) == (3, 2, 1, 3, 1, 1, None), dict(a)
    assert b.far is True and b.out is None
    assert (r.shops.n, r.shops.oldest, r.shops.jobs, dict(r.shops.refused)) == (2, 3, 1, {"AMULET": 1}), dict(r.shops)
    assert r.bins_out.n == 1 and r.bins_out.at.x == 12
    assert a.busy is None
    lua.execute("""
        E.df.global.world.buildings.other.STOCKPILE[1].has[1].flags.in_job = true
        E.df.specific_ref_type = {JOB = 1}
        E.df.job_type = {[9] = 'StoreItemInBin'}
        E.dfhack.items.getSpecificRef = function() return {data = {job = {job_type = 9}}} end
    """)
    r = P.report()
    assert r.piles[1].busy == 1 and dict(r.shops.by) == {"StoreItemInBin": 1}, dict(r.shops)


@test("lua: a zinc bar in a forbidden bin or out of reach is away; the look tells which, and lists what isn't free")
def _():
    lua, env, _s, _p, K = world()
    lua.globals().E = env
    lua.execute("""
        E.item(1, 'BAR', {mat = 7, box = {flags = {forbid = true}}}); E.item(2, 'BAR', {mat = 7, x = 99}); E.item(3, 'BAR', {mat = 7})
        E.item(4, 'BAR', {mat = 7, flags = {forbid = true}})
    """)
    r = K.report()
    assert dict(r.away.bars) == {"ZINC": 2} and r.away.cloth is None and r.bars_look is True, r.away and dict(r.away)
    k = K.stock_look(lua.table_from({"list": "bars", "material": "ZINC"}))
    assert (k.total, k.free) == (4, 2) and k["items"][1].barred == "forbid" and k["items"][2].reach is None and "forbid" in k["items"][4].flags


def fort(away, day=100):
    return {"date": {"year": 257, "tick": day * DAY}, "bridge_version": "0.110.0", "orders": [], "mood_help": {"cancels": []},
            "industry": {}, "stone_use": {}, "trade": {}, "stocks": {}, "dwarves": {"total": 99},
            "supplies": {"thread_kinds": {"plant": 3, "silk": 0, "yarn": 0}, "thread_short": {"plant": 1}, "cloth_kinds": {"plant": 46, "silk": 3, "yarn": 45}},
            "military": {"gear": {"bars": {"COPPER": 9, "IRON": 45}, "all_bars": {"COPPER": 9, "IRON": 45, "LEAD": 2, "ZINC": 1}, "pig_iron": 0}},
            "stock_word": {"away": away} if away else {}}


@test("one count: bars, cloth and thread no job gets are none for every rule; read twice the same; back with the switch off")
def _():
    m, s = Memory(), fort({"bars": {"ZINC": 1, "IRON": 5}, "cloth": {"plant": 6}, "thread": {"plant": 1}})
    note_cycle(s, m)
    for _i in range(2):
        g = s["military"]["gear"]
        assert g["all_bars"] == {"COPPER": 9, "IRON": 40, "LEAD": 2} and g["bars"] == {"COPPER": 9, "IRON": 40}, g
        assert s["supplies"]["cloth_kinds"]["plant"] == 40 and s["supplies"]["thread_kinds"]["plant"] == 1, s["supplies"]
        note_cycle(s, m)
    note_cycle(s, m, {**PLANNER_CONFIG, "orders_stock_word_on": False})
    assert s["military"]["gear"]["all_bars"]["ZINC"] == 1 and "counted_bars" not in s["military"]["gear"]
    assert s["supplies"]["cloth_kinds"]["plant"] == 46 and s["supplies"]["thread_kinds"]["plant"] == 3, s["supplies"]
    s = fort(None)
    note_cycle(s, m)
    assert "counted_bars" not in s["military"]["gear"] and "counted_cloth" not in s["supplies"]


@test("bars turned down are looked at too, by a bridge that can")
def _():
    m, s = Memory(), fort(None)
    now = W.abs_tick(s)
    m.ext["stock_word"] = {"heaps": {"bars:ZINC": {"dead": 1, "at": now, "until": now + 7 * DAY, "times": 1, "why": "Needs 1 zinc bars"}}}
    for look, want in ((None, []), (True, [{"type": "stock_look", "list": "bars", "material": "ZINC"}])):
        out = []
        s["stock_word"] = {"ore": {}, "bars_look": look}
        W.drop_rule(s, NS(memory=m, cfg=PLANNER_CONFIG), out, [])
        assert [p.action for p in out] == want, out


if __name__ == "__main__":
    sys.exit(finish())
