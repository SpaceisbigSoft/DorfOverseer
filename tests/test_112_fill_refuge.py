"""(0.112 5.2) The refuge's piles filled: loads ordered as jobs, what keeps them empty said in words, asked for till full;
the bolt thrower on one tile; the scene that no longer waits for ever, and the one whose piles are filled by hand.

    python3 tests/test_112_fill_refuge.py
"""
from __future__ import annotations

import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from defence_world import World, back  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402
from planner import Memory, PLANNER_CONFIG, Proposal, select  # noqa: E402
import planner_defence as D  # noqa: E402
import test_111_bench_scenes as BS  # noqa: E402

DAY = 1200

# a fort of piles: two of its own with drink and meals in barrels, the refuge's two empty ones on level 90
SIM = r"""
local src = ...
local W = {tick = 1000, jobs = {}, items = {}, folk = {}, no = {}, first = 0, drop = false, by = {}}
local env = setmetatable({}, {__index = _G})
local function P(x, y, z) return {x = x, y = y, z = z} end
env.xyz2pos = P
local T = {'DRINK', 'FOOD', 'BARREL', 'PLANT'}
env.df = {item_type = T, job_type = {[1] = 'StoreItemInStockpile', StoreItemInStockpile = 1}, job_role_type = {Hauled = 7}, unit_labor = {HAUL_FOOD = 13},
          job = {new = function() return {flags = {}, items = {}} end}, global = {world = {jobs = {list = {}}, buildings = {other = {STOCKPILE = {}, TRAP = {}}}}}}
for i, n in ipairs(T) do T[n] = i end
local piles = env.df.global.world.buildings.other.STOCKPILE
function W.pile(id, name, x1, x2, y, z)
    local b = {id = id, name = name, x1 = x1, x2 = x2, y1 = y, y2 = y, z = z, settings = {flags = {food = true}}, storage = {max_barrels = 0}}
    table.insert(piles, b)
    W.by[id] = b
    return b
end
function W.item(kind, n, x, y, z, inside)
    local it = {id = #W.items + 1, kind = kind, n = n, pos = P(x, y, z), inside = inside, flags = {}}
    it.getType = function(s) return T[s.kind] end
    it.getStackSize = function(s) return s.n end
    table.insert(W.items, it)
    return it
end
local function where(it) if it.inside then return where(it.inside) end return it.pos end
local function in_pile(b, it) local p = where(it); return p.z == b.z and p.x >= b.x1 and p.x <= b.x2 and p.y == b.y1 end
env.dfhack = {
    job = {getWorker = function(j) return j.worker end, linkIntoWorld = function(j) table.insert(W.jobs, j); W.relink() end,
           attachJobItem = function(j, it) if it.flags.in_job then return false end it.flags.in_job = true; j.items[1] = {item = it}; return true end},
    items = {getPosition = function(it) local p = where(it); return p.x, p.y, p.z end,
             getContainedItems = function(it) local o = {} for _, c in ipairs(W.items) do if c.inside == it then table.insert(o, c) end end return o end},
    buildings = {getStockpileContents = function(b) local o = {} for _, it in ipairs(W.items) do if not it.inside and in_pile(b, it) then table.insert(o, it) end end return o end},
    maps = {getWalkableGroup = function(p) if W.cut and p.z == 90 then return 2 end return 1 end,
            getTileFlags = function(x, y, z)
                local pile, item = false, false
                for _, b in ipairs(piles) do pile = pile or z == b.z and x >= b.x1 and x <= b.x2 and y == b.y1 end
                for _, it in ipairs(W.items) do local p = where(it); item = item or p.x == x and p.y == y and p.z == z end
                return {pile = pile}, {item = item}
            end}}
function W.relink()
    local node = nil
    for i = #W.jobs, 1, -1 do node = {item = W.jobs[i], next = node} end
    env.df.global.world.jobs.list.next = node
end
W.relink()
env.reqscript = function(n)
    if n == 'ai-util' then return {abs_tick = function() return W.tick end, citizens = function() return W.folk end, site_get = function(_, d) return d end,
                                   item_free = function(it) return not (it.flags.in_job or it.flags.forbid) end} end
    if n == 'ai-pile-links' then return {own_set = function() return {} end, is_own = function(b) return not W.no[b.id] end} end
    if n == 'ai-feat-donow' then return {want = function(c, jobs) W.class, W.first = c, #jobs; return {first = #jobs} end} end
    if n == 'ai-defence-works' then return {GAME = {stock = function(b, kind)
        local s = 0
        for _, it in ipairs(W.items) do if it.kind == kind and in_pile(b, it) and not it.flags.forbid then s = s + it.n end end
        return s end}} end
    error('no ' .. n)
end
assert(load(src, 'audit', 't', env))()
-- the haulers' day: each load carried in (or dropped, when W.drop)
function W.haul(n)
    local rest = {}
    for i, j in ipairs(W.jobs) do
        if i <= n then
            local it = j.items[1].item
            it.flags.in_job = nil
            if not W.drop then it.inside, it.pos = nil, j.pos end
        else table.insert(rest, j) end
    end
    W.jobs = rest
    W.relink()
end
W.A = env
return W
"""


