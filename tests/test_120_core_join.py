from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import json

from defence_world import back  # noqa: E402
from inner_world import FAR, HOME, SITE, Inner  # noqa: E402
from planner_gates import _link_wanted  # noqa: E402

KEY = "ai-overseer/inner-core"
GATE = 77
ROOM = {(x, y, 100) for x in range(31, 46) for y in range(43, 58)}
WORK_ROOM = {(x, y, 100) for x in range(59, 66) for y in range(45, 56)}

GLUE = r"""
local W, core, h = ...
local game, plan = core.GAME, W.mods['ai-core-plan']
local function note(name, value)
    local rows = h.log[name] or {}
    h.log[name] = rows
    rows[#rows + 1] = value
end

local gates, flood, judge_alarm = game.gates, game.flood, plan.alarm
game.gates = function()
    local rows, why = gates()
    for _, row in ipairs(rows or {}) do
        if row.id == h.gate then row.levers = {h.gate_lever} end
    end
    return rows, why
end
game.flood = function(...)
    local side, why = flood(...)
    note('flood', side and side.n or false)
    return side, why
end
plan.alarm = function(facts)
    note('alarm_folk', facts.folk)
    return judge_alarm(facts)
end

game.count = function(side)
    note('count', side.n)
    h.side = side
    local counts = W.IG.GAME.count(side)
    counts.wells = h.wells or counts.wells
    return counts
end
game.folk = function()
    local rows = {}
    for i, u in ipairs(W.folk) do
        local p = u.pos
        rows[i] = {id = i, name = 'Dwarf ' .. i, x = p.x, y = p.y, z = p.z, stays = u.stays}
    end
    note('folk', #rows)
    return rows
end
local water_safe = game.water_safe
game.water_safe = function()
    note('water_safe', true)
    if h.read_water_safe then return water_safe() end
    return true
end
game.near = function(side)
    local p = {x = 31, y = 43, z = 100}
    note('near', p)
    if side.has(p.x, p.y, p.z) then return p end
end
game.court = function()
    note('court', true)
    return {}
end

local function key(x, y, z) return x .. ',' .. y .. ',' .. z end
game.free = function(x, y, z, court)
    note('free', {x = x, y = y, z = z})
    for _, b in ipairs(court or {}) do
        if z == b.z and x >= b.x1 and x <= b.x2 and y >= b.y1 and y <= b.y2 then return false end
    end
    local t = W.raw(x, y, z)
    return t ~= nil and t.shape == 'FLOOR' and not W.at(x, y, z) and not h.covered[key(x, y, z)]
end
game.pile = function(name)
    note('pile', name)
    return h.piles[name]
end
game.place = function(p)
    note('place', p)
    h.piles[p.name] = p
    for y = p.y, p.y + p.h - 1 do
        for x = p.x, p.x + p.w - 1 do h.covered[key(x, y, p.z)] = true end
    end
    return true
end
game.stock = function(b, kind)
    note('stock', {name = b.name, kind = kind})
    return h.stock[kind] or 0
end
game.fill = function(_, rows)
    note('fill', rows)
    return {made = #rows}
end
game.alarm = function()
    note('alarm', h.alarm_up)
    return h.alarm_up
end

game.place_lever = function(entrance, dry, starts)
    note('place_lever', {entrance = entrance, dry = dry, starts = starts})
    if not dry then h.lever = {id = 79, built = false, linked = false, linking = false} end
    return {ok = true, at = h.lever_at}
end
game.lever_at = function(at, target)
    note('lever_at', {at = at, target = target})
    local p = h.lever_at
    if target == h.gate and at.x == p.x and at.y == p.y and at.z == p.z then return h.lever end
end
game.link = function(lever, target, dry)
    note('link', {lever = lever, target = target, dry = dry})
    if not dry then h.lever.linking = true end
    return {ok = true}
end
"""

GATE_JOBS = r"""
local W, gate, entrance = ...
local G, df, dfh = W.G, W.df, W.dfh
local state = {calls = {}, danger = false, outside = 0}
local function build(id)
    W.bld[id] = {id = id, jobs = {}}
    return W.bld[id]
end
local bridge = build(gate)
bridge.gate_flags = {raised = false, raising = false, lowering = false}
state.bridge = bridge
build(78).name = 'AI gate lever'
build(79).name = 'AI gate core lever'
local function toggle()
    bridge.gate_flags.raised = not bridge.gate_flags.raised
    W.gate = bridge.gate_flags.raised and 'shut' or 'open'
    W.changed()
end
df.job_type = {PullLever = 9}
df.global.cur_year, df.global.cur_year_tick = 1, 5000
dfh.units.getCitizens = function() return {} end
dfh.persistent.getSiteData, dfh.persistent.saveSiteData = W.U.site_get, W.U.site_put
dfh.job = {removeJob = function(job)
    if state.refuse_cancel then return false end
    for id = 78, 79 do
        for i, candidate in ipairs(W.bld[id].jobs) do
            if candidate == job then
                table.remove(W.bld[id].jobs, i)
                if state.finish_on_cancel then toggle() end
                return true
            end
        end
    end
    return false
end}
dfh.run_command_silent = function(command, _, _, id, instant)
    if command == 'lever' then
        local lid = tonumber(id)
        table.insert(state.calls, lid)
        if instant == '--instant' then toggle()
        else table.insert(W.bld[lid].jobs, {job_type = df.job_type.PullLever}) end
    end
    return '', 0
end
G.visible_dangers = function()
    return state.danger and {{pos = {x = 15, y = 50, z = 100}, smash = state.smash}} or {}
end
G.citizens_outside = function() return state.outside end
G.bridge_occupied = function() return false end
G.lure_holds = function() return {} end
G.seal_holds = function() return {ids = {}, levers = {}} end
G.note_split_after_open = function() end
G.GATES.scanned, G.GATES.armed, G.GATES.peak = true, true, 0
G.GATES.brain_tick = G.now_tick_abs()
G.GATES.entrances = {[entrance.id] = entrance}
G.GATES.closed = {}

state.pending = function()
    local ids = {}
    for id = 78, 79 do
        if #W.bld[id].jobs > 0 then ids[#ids + 1] = id end
    end
    return ids
end
state.pull = function(id)
    local jobs = W.bld[id].jobs
    assert(#jobs == 1)
    table.remove(jobs, 1)
    toggle()
end
return state
"""


