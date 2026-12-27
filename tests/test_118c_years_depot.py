"""(0.118c years) What three passed first years of game 8 (0.116) had wrong, on their own reports' numbers:
a merchant cut off in a pool kept DF's trade screen at "still unloading" all visit (Garden fort: nothing sold, he and his guard frozen in);
the depot 58 days unbuilt, last of twelve pieces; no pile for finished goods for most of a year."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

import planner_outside as O  # noqa: E402
from planner import PLANNER_CONFIG, Memory  # noqa: E402

DAY, T0 = 1200, 250 * 403200 + 220864            # 17 Limestone 250: the caravan at the depot
CFG = dict(PLANNER_CONFIG)


def fort(days: float, **car) -> dict:
    now = T0 + int(days * DAY)
    c = {"entity": 300, "own": True, "state": "AtDepot", "days_left": 20, "merchants": 4, **car}
    return {"settings": {"traits": {}, "set_pop_cap": True, "fort_goal": "expand"}, "society": {"pop_cap": 200}, "dwarves": {"total": 19},
            "stocks": {}, "others_on_map": {}, "date": {"year": now // 403200, "tick": now % 403200},
            "migration": {"civ": True, "force": "force", "hermit_tool": False, "queued": 0, "caravans": [c]}}


def cycle(m, s, cfg=CFG):
    props = []
    O.note_outside(s, m, cfg)
    O._drought_rule(s, m, cfg, props, [])
    return props


@test("a merchant cut off from depot and edge for a day, the caravan still trading: taken to his fellows; not before, not when he is back")
def _():
    m = Memory()
    assert not cycle(m, fort(0, cut_off=1)) and not cycle(m, fort(0.5, cut_off=1))
    p = cycle(m, fort(1.1, cut_off=1))
    assert [(x.rule, x.action) for x in p] == [("cut_off_caravan", {"type": "free_caravan", "entity": 300, "step": "depot"})], p
    O.note_caravan_try(p[0], {"ok": True, "moved": 1}, m, T0)
    assert not m.outside.get("stuck"), "no step of the way out is used up by it"
    assert not cycle(m, fort(1.5)) and not cycle(m, fort(3, cut_off=1)), "the day starts anew"
    m2 = Memory()
    off = {**CFG, "tradewide_cut_off_days": 0}
    assert not cycle(m2, fort(0, cut_off=1), off) and not cycle(m2, fort(9, cut_off=1), off)


FAKE = r"""
local src = ...
local W = {tp = {}}
local env = setmetatable({}, {__index = _G})
env.CR_OK = 0
local function unit(id, x, y, z, grp, race)
  return {id = id, civ_id = 300, race = race or 1, pos = {x = x, y = y, z = z, grp = grp}, animal = {leave_countdown = 0}, opponent = {unit_id = -1},
          flags1 = {merchant = true, left = false, inactive = false, forest = false, caged = false, chained = false}}
end
W.pool = unit(1, 64, 123, 170, 5)          -- in the pool: a walk group of its own, no way anywhere
W.there = unit(2, 56, 150, 169, 7)         -- at the depot
W.gate = unit(3, 20, 20, 170, 8)           -- outside a shut gate: he can still leave
W.wagon = unit(4, 64, 122, 170, 5, 2)
W.units = {W.pool, W.there, W.gate, W.wagon}
W.car = {entity = 300, trade_state = 2, time_remaining = 5000, flags = {tribute = false}}
env.df = {global = {timed_events = {}, plotinfo = {civ_id = 300, caravans = {W.car}},
                    world = {units = {active = W.units}, map = {x_count = 200, y_count = 200, z_count = 180},
                             buildings = {other = {TRADE_DEPOT = {{x1 = 54, x2 = 58, y1 = 149, y2 = 153, z = 169}}}}}},
          creature_raw = {find = function(r) return {creature_id = r == 2 and 'WAGON' or 'DWARF'} end},
          caravan_state = {T_trade_state = {[1] = 'Approaching', [2] = 'AtDepot', [3] = 'Leaving'}}, timed_event_type = {Migrants = 2},
          historical_entity = {find = function(id) return {id = id} end}}
