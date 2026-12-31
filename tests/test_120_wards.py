from __future__ import annotations

from pathlib import Path
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]

from harness import finish, need_lua, test  # noqa: E402
from planner import Memory, PLANNER_CONFIG, note_cycle, plan  # noqa: E402
from test_planner import fort  # noqa: E402


def ward(day, occupied=8, welfare=0, citizens=60):
    s = fort()
    s["date"]["tick"] = day * 1200
    s["dwarves"].update(total=citizens, adults=citizens)
    s["settings"]["traits"] = {"welfare": welfare}
    s["locations"]["count"]["HOSPITAL"] = 1
    s["health"] = {"hospital": [{"id": 7, "zones": [{"id": 41, "beds": 10}]}], "resting": occupied}
    s["wards"] = {"location_id": 7, "zone_id": 41, "finished": 10, "occupied": occupied}
    s["projects"]["open"] = []
    return s


def starts(s, memory, cfg=PLANNER_CONFIG):
    note_cycle(s, memory, cfg)
    return [p.action for p in plan(s, memory, cfg)[0]
            if p.action.get("type") == "start_project" and p.action.get("kind") == "hospital"]


@test("a first ward is styled only for a bridge that reports ward support")
def _():
    path = ROOT / "tests" / "fixtures" / "real" / "region2-0.42-y51-winter.json"
    report = json.loads(path.read_text(encoding="utf-8"))
    before = starts(report, Memory())
    assert before and "ward_layout" not in before[0], before
    report["wards"] = {"available": True}
    after = starts(report, Memory())
    assert after and after[0]["ward_layout"] is True, after


@test("a ward needs three distinct days above 70 percent in the last 28 days")
def _():
    m = Memory()
    assert not starts(ward(100), m)
    assert not starts(ward(101), m)
    assert not starts(ward(101), m)
    actions = starts(ward(127), m)
    assert len(actions) == 1 and actions[0].get("ward_zone") == 41 and actions[0]["beds"] == 4, actions


@test("the ward remembers its threshold over a reload, holds through 30%, and clears under it")
def _():
    for bad in (ward(128), ward(127, occupied=7)):
        m = Memory()
        assert not starts(ward(100), m) and not starts(ward(101), m)
        assert not starts(bad, m)
    m = Memory()
    for day in (100, 101):
        assert not starts(ward(day), m)
    m = Memory.from_dict(m.to_dict())
    proposal = starts(ward(127), m)[0]
    assert starts(ward(128, occupied=3), m)
    from planner_wards import record
    record(proposal, {"ok": True, "project_id": 5, "dry_run": True}, m, 0)
    assert starts(ward(129, occupied=3), m)
    record(proposal, {"ok": True, "project_id": 5}, m, 0)
    assert not starts(ward(130), Memory.from_dict(m.to_dict()))
    m = Memory()
    for day in (100, 101, 102):
        starts(ward(day), m)
    assert not starts(ward(103, occupied=2), m)


@test("Welfare reaches four beds at 50 and above 60 citizens; off keeps the legacy request")
def _():
    for welfare, citizens, expect in ((49, 61, False), (50, 60, False), (50, 61, True)):
        m = Memory()
        s = ward(170, occupied=1, welfare=welfare, citizens=citizens)
        note_cycle(s, m)
        from planner_wards import proposal
        p = proposal(s, {"welfare": welfare}, PLANNER_CONFIG, m)
        assert bool(p) == expect
        if p:
            assert p.action["beds"] == 4 and not p.action.get("urgent")
    s = ward(151, welfare=40, citizens=97)
    s["health"]["hospital"][0]["zones"][0]["beds"] = 4
    s["health"]["resting"] = 20
    off = {**PLANNER_CONFIG, "wards_on": False}
    old = starts(s, Memory(), off)
    assert old and "ward_zone" not in old[0] and old[0]["beds"] > 4, old


@test("a rotated four-bed bay leaves two free floor rows beside each bed")
def _():
    need_lua()
    from embark_world import Embark
    e = Embark("flat")
    e.lua.execute("""
        local W, L = ...
        for q = 0, 3 do
            local h = assert(L.make('hospital', {ward_turn = q, style = {orient = 3}}))
            assert(h.summary.ward_bay and h.furniture.Bed == 4 and h.furniture.Box == 2 and #h.zone == 1)
            local occupied = {}
            for _, c in ipairs(h.build) do occupied[c.x * 100 + c.y] = true end
            for _, x in ipairs({3, 5}) do
                for _, y in ipairs({-1, 0, 1, 2}) do
                    local a, b = W.point(q, x, y)
                    assert(h.tiles[a][b] and not occupied[a * 100 + b], 'blocked bed lane')
                end
            end
            assert(not h.zone[1].text:find('location=', 1, true), 'a bay starts as a plain zone')
        end
    """, e.mod("ai-wards"), e.mod("ai-layouts"))


