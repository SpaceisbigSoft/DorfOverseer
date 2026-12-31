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


if __name__ == "__main__":
    finish()
