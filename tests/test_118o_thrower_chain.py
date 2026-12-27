"""(0.118 thrower) Why the bolt thrower stays empty: the chain as it is read (lua/ai-thrower.lua), and the scene `thrower` whole on a
drawn engine whose game loads it by one rule at a time (lua/ai-scenario-thrower.lua, brain/scenario_thrower.py).

    python tests/test_118o_thrower_chain.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, make_test, need_lua, test  # noqa: E402

import planner_defence_audit as PA  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_thrower as ST  # noqa: E402

lua_test = make_test(before=need_lua)
DAY = 1200
WORLD = r"""
local thrower, scene, rule = ...
W = {t = 5000, items = {}, next = 100, folk = {}, rule = rule, jobs_made = 0}
local function vec(t)              -- a DF vector: from 0, insert, erase
    t = t or {}
    local v = {}
    return setmetatable(v, {__len = function() return #t end, __index = function(_, k)
        if k == 'insert' then return function(_, i, x) table.insert(t, i + 1, x) end end
        if k == 'erase' then return function(_, i) table.remove(t, i + 1) end end
        return t[k + 1] end,
        __ipairs = function() return function(_, i) i = i + 1; if t[i + 1] ~= nil then return i, t[i + 1] end end, v, -1 end})
end
W.vec = vec
local function enum(...) local e = {} for i, n in ipairs({...}) do e[n], e[i - 1] = i - 1, n end return e end
local env = setmetatable({}, {__index = _G})
env.ipairs = function(t) local m = getmetatable(t); if m and m.__ipairs then return m.__ipairs(t) end return ipairs(t) end
env.df = {siegeengine_action = enum('NotInUse', 'KeepLoaded'), job_type = enum('LoadBoltThrower'), item_type = enum('AMMO'),
          building_item_role_type = {TEMP = 0}}
env.dfhack = {}
local function load_in(src, name)
    local e = setmetatable({}, {__index = env})
    assert(load(src, name, 't', e))()
    return e