class CoreFort(Inner):
    def __init__(self, bridge=True, enabled=True):
        super().__init__(on=bridge)
        if bridge:
            bridge_id = self.ready()
            assert self.do("state", bridge_id) == "ready"

        self.W.far = self.lt({"beds": 2, "food": 12, "drink": 13})
        west = min(self.W.G.GATES.entrances.values(), key=lambda entrance: entrance.x)
        self.entrance = west.id
        west.sealed = True
        west.equipment = self.lt([{"id": GATE, "kind": "bridge", "x": 20, "y": 50, "z": 100}])
        self.W.mods["ai-builder"] = self.lt({"OFFSET": 0})

        self.h = self.lt({
            "log": {}, "gate": GATE, "piles": {}, "stock": {}, "covered": {},
            "alarm_up": False, "lever_at": {"x": 32, "y": 44, "z": 100},
        })
        self.move_gate_lever(*HOME)
        self.sources = {
            name: (ROOT / "lua" / f"{name}.lua").read_text(encoding="utf-8")
            for name in ("ai-core-plan", "ai-core")
        }
        self.load_core()
        if enabled:
            result = self.call("set_switches", {"on": True, "alarm": True}, False)
            assert result["ok"], result

    def load_core(self):
        self.W.load("ai-core-plan", self.sources["ai-core-plan"])
        self.core = self.W.load("ai-core", self.sources["ai-core"])
        self.lua.execute(GLUE, self.W, self.core, self.h)

    def move_gate_lever(self, x, y, z):
        self.h.gate_lever = self.lt({"id": 78, "x": x, "y": y, "z": z})

    def call(self, name, *args):
        return back(self.core[name](*(self.lt(arg) for arg in args)))

    def feature(self):
        return self.W.load(
            "ai-feat-inner_core", (ROOT / "lua" / "ai-feat-inner_core.lua").read_text(encoding="utf-8")
        ).FEATURE

    def feature_act(self, name, **action):
        return back(self.feature().actions[name](self.lt(action)))

    def core_record(self):
        return back(self.W.site[KEY])

    def calls(self, name):
        return back(self.h.log[name]) or []

    def survey(self):
        for _ in range(10):
            result = self.call("look", False)
            assert result["ok"], result
            if result.get("stage") == "done":
                return self.call("report")["look"]
            assert result.get("searching"), result
        raise AssertionError(f"core look did not finish: {result}")


@test("A ready inner bridge keeps the room in the core and the work room out")
def _():
    w = CoreFort()
    look = w.survey()
    core, alarm = look["core"], look["alarm"]
    assert (core["inner"], core["gates"]) == (1, 1), core
    assert (core["beds"], core["food"], core["drink"]) == (9, 90, 90), core
    assert all(w.h.side.has(*p) for p in ROOM)
    assert not any(w.h.side.has(*p) for p in WORK_ROOM)
    assert alarm["ok"] and alarm["n_in"] == len(w.W.folk) and alarm["n_out"] == 0, alarm


@test("A dwarf can reach the inner bridge from the work room unless he must stay")
def _():
    w = CoreFort()
    w.W.move(1, *FAR)
    alarm = w.survey()["alarm"]
    dwarf = w.calls("alarm_folk")[-1][0]
    assert dwarf["id"] == 1 and dwarf["inside"] is False, dwarf
    assert (dwarf["steps"], dwarf["last"]) == (FAR[0] - SITE["x"], "inner"), dwarf
    assert alarm["ok"] and alarm["n_out"] == 1 and not alarm["left"], alarm

    w.W.folk[1].stays = "patient"
    alarm = w.survey()["alarm"]
    left, = alarm["left"]
    assert not alarm["ok"] and alarm["n_left"] == 1, alarm
    assert (left["id"], left["steps"], left["why"]) == (1, 14, "cannot walk"), left


@test("An isolated dwarf has no way to a bridge")
def _():
    w = CoreFort()
    w.W.set(70, 70, 70, 70, 100, "FLOOR")
    w.W.move(1, 70, 70, 100)
    alarm = w.survey()["alarm"]
    left, = alarm["left"]
    assert not alarm["ok"] and alarm["n_left"] == 1, alarm
    assert (left["id"], left["why"], left.get("steps")) == (1, "no way", None), left


