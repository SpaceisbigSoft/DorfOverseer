"""(0.114 refstore) The refuge's stores: each ordered load followed to its pile or to its end, each unit that leaves told by the job
that took it; the day's balance closes; the caravan gets nothing out of them. lua/ai-store-watch.lua, planner_store_watch.py.

    python tests/test_114_refstore_watch.py
"""
from __future__ import annotations

import json
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from defence_world import back  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

DAY = 1200
SIM = r"""
local src = ...
local W = {tick = 12000, items = {}, site = {}, timers = {}, nid = 0, nj = 0, alarm = 0}
local env = setmetatable({}, {__index = _G})
local function P(x, y, z) return {x = x, y = y, z = z} end
env.xyz2pos = P
local function enum(l) local e = {} for i, n in ipairs(l) do e[i] = n; e[n] = i end return e end
local piles = {}
env.df = {item_type = enum{'DRINK', 'FOOD', 'BARREL', 'BOULDER'}, building_type = enum{'Stockpile', 'TradeDepot'}, specific_ref_type = {JOB = 5},
          job_type = enum{'StoreItemInStockpile', 'Drink', 'Eat', 'GetProvisions', 'PrepareMeal', 'BringItemToDepot', 'DumpItem', 'Oddity'},
          item = {find = function(id) return W.items[id] end},
          global = {plotinfo = {alerts = setmetatable({}, {__index = function() return W.alarm end})}, world = {buildings = {other = {STOCKPILE = piles}}}}}
function W.pile(id, name, x1, x2, z, kind)
    local b = {id = id, name = name, x1 = x1, x2 = x2, y1 = 5, y2 = 5, z = z, storage = {container_item_id = {}}, getType = function() return kind or 1 end}
    table.insert(piles, b)
    return b
end
function W.item(kind, n, x, z, inside)
    W.nid = W.nid + 1
    local it = {id = W.nid, kind = kind, n = n, pos = P(x, 5, z), box = inside, flags = {}}
    it.getType = function(s) return env.df.item_type[s.kind] end
    it.getStackSize = function(s) return s.n end
    W.items[it.id] = it
    return it
end
local function top(it) return it.box and top(it.box) or it end
local function on(b, p) return p.z == b.z and p.x >= b.x1 and p.x <= b.x2 end
local function each() local l = {} for _, it in pairs(W.items) do table.insert(l, it) end table.sort(l, function(a, b) return a.id < b.id end) return l end
env.dfhack = {
    df2utf = function(s) return s end, timeout_active = function(i) return W.timers[i] and 1 or nil end,
    timeout = function(n, _, f) table.insert(W.timers, {at = W.tick + n, f = f}); return #W.timers end,
    job = {getWorker = function(j) return j.worker end}, units = {},
    maps = {getWalkableGroup = function(p) return W.cut and p.z == 90 and 2 or 1 end},
    items = {getSpecificRef = function(it) return it.job and {data = {job = it.job}} or nil end, getContainer = function(it) return it.box end,
             getHolderUnit = function(it) return top(it).holder end, getPosition = function(it) local p = top(it).pos return p.x, p.y, p.z end,
             getContainedItems = function(it) local o = {} for _, c in ipairs(each()) do if c.box == it then table.insert(o, c) end end return o end},
    buildings = {findAtTile = function(p) for _, b in ipairs(piles) do if on(b, p) then return b end end end,
                 getStockpileContents = function(b) local o = {} for _, it in ipairs(each()) do if not it.box and not it.holder and on(b, it.pos) then table.insert(o, it) end end return o end}}
env.reqscript = function(n)
    if n == 'ai-util' then return {abs_tick = function() return W.tick end, name_of = function(u) return u.name end,
                                   site_get = function(k, d) return W.site[k] or d end, site_put = function(k, v) W.site[k] = v; W.saved = (W.saved or 0) + 1 end} end
    error('no ' .. n)
end
assert(load(src, 'watch', 't', env))()
function W.job(it, kind, worker, x, z)
    W.nj = W.nj + 1
    it.job, it.flags.in_job = {id = W.nj, job_type = env.df.job_type[kind], pos = P(x or 0, 5, z or 0), worker = worker and {name = worker} or nil}, true
    return it.job
end
function W.pick(it, who) it.holder = {name = who} end            -- (in somebody's hands)
function W.put(it, x, z) it.holder, it.job, it.flags.in_job, it.pos = nil, nil, nil, P(x, 5, z) end
function W.free(it) it.job, it.flags.in_job = nil, nil end
function W.run(n)
    local stop = W.tick + n
    while W.tick < stop do
        W.tick = W.tick + 1
        for i = 1, #W.timers do local t = W.timers[i]; if t and t.at <= W.tick then W.timers[i] = false; t.f() end end
    end
end
function W.drop(id) for i, b in ipairs(piles) do if b.id == id then table.remove(piles, i) end end end
W.M = env
return W
"""


