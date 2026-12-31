from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]

from harness import finish, need_lua, test  # noqa: E402
from planner import Memory, PLANNER_CONFIG, jail_plan, plan  # noqa: E402
from planner_core import Proposal, level_refused  # noqa: E402
from test_planner import fort  # noqa: E402


@test("Justice sets the prison share and both Mining settings respect it")
def _():
    for justice, people, minimum, cells in ((-100, 200, None, None), (0, 20, 20, 1),
                                           (50, 30, 15, 2), (100, 7, 1, 4), (100, 200, 1, 8)):
        for mining in (-100, 0):
            traits = {"justice": justice, "mining": mining}
            s = {"settings": {"traits": traits}, "dwarves": {"total": people}}
            assert jail_plan(traits, PLANNER_CONFIG, people) == (
                None if minimum is None else {"min_dwarves": minimum, "cells": cells})
            allowed = justice != -100 and (mining == 0 or justice >= 40)
            assert (level_refused(s, "jail", PLANNER_CONFIG) is None) == allowed
    for justice, allowed in ((39, False), (40, True)):
        s = {"settings": {"traits": {"justice": justice, "mining": -100}}}
        assert (level_refused(s, "jail", PLANNER_CONFIG) is None) == allowed


@test("a high-Justice founding fort can plan cells without a sheriff at Mining -100")
def _():
    s = fort()
    s["dwarves"].update(total=7, adults=7)
    s["buildings"]["zones"].pop("Dungeon", None)
    s["offices"] = {"offices": {}}
    s["settings"]["traits"] = {"justice": 100, "mining": -100}
    actions = [p.action for p in plan(s, Memory())[0] if p.action.get("kind") == "jail"]
    assert actions and actions[0]["cells"] == 4 and actions[0]["cells_furnished"] is True, actions
    off = {**PLANNER_CONFIG, "cells_on": False}
    assert level_refused(s, "jail", off) is not None
    assert not [p for p in plan(s, Memory(), off)[0] if p.action.get("kind") == "jail"]


@test("furnished cells each have a single hall door and a separate supply pile")
def _():
    need_lua()
    from embark_world import Embark

    E = Embark("flat")
    layouts = E.mod("ai-layouts")
    E.lua.execute("""
        local layouts, units = ...
        local p = {cells = 4, cells_furnished = true}
        local L = assert(layouts.make('jail', p))
        assert(L.summary.cells == 4 and L.summary.pantry == true)
        assert(L.furniture.Bed == 4 and L.furniture.Chain == 4 and #L.zone == 4)
        assert(#L.place == 1 and L.place[1].text == 'f(3x2)')
        local cut = assert(units.cut(L, p))
        assert(#cut == 5)
        for _, room in ipairs(cut) do assert(room.open[1] == room.open[2]) end
        local old = assert(layouts.make('jail', {cells = 4, cells_furnished = false}))
        assert(not old.furniture.Bed and not old.summary.pantry and #old.place == 0)
    """, layouts, E.mod("ai-floorunits"))


@test("a ruler's jail uses the furnished cells only while the switch is on")
def _():
    from digest import normalize
    from ruler_push import _start_hall

    s = fort()
    s["dwarves"]["total"] = 45
    s["buildings"]["zones"].pop("Dungeon", None)
    s["settings"]["traits"] = {"justice": 100, "mining": 0}
    s["projects"]["open"] = []
    s = normalize(s)
    lease = {"id": 4, "kind": "jail", "measure": "jail_cells", "start": 0, "target": 4, "params": {"cells": 4}}
    on = _start_hall(s, Memory(), lease, PLANNER_CONFIG, 0)[0].action
    assert on["ruler"] and on["cells_furnished"] is True, on
    off = _start_hall(s, Memory(), lease, {**PLANNER_CONFIG, "cells_on": False}, 0)[0].action
    assert off["ruler"] and "cells_furnished" not in off, off