env.dfhack = {findScript = function() return nil end,
              units = {isDead = function() return false end, getContainer = function() return nil end,
                       teleport = function(u, p) table.insert(W.tp, u.id); u.pos = {x = p.x, y = p.y, z = p.z, grp = 7}; return true end},
              maps = {getWalkableGroup = function(p) return p.grp end}}
env.reqscript = function(name)
    if name == 'ai-way-out' then return {edge_groups = function() return {[7] = true, [8] = true} end} end
    error('no module ' .. tostring(name))
end
assert(load(src, 'ai-recovery', 't', env))()
return env, W
"""


@test("lua: only the one with no way at all is counted and moved (not one before a shut gate, no wagon); a caravan coming is left alone")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    env, w = LuaRuntime(unpack_returned_tuples=True).execute(FAKE, module_src("ai-recovery.lua"))
    one = lambda: list(env.caravans().values())[0]                                     # noqa: E731
    assert one().cut_off == 1, dict(one())
    d = env.free_caravan(300, True, "depot")
    assert d.ok and d.dry_run and d.moved == 1 and not list(w.tp.values()), dict(d)
    d = env.free_caravan(300, False, "depot")
    assert d.ok and list(w.tp.values()) == [1] and (w.pool.pos.x, w.pool.pos.y, w.pool.pos.z) == (56, 150, 169), dict(d)
    assert w.pool.flags1.forest is False, "he is there to trade, not told to leave"
    assert one().cut_off is None and env.free_caravan(300, False, "depot").ok is False
    # nobody at the depot yet, or the caravan on its way: nothing counted
    w.pool.pos.grp, w.pool.pos.x = 5, 64
    w.car.trade_state = 1
    assert one().cut_off is None
    w.car.trade_state, w.there.pos.x = 2, 90
    assert one().cut_off is None and env.free_caravan(300, False, "depot").ok is False


@test("a storage level dug for wood brings the fort's first pile for finished goods; none where one stands or nothing lies about")
def _():
    from planner_stores import storage_piles
    def st(**fg):
        return {"logistics": {"storage": {"wood": {"tiles": 0, "used": 0, "loose": 42}, "finished_goods": {"used": 0, "in_workshops": 0, **fg}}}}
    assert storage_piles(st(tiles=0, loose=11), CFG, ["wood"], 7) == ["wood", "finished_goods"]       # Garden fort, summer 250
    assert storage_piles(st(tiles=9, loose=11), CFG, ["wood"], 7) == ["wood"]
    assert storage_piles(st(tiles=0, loose=0), CFG, ["wood"], 7) == ["wood"]
    assert "finished_goods" in storage_piles(st(tiles=0, loose=11), CFG, ["wood", "food", "gems", "cloth", "leather"], 7)
    assert storage_piles({"logistics": {"storage": {"wood": {"loose": 42}}}}, CFG, ["wood"], 7) == ["wood"]


@test("a depot ordered a week ago with its parts there is built before the chests and cabinets of 50 days")
def _():
    from types import SimpleNamespace as N
    from features import f_finished as F
    def row(i, kind, days):
        return {"id": i, "kind": kind, "days": days, "reach": True, "own": True, "x": 1, "y": 1, "z": 1, "e": 38}
    pieces = {str(i): {"level": 2, "kind": "bedrooms", "closed": True, "sure": True} for i in range(100, 113)}
    def ask(depot_days):
        rows = [row(i, "Cabinet", 52) for i in range(100, 113)] + [row(134, "TradeDepot", depot_days)]
        s = {"finished": {"mode": True, "pieces": pieces}, "built_watch": {"n": len(rows), "list": rows}}
        props = []
        F.finished_rule(s, N(cfg=dict(CFG), memory=N(ext={"finished": {}}), now=10 ** 8), props, [])
        return next(p.action["ids"] for p in props if p.rule == "pieces_first")
    assert ask(8)[0] == 134 and len(ask(8)) == 12, ask(8)
    assert 134 not in ask(3)


if __name__ == "__main__":
    finish()