class Hall:
    def __init__(self, barrels=3):
        need_lua()
        from lupa.lua53 import LuaRuntime
        self.W = W = LuaRuntime(unpack_returned_tuples=True).execute(SIM, (ROOT / "lua/ai-store-watch.lua").read_text(encoding="utf-8"))
        self.old = W.pile(1, "", 1, 30, 100)
        self.d = W.pile(2, "AI refuge drink", 1, 11, 90)
        W.pile(3, "Depot", 50, 54, 100, 2)
        self.b = []
        for i in range(barrels):
            b = W.item("BARREL", 1, 1 + i, 90)
            if i == 1:
                self.old.storage.container_item_id[1] = b.id             # (still on the old pile's list of barrels)
            self.b.append((b, W.item("DRINK", 20, 0, 0, b)))
        W.M.ensure()

    def load(self, take=None, x=9):
        """A barrel of the fort's ordered to the refuge; `take`: picked up by him."""
        b = self.W.item("BARREL", 1, 4, 100)
        drink = self.W.item("DRINK", 25, 0, 0, b)
        j = self.W.job(b, "StoreItemInStockpile", take, x, 90)
        self.W.M.ordered(self.d, b, j, "DRINK", 25)
        if take:
            self.W.pick(b, take)
        return b, drink

    def row(self):
        r = back(self.W.M.report())
        assert not r.get("error"), r
        return r["rows"][0]

    def total(self):
        """The whole book, its balance closed."""
        r = self.row()
        t = r["total"]
        assert t["start"] + sum((t.get("came") or {}).values()) - sum((t.get("out") or {}).values()) == r["have"], r
        return t