@test("the bridge records furnished jail rooms for a normal project")
def _():
    need_lua()
    from test_120_work_join import place, ready_fort

    E = ready_fort()
    result = place(E, "jail", cells=4, cells_furnished=True)
    planned = next(p for p in E.mod("ai-builder").load_projects().list.values() if p.id == result["project_id"])
    assert planned.summary.cells == 4 and planned.summary.pantry
    assert planned.furniture.Bed == 4 and planned.furniture.Chain == 4 and len(planned.cells.zone) == 4
    assert len(planned.cells.place) == 1
    cells = E.mod("ai-cells")
    assert cells.report().underway == 1 and cells.report().planned_cells == 4
    bed = next(c for c in planned.cells.build.values() if c.text == "b")
    x, y = planned.anchor.x + bed.x, planned.anchor.y + bed.y
    built = E.W.building("Bed", x, y, x, y, planned.z)
    from planner_cells import housing_beds
    section = dict(cells.report())
    assert section["built_beds"] == 1 and housing_beds({"cells": section}, 7) == 6
    E.lua.execute("""
        local C, bed = ...
        local old, df0, hack0 = C.reqscript, C.df, C.dfhack
        C.df = {global = {world = {buildings = {other = {BED = {bed}, ZONE_DUNGEON = {{z = bed.z}}}}}}}
        C.dfhack = {buildings = {containsTile = function(_, x, y) return x == bed.centerx and y == bed.centery end}}
        C.reqscript = function()
            local function projects() return {list = {}} end
            return {load_projects = projects, projects_read_only = projects}
        end
        local ok, after = pcall(C.report)
        C.reqscript, C.df, C.dfhack = old, df0, hack0
        assert(ok and after and after.built_beds == 1)
    """, cells, built)
    assert housing_beds({"cells": section}, 7, {"cells_on": False}) == 7
    assert not E.errors, E.errors


@test("dungeon beds do not make a bedroom order expendable")
def _():
    from planner_dig_budget import essential

    s = fort()
    s["dwarves"]["total"] = 10
    s["buildings"]["other"]["Bed"] = 12
    s["homes"] = {}
    s["cells"] = {"built_beds": 4}
    p = Proposal("build", {"type": "start_project", "kind": "bedrooms"}, "beds", 6)
    assert essential(p, s, PLANNER_CONFIG) == "dwarves without a bed"
    assert essential(p, s, {**PLANNER_CONFIG, "cells_on": False}) != "dwarves without a bed"


