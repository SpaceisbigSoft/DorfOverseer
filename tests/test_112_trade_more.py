"""(0.112, 4.2) Clothes bought, goods kept to sell, each caravan written down; the depot the merchants walk to; the
proof of the inside depot where no wagon can come.

    python tests/test_112_trade_more.py
"""
from __future__ import annotations

import copy
import gzip
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402
import planner_trade_more as M  # noqa: E402
import planner_trade_terms as T  # noqa: E402
import planner_trade_wide as W  # noqa: E402
from planner import Memory, PLANNER_CONFIG, note_cycle  # noqa: E402
from planner_core import TICKS_PER_DAY  # noqa: E402

CFG = dict(PLANNER_CONFIG, tradewide_on=True, trademore_on=True)
OFF = dict(CFG, trademore_on=False)
A254 = json.loads(gzip.decompress((ROOT / "tests/fixtures/f1072/a-y254-autumn.json.gz").read_bytes()))


def fort(day=0, state="AtDepot", worth=1400, free=(30, 90, 310), **trade):
    s = copy.deepcopy(A254)
    s["date"]["tick"] += int(day * TICKS_PER_DAY)
    s["mandates"], s["orders"], s["civ_alert"] = [], [], False
    s["dwarves"]["total"] = 100
    s.setdefault("needs", {}).setdefault("clothing", {})["wearable"] = {
        k: {"stockpile": n, "workshop": 0} for k, n in zip(("body", "legs", "shoes"), free)}
    s["trade"] = {"depot": True, "terms": {}, "goods": 90, "goods_value": worth, "at_depot": 0, "trader": {},
                  "caravans": [{"civ": "The Moral Wire", "state": state}] if state else [], **trade}
    s["world"] = {"civs": [], "caravans": []}
    return s


def goods(ws):
    return {w["key"]: w["count"] for w in ws}


@test("spare clothes are asked by the wardrobe's count: 40 of 70 shirts short, ten trousers, no shoes; switched off none")
def _():
    s = fort()
    got = goods(T.lacks(s, CFG, 100, {}, Memory()))
    assert (got["WEAR:BODY"], got["WEAR:LEGS"]) == (40, 10) and "WEAR:FEET" not in got, got
    assert not any(k.startswith("WEAR") for k in goods(T.lacks(s, OFF, 100, {}, Memory())))
    del s["needs"]["clothing"]["wearable"]
    assert M.wear_wants(s, CFG, 100) == [], "a wardrobe nobody counted is no want"


@test("1,400 of goods and no agreement: mugs for the next caravan, once a month; none with enough in store")
def _():
    class Ctx:
        cfg, memory = CFG, Memory()
    s, out = fort(), []
    s["buildings"].setdefault("workshops", {})["Craftsdwarfs"] = 1
    s["industry"]["ore_stock_by"] = {}
    was, W.stone_short = W.stone_short, lambda *a, **k: False
    try:
        W.export_rule(s, Ctx, out, [])
        assert [p.action.get("recipe") for p in out] == ["stone_mugs"] and out[0].rule == "export_stock", out
        W.record(out[0].action, {"ok": True}, Ctx.memory, W.abs_tick(s))
        out.clear()
        W.export_rule(s, Ctx, out, [])
        assert out == []
        Ctx.memory = Memory()
        W.export_rule(fort(worth=4500), Ctx, out, [])
        Ctx.cfg = OFF
        W.export_rule(s, Ctx, out, [])
        assert out == []
    finally:
        W.stone_short = was
    s["trade"]["bans"] = [{"item": "GOBLET", "days_left": 60}]
    s["mandates"] = [{"kind": "Export", "item": "GOBLET", "days_left": 60, "remaining": 1, "total": 1}]
    import planner_core as C
    keep, C.stone_short = C.stone_short, lambda *a, **k: False
    try:
        s["military"]["gear"]["all_bars"] = {}
        assert M.ware(s, CFG, 10, 100)[0]["recipe"] == "stone_figurine", "no mugs while the mayor bans goblets"
        s["military"]["gear"].update(all_bars={"PLATINUM": 16}, forges=1)
        s["supplies"]["fuel"] = 50
        assert M.ware(s, CFG, 10, 100)[0] == {"recipe": "metal_crafts", "amount": 6, "material": "INORGANIC:PLATINUM"}
        C.stone_short = lambda *a, **k: True
        s["military"]["gear"]["all_bars"] = {}
        s["needs"]["bones"], s["stocks"]["wood"] = 5, 334
        assert M.ware(s, CFG, 10, 100)[0] == {"recipe": "wood_crafts", "amount": 10}
        s["stocks"]["wood"] = 111
        assert M.ware(s, CFG, 10, 100) is None
    finally:
        C.stone_short = keep