def claim_replay(on, scenario):
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    world = lua.execute(SIM, (ROOT / "lua/ai-store-watch.lua").read_text(encoding="utf-8"))
    reads, reports, log, saves = lua.execute(r"""
local W, on, scenario = ...
local M = W.M
M.CLAIM_MAP_ON = on
local cells = {W.pile(101, 'AI refuge drink', 1, 9, 90), W.pile(102, 'AI cell drink', 11, 19, 90)}
local piles = M.df.global.world.buildings.other.STOCKPILE
local books, rows, jobs, reads, reports, log, saves = {}, {{}, {}}, {}, {}, {}, {}, {}
local pile_reads, container_reads = 0, 0
local function copy(v)
    if type(v) ~= 'table' then return v end
    local out = {}
    for k, value in pairs(v) do out[k] = copy(value) end
    return out
end
local function vector(items, visit)
    return setmetatable({}, {__index = function(_, i)
        local item = items[i]
        if item ~= nil then visit() end
        return item
    end})
end
for i = 1, 24 do W.pile(i, '', 1, 9, 100) end
for i, pile in ipairs(piles) do
    local items = {}
    for j = 1, 40 do items[j] = i * 1000 + j end
    books[pile.id] = items
    pile.storage.container_item_id = vector(items, function() container_reads = container_reads + 1 end)
end
M.df.global.world.buildings.other.STOCKPILE = vector(piles, function() pile_reads = pile_reads + 1 end)
books[1][1], books[2][1] = 11, 11
if scenario == 'bad' then piles[#piles].storage = nil end
if scenario == 'replace' then
    M.GAME.claim = function(id) log[#log + 1] = 'claim ' .. id; return 9 end
end
M.GAME.piles = function()
    local out = {}
    for i, b in ipairs(cells) do out[i] = {id = b.id, name = b.name, b = b} end
    return out
end
M.GAME.contents = function(b) return {rows = rows[b.id - 100], ids = {}, other = {n = 0}} end
M.GAME.alarm_step = function()
    log[#log + 1] = 'alarm'
    if #reports == 2 then books[3][2], books[4][1] = 111, 111 end
end
M.GAME.danger = function() return {[102] = true} end
M.GAME.call_off = function(id, jid)
    log[#log + 1] = 'cancel ' .. jid
    jobs[id] = nil
    return true
end
M.GAME.where = function(id) return jobs[id] and {job = {id = jobs[id]}} or {} end
M.GAME.hands = function(give)
    local id = give[1].id
    log[#log + 1] = 'give ' .. id
    return {[tostring(id)] = {id = 7, name = 'Urist'}}
end
M.GAME.save = function(d)
    log[#log + 1] = 'save'
    saves[#saves + 1] = copy(d)
end
M.TIMER = 1
W.timers[1] = {}
local function look()
    pile_reads, container_reads = 0, 0
    W.tick = W.tick + 301
    M.look()
    reads[#reads + 1] = {pile_reads, container_reads}
    reports[#reports + 1] = copy(M.report())
end
local function add(at, id, box)
    table.insert(rows[at], {id = id, box = box, n = 10, kind = 'DRINK'})
end
local function order(at, id, jid)
    jobs[id] = jid
    M.ordered(cells[at], {id = id}, {id = jid}, 'DRINK', 5)
end
add(1, 1, 11)      -- first of two piles claiming this barrel
add(1, 2, 12)      -- miss, including when the last pile is malformed
add(2, 3, 2002)    -- this pile's own claim is suppressed
add(2, 4, 11)      -- later lookup must find the earlier claim after a failed index
for id = 5, 44 do add(id % 2 + 1, id, id + 10) end
order(1, 501, 901)
order(2, 502, 902)
look()
look()            -- unchanged rows need no indexes or claims
add(2, 101, 111)
look()            -- one new row sees the move in alarm_step
books[2][2] = 503
order(2, 503, 903)
local ordered_claim = M.S.loads['903'].claim
look()
return reads, reports, log, {saves, ordered_claim}
""", world, on, scenario)
    return back(reads), json.dumps(back(reports), sort_keys=True), back(log), json.dumps(back(saves), sort_keys=True)


@test("claim indexing cuts repeat walks and leaves zero or one new row at the old read count")
def _():
    need_lua()
    old, *before = claim_replay(False, "normal")
    new, *after = claim_replay(True, "normal")
    assert before == after
    assert new[1] == old[1] == [0, 0]
    assert new[2] == old[2] and new[2][1] > 0
    assert new[0][0] * 10 < old[0][0] and new[0][1] * 10 < old[0][1], (old, new)
    assert before[1][:4] == ["alarm", "cancel 902", "give 901", "save"]
    saved, ordered_claim = json.loads(before[2])
    assert ordered_claim == 2
    assert saved[0]["piles"]["101"]["seen"]["1"]["c"] == 1
    assert "c" not in saved[0]["piles"]["102"]["seen"]["3"]
    assert saved[-1]["piles"]["102"]["seen"]["101"]["c"] == 3