class Fort:
    def __init__(self, folk=20, drink=10, meals=10):
        need_lua()
        from lupa.lua53 import LuaRuntime
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.W = W = self.lua.execute(SIM, (ROOT / "lua/ai-defence-audit.lua").read_text(encoding="utf-8"))
        for i in range(folk):
            W.folk[i + 1] = self.lua.table_from({"pos": self.lua.table_from({"x": 1, "y": 1, "z": 100}), "id": i})
        W.pile(1, "food", 1, 30, 5, 100)
        self.d, self.m = W.pile(2, "AI refuge drink", 1, 8, 9, 90), W.pile(3, "AI refuge meals", 11, 18, 9, 90)
        for i in range(drink):
            W.item("DRINK", 25, 1 + i, 5, 100, W.item("BARREL", 1, 1 + i, 5, 100))
        for i in range(meals):                              # (a barrel holds a plant beside the meals)
            b = W.item("BARREL", 1, 15 + i, 5, 100)
            W.item("PLANT", 3, 15 + i, 5, 100, b)
            W.item("FOOD", 12, 15 + i, 5, 100, b)
        self.w = self.lua.table_from({"kind": "refuge"})

    def fill(self, dry=False, drink=80, meals=40):
        t = self.lua.table_from
        return back(self.W.A.fill(self.w, t([t({"n": "drink", "kind": "DRINK", "b": self.d, "want": drink}),
                                             t({"n": "meals", "kind": "FOOD", "b": self.m, "want": meals})]), dry))

    def stock(self):
        return tuple(self.W.A.FILL.stock(b, k) for b, k in ((self.d, "DRINK"), (self.m, "FOOD")))


@test("an empty refuge: loads are ordered at once, a few a pile, first in line; carried, it is full within four game days")
def _():
    f = Fort()
    r = f.fill(dry=True)
    assert r["made"] == 8 and len(back(f.W.jobs) or []) == 0, r
    r = f.fill()
    assert r["made"] == 8 and f.W["class"] == "refuge" and f.W.first == 8, r
    j = f.W.jobs[1]
    assert j.job_type == 1 and j.item_subtype == 13 and j.pos.z == 90, "the game's own job: its tile, its labour"
    tiles = {(f.W.jobs[i].pos.x, f.W.jobs[i].pos.y) for i in range(1, 9)}
    assert len(tiles) == 8, "no two loads for one tile"
    assert f.d.storage.max_barrels == 0 and f.m.storage.max_barrels == 4, "(0.113) no empty barrel in the drink's pile"
    r = f.fill()
    assert r["made"] == 0 and r["heading"] == 8 and "4 load(s) on their way" in r["why"], r
    days = 0
    while f.fill()["lacks"]:
        f.W.haul(4)
        f.W.tick += DAY
        days += 1
        assert days <= 4, f.stock()
    assert f.stock()[0] >= 80 and f.stock()[1] >= 40 and f.fill().get("why") is None, f.stock()