@test("the bridge builds and joins a four-bed bay beside the live first ward")
def _():
    need_lua()
    from test_120_work_join import place, plain, ready_fort
    e = ready_fort()
    first = place(e, "hospital", beds=4, floor=False)
    builder = e.mod("ai-builder")
    p = next(x for x in builder.load_projects().list.values() if x.id == first["project_id"])
    e.work()
    e.finish()
    c = p.cells.zone[1]
    w, h = map(int, re.search(r"\((\d+)x(\d+)\)$", c.text).groups())
    x, y, z = p.anchor.x + c.x, p.anchor.y + c.y, p.z
    ward = e.W.building("Civzone", x, y, x + w - 1, y + h - 1, z)
    e.lua.execute("""
        local M, W, z = ...
        local original = W.building
        W.building = function(...)
            local b = original(...)
            b.uncategorize, b.categorize = function() end, function() end
            return b
        end
        local ids = {z.id, insert = function(t, _, id) t[#t + 1] = id end}
        local loc = {id = 7, flags = {}, getContents = function() return {building_ids = ids} end,
                     getType = function() return 1 end}
        local site = {id = 1, buildings = {loc}}
        M.dfhack = setmetatable({world = {getCurrentSite = function() return site end}}, {__index = M.dfhack})
        M.df = setmetatable({abstract_building_type = {[1] = 'HOSPITAL'},
                             civzone_type = {[0] = 'MeetingHall'}, job_type = {Rest = 1200}}, {__index = M.df})
        z.site_id, z.location_id = 1, loc.id
    """, e.mod("ai-wards"), e.W, ward)
    old_mode, old_boxes = builder.floor_mode, builder.floor_keep_boxes
    e.lua.execute("""
        local B, z = ...
        B.floor_mode = function() return 'hallway' end
        B.floor_keep_boxes = function() return {{x1 = 1, y1 = 1, x2 = 298, y2 = 298, z = z}} end
    """, builder, z)
    refused = plain(e.act("start_project", kind="hospital", beds=4, ward_zone=ward.id, dry_run=True))
    builder.floor_mode, builder.floor_keep_boxes = old_mode, old_boxes
    assert not refused["ok"], refused
    bay = place(e, "hospital", beds=4, ward_zone=ward.id)
    assert bay["z"] == z and bay["summary"]["ward_bay"], bay
    p = next(q for q in builder.load_projects().list.values() if q.id == bay["project_id"])
    assert p.ward_from == ward.id and p.ward_location == 7 and p.furniture.Bed == 4
    blocked = e.mod("ai-wards").side_slots(ward.id)
    assert len(p.ward_entry) == 2 and all(not blocked(a.x, a.y) for a in p.ward_entry.values())
    e.work()
    reply = e.call(builder.furnish_project, p.id, True)
    assert reply["ok"], reply
    wards = e.mod("ai-wards")
    zone = wards.placed_zone(p)
    assert zone.location_id == 7 and wards.join(p, zone)
    saved = builder.load_projects()
    next(q for q in saved.list.values() if q.id == p.id).phase = "dig"
    assert builder.save_projects(saved)
    e.work()
    retried = e.call(builder.furnish_project, p.id, True)
    assert retried["ok"] and wards.placed_zone(p).id == zone.id, retried
    side = wards.side_slots(zone.id)
    assert side(zone.x1, zone.y1) and not side(zone.centerx, zone.centery)
    e.lua.execute("""
        local M, W, z = ...
        W.building('Bed', z.x1 + 1, z.y1 + 1, z.x1 + 1, z.y1 + 1, z.z)
        W.building('Bed', z.x1 + 2, z.y1 + 1, z.x1 + 2, z.y1 + 1, z.z, {built_ = false})
        for i = 1, 3 do
            local u = W.units[i]
            u.job.current_job = {job_type = 1200}
            u.pos = {x = z.x1 + i, y = z.y1 + 1, z = z.z}
        end
        local r = M.report()
        assert(r.expansion and r.finished == 1 and r.occupied == 1)
    """, wards, e.W, ward)
    assert not e.errors, e.errors


@test("a detached ward uses an open second stair with a reachable well")
def _():
    need_lua()
    from embark_world import Embark
    e = Embark("flat")
    e.lua.execute("""
        local M = ...
        local mode, group = 'open', 2
        local first, second = {x = 8, y = 9}, {x = 23, y = 29, z_top = 59, z_bottom = 58}
        local W = {centerx = 24, centery = 31, z = 58}
        M.df = {global = {world = {buildings = {other = {WELL = {W}}}}}}
        M.reqscript = function() return {well_gives_water = function() return true end} end
        local B = {
            second_state = function() return {state = mode, x = second.x, y = second.y, elev_top = 59, elev_bottom = 57} end,
            elevation_offset = function() return 0 end,
            citizen_groups = function() return {[2] = true} end,
            walk_group = function(x, y) return x == second.x and y == second.y and 2 or group end,
            stair_levels = function(s) assert(s == second); return {{z = 58}, {z = 57, extend = true}} end,
            room_tiles = function() return {} end,
            offset_sites = function(_, stair, z, _, try)
                assert(stair == second and z == 58)
                return try(true, nil, {anchor = {x = 27, y = 31}, z = z})
            end,
        }
        local function site() return M.second_site(B, {}, {first, second}, {}) end
        assert(site().stair == second)
        mode = 'kept'
        assert(not site())
        mode, group = 'open', 3
        assert(not site())
        group, second.z_top = 2, 58
        assert(not site(), 'an isolated stair tile is not a second staircase')
    """, e.mod("ai-wards"))


if __name__ == "__main__":
    finish()
