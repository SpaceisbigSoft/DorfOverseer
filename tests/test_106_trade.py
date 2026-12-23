"""(0.106, W5 2.3 and 2.5) Trade that closes, buys what the fort lacks, and
migrant waves called after the caravan has gone: proved on the 5 Dec run's 52
recorded offers and its caravan, call and wave days (tests/fixtures/f106/trade.json).

    python tests/test_106_trade.py
"""

from __future__ import annotations

import copy
import json
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import test, finish  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

import planner_migrant_calls as MC  # noqa: E402
import planner_outside as O  # noqa: E402
import planner_recovery as R  # noqa: E402
import planner_trade_terms as T  # noqa: E402
from planner import PLANNER_CONFIG as CFG, Memory  # noqa: E402
from planner_trade import _trade_rules, trade_wants  # noqa: E402

DATA = json.loads((ROOT / "tests" / "fixtures" / "f106" / "trade.json").read_text(encoding="utf-8"))
DEALS = DATA["deals"]
DAY, YEAR = 1200, 403200


def mem():
    m = Memory()
    if not isinstance(getattr(m, "ext", None), dict):
        m.ext = {}
    return m


# ---- 1. the offer made again (Lua) ---------------------------------------------------------

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None
    print("SKIPPED in part: the Lua tests need the lupa package (pip install lupa)")

WORLD = r"""
local trade_src, feat_src, buys, fort_n, fort_value, needs, opts = ...
-- the merchants' goods of a recorded offer (its category, count, value), the
-- fort's `fort_n` goods worth `fort_value` in all; they say yes at `needs`
-- times the price, no below it
local NAMES = {'BAR', 'CLOTH', 'THREAD', 'SKIN_TANNED', 'WOOD', 'SEEDS', 'DRINK', 'MEAT', 'FIGURINE', 'FOOD', 'HELM',
               'WEAPON', 'BIN', 'BARREL', 'BOX', 'BAG'}
local item_type = {}
for i, n in ipairs(NAMES) do item_type[n] = i; item_type[i] = n end
local function vec(list)
    local v = {}
    for i, x in ipairs(list) do v[i - 1] = x end
    return setmetatable(v, {__len = function() return #list end})
end
local function item(t, value, n, tok, mat)
    local it = {t = item_type[t], value = value, n = n or 1, token = tok or 'INORGANIC:STONE', mat = mat or 0,
                flags = {trader = false}, improvements = {}}
    it.getType = function(self) return self.t end
    it.getMaterial = function(self) return self.mat end
    it.getStackSize = function(self) return self.n end
    it.hasImprovements = function() return false end
    it.getMakerRace = function() return 1 end
    return it
end
local env = setmetatable({}, {__index = _G})
env.ipairs = function(t)
    if getmetatable(t) and getmetatable(t).__len then
        local i, n = -1, #t
        return function() i = i + 1; if i < n then return i, t[i] end end
    end
    return ipairs(t)
end
local merch, fort = {}, {}
for _, b in ipairs(buys) do
    local cat, tok = b[1], nil
    if cat:find('^BAR:') then cat, tok = 'BAR', 'INORGANIC:' .. b[1]:sub(5) end
    if cat == 'FOOD' then cat = 'MEAT' end
    table.insert(merch, item(cat, b[3], b[2], tok))
end
local each = fort_value // fort_n
for i = 1, fort_n do table.insert(fort, item('FIGURINE', i == 1 and fort_value - each * (fort_n - 1) or each)) end
for _, x in ipairs(opts.fort or {}) do table.insert(fort, item(x[1], x[2], 1, x[3], x[4])) end
local function flags(n) local f = {}; for i = 1, n do f[i] = {selected = false, contained = false} end; return f end
local mf, ff = flags(#merch), flags(#fort)
local saved, presses = {}, {}
local trade = {open = true, havetalker = 1, stillunloading = 0, counter_offer = false, talkline = 0,
               mer = {entity = 308, import_value = 5, haggle_fail_count = 0},
               good = {[0] = vec(merch), [1] = vec(fort)}, goodflag = {[0] = vec(mf), [1] = vec(ff)}}
env.df = {item_type = item_type,
          talk_line_type = {[0] = 'Greet', [8] = 'Trade', [30] = 'CouldNotFindCounterOffer1'},
          historical_entity = {find = function() return {race = opts.race or 1} end},
          creature_raw = {find = function(r) return {creature_id = r == 2 and 'ELF' or 'DWARF', adultsize = 6000} end},
          global = {world = {items = {other = {}}, buildings = {other = {TRADE_DEPOT = {}}}},
                    plotinfo = {caravans = {}, race_id = 1},
                    gps = {mouse_x = 40, mouse_y = 50, dimx = 120, dimy = 60, tile_pixel_x = 8, tile_pixel_y = 12},
                    game = {main_interface = {trade = trade}}},
          caravan_state = {T_trade_state = {Approaching = 1, AtDepot = 2}}}
env.dfhack = {items = {getValue = function(it) return it.value end, getContainedItems = function() return {} end,
                       getDescription = function(it) return item_type[it.t] end},
              matinfo = {decode = function(it)
                  local id = it.token:gsub('^INORGANIC:', '')
                  return {getToken = function() return it.token end, inorganic = {id = id},
                          material = {flags = {WOOD = it.token == 'WOOD'}}} end},
              persistent = {getSiteData = function(k, d) return saved[k] or d end,
                            saveSiteData = function(k, v) saved[k] = v end},
              screen = {readTile = function() return nil end},
              gui = {getDFViewscreen = function() return {} end}}
env.require = function(name)
    if name ~= 'gui' then return require(name) end
    return {simulateInput = function(_, key)
        if key == 'LEAVESCREEN' then trade.open = false; return end
        local buy, give = 0, 0
        for i, f in ipairs(mf) do if f.selected then buy = buy + merch[i].value end end
        for i, f in ipairs(ff) do if f.selected then give = give + fort[i].value end end
        table.insert(presses, give / buy)
        if give >= buy * needs then
            trade.talkline = 8
        else
            trade.talkline = 30; trade.mer.haggle_fail_count = trade.mer.haggle_fail_count + 1
        end
    end}
end
local feat
env.reqscript = function(n)
    if n == 'ai-feat-trade' and feat then return feat end
    error('no script ' .. tostring(n))
end
if not opts.old then
    local fenv = setmetatable({}, {__index = env})
    assert(load(feat_src, 'ai-feat-trade', 't', fenv))()
    feat = fenv
    if not opts.no_terms then fenv.set_terms({retries = 2, cap = opts.cap or 2.0, must = opts.must or {}, helms = opts.helms}) end
end
assert(load(trade_src, 'ai-trade', 't', env))()
return env, presses, feat, ff
"""


