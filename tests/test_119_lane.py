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
from lua_modules_util import hub_src  # noqa: E402
import scenario_defs as SD  # noqa: E402

SC = SD.SCENARIOS["open_lane"]
DAY = 1200
RIG = r"""
local env, W, sources = ...
local old, mods = env.reqscript, {}
env.reqscript = function(n) return mods[n] or old(n) end
local function load_(src, name)
    local e = setmetatable({}, {__index = env})
    assert(load(src, name, 't', e))()
    mods[name] = e
    return e
end
local scenes = load_(sources['ai-scenario-scenes'], 'ai-scenario-scenes')
W.scene_facts = scenes.facts
local L = load_(sources['ai-scenario-lane'], 'ai-scenario-lane')
local G = L.GAME
load_(sources['ai-scenario-prey'], 'ai-scenario-prey')
local works = load_(sources['ai-defence-works'], 'ai-defence-works')
local military = env.reqscript('ai-military')
local function idle() return {} end
local way = {step = idle}
mods['ai-siege-way'] = way
W.G.lure_holds, military.orders = idle, idle
W.hold_restored = function() return W.G.lure_holds == idle and military.orders == idle and way.step == idle end
local function p(x) return {x = x, y = 100, z = 10} end
W.foes, W.asked, W.closed, W.released, W.looks, W.pulls = {}, 0, 0, 0, 0, 0
W.status, W.open, W.up = 'waiting', false, true
G.now = function() return env.df.global.cur_year * 403200 + env.df.global.cur_year_tick end
G.plan = function()
    return {G = W.G, mode = W.mode or 'siegeway', at = '49,100,10', front = p(49), outer = {id = 1}}
end
local real_people = G.people
G.people = function() if not W.exposed then return {p(56)}, 1 end end
local real_line = G.line
G.line = function() return {id = 2, work = 'line', at = p(52)}, {['50,100,10'] = p(50), ['51,100,10'] = p(51)} end
G.close = function() W.closed = W.closed + 1 end
G.open = function() W.open, W.pulls = true, W.pulls + 1 end
local real_hold = G.hold
G.hold = function(run)
    local unmake = real_hold(run)
    return function()
        unmake()
        W.released = W.released + 1
    end
end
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
    local U = load_(sources['ai-util'], 'ai-util')
    local weres = load_(sources['ai-feat-weres'], 'ai-feat-weres')
    load_(sources['ai-threats'], 'ai-threats')
    local killers = load_(sources['ai-killers'], 'ai-killers')
    W.held_by_killers, W.kept_now = killers.held_ids, F.TOOLS.kept_now
    local persistent, base_require = env.dfhack.persistent, env.require
    local base_get = persistent.getSiteData
    persistent.getSiteData = function(k, default)
        if k == W.unread_site then error('site read failed') end
        return U.deep_copy(base_get(k, default))
    end
    persistent.getSiteDataString = function(k)
        if k == W.unread_site then error('site read failed') end
        if W.site[k] ~= nil then return 'fixture:' .. k end
    end
    persistent.saveSiteData = function(k, data)
        if k == W.failed_write then error('site write failed') end
        W.site[k] = U.deep_copy(data)
    end
    env.require = function(n)
        if n ~= 'json' then return base_require(n) end
        local decode = base_require(n).decode
        return {encode = function(data) assert(type(data) == 'table') return '{}' end, decode = function(raw)
            local k = raw:match('^fixture:(.+)$')
            if k == W.corrupt_site and k ~= nil then error('invalid JSON') end
            if k then return U.deep_copy(W.site[k]) end
            return decode(raw)
        end}
    end
    W.record_vault = function(id)
        W.site[weres.STATE_KEY] = {inside = {[tostring(id)] = {key = 'room', tick = G.now()}},
            vaults = {room = {phase = 'ready', x = 40, y = 5, z = 10}}}
    end
    W.record_killer = function(id, pending)
        local data = {cells = id and {[tostring(id)] = {locked = true}} or {}}
        if pending then
            W.failed_write = killers.SITE_KEY
            assert(U.site_put(killers.SITE_KEY, data, true) == false)
            assert(U.site_held(killers.SITE_KEY))
        else
            assert(U.site_put(killers.SITE_KEY, data, true) == true)
        end
    end
    W.unknown_overlay = function()
        local site_held = U.site_held
        U.site_held = function(k) return k == killers.SITE_KEY or site_held(k) end
    end
    W.record_cell = function(id)
        W.site['ai-overseer/threats'] = {cells = {[tostring(id)] = {locked = true, zone = 99, tick = G.now()}}}
    end
    local units, base_citizens = env.dfhack.units, env.dfhack.units.getCitizens
    units.getCitizens = function(own)
        local unread = W.unread_residents
        if own == false then
            if unread == 'exception' then error('resident read failed') end
            if unread == 'nil' then return nil end
            if unread == 'empty' then return {} end
            if unread == 'scalar' then return 42 end
            if unread == 'bad row' then return {base_citizens()[1], 'unknown'} end
            if unread == 'sparse' then return {[1] = base_citizens()[1], [3] = base_citizens()[3]} end
        end
        local residents = base_citizens()
        if own == false and W.resident then residents[#residents + 1] = W.resident end
        return residents
    end
    W.G.inside_fort = function(q) return q.x < 50 end
    W.G.citizens_outside = function()
        if not W.G.GATES.inside then return 0 end
        local n = 0
        for _, u in ipairs(units.getCitizens(true)) do
            if not W.G.GATES.inside[u.pos.x] and not weres.kept_ids()[u.id] then n = n + 1 end
        end
        return n
    end
    local base_group = env.dfhack.maps.getWalkableGroup
    env.dfhack.maps.getWalkableGroup = function(q)
        if q.x == W.unread_group then return nil end
        if q.x == 40 or q.x == 41 then return 3 end
        if W.joined_outside and q.x >= 50 then return 1 end
        return base_group(q)
    end
    local base_tile = env.dfhack.maps.getTileFlags
    env.dfhack.maps.getTileFlags = function(x, y, z)
        if x == W.unread_tile then return nil end
        return base_tile(x, y, z)
    end
    local base_teleport = units.teleport
    W.teleported = {}
    units.teleport = function(u, q)
        W.teleported[#W.teleported + 1] = u.id
        return base_teleport(u, q)
    end
    G.people, tools = real_people, F.TOOLS
end
W.edit_line = function()
    G.line = real_line
    works.GAME.load = function() return {works = {}} end
    works.step = function(kind, at, _, dry)
        assert(kind == 'line' and at == '49,100,10' and dry == false)
        W.line_writes = (W.line_writes or 0) + 1
        return {error = 'waiting for the second line'}
    end
    mods['ai-scenario-hurry'] = {stage = function() return {ok = true} end}
end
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
    def __init__(self, mark="r1"):
        self.ask, self.w, self.env, _ = W6.lua_world(mark)
        modules = ("ai-scenario-lane", "ai-scenario-scenes", "ai-scenario-prey", "ai-defence-works",
                   "ai-util", "ai-feat-weres", "ai-threats", "ai-killers")
        data = self.env["load"]("return {}")()
        for name in modules:
            data[name] = hub_src(name + ".lua")
        self.env["load"](RIG)(self.env, self.w, data)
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


@test("open lane requires the copy mark and dry staging only probes the army range")
def _():
    unmarked = Fort(None)
    r = unmarked.ask("open_lane", args={})
    assert r["unmarked"] and unmarked.w.asked == unmarked.w.closed == 0
    f = Fort()
    r = f.ask("open_lane", dry=True, args={"way": "march"})
    assert r["ok"] and r["dry_run"], r
    assert f.w.asked == 0 and f.w.closed == 0
    assert (f.w.march_min, f.w.march_max) == (30, 40)


@test("revoking the native mark in the same copy prevents setup writes on the next timer beat")
def _():
    for edit_line in (True, False):
        f = Fort()
        f.w.read_people()
        f.w.units[3].pos.x = 60
        f.w.set_job(3, True, False)
        if edit_line:
            f.w.edit_line()
        assert f.ask("open_lane", args={})["ok"]
        f.w.site["ai-overseer/run"] = None
        f.w.run(25)
        s = f.w.scene_facts().scene
        assert f.w.units[3].pos.x == 60 and f.w.units[3].job.current_job is not None
        assert len(f.w.teleported) == f.w.closed == f.w.asked == (f.w.line_writes or 0) == 0
        assert s.done is True and "copy mark changed" in s.invalid


@test("revoking the mark during a live trial releases its hold without opening the gate")
def _():
    f = Fort()
    f.w.mode = "held line"
    f.stage()
    assert not f.w.hold_restored()
    f.w.band(35)
    f.w.site["ai-overseer/run"] = None
    f.w.run(25)
    s = f.w.scene_facts().scene
    assert f.w.pulls == 0 and f.w.released == 1 and f.w.hold_restored()
    assert s.done is True and "copy mark changed" in s.invalid
    f.w.run(100)
    assert f.w.released == 1


@test("lane voids promptly with IDs for a confined citizen and a cut-off noncitizen")
def _():
    f = Fort()
    f.w.read_people()
    held = f.w.units[3]
    held.pos.x = 40
    f.w.record_vault(3)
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
    assert f.w.kept_now()[3] is True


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


@test("lane keeps a citizen listed in either the saved or pending native killer ledger in place")
def _():
    for pending in (False, True):
        f = Fort()
        f.w.read_people()
        f.w.units[3].pos.x = 40
        f.w.set_job(3, True, False)
        f.w.record_killer(3, pending)
        assert f.w.held_by_killers()[3] is True
        assert f.ask("open_lane", args={})["ok"]
        f.w.run(25)
        assert f.w.units[3].pos.x == 40
        assert f.w.units[3].job.current_job is not None
        assert "unit 3 at 40,5,10 (confined)" in f.scene["invalid"]
        assert len(f.w.teleported) == f.w.closed == f.w.asked == 0


@test("a verified held killer release supersedes the old saved cell for that citizen")
def _():
    f = Fort()
    f.w.read_people()
    f.w.units[3].pos.x = 40
    f.w.record_killer(3, False)
    f.w.record_killer(None, True)
    assert f.w.site["ai-overseer/killers"].cells["3"].locked is True
    assert f.w.held_by_killers()[3] is None
    assert f.ask("open_lane", args={})["ok"]
    f.w.run(50)
    assert list(f.w.teleported.values()) == [3]
    assert f.w.closed == f.w.asked == f.scene["fetched"] == 1


@test("a reported held ledger without its snapshot leaves the resident pending")
def _():
    f = Fort()
    f.w.read_people()
    f.w.units[3].pos.x = 40
    f.w.set_job(3, True, False)
    f.w.record_killer(3, False)
    f.w.unknown_overlay()
    assert f.ask("open_lane", args={})["ok"]
    f.w.run(25)
    s = f.scene
    assert not s.get("done") and "Confinement could not be read" in s.get("why", ""), s
    assert f.w.units[3].pos.x == 40 and f.w.units[3].job.current_job is not None
    assert len(f.w.teleported) == f.w.closed == f.w.asked == 0


@test("lane leaves occupants in place while persisted confinement cannot be read")
def _():
    f = Fort()
    f.w.read_people()
    f.w.units[3].pos.x = 40
    f.w.set_job(3, True, False)
    f.w.record_vault(3)
    assert f.w.kept_now()[3] is True
    f.w.unread_site = "ai-overseer/were-vault"
    r = f.ask("open_lane", args={})
    assert r["ok"], r
    f.w.run(25)
    s = f.scene
    assert f.w.units[3].pos.x == 40
    assert f.w.units[3].job.current_job is not None
    assert len(f.w.teleported) == f.w.closed == f.w.asked == 0
    assert not s.get("done") and "confinement could not be read" in s.get("why", "").lower(), s
    f.w.unread_site, f.w.corrupt_site = None, "ai-overseer/were-vault"
    f.w.run(25)
    assert not f.scene.get("done") and len(f.w.teleported) == 0
    f.w.corrupt_site = None
    f.w.run(25)
    assert "confined" in f.scene["why"] and len(f.w.teleported) == 0


@test("lane protects the occupant of a recorded locked cell when its zone cannot be read")
def _():
    f = Fort()
    f.w.read_people()
    f.w.units[3].pos.x = 40
    f.w.record_cell(3)
    assert not f.w.kept_now()[3]
    assert f.ask("open_lane", args={})["ok"]
    f.w.run(25)
    assert f.w.units[3].pos.x == 40 and len(f.w.teleported) == 0
    assert "confined" in f.scene["invalid"]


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
    reason = s.get("invalid") or s.get("why", "")
    assert "unit 3 at 60,5,10 (confined)" in reason, s


@test("lane requires a mapped inside location for residents sharing the home walk area")
def _():
    for site in ("outside", "porch", "unread map"):
        f = Fort()
        f.w.read_people()
        f.w.joined_outside = True
        f.w.resident = f.w.unit(101, 60 if site == "outside" else 25)
        gates = f.w.G.GATES
        if site == "porch":
            gates.entrances[1].porch = f.env["load"]("return {[25] = true}")()
        if site == "unread map":
            gates.inside = None
        assert f.ask("open_lane", args={})["ok"]
        f.w.run(50)
        s = f.scene
        assert f.w.closed == f.w.asked == 0, (site, s)
        want = "gate map" if site == "unread map" else "unit 101"
        assert want in s.get("why", ""), (site, s)


@test("lane preserves a citizen and their job until both source tile and area can be read")
def _():
    for unread in ("unread_group", "unread_tile"):
        f = Fort()
        f.w.read_people()
        f.w.units[3].pos.x = 60
        f.w[unread] = 60
        f.w.set_job(3, True, False)
        assert f.ask("open_lane", args={})["ok"]
        f.w.run(25)
        s = f.scene
        assert f.w.units[3].pos.x == 60, (unread, s)
        assert f.w.units[3].job.current_job is not None
        assert not s.get("done") and len(f.w.teleported) == f.w.closed == f.w.asked == 0
        f.w[unread] = None
        f.w.run(50)
        assert f.w.closed == f.w.asked == f.scene["fetched"] == 1


@test("a blocker after a live line or fetch attempt keeps the ordinary setup timeout")
def _():
    for edit in ("line", "fetch"):
        f = Fort()
        f.w.read_people()
        if edit == "line":
            f.w.edit_line()
        else:
            f.w.units[3].pos.x, f.w.units[4].pos.x = 60, 61
            f.w.unread_group = 61
        assert f.ask("open_lane", args={})["ok"]
        f.w.run(25)
        if edit == "line":
            assert f.w.line_writes == 1
        else:
            assert list(f.w.teleported.values()) == [3]
        f.w.resident = f.w.unit(101, 41)
        f.w.run(25)
        s = f.scene
        assert not s.get("done") and "unit 101" in s.get("why", ""), (edit, s)
        assert f.w.closed == f.w.asked == 0
        f.w.run(4 * DAY - 50)
        assert f.scene["done"] and "unit 101" in f.scene["invalid"]


@test("throwing, missing or malformed resident reads stay pending after a line edit")
def _():
    for unread in ("exception", "nil", "empty", "scalar", "bad row", "sparse"):
        f = Fort()
        f.w.read_people()
        f.w.edit_line()
        assert f.ask("open_lane", args={})["ok"]
        f.w.run(25)
        assert f.w.line_writes == 1
        f.w.unread_residents = unread
        f.w.run(25)
        s = f.scene
        assert not s.get("done") and "the resident list could not be read" in s.get("why", ""), (unread, s)
        f.w.run(4 * DAY - 51)
        assert not f.scene.get("done")
        assert len(f.w.teleported) == f.w.closed == f.w.asked == 0 and f.w.line_writes == 1
        f.w.run(1)
        assert f.scene["done"] and "the resident list could not be read" in f.scene["invalid"]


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