end
function W.stack(n, f)
    W.next = W.next + 1
    local it = {id = W.next, n = n, flags = f or {}, subtype = {id = 'ITEM_AMMO_BOLTS'}, getStackSize = function(s) return s.n end,
                setStackSize = function(s, k) s.n = k end}
    W.items[#W.items + 1] = it
    return it
end
function W.man(f)
    local u = {military = {squad_id = -1}, pos = {x = 9, y = 9, z = 1}, burrows = {}, job = {}, labour = true}
    for k, v in pairs(f or {}) do u[k] = v end
    W.folk[#W.folk + 1] = u
    return u
end
W.entry = {assigned = vec(), amount = 500}
W.b = {id = 7, action = 1, x1 = 5, x2 = 5, y1 = 5, y2 = 5, centerx = 5, centery = 5, z = 1, jobs = {}, contained_items = {}}
local TH = load_in(thrower, 'ai-thrower')
local G = TH.GAME
G.group = function(p) return p.x == 5 and p.y == 5 and 0 or 1 end
G.squads = function() return {{ammo = {ammunition = {W.entry}}}} end
G.hunters = function() return {} end
G.ammo = function() return W.items end
G.at = function() return {x = 9, y = 9, z = 1} end
G.holder = function(it) return it.held end
G.folk = function() return W.folk end
G.adult = function(u) return not u.child end
G.labour = function(u) return u.labour end
G.worker = function(j) return j.man end
G.in_burrow = function(id) return id == 1 end
G.alert = function() return false end
W.TH = TH
local S = load_in(scene, 'ai-scenario-thrower')
local X = S.GAME
X.now = function() return W.t end
X.thrower = function() return TH end
X.building = function() return not W.gone and W.b or nil end
X.standing = function() return W.b end
X.keep = function() end
X.action = function(b) return env.df.siegeengine_action[b.action] end
X.lay = function() return W.stack(25) end
X.item = function(id) for _, i in ipairs(W.items) do if i.id == id then return i end end end
W.lists = {items_unassigned = {AMMO = vec()}, items_assigned = {AMMO = vec()}}
X.lists = function() return W.lists end
X.is_ammo = function() return true end
X.begin = function(s, fn, T) W.run = {scene = s, start = W.t}; W.fn = fn return W.run end
W.S = S
W.T = {danger_about = function() return nil end, plain_name = tostring, gates = function() end, interior_group = function() return 1 end, group = G.group}
-- the game's half: a load job always stands; rule(it, claimed, job) says whether this stack is brought
function W.game()
    if not W.b.jobs[1] and not W.nojob then
        W.jobs_made = W.jobs_made + 1
        W.b.jobs[1] = {id = W.jobs_made, job_type = 0, items = {}, flags = {}, job_items = {elements = {[0] = {item_type = 0, item_subtype = 0, quantity = 1, flags1 = {}}}}}
    end
    local cl = TH.claims()
    for _, it in ipairs(W.items) do
        if not it.held and W.rule(it, cl[it.id] == true, W.b.jobs[1] or {flags = {}}) then
            it.flags.in_building = true
            W.b.contained_items = {{item = it, use_mode = 0}}
            W.b.jobs = {}
            return
        end
    end
end
function W.play(days)
    for _ = 1, days * 48 do W.t = W.t + 25; if not W.run.scene.loaded_at then W.game() end W.fn(W.run, W.run.scene) end
end
return W
"""


def world(rule="function() return false end"):
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    read = lambda n: (ROOT / "lua" / n).read_text(encoding="utf-8")  # noqa: E731
    W = L.execute(WORLD, read("ai-thrower.lua"), read("ai-scenario-thrower.lua"), L.eval(rule))
    W.L = L
    return W


def py(v):
    return {k: py(x) for k, x in v.items()} if hasattr(v, "items") else v


def played(rule, days=11, carried=250):
    W = world(rule)
    W.man()
    own = W.stack(carried, W.L.table_from({"in_inventory": True}))
    own.held = 1
    W.entry.assigned.insert(W.entry.assigned, 0, own.id)
    r = W.S.stage(W.L.table_from({}), False, W.T)
    assert r.ok, py(r)
    W.play(days)
    return W, py(W.run.scene)


def verdict(s, start=5000, now=5000 + 11 * DAY, final=True):
    tr = SD.Track(SD.SCENARIOS["thrower"], {"units": [], "what": "thrower", "year": 0, "tick": 1}, {"year": 0, "tick": 1, "citizens": []})
    tr.start, tr.now, tr.last = start, now, {"scene": {"op": "thrower", "scene": s}}
    return ST.KINDS["thrower"](tr, tr.rule, final)


@lua_test("the chain: each link that breaks is the one that is said")
def _():
    W = world()
    link = lambda: W.TH.chain(W.b).link  # noqa: E731
    assert link() == "no job to load it stands: nobody has the labour", link()
    W.man(W.L.table_from({"burrows": W.L.table_from([2])}))
    assert link() == "no job to load it stands: no operator may or can go there", link()
    W.man()
    W.stack(25, W.L.table_from({"in_inventory": True})).held = 1
    assert link() == "no job to load it stands: no bolt lies in its reach", link()
    it = W.stack(25, W.L.table_from({"in_inventory": True}))          # in a bin
    W.entry.assigned.insert(W.entry.assigned, 0, it.id)
    W.game()
    assert link() == "nobody takes its job: every bolt in its reach is claimed", link()
    W.stack(5)
    c = py(W.TH.chain(W.b))
    assert c["link"] == "nobody takes its job: bolts and operators are there" and c["job"]["wants"]["item"] == "AMMO", c
    assert (c["bolts"]["all"], c["bolts"]["carried"], c["bolts"]["near"], c["bolts"]["near_free"]) == (55, 25, 30, 5), c
    assert (c["hands"]["n"], c["hands"]["near"], c["hands"]["kept"]) == (2, 1, 1), c
    W.b.jobs[1].man = 1
    assert link() == "somebody is at it without a bolt"


@lua_test("the scene: claims the cause: loaded in the third stretch, said so; the squads' wish is put back")
def _():
    W, s = played("function(it, claimed) return not claimed end")
    assert s["by"] == "freed" and not s.get("took_claimed"), s
    out, why = verdict(s)
    assert out == "pass" and "the claim is the cause" in why[0], why
    W.run.unmake()
    assert W.entry.amount == 500


@lua_test("the scene: claimed bolts are loaded if they lie there: the claim is cleared, and the lists hold each id once, in order")
def _():
    W, s = played("function(it) return true end")
    out, why = verdict(s)
    assert s["by"] == "claimed" and s["took_claimed"] and out == "pass" and "the claim is not the cause" in why[0], (s, why)
    ids = [W.entry.assigned[i] for i in range(5)]
    assert ids == sorted(set(ids)) and W.lists["items_assigned"]["AMMO"][3] == ids[4], ids


@lua_test("the scene: only a job put first is taken: hands are the cause; nothing helps: a fail that tells each stretch; engine gone: void")
def _():
    _W, s = played("function(it, claimed, job) return job.flags.do_now == true end")
    assert s["by"] == "first" and "hands are the cause" in verdict(s)[1][0], s
    _W, s = played("function() return false end")
    out, why = verdict(s)
    assert out == "fail" and s["over"] and len([w for w in why if "in reach" in w or "its reach" in w]) == 4, why
    assert s["phases"]["claimed"]["link"].endswith("every bolt in its reach is claimed") and s["phases"]["freed"]["link"].endswith("operators are there"), s["phases"]
    assert verdict({**s, "over": None, "gone_at": 6000})[0] == "void" and verdict({**s, "over": None}, final=False) is None


@lua_test("the scene: claimed stacks the soldiers fetched at once prove nothing about claims")
def _():
    W = world("function(it, claimed) return not claimed end")
    W.man()
    assert W.S.stage(W.L.table_from({}), False, W.T).ok
    W.play(2.1)
    for it in W["items"].values():
        it.held, it.flags.in_inventory = 1, True
    W.play(4)
    s = py(W.run.scene)
    assert s["by"] == "freed" and "not lie there long enough" in verdict(s)[1][0], (s, verdict(s))


@test("the journal: a link never seen before is told, the same one again only after four weeks, with how often and how many jobs")
def _():
    m = NS(ext={})
    def told(link, tick, job=1):
        s = {"date": {"year": 257, "tick": tick}, "siege": {"engines": [{"id": 9, "chain": {"link": link, "job": {"id": job}}}]}}
        return PA.thrower_journal(s, m, {"defence_audit_on": True})
    assert len(told("a", 1000)) == 1 and told("a", 2000, 2) == [] and len(told("b", 3000)) == 1
    (row,) = told("a", 3000 + 28 * DAY, 3)
    assert row["seen"] == {"a": 3, "b": 1} and row["jobs"] == 4, row
    assert PA.thrower_journal({"date": {"year": 257, "tick": 1}, "siege": {"engines": [{"id": 9}]}}, m, {"defence_audit_on": True}) == []


@lua_test("the bench plays it: asked on a marked copy alone; the made-up game passes, fails and voids")
def _():
    from test_106_scenario import lua_world
    import scenario_bench as SB
    import scenario_fake as SF
    r = lua_world(None)[0]("thrower", args={})
    assert r["ok"] is False and "no scenario mark" in r["error"], r
    for play in ("pass", "fail", "void"):
        slot = SF.FakeSlot("thrower", play)
        r = SB.Play(slot, "thrower", clock=slot.clock, sleep=slot.sleep, log=lambda *a: None).run()
        assert r["outcome"] == play and not r.get("trouble"), (play, r["reasons"], r.get("trouble"))


if __name__ == "__main__":
    finish()
