from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, have_lua, make_test, skip, test  # noqa: E402

# Exercise the seat feature and planner with a small fake fortress.
from unittest.mock import patch  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    print("SKIPPED: needs lupa")
    sys.exit(0)

from planner_seats import CONFIG, counted, off, read, rule  # noqa: E402

LUA = LuaRuntime(unpack_returned_tuples=True)
MAKE = LUA.eval("function(src, name, req) local e = setmetatable({reqscript = req}, {__index = _G}); assert(load(src, name, 't', e))(); return e end")
SOURCE = (ROOT / "lua" / "ai-feat-seats.lua").read_text(encoding="utf-8")

REQ = LUA.eval("""
(function()
    local sides = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}

    local function audit(tables, chairs, free, starts)
        local result = {seats = 0, tables = #tables, chairs = #chairs, lone = {}, shut = {}, spare = {}, reach = {}}
        local used = {}
        for _, t in ipairs(tables) do
            local match
            for i, c in ipairs(chairs) do
                if not used[i] and math.abs(t[1] - c[1]) + math.abs(t[2] - c[2]) == 1 then
                    match = i
                    break
                end
            end
            if match then
                used[match] = true
                result.seats = result.seats + 1
            else
                result.lone[#result.lone + 1] = t
            end
        end
        for i, c in ipairs(chairs) do
            if not used[i] then result.spare[#result.spare + 1] = c end
        end
        return result
    end

    local function mend(tables, chairs, free, starts, max)
        local spots, none, claimed = {}, {}, {}
        for _, t in ipairs(audit(tables, chairs, free, starts).lone) do
            local spot, key
            for _, side in ipairs(sides) do
                local x, y = t[1] + side[1], t[2] + side[2]
                local candidate = x .. ',' .. y
                if not claimed[candidate] and free(x, y) then
                    spot, key = {x, y}, candidate
                    break
                end
            end
            if not spot then
                none[#none + 1] = t
            elseif #spots < max then
                spots[#spots + 1] = spot
                claimed[key] = true
            end
        end
        return spots, none
    end

    local pure = {audit = audit, mend = mend}
    return function(name)
        assert(name == 'ai-seats', name)
        return pure
    end
end)()
""")

FIXTURE = LUA.eval("""
function(e)
    local w = {zones = {}, pieces = {}, items = {}, calls = {}, enabled = true, scans = 0}

    local function key(x, y, z)
        return x .. ',' .. y .. ',' .. z
    end

    function w.zone(id, kind, x1, y1, x2, y2, z)
        w.zones[#w.zones + 1] = {id = id, kind = kind, x1 = x1, y1 = y1, x2 = x2, y2 = y2, z = z}
    end

    function w.piece(x, y, z, kind, built)
        w.pieces[key(x, y, z)] = {kind, built}
    end

    function w.clear(x, y, z)
        w.pieces[key(x, y, z)] = nil
    end

    function w.drop(x, y, z)
        w.items[key(x, y, z)] = true
    end

    function w.alert(index)
        e.df = {global = {plotinfo = {alerts = {civ_alert_idx = index}}}}
    end

    e.GAME.zones = function()
        w.scans = w.scans + 1
        return w.zones
    end
    e.GAME.has = function(zone, x, y) return true end
    e.GAME.piece = function(x, y, z)
        local p = w.pieces[key(x, y, z)]
        if p then return p[1], p[2] end
    end
    e.GAME.tile = function(x, y, z)
        local k = key(x, y, z)
        return {shape = 'FLOOR', building = w.pieces[k] ~= nil, liquid = 0, hidden = false, items = w.items[k]}
    end
    e.GAME.place = function(x, y, z, dry)
        w.calls[#w.calls + 1] = {x, y, z, dry}
        if not dry then w.piece(x, y, z, 'Chair', false) end
        return true
    end
    e.GAME.off = function() return -4 end
    e.GAME.mode = function() return w.enabled end
    e.GAME.set_mode = function(on) w.enabled = on end
    return w
end
""")