@test("The alarm needs no route search when all citizens are inside")
def _():
    w = CoreFort()
    w.lua.execute("""local g, h = ...; local steps = g.steps
        g.steps = function(...) h.step_calls = (h.step_calls or 0) + 1; return steps(...) end""", w.core.GAME, w.h)
    alarm = w.survey()["alarm"]
    assert alarm["ok"] and alarm["n_in"] == len(w.W.folk), alarm
    assert not w.h.step_calls, w.h.step_calls


@test("The shorter alarm search keeps the same first bridge and distance for each outside citizen")
def _():
    w = CoreFort()
    old, short, old_visits, short_visits = w.lua.execute("""
        local W, game = ...
        local G, visits = W.G, 0
        local moves = G.moves
        G.moves = function(...) visits = visits + 1; return moves(...) end
        local starts = {{x = 42, y = 50, z = 100}, {x = 46, y = 50, z = 100}}
        local first, second = G.key(44, 50, 100), G.key(46, 51, 100)
        local old = assert(game.steps(starts, 80, {}))
        local old_visits = visits
        visits = 0
        local short = assert(game.steps(starts, 80, {}, {[first] = true, [second] = true}))
        local short_visits = visits
        G.moves = moves
        return {old[first], old[second]}, {short[first], short[second]}, old_visits, short_visits
        """, w.W, w.core.GAME)
    assert len(old) == len(short) == 2
    assert back(short) == back(old)
    assert short_visits < old_visits // 2, (old_visits, short_visits)


@test("Without an inner bridge the core is the whole fort inside")
def _():
    w = CoreFort(bridge=False)
    w.W.move(1, *FAR)
    look = w.survey()
    core = look["core"]
    assert core["inner"] == 0, core
    assert core["tiles"] == w.calls("flood")[0], core
    assert (core["beds"], core["food"], core["drink"]) == (11, 102, 103), core
    assert all(w.h.side.has(*p) for p in ROOM | WORK_ROOM)
    assert not w.h.side.has(19, 50, 100)
    assert look["alarm"]["n_in"] == len(w.W.folk), look["alarm"]


@test("The alarm names a gate bridge whose own lever is outside the core")
def _():
    w = CoreFort()
    w.move_gate_lever(*FAR)
    alarm = w.survey()["alarm"]
    bad, = alarm["bad"]
    assert not alarm["ok"] and alarm["n_bad"] == 1, alarm
    assert (bad["what"], bad["id"]) == ("gate", GATE), bad

    w.move_gate_lever(*HOME)
    alarm = w.survey()["alarm"]
    assert alarm["ok"] and alarm["n_bad"] == 0 and not alarm["bad"], alarm


@test("Look keeps its floods between stages and starts over after done in the same tick")
def _():
    w = CoreFort()
    tick = w.W.tick
    assert w.call("look", False).get("stage") == "all"
    assert len(w.calls("flood")) == 1
    assert w.call("report")["looking"] is True

    w.survey()
    first = len(w.calls("flood"))
    assert 1 <= first <= 3, w.calls("flood")
    assert w.call("report")["looking"] is False
    assert w.W.tick == tick

    assert w.call("look", False).get("stage") == "all"
    assert len(w.calls("flood")) == first + 1
    w.survey()
    assert 1 <= len(w.calls("flood")) - first <= 3, w.calls("flood")
    assert w.W.tick == tick


@test("A dry look leaves the record and report as they were")
def _():
    w = CoreFort()
    w.survey()
    record, report = w.core_record(), w.call("report")
    floods = w.calls("flood")
    w.W.tick += 1
    w.W.home.food += 10

    result = w.call("look", True)
    assert result["ok"] and result.get("dry_run"), result
    assert w.core_record() == record
    assert {**w.call("report"), "now": 0} == {**report, "now": 0}
    assert w.calls("flood") == floods


@test("The store leaves the old dormitory free while its new use is underway")
def _():
    w = CoreFort()
    w.survey()
    want = {"drink": 30, "meals": 20}
    preview = w.call("store", want, True)
    assert preview["ok"] and preview["placed"] == "drink", preview
    x, y, z = preview["x"], preview["y"], preview["z"]
    room = {"x1": x, "y1": y, "x2": x + 2, "y2": y + 2, "z": z}
    w.W.site["ai-overseer/dormuse"] = w.lt({"now": room})
    result = w.call("store", want, False)
    assert result["ok"] and result["placed"] == "drink", result
    p, = w.calls("place")
    tiles = {(i, j, p["z"]) for i in range(p["x"], p["x"] + p["w"]) for j in range(p["y"], p["y"] + p["h"])}
    assert tiles.isdisjoint({(i, j, z) for i in range(x, x + 3) for j in range(y, y + 3)}), p


@test("Core seats pair built chairs and tables once each on the same side and level")
def _():
    w = CoreFort()
    w.survey()
    seats = w.lua.execute("""
        local src, inner, side = ...
        local function piece(x, y, stage, z)
            return {x1 = x, x2 = x, y1 = y, y2 = y, z = z or 100,
                getBuildStage = function() return stage or 1 end, getMaxBuildStage = function() return 1 end}
        end
        local other = {
            WELL = {}, FARM_PLOT = {}, ANY_ZONE = {},
            TABLE = {
                piece(34, 44), piece(36, 44), piece(40, 44),
                piece(34, 48), piece(36, 48), piece(40, 48, 0),
                piece(34, 52), piece(38, 52), piece(45, 52), piece(44, 56), piece(40, 55, 1, 101),
            },
            CHAIR = {
                piece(35, 44), piece(33, 44), piece(40, 43), piece(40, 45),
                piece(35, 48), piece(41, 48),
                piece(34, 53, 0), piece(39, 53), piece(44, 52), piece(45, 56), piece(41, 55), piece(32, 56),
            },
        }
        local env = setmetatable({GAME = {}, df = {global = {world = {buildings = {other = other}}}},
            reqscript = function(name) assert(name == 'ai-inner-game'); return inner end}, {__index = _G})
        assert(load(src, '@ai-core.lua', 't', env))()
        local has = side.has
        side.has = function(x, y, z) return x < 45 and (z == 101 or has(x, y, z)) end
        return env.GAME.count(side).seats
    """, w.sources["ai-core"], w.W.IG, w.h.side)
    assert seats == 4, seats      # (two pairs at the first two tables, then one each for the two shared groups)


