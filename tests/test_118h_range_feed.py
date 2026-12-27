"""(0.118n2 range) The bolt thrower's own stack (lua/ai-thrower-feed.lua), and the archers' scene held on training (lua/ai-archers.lua).

    python tests/test_118h_range_feed.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402

_test, harness.test = harness.test, (lambda name: (lambda f: f))
import test_118_archers_dose as AD  # noqa: E402
import test_118o_thrower_chain as TC  # noqa: E402
harness.test = _test
from harness import finish, make_test, need_lua, test  # noqa: E402

import planner_bow_dose as D  # noqa: E402
import scenario_archers as SA  # noqa: E402

lua_test = make_test(before=need_lua)
FEED = r"""
local W, src = ...
local env = setmetatable({}, {__index = _G})
env.ipairs = function(t) local m = getmetatable(t); if m and m.__ipairs then return m.__ipairs(t) end return ipairs(t) end
assert(load(src, 'ai-thrower-feed', 't', env))()
local G = env.GAME
W.saved, W.alarm, W.inside, W.stands, W.firsts = {}, false, 0, true, 0
W.train = {assigned = W.vec(), amount = 250, flags = {use_training = true}}
W.res = {assigned = W.vec(), amount = 250, flags = {use_combat = true}}
W.sq = {positions = {{occupant = 1}, {occupant = 2}, {occupant = -1}}, ammo = {ammunition = {W.res, W.train}, ammo_items = {}}}
W.TH.GAME.squads = function() return {W.sq} end
W.TH.GAME.alert = function() return W.alarm end
G.now = function() return W.t end
G.load = function() return W.saved end
G.save = function(d) W.saved = d end
G.thrower = function() return W.TH end
G.engines = function() return W.stands and {W.b} or {} end
G.inside = function() return W.inside end
G.item = function(id) for _, i in ipairs(W.items) do if i.id == id then return i end end end
G.lists = function() return W.lists end
G.first = function(j) j.flags.do_now = true; W.firsts = W.firsts + 1 end
W.F = env
function W.give(e, n, held)            -- a stack on an entry's list
    local it = W.stack(n)
    it.held = held
    e.assigned:insert(#e.assigned, it.id)
    W.lists.items_assigned.AMMO:insert(#W.lists.items_assigned.AMMO, it.id)
    return it.id
end
function W.look() W.t = W.t + 100; env.settle(true); local h = W.saved['7']; return h and h.item end
function W.claimed(id) return W.TH.claims()[id] == true end
return W
"""


def feed():
    W = TC.world()
    W.L.execute(FEED, W, (ROOT / "lua/ai-thrower-feed.lua").read_text(encoding="utf-8"))
    return W


@lua_test("the thrower's stack: one off the range's list, never what the two men need or carry; its job first; claimed again: off again")
def _():
    W = feed()
    W.give(W.res, 25, 1), W.give(W.res, 25, 1)
    assert W.look() is None, "the fight's 50 of two men are theirs"
    r = W.give(W.res, 25)
    a = W.give(W.train, 25)
    assert W.look() == a and not W.claimed(a) and W.claimed(r), "the range's before the fight's"
    assert W.lists.items_unassigned.AMMO[0] == a and (W.train.amount, W.res.amount) == (250, 250)
    j = W.L.eval("{id = 1, job_type = 0, flags = {}, items = {}}")
    W.b.jobs[1] = j
    W.train.assigned.insert(W.train.assigned, 0, a)
    assert W.look() == a and not W.claimed(a) and j.flags.do_now, "one stack at a time, kept"
    j.man, n = 1, W.firsts
    W.look()
    assert W.firsts == n, "somebody is on it"


@lua_test("a free stack before a squad's; full, under the alarm, switched off: nothing kept, all the squads' again; a quiver's bolts are carried")
def _():
    W = feed()
    W.give(W.train, 100)
    f = W.stack(25).id
    assert W.look() == f and dict(W.F.held().items()) == {f: True}
    for name, on, off in (("inside", 50, 0), ("alarm", True, False)):
        W[name] = on
        assert W.look() is None and not dict(W.F.held().items()), name
        W[name] = off
        assert W.look() == f, name
    W.F.settle(False)
    assert not dict(W.F.held().items())
    env = W.L.execute("""local src = ...
        local quiver, u = {holder = 'archer'}, nil
        local e = setmetatable({dfhack = {items = {getHolderUnit = function(i) return i.holder end, getContainer = function(i) return i.inside end}}}, {__index = _G})
        assert(load(src, 'ai-thrower', 't', e))()
        return e.GAME.holder({inside = quiver}), e.GAME.holder({inside = {}})""", (ROOT / "lua/ai-thrower.lua").read_text(encoding="utf-8"))
    assert env == ("archer", None), env


def scene():
    lua, X = AD.world()
    lua.execute("""local X = ...
        X.routine, X.set, X.told = 'Ready', 0, 0
        local function vec(t) return setmetatable({}, {__index = function(_, k)
            if k == 'insert' then return function(_, i, v) table.insert(t, i + 1, v) end end
            if k == 'erase' then return function(_, i) table.remove(t, i + 1) end end
            return t[k + 1] end, __len = function() return #t end}) end
        X.vec = vec
        local G = X.e.GAME
        G.targets = function() return 4 end
        G.routine = function() return X.routine end
        G.doing = function() return 'idle' end
        G.look_again = function() X.told = X.told + 1 end
        G.quiver = function(u) return {u.id == 3 and 71 or 70} end
        G.army().set_routine = function(_, n) X.routine, X.set = n, X.set + 1 end""", X)
    return lua, X


@test("the scene: a squad sent on its month of rest is called back; three stretches, each man counted; the stretch that helps is named")
def _():
    lua, X = scene()
    assert X.e.stage(lua.table(), False, X.T).ok
    n = 0
    for look in range(361):
        X.t += 100
        if look == 100:
            X.routine = "Ready"
        rate = 1 if look <= 120 else 1 if look <= 240 else 6
        n += rate
        for i in range(1, 6):
            X.men[i].skills[1].ip = 100 + n * 100 / 1200
        if look == 241:                       # (the fight's list as DF holds it: from 0)
            X.res.assigned = X.vec(lua.table_from([70]))
            X.train.assigned = X.vec(lua.table_from([71]))
            X.e.ipairs = lua.eval("function(t) if getmetatable(t) then local o = {} for i = 0, #t - 1 do o[#o + 1] = t[i] end return ipairs(o) end return ipairs(t) end")
        X.look(X.run, X.scene)
    s = TC.py(X.scene)
    assert "unread" not in s, s.get("unread")
    assert s["rested"] == 2 and X.routine == "Constant training" and s["targets"] == 4, s
    assert set(s["did"]) == {"held", "look", "carried"} and s["did"]["held"]["n"]["idle-"] > 400 and X.told == 40, (s["did"], X.told)
    assert s["moved"] == 1 and X.train.assigned[0] == 70 and len(X.res.assigned) == 0
    words = SA.stretches(s)
    assert words[0].startswith("held: 1.0 points") and "the fight's stack in the quiver is the cause" in " ".join(words), words


@test("the season's line: most of it on leave is no fault of the range")
def _():
    assert D.link(4, 35, 9, 35.4, rest_pct=70) == "leave" and D.link(4, 35, 9, 35.4) == "shooting" and D.link(4, 35, 60, 35.4, 70) == "supply"
    s, _ = AD.BS.fort_b(units=500, kept=250)
    q = s["military"]["squads"][1]
    q["routine"] = "Ready"
    assert AD.S._state(s)["rest"] is True
    q["routine"] = "Constant training"
    assert AD.S._state(s)["rest"] is False


if __name__ == "__main__":
    finish()