def offer(deal_, needs, **opts):
    """A recorded refused offer put to merchants who want `needs` times the
    price: (the bridge's r, p, the margins pressed at, env)."""
    lua = LuaRuntime(unpack_returned_tuples=True)
    t = lambda x: lua.table_from([t(y) for y in x]) if isinstance(x, (list, tuple)) else x   # noqa: E731
    o = lua.table_from({k: t(v) for k, v in opts.items()})
    env, presses, feat, ff = lua.execute(WORLD, module_src("ai-trade.lua"), module_src("ai-feat-trade.lua"),
                                         t(deal_["bought"]), deal_["given"], deal_["give"], needs, o)
    env.calibrate("Trade")
    wants = lua.table_from([lua.table_from({"key": k, "count": n}) for k, n in deal_["wants"]])
    r = env.deal(wants, opts.get("margin", 1.2), False, None, lua.table())
    p = env.press("Trade", None) if r.ok else None
    return r, p, [presses[i] for i in range(1, len(presses) + 1)], env, ff


REFUSED = [d for d in DEALS if not d["traded"]]


@test("the record: 14 of the 36 offers at 1.2 refused, none of the 16 at 1.5 or more; D's five all refused")
def _():
    low = [d for d in DEALS if d["margin"] < 1.5]
    high = [d for d in DEALS if d["margin"] >= 1.5]
    assert (len(low), len([d for d in low if not d["traded"]])) == (36, 14)
    assert (len(high), len([d for d in high if not d["traded"]])) == (16, 0)
    assert [d["traded"] for d in DEALS if d["fort"] == "D"] == [False] * 5