@test("The store's pile may lie turned along a wall that runs the other way")
def _():
    w = CoreFort()
    w.survey()
    core = w.lua.eval("""function(M) local P = M['ai-core-plan']; local real = P.spots
        P.spots = function(t, ok, a, b, n) local r = real(t, ok, b, a, n); return r end end""")
    core(w.W.mods)
    assert w.call("store", {"drink": 60, "meals": 30})["ok"]


@test("Look requires a switch and can survey the core with the alarm off")
def _():
    w = CoreFort(enabled=False)
    result = w.call("look", False)
    assert result["ok"] is False and result["rejected"] and result["error"] == "switched off", result
    assert not w.calls("flood")

    result = w.call("set_switches", {"on": True, "alarm": False}, False)
    assert result["ok"], result
    look = w.survey()
    assert look["core"]["inner"] == 1 and look["core"]["tiles"] > 0, look
    assert look.get("alarm") is None and not w.calls("alarm_folk"), look


@test("Store needs a look, places drink before meals, and fills only below the targets")
def _():
    w = CoreFort()
    want = {"drink": 30, "meals": 20}
    result = w.call("store", want, False)
    assert result["ok"] is False and result["needs_look"], result
    assert not w.calls("place") and not w.calls("fill")

    w.survey()
    for kind in ("drink", "meals"):
        result = w.call("store", want, False)
        assert result["ok"] and result["placed"] == kind, result
    piles = w.calls("place")
    assert [p["n"] for p in piles] == ["drink", "meals"], piles
    occupied = set()
    for p in piles:
        tiles = {(x, y, p["z"]) for x in range(p["x"], p["x"] + p["w"]) for y in range(p["y"], p["y"] + p["h"])}
        assert tiles and all(w.h.side.has(*at) for at in tiles), p
        assert tiles.isdisjoint(WORK_ROOM | occupied), p
        occupied.update(tiles)
    assert not w.calls("fill")

    result = w.call("store", want, False)
    assert result["ok"] and result["ordered"] == 2, result
    rows, = w.calls("fill")
    assert [(r["b"]["n"], r["kind"], r["want"]) for r in rows] == [
        ("drink", "DRINK", want["drink"]), ("meals", "FOOD", want["meals"]),
    ], rows

    w.h.stock.DRINK, w.h.stock.FOOD = want["drink"], want["meals"] + 1
    result = w.call("store", want, False)
    assert result["nothing_to_do"], result

    w.h.stock.DRINK = 0
    w.h.alarm_up = True
    result = w.call("store", want, False)
    assert result["ok"] is False and result["rejected"] and result["error"] == "the alarm is up", result
    assert w.calls("place") == piles and w.calls("fill") == [rows]


@test("Only a bad gate gets a new lever and its link is ordered once")
def _():
    w = CoreFort()
    w.survey()
    result = w.call("lever", GATE, False)
    assert result["ok"] is False and result["rejected"], result
    assert not w.calls("place_lever") and not w.calls("link")

    w.move_gate_lever(*FAR)
    w.survey()
    result = w.call("lever", GATE, False)
    assert result["ok"] and result["at"] == back(w.h.lever_at), result
    placements = w.calls("place_lever")
    assert [(r["entrance"], r["dry"]) for r in placements] == [(w.entrance, True), (w.entrance, False)]
    for row in placements:
        assert row["starts"] and all(w.h.side.has(p["x"], p["y"], p["z"]) for p in row["starts"]), row

    result = w.call("lever", GATE, False)
    assert result["waiting"] and result["error"] == "its lever is being built", result
    assert not w.calls("link")

    w.W.site[KEY] = w.lt(json.loads(json.dumps(w.core_record())))
    w.load_core()
    assert w.call("lever", GATE, False)["needs_look"]
    w.survey()
    for _ in range(3):
        assert w.call("lever", GATE, False)["waiting"]
    assert w.calls("place_lever") == placements and not w.calls("link")

    w.h.lever.built = True
    result = w.call("lever", GATE, False)
    assert result["ok"] and result["linked"] and result["lever"] == w.h.lever.id, result
    result = w.call("lever", GATE, False)
    assert result["waiting"] and result["error"] == "its lever is being linked", result

    w.h.lever.linking, w.h.lever.linked = False, True
    result = w.call("lever", GATE, False)
    assert result["rejected"] and result["error"] == "its inside lever already works it", result
    assert w.calls("link") == [{"lever": w.h.lever.id, "target": GATE, "dry": False}]
    assert w.calls("place_lever") == placements


