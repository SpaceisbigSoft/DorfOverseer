"""Test A through the marked-copy staging and the game's 25-tick timer.

    python tests/test_119_lane.py
"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

need_lua()
_test, harness.test = harness.test, lambda *_a, **_k: lambda f: f
with contextlib.redirect_stdout(io.StringIO()):
    import test_106_scenario as W6  # noqa: E402
harness.test = _test
import scenario_defs as SD  # noqa: E402

SC = SD.SCENARIOS["open_lane"]
DAY = 1200
RIG = r"""
local env, W, lane, scenes, prey, works = ...
local old, mods = env.reqscript, {}
env.reqscript = function(n) return mods[n] or old(n) end
local function load_(src, name)
    local e = setmetatable({}, {__index = env})
    assert(load(src, name, 't', e))()
    mods[name] = e
    return e
end
load_(scenes, 'ai-scenario-scenes')
local L = load_(lane, 'ai-scenario-lane')
local G = L.GAME
load_(prey, 'ai-scenario-prey')
load_(works, 'ai-defence-works')
local function p(x) return {x = x, y = 100, z = 10} end
W.foes, W.asked, W.closed, W.released, W.looks = {}, 0, 0, 0, 0
W.status, W.open, W.up, W.copy = 'waiting', false, true, 'copy'
G.copy = function() return W.copy end
G.now = function() return env.df.global.cur_year * 403200 + env.df.global.cur_year_tick end
G.plan = function()
    return {G = W.G, mode = 'siegeway', at = '49,100,10', front = p(49), outer = {id = 1}}
end
local real_people = G.people
G.people = function() if not W.exposed then return {p(56)}, 1 end end
G.line = function() return {id = 2, work = 'line', at = p(52)}, {['50,100,10'] = p(50), ['51,100,10'] = p(51)} end
G.close = function() W.closed = W.closed + 1 end
G.hold = function() return function() W.released = W.released + 1 end end
G.other_gates = function()
    if W.alternate then return nil, 'entrance 2 reads open' end
    return W.cheap and {{id = 2, at = p(49), layers = 1}} or {}
end
G.piece = function(_, g) if g.id == 1 then return not W.open end return W.up end
local real_area = G.area
G.area = function(run, home)
    run.probe = p(48)
    return real_area(run, home)
end
W.group = function(q) return q.x >= 53 and 1 or q.x > 30 and 2 or 3 end
local F = env
local stage = F.STAGE.open_lane
local tools = {group = W.group}
F.STAGE.open_lane = function(a, dry)
    local function invite(args, probe)
        W.march_min, W.march_max = args.min_size, args.max_size
        if not probe then W.asked = W.asked + 1 end
        return {ok = true, was = {dig = {break_ = 20}}}
    end
    return L.stage(a, dry, tools, invite, F.run_mark)