if LuaRuntime:
    @test("each of the 14 refused offers, put again in the same visit at 1.5, closes; without the terms: one press, "
          "refused, and the bridge said ok (the bug)")
    def _():
        assert len(REFUSED) == 14
        for d in REFUSED:
            r, p, at, env, _ff = offer(d, 1.5, old=True)
            assert len(at) == 1 and not p.traded and r.ok, (d["fort"], d["year"], at)       # as recorded
            r, p, at, env, _ff = offer(d, 1.5)
            assert r.ok and p.traded and p.closed and len(at) == 2, (d["fort"], d["year"], at, r.error)
            assert abs(r.margin - 1.5) < 1e-6 and len(r.tries) == 1 and r.tries[1].margin == 1.2, dict(r)
            assert r.civ == 308 and r.buy_value > 0 and r.give_value <= 2.0 * r.buy_value + 60, dict(r)
            assert not r.refused and env.is_done(env.df["global"].game.main_interface.trade.mer)

    @test("refused at every step: at most two tries more, never past the cap, and the answer is a refusal, not ok")
    def _():
        d = REFUSED[4]
        for x in REFUSED:
            at = offer(x, 9)[2]
            assert len(at) == 3 and max(at) <= 2.25, (x["fort"], x["year"], at)
        r, p, at, env, _ff = offer(d, 9)
        assert r.ok is False and r.refused and "refused" in r.error and len(r.tries) == 3, dict(r)
        assert p.closed and not p.traded and p.held is None, dict(p)
        r, p, at, env, _ff = offer(d, 9, cap=1.6)
        assert len(at) == 2 and max(at) <= 1.76, at
        assert env.press("Trade", None).rejected                  # the screen is closed

    @test("no terms set: the feature file there changes nothing (one press, the old answer)")
    def _():
        r, p, at, env, _ff = offer(REFUSED[0], 1.5, no_terms=True)
        assert len(at) == 1 and r.ok and not p.traded and r.tries is None and r.civ is None and p.refused is None

    @test("the cap: a dear good isn't given for a little food (400 for 30 on 5 Dec); a mood's want is worth it")
    def _():
        d = {"bought": [["FOOD", 5, 10]] * 3, "given": 1, "give": 400, "wants": [["FOOD", 50]]}
        r, p, at, *_ = offer(d, 1.0, old=True)
        assert p.traded and r.give_value == 400 and r.buy_value == 30, dict(r)
        r, p, at, *_ = offer(d, 1.0)
        assert not r.ok and r.rejected and "too dear" in r.error and not at, dict(r)
        d = {"bought": [["CLOTH", 1, 30]], "given": 1, "give": 400, "wants": [["CLOTH", 1]]}
        r, p, at, *_ = offer(d, 1.0, must=["CLOTH"])
        assert p.traded and r.give_value == 400, dict(r)

    @test("sold: a spare helm when the terms say so; nothing with wood in it to elves; steel never")
    def _():
        d = {"bought": [["CLOTH", 1, 100]], "given": 1, "give": 1, "wants": [["CLOTH", 1]]}
        helm = [["HELM", 150, "INORGANIC:IRON", 0]]
        r, *_ = offer(d, 1.0, fort=helm)
        assert not r.ok                                                   # no helms among the terms
        r, p, at, env, ff = offer(d, 1.0, fort=helm, helms=5)
        assert p.traded and ff[2].selected, dict(r)
        r, *_ = offer(d, 1.0, fort=[["HELM", 150, "INORGANIC:STEEL", 0]], helms=5)
        assert not r.ok
        wood = [["FIGURINE", 150, "WOOD", 0]]
        assert offer(d, 1.0, fort=wood)[1].traded
        assert not offer(d, 1.0, fort=wood, race=2)[0].ok                 # race 2: elves


# ---- 2. the margin learned by civilisation -------------------------------------------------

def reply(m, traded, tries=(), civ=308, **kw):
    return {"civ": civ, "margin": m, "traded": traded, "refused": not traded, "answer": "Trade" if traded else "No",
            "tries": [{"margin": x} for x in tries], "buy_value": 100, "give_value": round(100 * m), **kw}


@test("the margin: raised by a refusal, kept for that civ alone, let down by three deals in a row, never past the cap")
def _():
    m, a = mem(), {"type": "trade_deal"}
    assert T.civ_margin(m, 308, 1.2, CFG) == 1.2
    T.record_trade(a, reply(1.5, True, [1.2]), m, 1, CFG)
    assert T.civ_margin(m, 308, 1.2, CFG) == 1.5 and T.civ_margin(m, 12, 1.2, CFG) == 1.2
    for i in range(3):
        T.record_trade(a, reply(1.5, True), m, 2 + i, CFG)
    assert T.civ_margin(m, 308, 1.2, CFG) == 1.4
    T.record_trade(a, reply(2.0, False, [1.4, 1.5, 2.0]), m, 9, CFG)
    assert T.civ_margin(m, 308, 1.2, CFG) == 2.0
    T.record_trade(a, dict(reply(1.2, True, civ=12), counter={"accepted": True, "give": 560, "value": 120, "buy": 466}),
                   m, 10, CFG)
    assert T.civ_margin(m, 12, 1.2, CFG) == 1.53            # A, 251
    # nothing pressed, or no civ: nothing learned
    before = copy.deepcopy(m.ext)
    T.record_trade(a, {"ok": False, "error": "no crafts"}, m, 11, CFG)
    T.record_trade({"type": "bring_goods"}, reply(1.2, False), m, 11, CFG)
    assert m.ext == before
    j = T.trade_journal(m)
    assert len(j) == 6 and j[4]["traded"] is False and j[4]["next_margin"] == 2.0 and not T.trade_journal(m), j
    json.dumps(m.ext)