@test("Turning off the core rejects queued fills for its existing piles across reload")
def _():
    w = CoreFort()
    w.survey()
    want = {"op": "store", "drink": 30, "meals": 20}
    for kind in ("drink", "meals"):
        assert w.feature_act("inner_core", **want)["placed"] == kind
    assert w.feature_act("inner_core", **want, dry_run=True)["ok"]

    for alarm in (True, False):
        assert w.feature_act("inner_core_switch", switches={"on": False, "alarm": alarm})["ok"]
        record = w.core_record()
        for reload in (False, True):
            if reload:
                w.W.site[KEY] = w.lt(json.loads(json.dumps(record)))
                w.load_core()
            results = [w.feature_act("inner_core", **want, dry_run=dry_run) for dry_run in (True, False)]
            assert all(not row["ok"] and row.get("rejected") for row in results), (results, w.calls("fill"))
            assert not w.calls("fill") and len(w.calls("place")) == 2
            assert w.core_record() == record


@test("Turning off only the alarm rejects a queued link for its built lever")
def _():
    w = CoreFort()
    w.move_gate_lever(*FAR)
    w.survey()
    assert w.feature_act("inner_core", op="lever", id=GATE)["ok"]
    w.h.lever.built = True
    assert w.feature_act("inner_core", op="lever", id=GATE, dry_run=True)["ok"]

    assert w.feature_act("inner_core_switch", switches={"alarm": False})["ok"]
    record = w.core_record()
    results = [w.feature_act("inner_core", op="lever", id=GATE, dry_run=dry_run) for dry_run in (True, False)]
    assert all(not row["ok"] and row.get("rejected") for row in results), (results, w.calls("link"))
    assert not [row for row in w.calls("link") if not row["dry"]]
    assert not w.h.lever.linking and w.core_record() == record
    assert w.feature_act("inner_core", op="store", drink=30, meals=20)["placed"] == "drink"


@test("The core report survives a JSON reload and refuses a newer record")
def _():
    w = CoreFort()
    w.move_gate_lever(*FAR)
    w.survey()
    assert w.call("lever", GATE, False)["ok"]
    before = w.call("report")
    record = json.loads(json.dumps(w.core_record()))
    w.W.site[KEY] = w.lt(record)
    w.load_core()
    assert w.call("report") == before

    record["v"] = 2
    w.W.site[KEY] = w.lt(record)
    for name, args in (("report", ()), ("look", (False,))):
        result = w.call(name, *args)
        assert result["ok"] is False and result["rejected"] and result["error"] == "a newer record", result
    assert w.core_record() == record


@test("A real alarm survey reaches the seasonal note and reports a new unsafe lever immediately")
def _():
    from types import SimpleNamespace
    import planner_inner_core as planner
    from planner_core_base import TICKS_PER_DAY

    w = CoreFort()
    memory = SimpleNamespace(ext={})

    def report():
        feature = w.feature()
        args = w.lt({"op": "look"})
        for _ in range(10):
            reply = back(feature.actions.inner_core(args))
            assert reply["ok"], reply
            if reply.get("stage") == "done":
                return {"inner_core": back(feature.sections.inner_core())}
            assert reply.get("searching"), reply
        raise AssertionError("the core look did not finish")

    state = report()
    line = f"alarm test: all {len(w.W.folk)} get in, every lever can be reached from the inside"
    assert planner.note(state, memory, planner.CONFIG)[0] == line
    assert not planner.note(state, memory, planner.CONFIG)
    assert planner.journal(state, memory)[-1] == {"kind": "defence", "text": "alarm test: 0 left, 0 bad"}

    w.W.tick += 84 * TICKS_PER_DAY - 1
    assert not planner.note(report(), memory, planner.CONFIG)
    w.W.site[KEY] = w.lt(json.loads(json.dumps(w.core_record())))
    w.load_core()
    memory.ext = json.loads(json.dumps(memory.ext))
    w.W.tick += 1
    assert planner.note(report(), memory, planner.CONFIG)[0] == line

    w.move_gate_lever(*FAR)
    w.W.tick += 1
    state = report()
    assert planner.note(state, memory, planner.CONFIG)[0] == (
        "alarm test: the lever of 1 gate can't be reached from the inside"
    )
    assert planner.journal(state, memory)[-1] == {"kind": "defence", "text": "alarm test: 0 left, 1 bad"}
    assert not planner.note(state, memory, planner.CONFIG)


@test("The journal distinguishes an unjudged well from safe or unsafe water after a core survey")
def _():
    from types import SimpleNamespace
    import planner_inner_core as planner

    w = CoreFort()
    w.h.wells, w.h.read_water_safe = 1, True
    w.lua.execute("""local W, h = ...
        W.mods['ai-water-safe-works'] = {report = function() return h.water end}
        """, w.W, w.h)
    for report, water in (
        ({"on": True, "works": {"cistern": {"standing": False, "ok": False}}}, "unknown"),
        ({"on": True, "works": {"cistern": {"standing": True, "ok": True}}}, True),
        ({"on": True, "works": {"cistern": {"standing": True, "ok": False}}}, False),
    ):
        w.h.water = w.lt(report)
        looked = w.survey()
        w.W.site[KEY] = w.lt(json.loads(json.dumps(w.core_record())))
        w.load_core()
        section = back(w.feature().sections.inner_core())
        assert section["look"] == looked
        assert looked["core"]["has"]["water"] == water
        assert looked["core"]["flood"] is (water is False)
        assert ("water" in looked["core"]["unknown"]) is (water == "unknown")
        summary = planner.journal({"inner_core": section}, SimpleNamespace(ext={}))[0]["text"]
        assert ("water not judged" in summary) is (water == "unknown"), summary
        assert ("the well there could flood it" in summary) is (water is False), summary