@test("what keeps it empty is said in words: cut off, nothing there, all taken, the fort short, a full pile, loads the game drops")
def _():
    f = Fort()
    f.W.cut = True
    r = f.fill()
    assert r["made"] == 0 and "nobody can walk to its pile" in r["why"], r
    f = Fort(drink=0, meals=0)
    assert "drink 0 of 80: the fort's own piles hold none" in f.fill()["why"]
    f = Fort()
    for i in range(1, len(back(f.lua.eval("function(W) local o = {} for i in ipairs(W.items) do o[i] = i end return o end")(f.W))) + 1):
        f.W["items"][i].flags.forbid = True
    assert "taken by other work or forbidden" in f.fill()["why"]
    f = Fort(folk=130)
    r = f.fill()
    assert r["made"] == 0 and "drink 0 of 80: the fort has only 250, 2 a head stay" in r["why"], r
    f = Fort()
    for x in range(1, 9):
        f.W.item("BARREL", 1, x, 9, 90)
    assert "full of other things or empty barrels" in f.fill()["why"]
    f = Fort()
    f.W.drop = True
    for _ in range(4):
        r = f.fill()
        f.W.haul(99)
        f.W.tick += DAY
    n = len(back(f.W.jobs) or [])
    assert "none came: the game dropped them" in r["why"] or "none came: the game dropped them" in f.fill()["why"], r
    f.W.tick += 15 * DAY
    f.W.drop = False
    assert f.fill()["made"] > 0 and n == 0, "after two weeks it is tried again"


@test("the player's own piles, and the last two of each a citizen, are left alone")
def _():
    f = Fort()
    f.W.no[1] = True
    assert "hold none" in f.fill()["why"]
    f = Fort(folk=100)                                      # 250 drink, 200 stay: two barrels at most
    f.fill()
    n = sum(1 for i in range(1, 9) if f.W.jobs[i] and f.W.jobs[i].pos.x <= 8)
    assert n == 2, n


@test("the refuge itself: feed() orders the loads, its answer is a wait with the reason, and its row tells what keeps it empty")
def _():
    w = World()
    w.build("refuge", n=14)
    w.W.stock.DRINK, w.W.stock.FOOD = 0, 0
    lua = w.lua
    fake = lua.eval("""function(W) W.WK.GAME.fill = function(w, rows, dry) W.rows = rows
        w.fill = {why = 'drink 0 of 56: 4 load(s) on their way, 0 in hand'}
        return {made = W.make or 0, heading = 4, taken = 0, why = w.fill.why} end end""")
    fake(w.W)
    r = w.step("refuge", n=14)
    assert r.get("waiting") and not r.get("nothing_to_do") and "on their way" in r["error"], r
    assert {(x["n"], x["kind"]) for x in back(w.W.rows)} == {("drink", "DRINK"), ("meals", "FOOD")}
    w.W.make = 4
    assert w.step("refuge", n=14)["ok"]
    assert "on their way" in w.row("refuge")["empty"]


@test("brain: an empty refuge is asked for every other day, never put off for a year, and the note says why it is empty")
def _():
    from planner_core import abs_tick
    row = {"kind": "refuge", "state": "ready", "level": 161, "up": False, "linked": True, "drink": 0, "meals": 0, "want_drink": 208, "want_meals": 104,
           "hiders": 49, "empty": "drink 0 of 208: its pile is full of other things or empty barrels"}
    s = {"date": {"year": 257, "tick": 5000}, "defence": {"works": [row], "switches": {"refuge": True}}, "dwarves": {"total": 90, "in_squads": 40}}
    c = types.SimpleNamespace(cfg=dict(PLANNER_CONFIG, defence_refuge_on=True), memory=Memory(), citizens=90, now=abs_tick(s))
    out, notes = [], []
    D._refuge(s, c, {}, out, notes, False)
    assert out[0].rule == "defence_refill" and "full of other things" in notes[0], notes
    ok, why = D.refuge_holds(s)
    assert not ok and "it holds 0 drink for 49 (drink 0 of 208" in why, why
    from planner import record
    m = Memory()
    for i in range(6):
        t = dict(s, date={"year": 257, "tick": 5000 + i * 2500})
        got, held = select(list(out), t, m)
        assert got, (i, held)
        record([(got[0], {"ok": False, "rejected": True, "waiting": True, "error": "drink 0 of 208: 4 load(s) on their way, 0 in hand"})], t, m)
    assert PLANNER_CONFIG["defence_refill_cooldown_ticks"] == DAY


@test("carry_first for the workshops' goods no longer breaks the limits (25 Dec: held every other cycle)")
def _():
    s = {"date": {"year": 257, "tick": 5000}}
    got, held = select([Proposal("carry_first", {"type": "carry_first", "shops": True}, "x", 6)], s, Memory())
    assert got, held


