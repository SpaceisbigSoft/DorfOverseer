"""(0.111 storeroom) Room for what is made, crafts that rest while the workshops are full, every craft for sale.

    python tests/test_111_storeroom_room.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
from lupa.lua53 import LuaRuntime  # noqa: E402
import test_110_stores_plan as P  # noqa: E402  (its report, memory, config and context)
import test_110_stores_lua as L  # noqa: E402
import test_trade as T  # noqa: E402
import planner_stores as S  # noqa: E402
import planner_trade_terms as TT  # noqa: E402
from planner_building import full_stores  # noqa: E402
from planner_core import Proposal  # noqa: E402

# fort A as the report of summer 258 has it, with what the survey tells now
STORAGE = {"armor": {"tiles": 16, "used": 6, "piles": 4, "loose": 265, "in_workshops": 83, "clothes": 150,
                     "clothes_cut_off": 90, "clothes_in_workshops": 80, "cut_off": 20},
           "finished_goods": {"tiles": 135, "used": 135, "piles": 7, "loose": 288, "in_workshops": 214},
           "wood": {"tiles": 69, "used": 69, "piles": 5, "loose": 130, "cut_off": 125}}


def fort(**kw):
    return P.rep(logistics={"storage": {**STORAGE, **kw}}, trade={"goods": 80, "depot": True}, needs={})


@test("clothing counts with the finished goods, what nobody can walk to not at all; off: the bridge's numbers")
def _():
    s = fort()
    r = S.storage_rows(s, P.cfg())
    assert (r["armor"]["loose"], r["armor"]["in_workshops"]) == (15, 3), r["armor"]
    assert (r["finished_goods"]["loose"], r["finished_goods"]["in_workshops"]) == (288 + 60 + 80, 294)
    assert r["wood"]["loose"] == 5
    assert S.storage_rows(s, P.cfg(stores_room_on=False)) == STORAGE and s["logistics"]["storage"] == STORAGE
    assert full_stores(s, P.cfg()) == ["finished_goods"]
    assert full_stores(s, P.cfg(stores_room_on=False)) == ["finished_goods", "wood"]


@test("a level holds as many piles of a kind as its loose things fill, three at most, each kind one first")
def _():
    s, c = fort(wood={"tiles": 69, "used": 69, "loose": 130}), P.cfg()
    assert S.storage_piles(s, c, ["finished_goods", "wood"], 5) == ["finished_goods", "wood"] * 2 + ["finished_goods", "wood"] * 1
    few = fort(finished_goods={"tiles": 30, "used": 30, "loose": 22}, armor={})
    assert S.storage_piles(few, c, ["finished_goods"], 5) == ["finished_goods"]
    assert S.storage_piles(s, P.cfg(stores_room_on=False), ["a", "b", "c", "d", "e"], 5) == ["a", "b", "c", "d"]
    assert len(S.storage_piles(s, c, ["finished_goods", "wood", "food", "gems"], 5)) <= 6


@test("the next level comes sooner only while the workshops are cluttered")
def _():
    c = P.cfg()
    assert S.storage_gap(fort(), c) == c["storage_gap_days"] / 2
    assert S.storage_gap(fort(armor={}, finished_goods={"in_workshops": 40}), c) == c["storage_gap_days"]
    assert S.storage_gap(fort(), P.cfg(stores_room_on=False)) == c["storage_gap_days"]


@test("fort A: 102 of 114 goods tiles and 202 of 234 food tiles are full while the shops are; with haulers idle beside free tiles, not")
def _():
    s = fort(armor={}, wood={}, finished_goods={"tiles": 114, "used": 102, "loose": 246, "in_workshops": 211},
             food={"tiles": 234, "used": 202, "loose": 631, "in_workshops": 387})
    s["food_store"] = {"items": {"in_shops": 160}}
    assert set(full_stores(s, P.cfg())) == {"finished_goods", "food"} and full_stores(s, P.cfg(stores_room_on=False)) == []
    s["food_store"]["items"]["in_shops"] = 12
    assert full_stores(s, P.cfg()) == ["finished_goods"], "387 in the shops, but seeds and drink"
    s["logistics"]["storage"]["finished_goods"].update(tiles=81, used=56, loose=472)
    assert full_stores(s, P.cfg()) == [], "fort B: room enough, nobody carries it there"


@test("no crafts for idle hands or for sale at 60 in the workshops, again under 30; a mandate's and a dwarf's own wish stay")
def _():
    def run(n, m, goods=80, **c):
        s = fort(finished_goods={"in_workshops": n})
        s["trade"]["goods"] = goods
        props = [Proposal(r, {"type": "work_order", "recipe": "stone_crafts", "amount": 9}, "", 5)
                 for r in ("crafts", "idle", "trinket_orders", "mandates")]
        S.stop_filter(s, P.ctx(m, P.cfg(**c)), props, [])
        S.note_cycle(s, m, P.cfg(**c))
        return [p.rule for p in props]
    m, rest = P.mem(), ["trinket_orders", "mandates"]
    assert len(run(59, m)) == 4
    assert run(60, m) == rest and run(31, m) == rest
    assert len(run(29, m)) == 4 and len(run(45, m)) == 4, "under 30: made again until 60"
    assert len(run(200, P.mem(), goods=5)) == 4, "nothing to sell: made all the same"
    assert len(run(200, P.mem(), stores_stop_on=False)) == 4


@test("the trade's terms carry every craft and the dearest load; a change is sent, and nothing of it while off")
def _():
    s = P.rep()
    t = TT.terms_for(s, P.cfg(), P.mem())
    assert t["any_craft"] is True and t["by_load"] is True and TT._same(dict(t), t)
    off = TT.terms_for(s, P.cfg(stores_sell_on=False), P.mem())
    assert "any_craft" not in off and "by_load" not in off
    assert not TT._same(off, t) and not TT._same(t, off) and TT._same(dict(off), off)


@test("the survey's sorter: a shirt is clothing, a breastplate is not; the group most citizens stand in is home")
def _():
    lua, w = L.world()
    lua.globals().W = w
    lua.execute("""
      W.env.dfhack.maps = {getWalkableGroup = function(p) return p.x end}
      W.env.dfhack.units.getPosition = function(u) return u.x, 1, 1 end
      W.env.reqscript('ai-util').report_citizens = function() return {{x = 7}, {x = 3}, {x = 7}} end
      local function it(t, level) return {getType = function() return t end, subtype = {armorlevel = level}} end
      local sort, row = W.mods.stores.loose_sorter(), {}
      sort(row, it(3, 0), 7, 1, 1); sort(row, it(3, 0), 3, 1, 1); sort(row, it(1, 0)); sort(row, it(3, 2), 7, 1, 1)
      sort(row, it(3, 2), 0, 1, 1); sort(row, {getType = function() return 5 end}, 3, 1, 1)
      W.row = row
    """)
    assert dict(w.row) == {"clothes": 2, "clothes_cut_off": 1, "clothes_in_workshops": 1, "cut_off": 2}, dict(w.row)


BINS = """
  local it = function(x, y) return {x = x, y = y, z = 1, getType = function() return 3 end} end
  local has = {}
  for x = 1, 5 do for y = 1, 2 do if #has < W.n then table.insert(has, it(x, y)) end end end
  local full = {id = 5, x1 = 1, x2 = 5, y1 = 1, y2 = 2, z = 1, has = has, settings = {flags = {finished_goods = true}}, storage = {max_bins = 0},
                links = {give_to_pile = W.vec(), take_from_pile = W.vec()}, getType = function() return 9 end}
  local new = {id = 6, x1 = 50, x2 = 54, y1 = 50, y2 = 54, z = 1, settings = {flags = {finished_goods = true}}, storage = {max_bins = 0},
               links = {give_to_pile = W.vec(), take_from_pile = W.vec()}, getType = function() return 9 end}
  W.b = {[6] = new}
  W.at = function(p) return p.x >= 50 and new or p.x <= 5 and full or nil end
  W.env.df.global.world.buildings.other.STOCKPILE = {full}
  W.env.df.global.world.items.other.BIN = {{x = 1, y = 1, z = 1, flags = {on_ground = true}, getType = function() return 4 end}}
  local tries = 0
  W.B.qf_try = function() tries = tries + 1; W.tries = tries; return tries > W.no, 'in the way' end