@test("The preferred core lever still counts as away from the gate for the planner")
def _():
    w = CoreFort()
    w.move_gate_lever(*FAR)
    w.survey()
    g = w.W.G
    entrance = g.GATES.entrances[w.entrance]
    gate = entrance.equipment[1]
    entrance.z = w.h.lever_at.z + 4
    old = {**back(w.h.gate_lever), "targets": [GATE]}
    inside = {**back(w.h.lever_at), "id": 79, "targets": [GATE]}
    assert w.feature_act("inner_core", op="lever", id=GATE)["ok"]
    w.h.lever.built = True
    assert w.feature_act("inner_core", op="lever", id=GATE)["linked"]
    gate.levers = w.lt([old, inside])
    inside_map = w.lt({g.key(p["x"], p["y"], p["z"]): True for p in (old, inside)})
    g.pick_levers(g.GATES.entrances, inside_map)
    assert gate.lever_id == 79
    row = {"kind": "bridge", "id": GATE, "lever_away": gate.lever_away}
    assert _link_wanted(None, {"equipment": [row]}) == [], row


@test("A gate can close on its old lever and reopen on the installed core lever without conflicting pulls")
def _():
    w = CoreFort()
    w.move_gate_lever(*FAR)
    w.survey()
    old = {**back(w.h.gate_lever), "targets": [GATE]}
    inside = {**back(w.h.lever_at), "id": 79, "targets": [GATE]}
    assert w.feature_act("inner_core", op="lever", id=GATE)["ok"]
    w.h.lever.built = True

    g = w.W.G
    entrance = g.GATES.entrances[w.entrance]
    gate = entrance.equipment[1]
    gate.levers = w.lt([old])
    state = w.lua.execute(GATE_JOBS, w.W, GATE, entrance)
    inside_map = w.lt({g.key(p["x"], p["y"], p["z"]): True for p in (old, inside)})
    g.pick_levers(g.GATES.entrances, inside_map)
    assert gate.lever_id == 78
    state.danger = True
    g.check()
    assert back(state.pending()) == [78]

    assert w.feature_act("inner_core", op="lever", id=GATE)["linked"]
    w.h.lever.linking, w.h.lever.linked = False, True
    gate.levers = w.lt([old, inside])
    g.pick_levers(g.GATES.entrances, inside_map)
    assert gate.lever_id == 79
    for _ in range(3):
        g.check()
        assert back(state.pending()) == [78], back(state.pending())

    state.pull(78)
    assert w.W.gate == "shut"
    g.GATES_SAVE.restored = True
    g.gates_persist()
    saved = back(w.W.site["ai-overseer/gates"])
    assert saved["armed"] and saved["gates"][0]["id"] == GATE, saved
    w.W.site[KEY] = w.lt(json.loads(json.dumps(w.core_record())))
    w.W.site["ai-overseer/gates"] = w.lt(json.loads(json.dumps(saved)))
    w.load_core()
    g.GATES_SAVE = w.lt({})
    g.GATES = w.lt({"scanned": True, "entrances": {w.entrance: entrance}, "closed": {}})
    assert g.gates_restore(True)
    assert g.GATES.closed[w.entrance] is True
    state.danger = False
    for _ in range(g.REOPEN_CHECKS + 2):
        g.check()
    assert back(state.pending()) == [79]
    state.pull(79)
    for _ in range(g.REOPEN_CHECKS + 2):
        g.check()
    assert w.W.gate == "open" and not g.GATES.closed[w.entrance]
    assert back(state.calls) == [78, 79] and not back(state.pending())

    assert w.feature_act("inner_core_switch", switches={"alarm": False})["ok"]
    g.pick_levers(g.GATES.entrances, inside_map)
    assert gate.lever_id == 78
    state.danger = True
    g.check()
    assert back(state.pending()) == [78]
    assert w.feature_act("inner_core_switch", switches={"alarm": True})["ok"]
    g.pick_levers(g.GATES.entrances, inside_map)
    assert gate.lever_id == 79

    state.danger = False
    for _ in range(g.REOPEN_CHECKS + 2):
        g.check()
    assert w.W.gate == "open" and not g.GATES.closed[w.entrance]
    assert back(state.calls) == [78, 79, 78] and not back(state.pending())


def two_lever_move(raised):
    w = CoreFort()
    g = w.W.G
    entrance = g.GATES.entrances[w.entrance]
    gate = entrance.equipment[1]
    gate.lever_id = 79
    gate.levers = w.lt([
        {"id": 78, "name": "AI gate lever", "targets": [GATE]},
        {"id": 79, "name": "AI gate core lever", "targets": [GATE]},
    ])
    w.W.links[GATE] = w.lt([78, 79])
    state = w.lua.execute(GATE_JOBS, w.W, GATE, entrance)
    state.bridge.gate_flags.raised = raised
    w.W.gate = "shut" if raised else "open"
    w.W.bld[78].jobs = w.lt([{"job_type": w.W.df.job_type.PullLever}])
    g.GATES.closed[w.entrance] = True
    return w, g, entrance, gate, state