@test("native platinum by the smelter for six years: four stones smelted for the caravans, not twice, nor with fuel low")
def _():
    s = fort()
    s["buildings"]["furnaces"] = {"Smelter": 2}
    s["military"]["gear"].update(all_bars={"SILVER": 4}, forges=2)
    s["industry"]["ore_stock_by"] = {"MAGNETITE": {"n": 24, "metals": ["IRON"]}, "NATIVE_PLATINUM": {"n": 9, "metals": ["PLATINUM"]}}
    s["supplies"]["fuel"] = 57

    class Ctx:
        cfg, memory = CFG, Memory()
    out = []
    W.export_rule(s, Ctx, out, [])
    p, = [p for p in out if p.rule == "export_ore"]
    assert p.action["material"] == "INORGANIC:NATIVE_PLATINUM" and p.action["amount"] == 4, p.action
    for change in ({"supplies": {"fuel": 12}}, {"military": {"gear": {"all_bars": {"PLATINUM": 20}, "forges": 2}}},
                   {"orders": [{"recipe": "smelt_ore", "material": "INORGANIC:NATIVE_PLATINUM", "by_ai": True, "amount_left": 3, "amount": 3}]}, {"trade": dict(s["trade"], goods_value=5000)}):
        out = []
        W.export_rule(dict(s, **change), Ctx, out, [])
        assert not any(p.rule == "export_ore" for p in out), change


@test("a visit from its coming to its going: one line, with the deal, or with why there was none")
def _():
    m = Memory()
    M.note(fort(0, "Approaching"), m, CFG)
    M.record({"type": "bring_goods"}, {"ok": True, "items": 60, "value": 3000}, m, 0)
    M.note(fort(4, at_depot=60, trader={"at_depot": True}), m, CFG)
    M.record({"type": "trade_deal"}, {"ok": True, "traded": True, "buy_value": 2100, "give_value": 3300, "offered": 5000,
                                      "brought": 9000, "on_sale": {"CLOTH:SILK": 0, "SKIN_TANNED": 90}}, m, 0)
    s = fort(30, None)
    M.note(s, m, CFG)
    row, = M.journal({}, m)
    assert (row["bought"], row["hauled"], row["to_depot_days"], row["days"], row["missing"]) == (2100, 60, 4, 30, ["CLOTH:SILK"]), row
    assert s["trade_visits"] == {"n": 1, "bought": 2100, "traded": 1}
    M.note(fort(100), m, CFG)
    M.record({"type": "trade_deal"}, {"ok": False, "error": "too dear: 400 for 40", "offer_value": 2847}, m, 0)
    M.note(fort(130, None), m, CFG)
    M.note(fort(200, "Approaching"), m, CFG)
    s = fort(210, None)
    M.note(s, m, CFG)
    a, b = M.journal({}, m)
    assert a["why"] == "too dear: 400 for 40" and b["why"] == "it never reached the depot" and s["trade_visits"]["n"] == 3
    from effects import trade_more as E
    assert E.per_visit(s) == 700 and E.untraded(s) == 2 and E.per_visit({}) is None
    x = Memory()
    note_cycle(fort(), x, CFG)
    assert x.ext["trademore"]["now"], "the feature is loaded"
    x = Memory()
    note_cycle(fort(), x, OFF)
    assert not x.ext.get("trademore", {}).get("now")


@test("the tool prints a row for each caravan of a journal")
def _():
    spec = importlib.util.spec_from_file_location("caravan_rows", ROOT / "tools/caravan_rows.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    ev = lambda i, t, text: {"time": f"2026-01-01T00:00:{i:02d}", "kind": "event", "event": {"tick": t, "year": 251, "text": text}}   # noqa: E731
    dec = lambda i, a, r, why="": {"time": f"2026-01-01T00:00:{i:02d}", "kind": "decision", "reason": why, "action": {"type": a},      # noqa: E731
                                   "result": r, "date": {"year": 251, "tick": 220000}}
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "journal.jsonl").write_text("\n".join(json.dumps(x) for x in (
            ev(1, 216340, "A caravan from Tumamshorast has arrived.  Overall trade sentiments are lukewarm."),
            dec(2, "bring_goods", {"ok": True, "items": 40}, "a caravan from X is at the depot: take"),
            dec(3, "trade_deal", {"traded": True, "buy_value": 95, "give_value": 120}),
            ev(4, 250000, "A elven caravan from Cadenithithu has arrived.  Overall trade sentiments are cautious."))), encoding="utf-8")
        own, elves = tool.rows(tmp)
    assert own["who"] == "own" and own["hauled"] == 40 and own["deal"]["buy_value"] == 95 and own["feel"] == "lukewarm"
    assert elves["who"] == "elven" and elves["why"] == "never at the depot"


