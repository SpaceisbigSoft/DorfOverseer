"""The DFHack infant probe records observations without issuing orders."""

from pathlib import Path

from harness import finish, test
from lupa.lua53 import LuaRuntime


PROBE = Path(__file__).resolve().parents[1] / "lua" / "probes" / "probe-infant-carriers.lua"


def observations(loaded=True):
    lua = LuaRuntime()
    run = lua.eval("""function(source, loaded)
        local units = {
            {id = 7, baby = true, pos = {x = 2, y = 3, z = 4}, relationship_ids = {Mother = 8, [2] = 9}},
            {id = 8, pos = {x = 2, y = 3, z = 4}, military = {squad_id = -1}},
            {id = 9, pos = {x = 2, y = 3, z = 4}, military = {squad_id = 44}},
            {id = 10, baby = true, pos = {x = 5, y = 6, z = 7}, relationship_ids = {Mother = 999, [2] = -1}},
        }
        local out, before = nil, units[1].relationship_ids[2]
        local env = setmetatable({
            print = function(value) assert(out == nil); out = value end,
            require = function(name) assert(name == 'json'); return {encode = function(value) return value end} end,
            df = {
                global = {cur_year = 270, cur_year_tick = 1200},
                unit_relationship_type = {RiderMount = 2},
                unit = {find = function(id) for _, u in ipairs(units) do if u.id == id then return u end end end},
            },
            dfhack = {
                isMapLoaded = function() return loaded end,
                units = {
                    getCitizens = function() assert(loaded); return units end,
                    isBaby = function(u) return u.baby == true end,
                },
            },
        }, {__index = _G})
        assert(load(source, 'probe-infant-carriers', 't', env))()
        assert(units[1].relationship_ids[2] == before and units[3].military.squad_id == 44)
        return out
    end""")
    return run(PROBE.read_text(encoding="utf-8"), loaded)


@test("the probe shows mother and RiderMount separately and leaves missing units unresolved")
def _():
    out = observations()
    assert out.read_only and out.year == 270 and out.tick == 1200
    assert len(out.infants) == 2
    known, missing = out.infants[1], out.infants[2]
    assert known.id == 7 and known.mother == 8 and known.rider_mount == 9
    assert known.mother_unit.squad == -1 and known.mount_unit.squad == 44
    assert known.mount_unit.pos.z == known.pos.z == 4
    assert missing.mother == 999 and missing.rider_mount == -1
    assert missing.mother_unit is None and missing.mount_unit is None


@test("the probe reports an unloaded map without reading citizens")
def _():
    out = observations(loaded=False)
    assert out.read_only and out.error == "no fortress map is loaded"


if __name__ == "__main__":
    finish()