@test("Way out waits for an alternate opening job and can safely replace it with an instant pull")
def _():
    w, g, _, _, state = two_lever_move(raised=True)
    way = w.W.load("ai-way-out", (ROOT / "lua" / "ai-way-out.lua").read_text(encoding="utf-8"))
    r = back(way.open_way(w.entrance))
    assert r["waiting"] and r["opened"] == 0 and back(state.pending()) == [78], r

    state.refuse_cancel = True
    r = back(way.open_way(w.entrance, w.lt({"instant": True})))
    assert r["waiting"] and r["opened"] == 0 and back(state.pending()) == [78], r
    assert w.W.gate == "shut" and not back(state.calls)
    state.refuse_cancel = False
    state.bridge.gate_flags.raising = True
    r = back(way.open_way(w.entrance, w.lt({"instant": True})))
    assert r["waiting"] and r["opened"] == 0 and back(state.pending()) == [78], r
    state.bridge.gate_flags.raising = False
    r = back(way.open_way(w.entrance, w.lt({"instant": True})))
    assert r["opened"] == 1 and w.W.gate == "open", r
    assert back(state.calls) == [79] and not back(state.pending())


@test("Way out keeps a shared lever's pending job and waits for its bridge")
def _():
    w, _, _, gate, state = two_lever_move(raised=True)
    gate.levers[1].targets = w.lt([GATE, 88])
    w.W.links[88] = w.lt([78])
    way = w.W.load("ai-way-out", (ROOT / "lua" / "ai-way-out.lua").read_text(encoding="utf-8"))
    for instant in (False, True):
        r = back(way.open_way(w.entrance, w.lt({"instant": instant})))
        assert r["waiting"] and r["opened"] == 0, r
        assert back(state.pending()) == [78] and not back(state.calls)


@test("The watcher opens at once for citizens outside when its old lever still has the job")
def _():
    w, g, entrance, _, state = two_lever_move(raised=True)
    state.outside = 1
    state.refuse_cancel = True
    assert g.set_entrance(entrance, False) == 0
    assert w.W.gate == "shut" and back(state.pending()) == [78] and not back(state.calls)
    state.refuse_cancel = False
    assert g.set_entrance(entrance, False) == 1
    assert w.W.gate == "open" and back(state.calls) == [79] and not back(state.pending())


@test("An urgent open turns a shared lever for both bridges, and keeps it queued while another lever has a pull")
def _():
    for preferred_queued in (False, True):
        w, g, entrance, gate, state = two_lever_move(raised=True)
        sibling = 88
        gate.levers[1].targets = w.lt([GATE, sibling])
        entrance.equipment[2] = w.lt({"id": sibling, "kind": "bridge", "lever_id": 78})
        entrance.equipment[2].levers = w.lt([back(gate.levers[1])])
        w.W.bld[sibling] = w.lt({"id": sibling, "jobs": {}, "gate_flags": {"raised": True}})
        w.W.links[sibling] = w.lt([78])
        if preferred_queued:
            w.W.bld[79].jobs = w.lt([{"job_type": w.W.df.job_type.PullLever}])
        state.outside = 1
        moved = g.set_entrance(entrance, False)
        if preferred_queued:
            # the sibling's lever would leave the pull at the other lever, which turns the bridge back
            assert moved == 0 and not back(state.calls) and back(state.pending()) == [78, 79]
            assert state.bridge.gate_flags.raised and w.W.bld[sibling].gate_flags.raised
        else:
            # the lever both bridges share opens them together: one pull at once, none left waiting
            assert moved == 1 and back(state.calls) == [78] and not back(state.pending())
            assert g.set_entrance(entrance, False) == 0 and back(state.calls) == [78]


@test("The watcher leaves the bridge open if the old pull took effect during cancellation")
def _():
    w, g, entrance, _, state = two_lever_move(raised=True)
    state.outside = 1
    state.finish_on_cancel = True
    assert g.set_entrance(entrance, False) == 0
    assert w.W.gate == "open" and not back(state.pending()) and not back(state.calls)


@test("The watcher upgrades a queued close when a building destroyer comes near")
def _():
    w, g, _, _, state = two_lever_move(raised=False)
    state.danger, state.smash = True, True
    g.check()
    assert w.W.gate == "shut" and back(state.calls) == [79] and not back(state.pending())


@test("Urgent opening pulls the shared lever once")
def _():
    # Fails without the mend that lets both raised bridges share one instant pull.
    w, g, entrance, gate, state = two_lever_move(raised=True)
    sibling = 88
    gate.levers = w.lt([{"id": 79, "name": "AI gate core lever", "targets": [GATE, sibling]}])
    entrance.equipment[2] = w.lt({"id": sibling, "kind": "bridge", "lever_id": 79})
    entrance.equipment[2].levers = gate.levers
    w.W.bld[sibling] = w.lt({"id": sibling, "jobs": {}, "gate_flags": {"raised": True}})
    w.W.links[GATE] = w.W.links[sibling] = w.lt([79])
    w.W.bld[78].jobs = w.lt({})
    w.W.bld[79].jobs = w.lt([{"job_type": w.W.df.job_type.PullLever}])
    state.outside = 1

    assert g.set_entrance(entrance, False) == 1
    assert w.W.gate == "open" and back(state.calls) == [79] and not back(state.pending())
    assert g.set_entrance(entrance, False) == 0
    assert back(state.calls) == [79] and not back(state.pending())