@test("bolt thrower: asked of the game as the one tile it stands on, never of quickfort; an old refusal for nine tiles is forgotten")
def _():
    w = World()
    lua = w.lua
    r = lua.eval("""function(W, src)
        local asked = {}
        local e = setmetatable({}, {__index = _G})
        e.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
        e.df = {building_type = {SiegeEngine = 9}, siegeengine_type = {BoltThrower = 3}}
        e.dfhack = {buildings = {findAtTile = function() return W.there end, checkFreeTiles = function(p, s) asked.size = s.x .. 'x' .. s.y return not W.rock end,
                    constructBuilding = function(o) asked.sub = o.subtype return {getType = function() return 9 end, getSubtype = function() return 3 end} end}}
        e.require = function(n) if n == 'plugins.buildingplan' then return {isEnabled = function() return true end, isPlannableBuilding = function() return true end,
                    addPlannedBuilding = function() asked.planned = true end} end end
        e.reqscript = function(n) error('quickfort was asked: ' .. n) end
        assert(load(src, 'works', 't', e))()
        local G = e.GAME
        local dry = G.build({text = 'it', x = 1, y = 2, z = 3}, true)
        local done = asked.sub
        local ok = G.build({text = 'it', x = 1, y = 2, z = 3}, false)
        W.rock = true
        local no, why = G.build({text = 'it', x = 1, y = 2, z = 3}, true)
        return {dry = dry, before = done, ok = ok, size = asked.size, sub = asked.sub, planned = asked.planned, no = no, why = why}
    end""")(w.W, (ROOT / "lua/ai-defence-works.lua").read_text(encoding="utf-8"))
    r = back(r)
    assert r["dry"] and "before" not in r and r["ok"] and r["size"] == "1x1" and r["sub"] == 3 and r["planned"] and r["no"] is False and "no free floor" in r["why"], r
    import test_111_gatekeep_places as GP
    w = World()
    GP.openings(w, 46)
    w.lua.eval("""function(W) W.WK.GAME.save({works = {}, no = {['bolts:20,50,100'] = {why = 'the game would not place it (dry run: build_unsuitable 6)', tick = W.tick, n = 2}}})
        W.WK.unload() end""")(w.W)
    assert not w.step("bolts").get("refused")


@test("an archers' room refused is refused for the same gate a tile on, and says what the ground lacks")
def _():
    w = World()
    w.lua.eval("""function(W) W.WK.GAME.save({works = {}, no = {['room:20,51,100'] = {why = 'no solid rock beside this gate', tick = W.tick, n = 1}}})
        W.WK.unload() end""")(w.W)
    r = w.step("room")
    assert r.get("refused") and "no solid rock" in r["error"], r
    assert back(w.W.WK.report())["refused"]["room:20,51,100"]["retry_days"] == 84
    s = {"defence": {"refused": {"room:137,123,165": {"why": "no rock", "retry_days": 50}}}}
    assert D._refused(s, "room:137,122,165") == "no rock" and not D._refused(s, "room:150,122,165") and not D._refused(s, "bolts:137,122,165")
    PL = w.W.PL
    site, why = PL.room_site(w.lua.eval("""function(W) return {read = function(x, y, z) return z == 100 and (x == 10 and {shape = 'WALL', material = 'STONE'} or {shape = 'FLOOR', material = 'STONE', outside = true, walk = true}) or nil end,
        forbid = function() end, inside = function() return false end} end""")(w.W), w.lua.table_from({"x": 20, "y": 50, "z": 100}))
    assert site is None and why, why


# --- the scenes ---------------------------------------------------------------------------------

def ready_row(**kw):
    return dict({"kind": "refuge", "state": "ready", "linked": True, "up": False, "drink": 0, "meals": 0, "hiders": 49,
                 "empty": "drink 0 of 208: 4 load(s) on their way, 0 in hand"}, **kw)