def game(req=REQ):
    env = MAKE(SOURCE, "@lua/ai-feat-seats.lua", req)
    return env.FEATURE, FIXTURE(env)


@test("seat and table totals cover dining halls, while mend totals also cover libraries")
def _():
    feature, w = game()
    w.zone(1, "dining", 0, 0, 6, 3, 6)
    w.zone(2, "library", 10, 0, 17, 3, 6)
    w.piece(1, 1, 6, "Table", True)
    w.piece(2, 1, 6, "Chair", True)
    w.piece(4, 1, 6, "Table", True)
    w.piece(5, 1, 6, "Chair", False)
    w.piece(11, 1, 6, "Table", True)
    w.piece(12, 1, 6, "Chair", True)
    w.piece(15, 1, 6, "Table", True)

    report = feature.sections.seats()
    assert [report[k] for k in ("tables", "seats", "built", "coming", "lone", "mend")] == [2, 2, 1, 1, 1, 1]
    assert report.halls[1].e == 2
    assert report.halls[2].kind == "library"
    assert report.halls[2].built == 1


@test("a chair for a library table waits for the alarm and is checked before placement")
def _():
    feature, w = game()
    w.zone(7, "library", 0, 0, 4, 3, 6)
    w.piece(1, 1, 6, "Table", True)
    w.alert(2)
    for dry in (True, False):
        result = feature.actions.seats_mend(LUA.table_from({"zone": 7, "dry_run": dry}))
        assert not result.ok and result.rejected and result.error == "the alarm is up"
    assert not list(w.calls.values()) and w.scans == 0
    w.alert(0)
    result = feature.actions.seats_mend(LUA.table_from({"zone": 7}))
    assert result.ok and result.zone == 7 and result.placed == 1
    assert [list(spot.values()) for spot in result.spots.values()] == [[2, 1]]
    assert [call[4] for call in w.calls.values()] == [True, False]
    assert feature.sections.seats().halls[1].seats == 1


@test("a dry mend returns its preview and leaves the furniture alone")
def _():
    feature, w = game()
    w.zone(7, "dining", 0, 0, 4, 3, 6)
    w.piece(1, 1, 6, "Table", True)
    result = feature.actions.seats_mend(LUA.table_from({"zone": 7, "dry_run": True}))
    assert result.ok and result.dry_run and result.placed == 1
    assert [call[4] for call in w.calls.values()] == [True]
    assert feature.sections.seats().seats == 0


@test("a reachable dining chair is offered, placed and counted before another hall is needed")
def _():
    from embark_world import plain
    from planner_building_rooms import dining_shortfall
    from planner_config import PLANNER_CONFIG

    audit = MAKE((ROOT / "lua" / "ai-seats.lua").read_text(encoding="utf-8"), "@lua/ai-seats.lua", REQ)
    req = LUA.eval("function(audit) return function(name) assert(name == 'ai-seats', name); return audit end end")(audit)
    feature, world = game(req)
    world.zone(7, "dining", 0, 0, 18, 6, 6)
    for x in (3, 9, 15):
        world.piece(x, 3, 6, "Table", True)
        for sx, sy in ((x - 1, 3), (x + 1, 3), (x, 2), (x, 4)):
            world.piece(sx, sy, 6, "Statue", True)

    state = {
        "dwarves": {"total": 6},
        "buildings": {"zones": {"DiningHall": 1}, "dining": {"hall": 3, "coming": 0}},
    }
    cfg = dict(PLANNER_CONFIG, seats_on=True)

    def seat_offers():
        state["seats"] = plain(feature.sections.seats())
        proposals = []
        rule(state, cfg, proposals, [])
        return [proposal.action for proposal in proposals]

    assert not seat_offers()
    assert dining_shortfall(state, cfg)["have"] == 0
    world.clear(4, 3, 6)
    proposal, = seat_offers()
    assert proposal == {"type": "seats_mend", "zone": 7, "max": 2}
    assert state["seats"]["dining_mend"] == 1 and state["seats"]["seats"] == 0
    assert dining_shortfall(state, cfg) is None

    result = feature.actions.seats_mend(LUA.table_from(proposal))
    assert result.ok and result.placed == 1 and plain(result.spots) == [[4, 3]]
    assert [call[4] for call in world.calls.values()] == [True, False]
    assert not seat_offers()
    assert (state["seats"]["built"], state["seats"]["coming"]) == (0, 1)
    assert dining_shortfall(state, cfg) is None
    world.piece(4, 3, 6, "Chair", True)
    assert not seat_offers()
    assert (state["seats"]["built"], state["seats"]["coming"]) == (1, 0)
    assert dining_shortfall(state, cfg) is None