@test("claim indexing preserves earlier matches on a malformed walk and honors claim overrides")
def _():
    need_lua()
    for scenario in ("bad", "replace"):
        old, *before = claim_replay(False, scenario)
        new, *after = claim_replay(True, scenario)
        assert before == after
        if scenario == "replace":
            assert old == new
        else:
            assert json.loads(after[2])[0][0]["piles"]["102"]["seen"]["4"]["c"] == 1


@test("a load is followed from its order to the pile; what comes unordered, or by the bench's hand, is told apart")
def _():
    h = Hall()
    h.W.run(50)
    b, _d = h.load("Urist")
    h.W.run(100)
    r = h.row()
    assert (r["heading"], r["in_hand"], r["have"]) == (1, 1, 60), r
    h.W.put(b, 9, 90)
    h.W.item("DRINK", 7, 0, 0, h.W.item("BARREL", 1, 10, 90))
    c = h.W.item("BARREL", 1, 11, 90)
    h.W.item("DRINK", 5, 0, 0, c)
    h.W.M.hand(c)
    h.W.run(50)
    t = h.total()
    assert t["came"] == {"ordered": 25, "own": 7, "hand": 5} and (t["asked"], t["arrived"]) == (1, 1) and "lost" not in t and "heading" not in h.row(), t


@test("a load that never comes: the reason, one each")
def _():
    def end(fn, take=None, alarm=0):
        h = Hall()
        h.W.run(50)
        b, drink = h.load(take)
        h.W.run(50)
        h.W.alarm = alarm
        fn(h, b, drink)
        h.W.run(50)
        t = h.total()
        assert t["asked"] == 1 and "arrived" not in t and sum(t["lost"].values()) == 1, t
        return next(iter(t["lost"])), h.row()["lost_last"]

    assert end(lambda h, b, d: h.W.free(b))[0] == "cancelled"
    assert end(lambda h, b, d: (h.W.run(1000), h.W.free(b)))[0] == "nobody took it"
    assert end(lambda h, b, d: h.W.put(b, 20, 100), "Urist")[0] == "dropped"
    assert end(lambda h, b, d: h.W.put(b, 20, 100), "Urist", 1)[0] == "alarm"
    assert end(lambda h, b, d: h.W.job(b, "Drink", "Kol"))[0] == "somebody hungry or thirsty"
    assert end(lambda h, b, d: h.W.job(b, "BringItemToDepot", "Kol"))[0] == "trade"

    def shut(h, b, d):
        h.W.free(b)
        b.flags.forbid = True
    assert end(shut)[0] == "forbidden"

    def cut(h, b, d):
        h.W.free(b)
        h.W.cut = True
    assert end(cut)[0] == "cut off"

    def other(h, b, d):
        h.W.pile(9, "", 40, 45, 100)
        h.W.put(b, 41, 100)
    why, last = end(other, "Urist")
    assert why == "another pile" and last["to"] == "stockpile at x40 y5 z100" and last["by"] == "Urist", last


@test("DF makes its own job of the same load to the same pile: followed on, and it counts as come")
def _():
    h = Hall()
    h.W.run(50)
    b, _d = h.load()
    h.W.run(50)
    h.W.job(b, "StoreItemInStockpile", "Urist", 8, 90)
    h.W.run(50)
    assert h.row()["heading"] == 1 and "lost" not in h.total()
    h.W.put(b, 8, 90)
    h.W.run(50)
    assert h.total()["arrived"] == 1