end
W.read_people = function()
    local units, base_citizens = env.dfhack.units, env.dfhack.units.getCitizens
    units.getCitizens = function(own)
        local residents = base_citizens()
        if own == false and W.resident then residents[#residents + 1] = W.resident end
        return residents
    end
    env.reqscript('ai-util').citizens = units.getCitizens
    W.G.inside_fort = function(q) return q.x < 50 end
    W.G.citizens_outside = function()
        local n = 0
        for _, u in ipairs(units.getCitizens(true)) do
            if u.pos.x >= 50 and not W.kept[u.id] then n = n + 1 end
        end
        return n
    end
    local base_group = env.dfhack.maps.getWalkableGroup
    env.dfhack.maps.getWalkableGroup = function(q)
        if q.x == 40 or q.x == 41 then return 3 end
        if W.joined_outside and q.x >= 50 then return 1 end
        return base_group(q)
    end
    local base_teleport = units.teleport
    W.teleported = {}
    units.teleport = function(u, q)
        W.teleported[#W.teleported + 1] = u.id
        return base_teleport(u, q)
    end
    G.people, tools = real_people, F.TOOLS
end
mods['ai-siege-way'] = {}
G.siege = function() return {first_id = 1, state = W.status, meets = W.meets, cuts = W.cuts} end
G.invaders = function()
    W.looks = W.looks + 1
    local out = {}
    for _, u in ipairs(W.foes) do out[#out + 1] = u end
    return out, nil, W.parley
end
W.band = function(n)
    W.status = 'here'
    for id = 1, n do W.foes[id] = {id = id, at = p(id == n and 20 or 45), free = true} end
end
W.run = function(n)
    for _ = 1, n do
        W.now = W.now + 1
        env.df.global.cur_year_tick = env.df.global.cur_year_tick + 1
        local due = {}
        for i = #W.timers, 1, -1 do
            if W.timers[i].at <= W.now then due[#due + 1] = table.remove(W.timers, i) end
        end
        for i = #due, 1, -1 do due[i].f() end
    end
end
return stage
"""


class Fort:
    def __init__(self):
        self.ask, self.w, self.env, _ = W6.lua_world()
        self.env["load"](RIG)(self.env, self.w, *(
            (ROOT / "lua" / name).read_text(encoding="utf-8")
            for name in ("ai-scenario-lane.lua", "ai-scenario-scenes.lua", "ai-scenario-prey.lua", "ai-defence-works.lua")
        ))
        self.base = self.ask("watch")

    def stage(self, **args):
        r = self.ask("open_lane", args=args)
        assert r["ok"] and r["what"] == "open_lane", r
        self.tr = SD.Track(SC, r, self.base)
        self.w.run(50)
        assert self.w.asked == 1 and self.w.closed == 1

    def move(self, *ids, x):
        for ident in ids:
            self.w.foes[ident].at.x = x

    def look(self, final=False):
        self.tr.update(self.ask("watch", scenes=True))
        return SD.judge(self.tr, {"cycles": 1}, final)

    @property
    def scene(self):
        return self.ask("watch", scenes=True)["scene"]["scene"]


@test("dry staging closes nothing and a march asks for a DF army in range")
def _():
    f = Fort()
    r = f.ask("open_lane", dry=True, args={"way": "march"})
    assert r["ok"] and r["dry_run"], r
    assert f.w.asked == 0 and f.w.closed == 0
    assert (f.w.march_min, f.w.march_max) == (30, 40)


@test("lane voids promptly with IDs for a confined citizen and a cut-off noncitizen")
def _():
    f = Fort()
    f.w.read_people()
    held = f.w.units[3]
    held.pos.x, f.w.walled["3"] = 40, True
    f.w.resident = f.w.unit(101, 41)
    r = f.ask("open_lane", args={})
    assert r["ok"], r
    f.tr = SD.Track(SC, r, f.base)
    f.w.run(25)
    s = f.scene
    assert s.get("done") is True, s
    assert "unit 3 at 40,5,10 (confined)" in s["invalid"], s
    assert "unit 101 at 41,5,10 (outside the citizen fetch list)" in s["invalid"], s
    assert f.look() == ("void", [s["invalid"]])
    assert len(f.w.teleported) == f.w.closed == f.w.asked == 0
    assert (held.pos.x, f.w.resident.pos.x) == (40, 41)
    assert f.w.walled["3"] is True


@test("lane waits for a fetchable citizen after a failed fetch and stages once inside")
def _():
    f = Fort()
    f.w.read_people()
    f.w.units[3].pos.x, f.w.no_teleport = 60, True
    r = f.ask("open_lane", args={})
    assert r["ok"], r
    f.w.run(25)
    s = f.scene
    assert not s.get("done") and "unit 3 at 60,5,10" in s["why"], s
    assert "could not be fetched in" in s["why"], s
    assert f.w.closed == f.w.asked == 0
    f.w.no_teleport = False
    f.w.run(50)
    assert f.w.closed == f.w.asked == f.scene["fetched"] == 1


@test("lane leaves units in place when it cannot verify confinement")
def _():
    f = Fort()
    f.w.read_people()
    f.w.units[3].pos.x, f.w.kept = 40, "error"
    r = f.ask("open_lane", args={})
    assert r["ok"], r
    f.w.run(25)
    s = f.scene
    assert f.w.units[3].pos.x == 40
    assert len(f.w.teleported) == f.w.closed == f.w.asked == 0
    assert not s.get("done") and "confinement could not be read" in s.get("why", ""), s


@test("the gate watch still blocks setup on the shared walk area")
def _():
    f = Fort()
    f.w.read_people()
    f.w.units[3].pos.x, f.w.joined_outside = 60, True
    f.w.units[3].flags1.chained = True
    r = f.ask("open_lane", args={})
    assert r["ok"], r
    f.w.run(25)
    s = f.scene
    assert f.w.units[3].pos.x == 60
    assert len(f.w.teleported) == f.w.closed == f.w.asked == 0
    assert not s.get("done") and "the gate watch counts 1 outside" in s.get("why", ""), s


@test("25-tick samples separate the three places and record a death and a full day's lull")
def _():
    f = Fort()
    f.stage()
    f.w.band(35)
    f.w.open = True
    f.w.run(24)
    assert f.w.looks == 0
    f.w.run(1)
    first = f.scene["samples"][0]
    assert (first["lane"], first["near"], first["elsewhere"]) == (0, 34, 1), first
    f.move(1, 2, 3, 4, 5, x=50)
    f.w.run(25)
    assert f.scene["entered"] == 5 and f.scene["peak"] == 5
    u = f.w.foes[1]
    u.free, u.dead, u.tick = False, True, f.scene["first_at"] + 3
    f.w.run(100)
    f.move(2, x=45)
    f.w.run(25)
    assert f.scene["first_exit"] and len(f.scene["deaths"]) == 1
    f.move(6, x=51)
    f.w.run(25 + DAY - 1)
    assert "stopped" not in f.scene
    f.w.run(1)
    s = f.scene
    assert s["stopped"]["dead"] == 1 and s["entered"] == 6, s
    assert s["deaths"][0]["at"] == {"x": 50, "y": 100, "z": 10}, s
    assert s["deaths"][0]["tick"] == u.tick and s["stood_off_at"]
    assert f.look() is None
    for _day in range(3):
        f.w.run(DAY)
        f.look()
    f.w.run(DAY)
    got = f.look()
    assert got == ("pass", ["they came in: 5 at most in the lane at once, first after 25 ticks; stopped coming after 1 dead"]), got
    assert f.w.released == 1 and f.tr.timeline[-1]["record"]["entered"] == 6


@test("no DF army, wrong size, an open bypass, a cheaper gate and a lowered bridge are void")
def _():
    f = Fort()
    f.stage()
    f.w.status = "no_army"
    f.w.run(25)
    assert f.look() == ("void", ["no DF army came"])
    for mode, wanted in (("size", "81 invaders"), ("alternate", "reads open"),
                         ("cheap", "as cheap"), ("down", "no longer ends"),
                         ("exposed", "outside, reachable")):
        f = Fort()
        f.stage()
        f.w.band(81 if mode == "size" else 35)
        f.w.open = True
        if mode in ("alternate", "cheap", "exposed"):
            f.w[mode] = True
        f.w.run(50)
        if mode == "down":
            f.w.up = False
            f.w.run(25)
        got = f.look(final=True)
        assert got[0] == "void" and wanted in got[1][0], (mode, got)


@test("four entrants are a fail even if one of them keeps coming back")
def _():
    f = Fort()
    f.stage()
    f.w.band(35)
    f.w.open = True
    f.w.run(25)
    f.move(1, 2, 3, 4, x=50)
    f.w.run(25)
    f.move(1, x=45)
    f.w.run(25)
    f.move(1, x=50)
    f.w.run(4 * DAY)
    got = f.look()
    assert got == ("fail", ["an army stood 4.00 days and only 4 entered the open lane"]), got


finish()