@test("An open sibling keeps the shared pull queued")
def _():
    # Fails without the shared-lever mend once both bridges can open together.
    w, g, entrance, gate, state = two_lever_move(raised=True)
    sibling = 88
    gate.levers = w.lt([{"id": 79, "name": "AI gate core lever", "targets": [GATE, sibling]}])
    entrance.equipment[2] = w.lt({"id": sibling, "kind": "bridge", "lever_id": 79})
    entrance.equipment[2].levers = gate.levers
    w.W.bld[sibling] = w.lt({"id": sibling, "jobs": {}, "gate_flags": {"raised": False}})
    w.W.links[GATE] = w.W.links[sibling] = w.lt([79])
    w.W.bld[78].jobs = w.lt({})
    w.W.bld[79].jobs = w.lt([{"job_type": w.W.df.job_type.PullLever}])
    job = w.W.bld[79].jobs[1]
    state.outside = 1

    for _ in range(2):
        assert g.pull_bridge_instant(entrance, gate, state.bridge, False) is False
        assert not back(state.calls) and back(state.pending()) == [79]
        assert len(w.W.bld[79].jobs) == 1
        assert w.lua.eval("rawequal")(job, w.W.bld[79].jobs[1])
        assert state.bridge.gate_flags.raised and not w.W.bld[sibling].gate_flags.raised

    w.W.bld[sibling].gate_flags.raised = True
    assert g.pull_bridge_instant(entrance, gate, state.bridge, False) is True
    assert back(state.calls) == [79] and not back(state.pending())


@test("A refused instant pull requeues the move")
def _():
    # Fails without the mend that requeues the move after the instant pull is refused.
    w, g, entrance, gate, state = two_lever_move(raised=True)
    w.lua.execute("""
        local g, state = ...
        g.pull_instant = function(id)
            state.instant_lever = id
            state.pending_at_instant = state.pending()
            return false
        end
    """, g, state)

    assert g.pull_bridge_instant(entrance, gate, state.bridge, False) is False
    assert state.instant_lever == 79 and not back(state.pending_at_instant)
    assert w.W.gate == "shut" and back(state.pending()) == [79]
    jobs = w.W.bld[79].jobs
    assert len(jobs) == 1 and jobs[1].job_type == w.W.df.job_type.PullLever


@test("One instant pull of a shared lever with no job waiting is not undone by the second bridge")
def _():
    # Fails without the mend that marks every bridge of the lever as just pulled.
    w, g, entrance, gate, state = two_lever_move(raised=True)
    sibling = 88
    gate.levers = w.lt([{"id": 79, "name": "AI gate core lever", "targets": [GATE, sibling]}])
    entrance.equipment[2] = w.lt({"id": sibling, "kind": "bridge", "lever_id": 79})
    entrance.equipment[2].levers = gate.levers
    w.W.bld[sibling] = w.lt({"id": sibling, "jobs": {}, "gate_flags": {"raised": True}})
    w.W.links[GATE] = w.W.links[sibling] = w.lt([79])
    w.W.bld[78].jobs = w.lt({})
    state.outside = 1
    assert g.set_entrance(entrance, False) == 1 and back(state.calls) == [79]
    # (the second bridge still reads raised for some 100 ticks after the pull)
    assert w.W.bld[sibling].gate_flags.raised
    assert g.set_entrance(entrance, False) == 0 and back(state.calls) == [79]


@test("A shared lever is not pulled at once while a dwarf stands by the second bridge or the seal holds it")
def _():
    for why in ("near", "sealed"):
        w, g, entrance, gate, state = two_lever_move(raised=True)
        sibling = 88
        gate.levers = w.lt([{"id": 79, "name": "AI gate core lever", "targets": [GATE, sibling]}])
        entrance.equipment[2] = w.lt({"id": sibling, "kind": "bridge", "lever_id": 79})
        entrance.equipment[2].levers = gate.levers
        w.W.bld[sibling] = w.lt({"id": sibling, "jobs": {}, "gate_flags": {"raised": True}})
        w.W.links[GATE] = w.W.links[sibling] = w.lt([79])
        w.W.bld[78].jobs = w.lt({})
        w.W.bld[79].jobs = w.lt([{"job_type": w.W.df.job_type.PullLever}])
        w.lua.execute("""
            local g, why, sibling = ...
            if why == 'near' then
                local hold = g.bridge_hold
                g.bridge_hold = function(b, ...) if b.id == sibling then return true end return hold(b, ...) end
            else
                g.seal_has = function(_, o) return o.id == sibling end
            end
        """, g, why, sibling)
        assert g.pull_bridge_instant(entrance, gate, state.bridge, False) is False, why
        assert not back(state.calls) and back(state.pending()) == [79], why


@test("Two bridges of one lever that stand opposite are each marked with their own turn")
def _():
    # Fails without the mend that marks each bridge its own way.
    w, g, entrance, gate, state = two_lever_move(raised=True)
    sibling = 88
    gate.levers = w.lt([{"id": 79, "name": "AI gate core lever", "targets": [GATE, sibling]}])
    entrance.equipment[2] = w.lt({"id": sibling, "kind": "bridge", "lever_id": 79})
    entrance.equipment[2].levers = gate.levers
    w.W.bld[sibling] = w.lt({"id": sibling, "jobs": {}, "gate_flags": {"raised": False}})
    w.W.bld[78].jobs = w.lt({})
    assert g.pull_bridge_instant(entrance, gate, state.bridge, False) is True
    assert g.just_pulled(GATE, False) and not g.just_pulled(GATE, True)
    assert g.just_pulled(sibling, True) and not g.just_pulled(sibling, False)

if __name__ == "__main__":
    sys.exit(finish())