@test("mend passes over a spot with items and rejects a mend with no usable spots")
def _():
    feature, w = game()
    w.zone(7, "dining", 0, 0, 8, 3, 6)
    w.piece(1, 1, 6, "Table", True)
    w.piece(5, 1, 6, "Table", True)
    w.drop(2, 1, 6)

    result = feature.actions.seats_mend(LUA.table_from({"zone": 7, "max": 2}))
    assert result.ok and result.placed == 1
    assert [call[1] for call in w.calls.values()] == [6, 6]

    result = feature.actions.seats_mend(LUA.table_from({"zone": 7}))
    assert not result.ok and result.rejected
    assert result.error == "no table there wants a chair that can have one"
    assert len(list(w.calls.values())) == 2


@test("a zone over 64 tiles on either side is skipped")
def _():
    feature, w = game()
    w.zone(1, "dining", 0, 0, 64, 0, 6)
    w.zone(2, "dining", 0, 2, 63, 2, 6)
    w.piece(1, 0, 6, "Table", True)
    w.piece(1, 2, 6, "Table", True)

    report = feature.sections.seats()
    assert [hall.id for hall in report.halls.values()] == [2]
    assert report.tables == 1
    result = feature.actions.seats_mend(LUA.table_from({"zone": 1}))
    assert result.rejected and not list(w.calls.values())


@test("the disable action honors dry run and an off section skips zone reads")
def _():
    feature, w = game()
    result = feature.actions.seats_mode(LUA.table_from({"on": False, "dry_run": True}))
    assert result.ok and result.dry_run and w.enabled

    result = feature.actions.seats_mode(LUA.table_from({"on": False}))
    assert result.ok and not result.dry_run and not w.enabled
    assert dict(feature.sections.seats().items()) == {"mode": False}
    assert w.scans == 0


@test("the section continues through zones in batches and keeps earlier totals")
def _():
    feature, w = game()
    for zone in range(1, 14):
        x = zone * 4
        w.zone(zone, "dining", x, 0, x + 1, 0, 6)
        w.piece(x, 0, 6, "Table", True)
        w.piece(x + 1, 0, 6, "Chair", True)

    first = feature.sections.seats()
    assert [hall.id for hall in first.halls.values()] == list(range(1, 13))
    assert first.seats is None

    second = feature.sections.seats()
    assert [hall.id for hall in second.halls.values()] == [13]
    assert second.seats == second.built == 13
    feature.on_unload()
    assert feature.sections.seats().seats is None      # (all forgotten: no count till every zone was looked at)


@test("the planner asks for the mode switch in both directions")
def _():
    proposals = []
    rule({"seats": {"mode": False}}, {}, proposals, [])
    assert [p.action for p in proposals] == [{"type": "seats_mode", "on": True}]

    proposals.clear()
    off({"seats": {"mode": True}}, {}, proposals, [])
    assert [p.action for p in proposals] == [{"type": "seats_mode", "on": False}]