@test("the fourth game's day: 42 gone. Two drunk there, a barrel hauled to an older pile that still claims it, a flask filled, the rest cooked")
def _():
    h = Hall()
    (b1, d1), (b2, _d2), (b3, d3) = h.b
    h.W.run(100)
    h.W.job(b1, "Drink", "Kol")
    h.W.run(50)
    d1.n = 18
    h.W.free(b1)
    h.W.job(b2, "StoreItemInStockpile", "Urist", 20, 100)
    h.W.alarm = 1
    h.W.run(50)
    h.W.pick(b2, "Urist")
    h.W.run(50)
    h.W.put(b2, 20, 100)
    h.W.job(b3, "GetProvisions", "Asob")
    h.W.run(50)
    d3.n = 19
    h.W.job(b3, "PrepareMeal", "Cook")
    h.W.run(50)
    h.W["items"][d3.id] = None
    h.W.free(b3)
    h.W.run(50)
    t = h.total()
    assert t["out"] == {"drunk": 2, "pile": 20, "provisions": 1, "kitchen": 19}, t
    assert t["to"] == {"stockpile at x1 y5 z100": 20} and t["by"] == {"Urist": 20, "Cook": 19} and t["alarm"] == 42 and t["back"] == 20 and "unseen" not in t, t
    assert h.row()["other"] == {"n": 1, "kinds": {"BARREL": 1}}, "the empty barrel left on its tile"


@test("drunk with nobody seen is owned up to; forbidden is no drink; stacks put together are no loss; a job without a word keeps DF's name")
def _():
    h = Hall(4)
    h.W.run(50)
    ds = [d for _b, d in h.b]
    ds[0].n = 15
    ds[1].flags.forbid = True
    ds[2].n = 40
    h.W["items"][ds[3].id] = None
    h.W.run(50)
    t = h.total()
    assert t["out"] == {"drunk": 5, "forbidden": 20} and t["unseen"] == 5 and "came" not in t, t
    h.W.job(h.b[0][0], "Oddity", "Kol")
    h.W.pick(h.b[0][0], "Kol")
    h.W.run(50)
    assert h.total()["out"]["Oddity"] == 15


@test("the day turns over at DF's day; the books are kept in the save; another map's are never written into this one; no pile, no watch")
def _():
    h = Hall()
    h.W.run(100)
    h.b[0][1].n = 12
    h.W.run(DAY)
    r = h.row()
    assert r["last"]["out"] == {"drunk": 8} and r["last"]["start"] == 60 and r["today"]["start"] == 52 and "out" not in r["today"], r
    h.W.M.unload()
    assert back(h.W.site["ai-overseer/store-watch"])["piles"]["2"]["have"] == 52
    h.b[1][1].n = 19
    h.W.M.ensure()
    assert h.total()["out"] == {"drunk": 9}, "what went while the script was reloaded is told too"
    n = h.W.saved
    h.W.M.unload(True)
    assert h.W.saved == n
    h.W.M.ensure()
    h.W.drop(2)
    h.W.run(100)
    assert not back(h.W.M.report()).get("rows") and not any(back(h.W.timers) or [])


@test("a real fill: the audit's order is entered in the books (and a missing watch stops no load)")
def _():
    import test_112_fill_refuge as TF
    f = TF.Fort()
    assert f.fill()["made"] == 8
    f = TF.Fort()
    f.lua.eval("""function(W) W.seen = 0
        local was = W.A.reqscript
        W.A.reqscript = function(n) if n == 'ai-store-watch' then return {ordered = function(b, it, j, kind, units)
            if b.id and it.id and j.job_type == 1 and units > 0 and (kind == 'DRINK' or kind == 'FOOD') then W.seen = W.seen + 1 end end} end return was(n) end end""")(f.W)
    f.fill(dry=True)
    assert f.W.seen == 0
    f.fill()
    assert f.W.seen == 8