@test("the deal opens at the civ's margin; with trade_on off, at the fort's own and with the old wants")
def _():
    s = copy.deepcopy(DATA["states"]["D252"])
    s["trade"] = {"depot": True, "caravans": [{"civ": "The Moral Wire", "state": "AtDepot"}], "goods": 0, "at_depot": 36,
                  "trader": {"at_depot": True, "can_open": True, "fresh": True},
                  "screen": {"open": True, "ready": True, "by_ai": True, "civ": 308}}
    m = mem()
    T.record_trade({"type": "trade_deal"}, reply(1.5, True, [1.2]), m, 1, CFG)

    def act(cfg):
        props: list = []
        _trade_rules(copy.deepcopy(s), cfg, 49, props, [], None, m)
        return next(p.action for p in props if p.rule == "trade_deal")
    a = act(CFG)
    assert a["margin"] == 1.5 and a["civ"] == 308 and not any(w["key"] in ("FOOD", "DRINK") for w in a["wants"]), a
    b = act(dict(CFG, trade_on=False))
    assert b["margin"] < 1.5 and "civ" not in b and [w["key"] for w in b["wants"]].count("FOOD") == 1, b


# ---- 3. what is bought, what is sold -------------------------------------------------------

@test("bought: D's autumn 252 asked 500 food with 667 in store and no leather; now the mood kit, metal, cloth and "
      "leather, and wood for its 12 logs out of reach")
def _():
    s = DATA["states"]["D252"]
    old = {w["key"]: w["count"] for w in trade_wants(s, CFG, 49, {})}
    assert old["FOOD"] == 500 and "ANVIL" not in old
    m = mem()
    m.ext["moods"] = {"wants": [{"kind": "leather", "n": 5, "why": "kit"}, {"kind": "bone", "n": 4, "why": "kit"},
                                {"kind": "raw_glass", "n": 3, "why": "a mood"}, {"kind": "silk", "n": "x"}, None]}
    new = T.lacks(s, CFG, 49, {}, m)
    keys = [w["key"] for w in new]
    assert keys[:2] == ["SKIN_TANNED", "ROUGH:GLASS"], keys
    assert "FOOD" not in keys and "DRINK" not in keys and "WEAPON:METAL" in keys and "ANVIL" in keys, keys
    assert keys.index("BAR:STEEL") < keys.index("CLOTH") < keys.index("WEAPON:METAL") < keys.index("WOOD"), keys
    assert next(w["count"] for w in new if w["key"] == "SKIN_TANNED") == 15      # the larger of the two
    hungry = copy.deepcopy(s)
    hungry["stocks"].update(prepared_meals=20, meat=0, fish=0, plants=0, eggs=0, cheese=0)
    assert next(w for w in T.lacks(hungry, CFG, 49, {}, mem()))["key"] == "FOOD"
    # a count the report doesn't have is no want (the smelter's own list reads them its old way)
    blank = {"stocks": {}, "supplies": {}, "dwarves": {"total": 49}, "buildings": {}}
    left = [w["key"] for w in T.lacks(blank, CFG, 49, {}, mem())]
    assert not [k for k in left if not k.startswith("BAR:")] and "BAR:COAL" not in left, left


@test("sold: A's autumn 254 (1307 meals for 100, 48 spare helms, 54 soldiers): the surplus alone; D's 252: nothing")
def _():
    a = T.surplus(DATA["states"]["A254"], CFG)
    assert a["meals"] == 200 and 0 < a["helms"] <= 48 - (54 - 24) - 5 and a["shields"] == 0, a
    assert not any(T.surplus(DATA["states"]["D252"], CFG).values())
    assert not any(T.surplus({"dwarves": {"total": 5}}, CFG).values())