@test("cells and a ward bay share their first choice and keep separate routes in either order")
def _():
    need_lua()
    from planner_cells import housing_beds
    from test_120_wards import ready_ward
    from test_120_work_join import place, plain, start

    for first_kind, built_first in (("jail", False), ("hospital", False), ("jail", True), ("hospital", True)):
        e, builder, ward = ready_ward(north=True)
        z = ward.z
        e.lua.execute("""
            local B, z = ...
            local check = B.check_site
            B.floor_mode = function() return 'hallway' end
            B.floor_keep_boxes = function()
                return {{x1 = 80, x2 = 80, y1 = 55, y2 = 66, z = z, by_tile = true, why = 'planned hall arm'}}
            end
            B.check_site = function(L, extra, x, y, level, ...)
                -- Keep two equally long jail spurs; all admitted sites still use the real tile checks.
                if L.summary.cells and (level ~= z or y ~= 70 or (x ~= 79 and x ~= 61)) then
                    return false, 'outside the two jail spurs'
                end
                return check(L, extra, x, y, level, ...)
            end
        """, builder, z)
        args = {"jail": {"cells": 2, "cells_furnished": True, "floor": False},
                "hospital": {"beds": 4, "ward_zone": ward.id, "urgent": True}}

        jail = plain(start(e, "jail", **args["jail"], dry_run=True))
        bay = plain(start(e, "hospital", **args["hospital"], dry_run=True))
        assert jail["ok"] and bay["ok"], (jail, bay)
        assert jail["anchor"] == {"x": 79, "y": 70} and bay["anchor"] == {"x": 76, "y": 65}
        layouts = e.mod("ai-layouts")
        rooms = layouts.make("jail", e.lua.table_from(args["jail"])).zone
        wing = layouts.make("hospital", e.lua.table_from({"ward_turn": 1})).tiles
        dx = jail["anchor"]["x"] - bay["anchor"]["x"]
        dy = jail["anchor"]["y"] - bay["anchor"]["y"]
        assert any(wing[x] and wing[x][y] for room in rooms.values()
                   for x in range(room.x + dx, room.x + dx + 3) for y in range(room.y + dy, room.y + dy + 3))

        def project(result):
            return next(p for p in builder.load_projects().list.values() if p.id == result["project_id"])

        def routes(*results):
            stairs = e.W.group(70, 70, z)
            assert stairs > 0 and e.W.group(ward.centerx, ward.centery, z) == stairs
            for result in results:
                saved = project(result)
                for room in saved.cells.zone.values():
                    assert e.W.group(saved.anchor.x + room.x + 1, saved.anchor.y + room.y + 1, z) == stairs
                if saved.ward_entry:
                    assert all(e.W.group(tile.x, tile.y, z) == stairs for tile in saved.ward_entry.values())

        def furnish(result):
            e.work()
            reply = e.call(builder.furnish_project, result["project_id"], True)
            assert reply["ok"], (result, reply)
            e.work()
            # Embark does not complete every furniture order. Close only this project's reservation.
            data = builder.load_projects()
            next(p for p in data.list.values() if p.id == result["project_id"]).phase = "done"
            assert builder.save_projects(data)

        first = place(e, first_kind, **args[first_kind])
        assert first["anchor"] == (jail if first_kind == "jail" else bay)["anchor"], first
        if built_first:
            furnish(first)
            assert project(first).phase == "done"
        else:
            assert project(first).phase == "dig"
        assert builder.save_projects(builder.load_projects())
        if built_first:
            routes(first)
        else:
            routes()

        other = "hospital" if first_kind == "jail" else "jail"
        if other == "hospital":
            keep = builder.floor_keep_boxes
            e.lua.execute("""
                local B, z = ...
                local keep = B.floor_keep_boxes
                B.floor_keep_boxes = function(...)
                    local boxes = keep(...)
                    boxes[#boxes + 1] = {x1 = 71, x2 = 79, y1 = 56, y2 = 57, z = z, by_tile = true}
                    return boxes
                end
            """, builder, z)
            before = plain(builder.load_projects())
            marked = [(t.x, t.y, t.z, t.digkey) for t in e.W.marked().values()]
            for _ in range(2):
                refused = plain(start(e, other, **args[other]))
                assert refused == {"ok": False, "rejected": True,
                                   "error": "no safe bay beside the ward or second stair with nearby water"}, refused
                assert plain(builder.load_projects()) == before
                assert [(t.x, t.y, t.z, t.digkey) for t in e.W.marked().values()] == marked
            builder.floor_keep_boxes = keep

        second = place(e, other, **args[other])
        assert second["anchor"] == ({"x": 75, "y": 57} if other == "hospital" else {"x": 61, "y": 70}), second
        assert second["tiles"] == (bay if other == "hospital" else jail)["tiles"], second
        assert second["new_corridor"] == (bay if other == "hospital" else jail)["new_corridor"], second
        p, q = project(first), project(second)
        assert p.z == q.z == z

        def cut(project):
            return {(project.anchor.x + c.x, project.anchor.y + c.y) for c in project.cells.dig.values()}

        assert not cut(p) & cut(q)
        assert not (cut(p) | cut(q)) & {(80, y) for y in range(55, 67)}
        assert (70, 70) not in cut(p) | cut(q)
        if not built_first:
            furnish(first)
        furnish(second)
        routes(first, second)

        # The fake does not assign patients. Give the first ward one standing bed in its zone.
        x, y = ward.centerx, ward.centery
        e.W.building("Bed", x, y, x, y, z)
        ward_report = e.mod("ai-wards").report()
        cell_report = dict(e.mod("ai-cells").report())
        beds = sum(b.kind_ == "Bed" and b.built_ for b in e.W.buildings.values())
        assert ward_report.finished == 1 and ward_report.expansion, dict(ward_report)
        assert beds >= 7 and cell_report["built_beds"] == 2, (beds, cell_report)
        assert housing_beds({"cells": cell_report}, beds) == beds - 2
        assert not e.errors, e.errors


if __name__ == "__main__":
    finish()