LUA = r"""
local feat_src, trade_src, depot_src = ...
local types = {}
for i, n in ipairs{'ARMOR', 'PANTS', 'SHOES', 'HELM', 'WEAPON'} do types[n] = i; types[i] = n end
local size = {[1] = 60000, [2] = 60000, [3] = 70000}       -- dwarf, elf, human
df = {item_type = types, creature_raw = {find = function(r) return {adultsize = size[r]} end},
      global = {plotinfo = {race_id = 1}, world = {buildings = {other = {}}, units = {active = {}}}}}
dfhack = {matinfo = {decode = function(it) return {inorganic = it.metal and {id = it.metal} or nil} end},
          units = {isDead = function() return false end}}
local real = reqscript
reqscript = function(n) return {} end
local F = setmetatable({}, {__index = _G})
assert(load(feat_src, 'feat', 't', F))()
F.set_terms({wide = true, cap = 2})
local function piece(t, id, race, level, wear, metal)
  return {subtype = {id = id, armorlevel = level}, wear = wear or 0, metal = metal,
          getType = function() return types[t] end, getMakerRace = function() return race end}
end
local cats = {F.gear_category(piece('ARMOR', 'ITEM_ARMOR_SHIRT', 1, 0)) or '-', F.gear_category(piece('PANTS', 'ITEM_PANTS_PANTS', 2, 0)) or '-',
  F.gear_category(piece('SHOES', 'ITEM_SHOES_SHOES', 1, 0)) or '-', F.gear_category(piece('SHOES', 'ITEM_SHOES_SHOES', 3, 0)) or '-',
  F.gear_category(piece('SHOES', 'ITEM_SHOES_SOCKS', 1, 0)) or '-', F.gear_category(piece('ARMOR', 'ITEM_ARMOR_LEATHER', 1, 1)) or '-',
  F.gear_category(piece('PANTS', 'ITEM_PANTS_PANTS', 1, 0, 1)) or '-', F.gear_category(piece('ARMOR', 'ITEM_ARMOR_MAIL_SHIRT', 1, 2, 0, 'IRON')) or '-'}
-- two depots, the merchants on their way to the second
local function dep(x, built) return {x1 = x, x2 = x + 4, y1 = 0, y2 = 4, z = 1, getBuildStage = function() return built and 1 or 0 end,
                                     getMaxBuildStage = function() return 1 end} end
local block = trade_src:match('\nfunction bound_for.-\nend\n')
local E = setmetatable({}, {__index = _G})
assert(load(block, 'bound', 't', E))()
local out, ins = dep(0, true), dep(50, true)
df.global.world.units.active = {{flags1 = {merchant = true}, path = {dest = {x = 52, y = 2, z = 1}}}}
local to = E.bound_for({out, ins}) == ins
df.global.world.units.active[1].path.dest.x = 900
local none = E.bound_for({out, ins}) == nil
-- the wagons: none can come without a landholder or the monarch
local D = setmetatable({}, {__index = _G})
local posts = {}
dfhack.units.getCitizens = function() return {1} end
dfhack.units.getNoblePositions = function() return posts end
local N = {position_info = function(p) return p end,
           title_of = function(ps) for _, p in ipairs(ps) do if p.monarch or p.land_holder then return 'baron' end end end}
reqscript = function(n) return n == 'ai-noble-demands' and N or {} end
assert(load(depot_src, 'depot', 't', D))()
local w1 = D.wagons_come()
posts = {{code = 'BARON', land_holder = 1}}
local w2 = D.wagons_come()
dfhack.units.getNoblePositions = nil
local w3 = D.wagons_come()
-- the inside depot: our check clear 40 days, the game's own mark at no
D.now = function() return 100 * 1200 end
D.look_at = function() return nil end
B0 = {deep_depot_status = function() return {depot = 'built', wagon_access = false, wagon_check = 'clear'} end}
reqscript = function(n) return n == 'ai-builder' and B0 or {} end
D.wagons_come = function() return false end
local p1 = D.proven({clear_since = 60 * 1200, depot = {}}, true)
D.wagons_come = function() return true end
local p2 = D.proven({clear_since = 60 * 1200, depot = {}}, true)
D.wagons_come = function() return nil end
local p3 = D.proven({clear_since = 60 * 1200, depot = {}}, true)
return table.concat(cats, ' '), to, none, tostring(w1) .. ' ' .. tostring(w2) .. ' ' .. tostring(w3), tostring(p1) .. ' ' .. tostring(p2) .. ' ' .. tostring(p3)
"""


@test("(Lua) clothes a dwarf can wear; the depot the merchants walk to; no wagon's proof asked where none can come")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = lambda n: (ROOT / "lua" / n).read_text(encoding="utf-8")      # noqa: E731
    cats, to, none, come, proof = LuaRuntime(unpack_returned_tuples=True).execute(
        LUA, src("ai-feat-trade.lua"), src("ai-trade.lua"), src("ai-feat-depot.lua"))
    assert cats == "WEAR:BODY WEAR:LEGS WEAR:FEET - - - - ARMOR:METAL", cats
    assert to and none
    assert come == "false true nil" and proof == "true false false", (come, proof)


if __name__ == "__main__":
    finish()