"""


@test("bins: a pile eight tenths full wants its pile of bins; an empty bin on a pile that takes none is idle")
def _():
    for n, full in ((10, 1), (8, 1), (7, 0)):
        lua, w = L.world()
        lua.globals().W, w.n, w.no = w, n, 0
        lua.execute(BINS)
        b = w.mods.stores.FEATURE.sections.stores_watch().bins
        assert (b.full, b.empty) == (full, 1), (n, dict(b))


@test("bins: a spot the game refuses is not the last: the next size is tried; all refused, it says why")
def _():
    lua, w = L.world()
    lua.globals().W, w.n, w.no = w, 10, 2
    lua.execute(BINS)
    r = L.act(lua, w, "stores", "stores_bin_pile")
    assert r.ok and w.tries == 3, dict(r)
    lua, w = L.world()
    lua.globals().W, w.n, w.no = w, 10, 99
    lua.execute(BINS)
    r = L.act(lua, w, "stores", "stores_bin_pile")
    assert r.ok is False and "in the way" in r.error and w.tries == 5, dict(r)


@test("a feeder left on links alone, its shop's link gone, is opened again")
def _():
    from planner_piles import _feeder_links
    for on in (False, True):
        out = []
        _feeder_links({"feeders": [{"pile_id": 9, "kind": "Masons", "linked": False, "links_only": True, "stray": True}]},
                      P.cfg(feeder_links_on=on), out)
        assert [p.action for p in out] == [{"type": "feeder_link", "pile_id": 9, "unlink": True}]


@test("feeders: a link that fails leaves no half behind; a shop gone leaves a stray; a neighbour's tiles aren't counted")
def _():
    import test_r41_pile_links as R
    lua, env, w = R.world()
    shop, pile = R.ai_masons(lua, env, w)
    main = w.pile(R.T(lua, {"x1": 40, "y1": 20, "x2": 44, "y2": 24}))
    w.food_corners = R.T(lua, {"40,20,100": True})
    w.used["41,21,100"] = True
    ask = R.T(lua, {"pile_id": pile.id, "links_only": True})
    keep = pile.links.give_to_workshop
    pile.links.give_to_workshop = lua.eval("setmetatable({}, {__len = function() return 0 end, __index = {insert = function() error('no') end}})")
    assert env.link_feeder(ask, False).ok is False and R.ids(w, shop.profile.links.take_from_pile) == []
    pile.links.give_to_workshop = keep
    assert env.link_feeder(ask, False).ok and env.report().feeders[1].stray is None
    w.remove(main.id)
    shop.profile.links.take_from_pile.erase(shop.profile.links.take_from_pile, 0)
    row = env.report().feeders[1]
    assert row.stray is True and row.linked is False
    before = row.tiles
    env.dfhack.buildings = lua.eval("{containsTile = function(sp, x, y) return x > sp.x1 end}")
    assert 0 < env.report().feeders[1].tiles < before


FEAT = r"""
local env, src, U, wood_ok, animal_ok = ...
local dec = {[0] = {mode = 'inorganic', material = {flags = {}}}, [420] = {mode = 'plant', material = {flags = {WOOD = true}}},
             [19] = {mode = 'creature', material = {flags = {}}}}
