"""A wanted job stands first in its workshop's list (lua/ai-shop-first.lua, through ai-feat-donow), other shops' jobs give
way for a bounded time (off until the bench says so), and the bench's `first_place` that tells whether either helps.

    python tests/test_first_place.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test, need_lua, test  # noqa: E402
from features import f_orders as FO  # noqa: E402
from test_1091_benchorders import SHOPS, judged, played, world  # noqa: E402

lua_test = make_test(before=need_lua)
DAY = 1200

FORT = r"""
local donow, first, orders_jobs = ...
local W = {t = 1000, jobs = {}, shops = {}, saved = nil, unsaved = false, halted = false, ai = {}, workers = 40}
local function copy(x) if type(x) ~= 'table' then return x end local o = {} for k, v in pairs(x) do o[k] = copy(v) end return o end
-- a DF vector: from 0, its methods hidden
local function vec()
    local v, n = {}, 0
    return setmetatable({}, {__len = function() return n end, __index = function(_, k)
        if k == 'erase' then return function(_, i) assert(i < n) for x = i, n - 1 do v[x] = v[x + 1] end n = n - 1 end end
        if k == 'insert' then return function(_, i, j) if i == '#' then i = n end for x = n, i + 1, -1 do v[x] = v[x - 1] end v[i] = j n = n + 1 end end
        return v[k] end})
end
local ipairs0 = function(t)
    if getmetatable(t) and getmetatable(t).__len then
        return function(s, i) i = i + 1 if i < #s then return i, s[i] end end, t, -1
    end
    return ipairs(t)
end
local U = {abs_tick = function() return W.t end, citizens = function() return {} end, site_get = function(_, d) return copy(W.saved or d) end,
           site_put = function(_, v) if W.unsaved then return false end W.saved = copy(v) return true end}
local env
local function load_(src, name)
    local e = setmetatable({ipairs = ipairs0, reqscript = function(n) return n == 'ai-util' and U or env[n] or error('no ' .. n) end}, {__index = _G})
    e._G = e
    assert(load(src, name, 't', e))()
    env[name] = e
    return e
end
env = {}
function W.start()                                       -- a script loaded anew: only the save remains
    local s, d = load_(first, 'ai-shop-first'), load_(donow, 'ai-feat-donow')
    s.GAME.shop = function(j) return j.at end
    s.GAME.shops = function() return W.shops end
    s.GAME.worker = function(j) return j.worker end
    s.GAME.labour = function(j) return j.labour end
    s.GAME.kind = function(j) return j.kind end
    s.GAME.ai_orders = function() return W.ai end
    d.GAME.halted = function() return W.halted end
    d.GAME.worker = function(j) return j.worker end
    d.GAME.workers = function() return W.workers end
    d.GAME.moody = function() return true end
    d.GAME.jobs = function() local by = {} for _, j in ipairs(W.jobs) do by[tostring(j.id)] = j end return by end
    W.D, W.S = d, s