@test("the terms: sent when a caravan is about and they differ, once; never without a bridge that has them; taken back "
      "when switched off")
def _():
    s = copy.deepcopy(DATA["states"]["A254"])

    def run(tr, cfg=CFG):
        s["trade"], props = tr, []
        T.trade_terms_rule(s, types.SimpleNamespace(memory=mem(), cfg=cfg), props, [])
        return [p.action for p in props]
    cs = [{"civ": "x", "state": "Approaching"}]
    assert not run({"depot": True, "caravans": cs}) and not run({"depot": True, "caravans": [], "terms": False})
    a = run({"depot": True, "caravans": cs, "terms": False})
    assert len(a) == 1 and a[0]["retries"] == 2 and a[0]["cap"] == 2.0 and a[0]["meals"] == 200, a
    in_force = {k: v for k, v in a[0].items() if k != "type"}
    assert not run({"depot": True, "caravans": cs, "terms": in_force})
    assert run({"depot": True, "caravans": cs, "terms": dict(in_force, helms=40)})        # more than is spare
    off = dict(CFG, trade_on=False)
    assert run({"depot": True, "caravans": [], "terms": in_force}, off) == [{"type": "trade_terms", "off": True}]
    assert not run({"depot": True, "caravans": cs, "terms": False}, off)


# ---- 4. the migrant calls -------------------------------------------------------------------

def replay(fort: str, cfg: dict, until=(252, 1)):
    """The fort's days, its own caravan and its waves as recorded, up to the
    wave a recorded call brought (left out, so that ours is seen): the days the
    AI's rule asks for a call, none of them answered."""
    ev = DATA["events"][fort]
    called = {(y, d) for y, d, k in ev if k == "call"}
    waves = {(y, d) for y, d, k in ev if k == "wave" and (y, d) not in called and (y, d - 1) not in called}
    came = {y: d for y, d, k in ev if k == "own_came"}
    came[250] = 180
    gone = {y: d + 5 for y, d, k in ev if k == "own_leaving"}
    gone.update({y: d for y, d, k in ev if k == "own_gone"})
    m, pop, asked = mem(), 14, []
    for abs_day in range(250 * 336 + 80, until[0] * 336 + until[1]):
        y, d = divmod(abs_day, 336)
        pop += 6 if (y, d) in waves else 0
        s = {"settings": {"traits": {}, "set_pop_cap": True, "fort_goal": "expand"}, "society": {"pop_cap": 100},
             "dwarves": {"total": pop}, "stocks": {"drink": 20 * pop, "prepared_meals": 20 * pop},
             "migration": {"civ": True, "force": "force", "hermit_tool": False, "queued": 0},
             "others_on_map": {}, "date": {"year": y, "tick": d * DAY}}
        if y in came and came[y] <= d < gone.get(y, 0):
            s["migration"]["caravans"] = [{"entity": 308, "own": True, "state": "AtDepot", "merchants": 3}]
        O.note_outside(s, m, cfg)
        props: list = []
        O._drought_rule(s, m, cfg, props, [])
        for p in props:
            if p.action["type"] == "call_migrants":
                last = m.last_fired.get(p.rule)
                if last is None or y * YEAR + d * DAY - last >= (112 * DAY if p.rule == "migrant_drought" else 2 * DAY):
                    m.last_fired[p.rule] = y * YEAR + d * DAY
                    asked.append((y, d))
    return asked, gone, m


@test("the record: of 251's calls the nine made before the autumn caravan had gone brought nobody (E, with waves since "
      "the last one left, apart); the four after it all did")
def _():
    early, late = [], []
    for f, ev in DATA["events"].items():
        gone = {y: d + 5 for y, d, k in ev if k == "own_leaving"} | {y: d for y, d, k in ev if k == "own_gone"}
        waves = [(y, d) for y, d, k in ev if k == "wave"]
        for y, d, k in ev:
            if k == "call" and y == 251 and f != "E":
                (late if d > gone[y] else early).append(any((y, d + i) in waves for i in range(3)))
    assert len(early) in (8, 9) and not any(early) and late == [True] * 4, (early, late)


@test("the calls replayed: none in 251 before the caravan has gone, the first 14-20 days after it (it was 41-116); "
      "off: the old calls in spring and summer")
