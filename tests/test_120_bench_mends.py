from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

from embark_world import Embark  # noqa: E402
from plan_years import planned  # noqa: E402


@test("Stockpiles start with all categories off and accept category imports")
def _():
    E = Embark("flat")
    pile = E.W.building("Stockpile", 10, 10, 11, 11, 60, None)
    flags = pile.settings.flags
    names = ("animals food furniture corpses refuse stone ammo coins bars_blocks gems finished_goods "
             "leather cloth wood weapons_trapcomps armor sheet").split()
    assert dict(flags.items()) == dict.fromkeys(names, False)
    assert flags.unknown_category is None

    import_settings = E.lua.eval("require('plugins.stockpiles').import_settings")
    import_settings("library/cat_food", E.table({"id": pile.id, "mode": "enable"}))
    assert flags.food is True
    import_settings("library/cat_stone", E.table({"id": pile.id, "mode": "set"}))
    assert dict(flags.items()) == {name: name == "stone" for name in names}


@test("The wagon access plugin returns nil")
def _():
    E = Embark("flat")
    assert E.lua.execute("return require('plugins.pathable').getDepotAccessibleByWagons()") is None


@test("Landmark site geology reads the mineral event and its unmarked neighbor")
def _():
    E = Embark("flat")
    E.W.set(10, 10, 60, "WALL", E.table({"mat": "STONE", "ore": True}))
    E.W.set(11, 10, 60, "WALL", E.table({"mat": "STONE", "ore": False}))
    stone_at = E.mod("ai-builder").stone_at
    assert E.call(stone_at, 10, 10, 60) == "HEMATITE"
    assert E.call(stone_at, 11, 10, 60) == "DIORITE"
    assert E.errors == {}


@test("Planned runs merge floors, include stair tiles and steps, and skip a broken floor")
def _():
    from lupa.lua53 import LuaRuntime

    class StandIn:
        def __init__(self):
            lua = LuaRuntime(unpack_returned_tuples=True)
            builder, floorplan = lua.execute("""
                local floors = {
                    {z = 42, stair = {x = 10, y = 20}, steps = {{1, 0}, {0, 1}}},
                    {z = 42, stair = {x = 13, y = 20}},
                    {z = 43, stair = {x = 99, y = 99}, broken = true},
                }
                return {load_floors = function() return {floors = floors}, 1 end}, {
                    claims = function(floor)
                        if floor.broken then error('bad floor') end
                        if floor == floors[1] then
                            return {[6] = {[0] = true}, [-1] = {[-1] = true, [0] = true, [2] = false}}
                        end
                        assert(floor == floors[2])
                        return {[-4] = {[0] = true}, [-1] = {[0] = true}}
                    end,
                }
            """)
            self.modules = {"ai-builder": builder, "ai-floorplan": floorplan}

        def mod(self, name):
            return self.modules[name]

    assert planned(StandIn()) == {42: [[19, 9, 9], [20, 9, 13], [20, 16, 16], [21, 10, 10]]}


if __name__ == "__main__":
    sys.exit(finish())