@test("bench(): a refuge that stands and is not filled in 14 days is given up, and names its piles; filled in time it is ready")
def _():
    s = BS.Scene()
    s.X.works = s.g.to([ready_row()])
    got = s.py(s.X.ops.bench())["refuge"]
    assert got["state"] == "building" and got["why"].startswith("0 drink and 0 meals for 49: drink 0 of 208"), got
    s.W.run(13 * DAY)
    assert s.py(s.X.ops.bench())["refuge"]["state"] == "building"
    s.W.run(2 * DAY)
    got = s.py(s.X.ops.bench())["refuge"]
    assert got["state"] == "stuck" and got["fail"] is True and "not filled in 14 days: 0 drink and 0 meals for 49" in got["why"], got
    s.X.works = s.g.to([ready_row(drink=200, meals=100)])
    s.W.run(200)
    assert s.py(s.X.ops.bench())["refuge"]["state"] == "ready"


@test("bench(): a second line the ground refuses everywhere is given up after two weeks, with the ground's reason")
def _():
    s = BS.Scene()
    s.g.lua.execute("""local W, X = ...
        local env, old = W.env, W.env.reqscript
        env.reqscript = function(n) if n == 'ai-defence-works' then return {report = function() return {works = {}, refused = {['line:133,127,165'] = {why = 'the narrow place is a stair'}}} end} end return old(n) end""", s.W, s.X)
    assert s.py(s.X.ops.bench())["line"]["state"] == "none"
    s.W.run(15 * DAY)
    got = s.py(s.X.ops.bench())["line"]
    assert got["state"] == "stuck" and "a stair" in got["why"] and not got.get("fail"), got
    assert s.py(s.X.ops.bench())["refuge"]["state"] == "none"


@test("the bench: 'stuck' ends the wait at once: a fail that names the empty piles, or a void for the ground")
def _():
    import scenario_bench as SB
    for d, cls, out in (({"state": "stuck", "fail": True, "why": "its piles were not filled in 28 days: 0 drink"}, SB.Failed, "fail"),
                        ({"state": "stuck", "why": "a stair"}, SB.Void, "void")):
        run = SB.Run.__new__(SB.Run) if hasattr(SB, "Run") else None
        run = run or next(c for c in vars(SB).values() if isinstance(c, type) and hasattr(c, "moment")).__new__(next(c for c in vars(SB).values() if isinstance(c, type) and hasattr(c, "moment")))
        run.sc = {"when": {"ready": "refuge", "days": 168}}
        run.tick = None
        try:
            run.moment({"year": 257, "tick": 100, "refuge": d})
            raise AssertionError("it waited")
        except SB.Void as e:
            assert type(e) is cls and d["why"] in str(e) and getattr(e, "outcome", "void") == out, e


@test("refuge_stocked: the scene is known, judged as refuge is; its piles are filled out of the fort's own, nothing made")
def _():
    import scenario_defs as SD
    sc = SD.SCENARIOS["refuge_stocked"]
    assert sc["when"]["hurry"] == "refuge_stores" and sc["rule"] == SD.SCENARIOS["refuge"]["rule"] and sc["stage"][0] == "refuge"
    f = Fort()
    f.W.hurry = (ROOT / "lua/ai-scenario-hurry.lua").read_text(encoding="utf-8")
    h = f.lua.eval("""function(W)
        local e = setmetatable({}, {__index = _G})
        e.xyz2pos, e.df = W.A.xyz2pos, W.A.df
        e.dfhack = {items = {moveToGround = function(it, p) it.inside, it.pos = nil, p return true end}}
        e.reqscript = function(n) if n == 'ai-defence-audit' then return W.A end
            if n == 'ai-defence-works' then return {GAME = {load = function() return {} end}, report = function() return {works = {{kind = 'refuge', state = W.stands and 'ready' or 'building', want_drink = 80, want_meals = 40,
                drink = W.A.FILL.stock(W.by[2], 'DRINK'), meals = W.A.FILL.stock(W.by[3], 'FOOD')}}} end} end end
        assert(load(W.hurry, 'hurry', 't', e))()
        return e end""")(f.W)
    ask = lambda dry=False: back(h.stage(f.lua.table_from({"what": "refuge_stores", "clear": True}), dry, None))  # noqa: E731
    assert "does not stand yet" in ask()["wait"]
    f.W.stands = True
    assert ask(True)["carried"] == 8 and f.stock() == (0, 0)
    r = ask()
    assert r["ok"] and r["carried"] == 8 and r["left"] == 0 and f.stock() == (100, 48), (r, f.stock())
    assert ask()["carried"] == 0


if __name__ == "__main__":
    finish()