def _():
    for f in "ABCF":
        asked, gone, m = replay(f, CFG)
        y251 = [d for y, d in asked if y == 251]
        assert y251 and gone[251] + 14 <= y251[0] <= gone[251] + 20, (f, asked, gone)
        assert len(y251) == 2 and y251[1] - y251[0] >= 28, (f, y251)             # two tries a caravan, then waits
        old, _g, _m = replay(f, dict(CFG, trade_calls_on=False))
        assert any(y == 251 and d < gone[251] for y, d in old), (f, old)
    # D's own wave came on day 221: 251 needs no call after it
    asked, gone, m = replay("D", CFG)
    assert not [d for y, d in asked if y == 251 and d < gone[251]], asked


@test("the outcomes are kept and said once; a wave since the caravan left keeps later calls open (E, 254)")
def _():
    o = {"own_left": 100 * DAY, "own_here": False, "first": 0, "last_wave": 50 * DAY}
    m = mem()
    m.outside = o
    m.last_fired["migrant_call"] = 115 * DAY
    MC.note_calls(o, {}, m, CFG, 116 * DAY)
    assert o["call_log"][0]["out"] is None and o["call_log"][0]["after"] == 15 and not MC.calls_journal(m)
    MC.note_calls(o, {}, m, CFG, 131 * DAY)
    j = MC.calls_journal(m)
    assert j == [{"kind": "migrant_call", "tick": 115 * DAY, "rule": "migrant_call", "outcome": "nobody",
                  "days_after_caravan": 15, "caravan_here": False}] and not MC.calls_journal(m), j
    assert not MC.call_window(o, 140 * DAY, CFG)[0] and MC.call_window(o, 144 * DAY, CFG)[0]
    assert not MC.call_window(o, 230 * DAY + 100 * DAY, dict(CFG, trade_call_tries=1))[0]
    o["last_wave"] = 106 * DAY
    assert MC.call_window(o, 390 * DAY, CFG) == (True, "")
    # the report's migration part unread: the caravan isn't taken for gone
    o["own_here"] = True
    MC.note_calls(o, {"migration": {"error": "x"}}, m, CFG, 400 * DAY)
    assert o["own_here"] is True and not MC.call_window(o, 400 * DAY, CFG)[0]


@test("recovery: A, 251 day 205: no call with the caravan still here, and no Needs you for the calls made too early")
def _():
    m = mem()
    now = 251 * YEAR + 205 * DAY
    m.recovery = {"active": True, "since": now - 200 * DAY, "first": now - 300 * DAY, "why": "x",
                  "calls": [now - 150 * DAY, now - 38 * DAY, now - 20 * DAY]}
    s = {"settings": {"traits": {}, "set_pop_cap": True}, "society": {"pop_cap": 100}, "dwarves": {"total": 14},
         "stocks": {"drink": 300, "prepared_meals": 300}, "others_on_map": {},
         "migration": {"civ": True, "force": "force", "hermit_tool": False, "queued": 0},
         "date": {"year": 251, "tick": 205 * DAY}}

    def run(outside, cfg=CFG):
        m.outside, props, notes = outside, [], []
        R._migrants_rule(s, m, cfg, props, notes)
        return props, notes
    if not R.in_recovery(m):
        raise AssertionError("the fixture isn't in recovery")
    p, n = run({"own_here": True})
    assert not p and any("still here" in x for x in n), n
    p, n = run({"own_here": False, "own_left": now - 15 * DAY})
    assert p and p[0].rule == "recovery_migrants", n                 # one call since: the early two don't count


@test("the feature file: its config is new, its rules, record and journal run")
def _():
    from features.f_trade import FEATURE as F
    import planner_config
    assert F["name"] == "trade" and all(k.startswith("trade_") for k in F["config"])
    assert F["config"]["trade_on"] is True and F["config"]["trade_calls_on"] is True
    m = mem()
    F["record"]({"type": "trade_deal"}, reply(1.5, True, [1.2]), m, 1)
    assert m.ext["trade"]["civs"]["308"]["m"] == 1.5
    # the refusal's back-off is dropped once the screen is closed (else the next
    # caravan's screen would stand open with the deal held), kept while it is open
    m.refusals = {"trade_deal:{}": {"n": 6, "until": 10 ** 9}, "polish:{}": {"n": 1}}
    F["note_cycle"]({"trade": {"screen": {"open": True}}}, m, CFG)
    assert len(m.refusals) == 2
    F["note_cycle"]({"trade": {}}, m, CFG)
    assert list(m.refusals) == ["polish:{}"]
    assert F["journal"]({}, m)[0]["kind"] == "trade_outcome" and planner_config.PLANNER_CONFIG


if __name__ == "__main__":
    finish()