@test("the planner picks the most mendable hall and breaks ties by lowest id")
def _():
    state = {"seats": {"mode": True, "halls": [
        {"id": 9, "mend": 4},
        {"id": 3, "mend": 4, "kind": "dining", "tables": 7, "seats": 2, "shut": 1, "none": 1},
        {"id": 1, "mend": 2},
    ]}}
    proposals, notes = [], []
    rule(state, {"cfg": {"seats_mend_max": 3}}, proposals, notes)
    assert [p.action for p in proposals] == [{"type": "seats_mend", "zone": 3, "max": 3}]
    assert notes == ["dining hall 3: 5 of 7 tables seat no one (1 shut, 1 with no place for a chair)"]


@test("the planner orders chairs only for a shortage without an existing order or proposal")
def _():
    state = {"seats": {"mode": True, "mend": 13}, "supplies": {"chairs": 1}}
    proposals = []
    with patch("planner_seats.queued", return_value=0) as queued:
        rule(state, {}, proposals, [])
        queued.assert_called_once_with(state, {"stone_chair", "wooden_chair", "metal_chair"})
        rule(state, {}, proposals, [])
    assert [p.action for p in proposals] == [{"type": "work_order", "recipe": "stone_chair", "amount": 10}]
    assert proposals[0].is_order

    proposals.clear()
    with patch("planner_seats.queued", return_value=1):
        rule(state, {}, proposals, [])
    assert not proposals

    state["supplies"]["chairs"] = 13
    with patch("planner_seats.queued", return_value=0) as queued:
        rule(state, {}, proposals, [])
        queued.assert_not_called()
    assert not proposals


@test("the planner counts working and coming seats only when both switches are on")
def _():
    state = {"seats": {"mode": True, "seats": 5, "built": 3, "coming": 2}}
    assert counted(state, CONFIG) == 5
    assert counted(state, {"seats_on": False}) is None
    state["seats"]["mode"] = False
    assert counted(state, CONFIG) is None


@test("missing, failed and malformed seat reports are safe to read")
def _():
    for state in (None, {}, {"seats": []}, {"seats": {"error": "read failed"}},
                  {"seats": {"mode": False}, "_errors": {"seats": "read failed"}}):
        proposals, notes = [], []
        assert read(state) == {}
        assert counted(state, CONFIG) is None
        rule(state, {}, proposals, notes)
        assert not proposals and not notes

    state = {"seats": {"mode": True, "seats": True, "mend": "many", "halls": [None, {"id": [], "mend": 3}]},
             "supplies": {"chairs": []}}
    proposals, notes = [], []
    assert counted(state, CONFIG) is None
    rule(state, {}, proposals, notes)
    assert not proposals and not notes


@test("the live zone reader finds shared dining halls and zones of active libraries")
def _():
    env = MAKE(SOURCE, "@lua/ai-feat-seats.lua", REQ)
    LUA.eval("""
    function(e)
        local function zone(id, assigned)
            return {id = id, assigned_unit_id = assigned, x1 = 0, x2 = 3, y1 = 0, y2 = 3, z = 1}
        end
        local function location(kind, id, gone)
            return {
                flags = {DOES_NOT_EXIST = gone},
                getType = function() return kind end,
                getContents = function() return {building_ids = {id}} end,
            }
        end
        local other = {
            ZONE_DINING_HALL = {zone(1, -1), zone(2, 80)},
            ZONE_MEETING_HALL = {zone(3), zone(4), zone(5)},
        }
        e.df = {abstract_building_type = {[1] = 'LIBRARY', [2] = 'TEMPLE'},
                global = {world = {buildings = {other = other}}}}
        e.dfhack = {world = {getCurrentSite = function()
            return {buildings = {location(1, 3, false), location(2, 4, false), location(1, 5, true)}}
        end}}
    end
    """)(env)
    assert [(row.id, row.kind) for row in env.GAME.zones().values()] == [(1, "dining"), (3, "library")]


if __name__ == "__main__":
    sys.exit(finish())