@test("the caravan is offered the fort's meals, never the refuge's, however dear")
def _():
    h = Hall()
    dear, plain = h.W.item("FOOD", 10, 5, 90), h.W.item("FOOD", 10, 5, 100)
    kept = h.W.M.keeper()
    assert kept(dear) is True and kept(plain) is False
    src = (ROOT / "lua/ai-feat-trade.lua").read_text(encoding="utf-8")
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    got = lua.execute(r"""
        local src = ...
        local env = setmetatable({}, {__index = _G})
        local dear, plain = {id = 1, v = 900}, {id = 2, v = 5}
        env.df = {global = {world = {items = {other = {FOOD = {dear, plain}}}}}}
        env.dfhack = {items = {getValue = function(it) return it.v end}}
        env.reqscript = function(n)
            if n == 'ai-store-watch' then return {keeper = function() return function(it) return it.id == 1 end end} end
            return setmetatable({}, {__index = function() return function() end end})
        end
        assert(load(src, 'trade', 't', env))()
        env.TERMS = {meals = 50}
        dear.getStackSize, plain.getStackSize = function() return 10 end, function() return 10 end
        dear.stack_size, plain.stack_size = 10, 10
        dear.getType, plain.getType = function() return 1 end, function() return 1 end
        local ids = {}
        for _, it in ipairs((env.extra_goods({contained_items = {}}, function() return true end, false))) do table.insert(ids, it.id) end
        return table.concat(ids, ',')""", src)
    assert got == "2", got


ROW = {"pile": "AI refuge drink", "id": 2, "kind": "DRINK", "have": 94, "today": {"day": 11, "start": 94, "asked": 0},
       "last": {"day": 10, "start": 136, "asked": 6, "arrived": 1, "came": {"ordered": 25}, "out": {"drunk": 9, "pile": 58}, "to": {"food": 58},
                "by": {"Urist": 58}, "alarm": 58, "back": 33, "unseen": 2, "lost": {"nobody took it": 4, "alarm": 1}},
       "total": {"start": 0, "asked": 12, "arrived": 6, "lost": {"alarm": 2}}}


@test("the log says the day once, in words; a day on which nothing moved is silent")
def _():
    import planner_store_watch as SW
    ctx = types.SimpleNamespace(memory=types.SimpleNamespace(ext={}), cfg={})
    s = {"defence": {"stores": {"rows": [ROW]}}}
    notes: list = []
    SW.stores_rule(s, ctx, [], notes)
    SW.stores_rule(s, ctx, [], notes)
    assert notes == ["AI refuge drink: 136 to 94 drink in a day; came 25 by loads ordered; went 58 carried to another pile, 9 drunk there "
                     "(to food 58; by Urist 58; 33 of it back to the pile that still claimed the barrel; 58 of it under the alarm; 2 with nobody seen taking it); "
                     "loads: 6 ordered, 1 came, lost: 4 nobody took it, 1 alarm"], notes
    SW.stores_rule({"defence": {"stores": {"rows": [{**ROW, "last": {"day": 11, "start": 94, "asked": 0}}]}}}, ctx, [], notes)
    SW.stores_rule({}, ctx, [], notes)
    SW.stores_rule({"defence": {"stores": {"error": "x"}}}, ctx, [], notes)
    assert len(notes) == 1


@test("the promise: a load ordered comes; measured: of a hundred how many, and what is carried off")
def _():
    from effects import defence_5_2 as E
    e = next(x for x in E.EFFECTS if "load ordered" in x["what"])
    act = {"type": "defence_work", "kind": "refuge"}
    assert e["when"](act, {"ok": True, "stage": "feed", "made": 3}) and not e["when"](act, {"ok": True, "stage": "dig"})
    now = {"defence": {"works": [], "stores": {"rows": [ROW]}}}
    was = {"defence": {"works": [], "stores": {"rows": [{**ROW, "total": {"arrived": 6}}]}}}
    none = {"defence": {"works": [], "stores": {"rows": []}}}
    assert e["check"](none, now, act, {}) is True and e["check"]({}, now, act, {}) is None, "books unread before: an old load is no new one"
    assert e["check"](was, now, act, {}) is False and e["check"](was, {}, act, {}) is None
    m = {x["name"]: x["read"] for x in E.MEASURES}
    assert m["loads ordered for the refuge that came, of a hundred"](now) == 75
    assert m["units carried off out of the refuge in a day"](now) == 58
    assert all(m[k]({}) is None for k in m if "loads ordered" in k or "carried off" in k)


if __name__ == "__main__":
    finish()