end
W.start()
function W.shop(id) local b = {id = id, jobs = vec()} table.insert(W.shops, b) return b end
function W.job(b, labour, order, kind)
    local j = {id = #W.jobs + 1, at = b, labour = labour, order_id = order, kind = kind, flags = {do_now = false, suspend = false}}
    table.insert(W.jobs, j)
    if b then b.jobs:insert('#', j) end
    return j
end
function W.list(b) local o = {} for i = 0, #b.jobs - 1 do o[#o + 1] = b.jobs[i].id end return table.concat(o, ' ') end
function W.want(class, ...) return W.D.want(class, {...}) end
function W.later(t) W.t = W.t + t W.D.settle() end
function W.resume_ai()                                   -- the bridge's unsuspend_orders
    local e = setmetatable({}, {__index = _G})
    local head, last = {}, nil
    for _, j in ipairs(W.jobs) do local n = {item = j} if last then last.next = n else head.next = n end last = n end
    e.ai_orders = function() return {ids = W.ai} end
    e.whole_number = function(x) return x end
    e.reject = function(w) return {ok = false, rejected = true, error = w} end
    e.reqscript = function(n) return env[n] end
    e.df = {global = {world = {jobs = {list = head}}}, job_type = {}}
    local cut = orders_jobs:sub(orders_jobs:find('function act_unsuspend_orders', 1, true), orders_jobs:find('\n%-%- %(0%.105%.33%) one job'))
    assert(load(cut, 'x', 't', e))()
    return e.act_unsuspend_orders({})
end
return W
"""


def fort():
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = [(ROOT / "lua" / n).read_text(encoding="utf-8") for n in ("ai-feat-donow.lua", "ai-shop-first.lua", "ai-bridge-orders-jobs.lua")]
    return lua, lua.execute(FORT, *src)


def mode(lua, w, **kw):
    return w.D.mode(lua.table_from(kw))


@lua_test("a wanted job goes before the others waiting in its shop, not before one a dwarf is at; the more pressing first; nothing twice")
def _():
    _lua, w = fort()
    s = w.shop(1)
    j = [w.job(s, 5) for _ in range(5)]
    j[0].worker = True
    w.want("orders", j[4])
    assert w.list(s) == "1 5 2 3 4" and j[4].flags.do_now
    w.want("water", j[3])
    assert w.list(s) == "1 4 5 2 3" and w.D.report().moved == 2
    w.later(300)
    assert w.list(s) == "1 4 5 2 3" and w.D.report().moved == 2
    lone = w.job(None, 5)                                       # a haul, a dig: no shop, the flag alone
    w.want("library", lone)
    assert lone.flags.do_now and w.list(s) == "1 4 5 2 3"


@lua_test("orders_first_place_on false: the flag alone, as before; a job that only waits its turn is not moved")
def _():
    lua, w = fort()
    s = w.shop(1)
    j = [w.job(s, 5) for _ in range(3)]
    assert mode(lua, w, on=True, place=False).ok and w.D.report().place is False
    w.want("orders", j[2])
    assert w.list(s) == "1 2 3" and j[2].flags.do_now
    assert mode(lua, w, on=True, place=False).rejected and mode(lua, w, on=True, place=True).ok
    w.later(300)
    assert w.list(s) == "3 1 2" and j[2].flags.do_now
    w.workers = 1
    w.want("water", j[1])
    assert w.list(s) == "2 3 1" and not j[2].flags.do_now


def rivals(on=True):
    """The wanted job in shop 1; shops 2 (the AI's, same hands), 3 (a player's job in it), 4 (other hands)."""
    lua, w = fort()
    if on:
        assert mode(lua, w, on=True, rivals=True).ok
    w.ai = lua.table_from({"1": True, "2": True})
    a, b, c, d = (w.shop(i) for i in range(1, 5))
    me = w.job(a, 5, 1)
    js = {"b1": w.job(b, 5, 2), "b2": w.job(b, 5, 2), "c_ai": w.job(c, 5, 2), "c_player": w.job(c, 5, -1), "d": w.job(d, 6, 2)}
    w.want("orders", me)
    return lua, w, me, js


def held(js):
    return sorted(k for k, j in js.items() if j.flags.suspend)


@lua_test("rivals: only after half a day untaken, only the AI's jobs for the same hands in a shop with nobody else's; back after half a day")
def _():
    lua, w, me, js = rivals()
    w.later(300)
    assert held(js) == []
    w.later(300)
    assert held(js) == ["b1", "b2"] and w.D.report().resting == 2, held(js)
    assert w.resume_ai().rejected and held(js) == ["b1", "b2"]                    # (the AI's own resume leaves them)
    w.later(600)
    assert held(js) == [] and w.D.report().resting is None
    w.later(600)
    assert held(js) == []                                                          # (not at once again)
    w.later(1200)
    assert held(js) == ["b1", "b2"]
    _lua, w, me, js = rivals(on=False)
    w.later(1200)
    assert held(js) == [], "off by default"


@lua_test("rivals always come back: the job taken, done, the ledger off, the place off, the AI halted, the save loaded late")
def _():
    def taken(lua, w, me): me.worker = True
    def gone(lua, w, me): w.jobs[1] = w.jobs[2]
    def off(lua, w, me): assert mode(lua, w, on=False).ok
    def place(lua, w, me): assert mode(lua, w, on=True, place=False).ok
    def halted(lua, w, me): w.halted = True
    def loaded(lua, w, me): w.t += 30 * DAY; w.start()
    def loaded_soon(lua, w, me): w.start(); w.later(600)
    for end in (taken, gone, off, place, halted, loaded, loaded_soon):
        lua, w, me, js = rivals()
        w.later(600)
        assert held(js) == ["b1", "b2"], end.__name__
        end(lua, w, me)
        w.D.settle()
        assert held(js) == [], end.__name__


@lua_test("a suspension that is the player's is never touched, one he lifted is not put back, and nothing is suspended unrecorded")
def _():
    lua, w, me, js = rivals()
    js["b1"].flags.suspend = True                                # his
    w.later(600)
    assert held(js) == ["b1", "b2"] and w.D.report().resting == 1
    js["b2"].flags.suspend = False                               # he resumes ours
    w.later(300)
    assert held(js) == ["b1"]
    w.later(600)
    assert held(js) == ["b1"]
    lua, w, me, js = rivals()
    w.unsaved = True
    w.later(600)
    assert held(js) == []


@test("brain: the bridge follows both settings; an older bridge that knows neither is asked as before")
def _():
    def ask(have, **cfg):
        out = []
        FO.ledger_rule({"do_now": have}, NS(cfg=cfg), out, [])
        return [p.action for p in out]
    assert FO.CONFIG["orders_first_place_on"] is True and FO.CONFIG["orders_first_rivals_on"] is False
    new = {"mode": True, "place": True, "rivals": False}
    assert ask(new) == [] == ask({"mode": True}, orders_first_place_on=False)
    assert ask(new, orders_first_place_on=False) == [{"type": "donow_mode", "on": True, "place": False, "rivals": False}]
    assert ask(new, orders_first_rivals_on=True) == [{"type": "donow_mode", "on": True, "place": True, "rivals": True}]
    src = (ROOT / "lua" / "ai-bridge-orders.lua").read_text(encoding="utf-8")
    assert "if j.flags.suspend and not resting[tostring(j.id)] then e.suspended" in src


# --- the bench -----------------------------------------------------------------------------------------------

def arms(**took):
    return {"done": True, "rounds": [{"arm": k, "took": t, "posted": {"near 1": True}} for k, ts in took.items() for t in ts]}


@test("first_place: which arm is enough; none is a fail; a job taken first where it stands, or too few rounds, tells nothing")
def _():
    x, n = ["far 3"] * 4, ["near 1"] * 4
    for f, want, word in ((arms(plain=n, place=x, place_flag=x, rivals=x), "pass", "list is enough"),
                          (arms(plain=n, place=n, place_flag=x, rivals=x), "pass", "flag counts"),
                          (arms(plain=n, place=n, place_flag=n, rivals=x), "pass", "must be suspended"),
                          (arms(plain=n, place=n, place_flag=n, rivals=n), "fail", "moves nothing"),
                          (arms(plain=n, place=n, place_flag=n, rivals=x[:2] + n[:2]), "void", "unclear"),
                          (arms(plain=x, place=x, place_flag=x, rivals=x), "void", "where it stands"),
                          (arms(plain=n, place=x[:2], place_flag=x, rivals=x), "void", "too few")):
        got, why, _tr = judged("first_place", f)
        assert got == want and word in why[0], (want, got, why)


GAMES = r"""
local W, how, env, first = ...
W.df.building_type = {Workshop = 1, Furnace = 2}
for _, b in ipairs({W.near, W.far}) do b.getType = function() return 1 end end
W.D.job.getHolder = function(j)
    for _, b in ipairs({W.near, W.far}) do for i = 0, #b.jobs - 1 do if b.jobs[i] == j then return b end end end
end
local old, SF = env.reqscript, setmetatable({}, {__index = env})
assert(load(first, 'ai-shop-first', 't', SF))()
env.reqscript = function(n) return n == 'ai-shop-first' and SF or old(n) end
local free = 0
-- only the first job not suspended of each shop is on the board; how = 'flag': the flag goes before the way there
W.tick = function()
    if #W.far.jobs < 3 or W.taken then free = 0 return end
    free = free + 1
    if free < 25 then return end
    local board = {}
    for _, b in ipairs({W.near, W.far}) do
        for i = 0, #b.jobs - 1 do if not b.jobs[i].flags.suspend then b.jobs[i].posting_index = i table.insert(board, b.jobs[i]) break end end
    end
    W.taken = board[1]
    if how == 'flag' then for _, j in ipairs(board) do if j.flags.do_now then W.taken = j break end end end
end
"""


@lua_test("Lua first_place: sixteen rounds, four of each arm; where the flag counts for the first job that is said, else that the rival must rest")
def _():
    for how, word in (("flag", "flag counts"), ("way", "must be suspended")):
        ask, w, lua = world()
        w.D = w.dfhack
        lua.execute(SHOPS, w, 9)
        lua.execute(GAMES, w, how, ask.env, (ROOT / "lua" / "ai-shop-first.lua").read_text(encoding="utf-8"))
        f = played(ask, w, "do_now", {"rounds": 4, "arms": "place"}, looks=80)
        assert f["done"] is True and f.get("error") is None, f
        assert [r["arm"] for r in f["rounds"]] == ["plain", "place", "place_flag", "rivals"] * 4, f["rounds"]
        got, why, _tr = judged("first_place", f)
        assert got == "pass" and word in why[0], (how, got, why)
        plain, place = f["rounds"][0]["posted"], f["rounds"][1]["posted"]
        assert set(plain) == {"near 1", "far 1"} and set(place) == {"near 1", "far 3"}, (plain, place)


if __name__ == "__main__":
    finish()