local decode = function(a) return dec[type(a) == 'table' and a.mat or a] end
env.dfhack.matinfo = {decode = decode}
env.dfhack.items.isRequestedTradeGood = function() return false end
local common = {is_tree_lover_caravan = function() return not wood_ok end, is_animal_lover_caravan = function() return not animal_ok end}
local fe = setmetatable({df = env.df, dfhack = env.dfhack}, {__index = _G})
fe.reqscript = function(n) if n == 'ai-util' then return U end if n == 'internal/caravan/common' then return common end error(n) end
assert(load(src, 'ai-feat-trade', 't', fe))()
local rs = env.reqscript
env.reqscript = function(n) if n == 'ai-feat-trade' then return fe end return rs(n) end
env.df.global.plotinfo.caravans = {{entity = 1, trade_state = 1, time_remaining = 100, flags = {tribute = false}}}
env.df.historical_entity = {find = function() return nil end}
for _, l in pairs(env.df.global.world.items.other) do for _, it in ipairs(l) do it.hasImprovements = function() return false end end end
return fe
"""


def depot(terms, wood_ok=True, animal_ok=True, setup="", count=40):
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, marked = lua.execute(T.FAKE, T.SRC)
    if setup:
        lua.execute(setup, env)
    fe = lua.execute(FEAT, env, (ROOT / "lua/ai-feat-trade.lua").read_text(encoding="utf-8"), lua.eval("{}"), wood_ok, animal_ok)
    fe.FEATURE.actions.trade_terms(lua.eval(terms))
    r = env.bring(count, False)
    return [marked[i] for i in range(1, len(marked) + 1)] if r.ok else dict(r), fe, lua


@test("wood and bone crafts go to the depot too, never while a caravan about takes offence, and not with the switch off")
def _():
    on = "{any_craft = true}"
    assert sorted(depot(on)[0]) == [20, 21, 100, 101], "the mixed bin and the loose wooden one as well"
    assert sorted(depot(on, wood_ok=False)[0]) == [20, 100]
    assert sorted(depot("{}")[0]) == [20, 100]
    bone = "local e = ...; for _, it in ipairs(e.df.global.world.items.other.FIGURINE) do if it.mat == 420 then it.mat = 19 end end"
    assert sorted(depot(on, setup=bone)[0]) == [20, 21, 100, 101]
    assert sorted(depot(on, animal_ok=False, setup=bone)[0]) == [20, 100]


@test("the dearest load goes first: a bin of three at 10 before an amulet of 20; off, the amulet first")
def _():
    dear = "local e = ...; for _, it in ipairs(e.df.global.world.items.other.AMULET) do it.value = 20 end"
    assert depot("{wide = true, by_load = true}", setup=dear, count=3)[0] == [100]
    assert depot("{wide = true}", setup=dear, count=1)[0] == [20]


@test("on the trade screen: a wooden craft may be given to those who take wood; silent terms, as before")
def _():
    _, fe, lua = depot("{any_craft = true}")
    it = lua.eval("{mat = 420, getType = function() return 1 end, getMaterial = function() return 420 end, hasImprovements = function() return false end}")
    fine, elf = lua.eval("{wood = false, animal = false}"), lua.eval("{wood = true, animal = true}")
    assert fe.may_give(it, False, fine, True) is True
    assert fe.may_give(it, False, elf, True) is False and fe.may_give(it, False, fine, False) is False
    fe.FEATURE.actions.trade_terms(lua.eval("{}"))
    assert fe.may_give(it, False, fine, True) is False


if __name__ == "__main__":
    finish()
