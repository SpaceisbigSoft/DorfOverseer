"""Read-only recovery-bedroom preview through the normal housing action."""
from __future__ import annotations

from harness import ROOT, finish, need_lua, test
from lua_modules_util import module_src

WORLD = r"""
local civic, homes, recovery = ...
local function pos(x, y, z) return {x = x, y = y, z = z} end
local W = {welfare = 50, writes = 0, blocked = {}}
local BT = {Bed = 1, Chair = 2, Civzone = 3, Statue = 4, Door = 5}
local function zone(id, x, y, kind, furniture, owner, complete)
    local b = {centerx = x, centery = y, z = 1, getType = function() return furniture end,
        getBuildStage = function() return complete == false and 0 or 1 end, getMaxBuildStage = function() return 1 end}
    return {id = id, type = kind, assigned_unit_id = owner or -1, x1 = x, x2 = x, y1 = y, y2 = y, z = 1,
        getType = function() return BT.Civzone end, contained_buildings = {b}}
end
local rooms = {zone(10, 3, 3, 1, BT.Bed), zone(11, 12, 3, 1, BT.Bed),
    zone(12, 3, 2, 1, BT.Bed), zone(13, 4, 2, 1, BT.Bed, 9), zone(14, 5, 2, 1, BT.Bed),
    zone(15, 6, 2, 1, BT.Bed), zone(16, 7, 2, 1, BT.Bed, nil, false), zone(17, 2, 2, 1, BT.Bed)}
local ward, dining = zone(20, 4, 3, 0, BT.Bed), zone(21, 6, 3, 2, BT.Chair)
local drink = {pos = pos(7, 3, 1), flags = {}, stack_size = 4}
local site = {buildings = {{getContents = function() return {building_ids = {15, 20}} end}}}
local function key(x, y, z) return (z * 4096 + y) * 4096 + x end
local gates = {GATES = {scanned = true, inside = {}, entrances = {{porch = {[key(2, 2, 1)] = true}}}}, key = key}
for x = 1, 16 do for y = 1, 5 do gates.GATES.inside[key(x, y, 1)] = true end end
gates.tile = function(x, y, z)
    if W.unread == x or z ~= 1 or not gates.GATES.inside[key(x, y, z)] then return nil end
    return {shape = 'FLOOR', walk = true, liquid = W.blocked[x] == true, outside = false,
        hidden = false, feature = false, special = false, canopy = false}
end
local alert = {civ_alert_idx = 0}
local df = {global = {plotinfo = {alerts = alert}, world = {
    units = {active = {{id = 9, pos = pos(3, 2, 1)}}},
    buildings = {other = {ZONE_BEDROOM = rooms, ZONE_DINING_HALL = {dining}}, all = rooms},
    items = {other = {DRINK = {drink}}}}},
    building_type = BT, civzone_type = {[1] = 'Bedroom', [2] = 'DiningHall'},
    tile_building_occ = {None = 0, Passable = 1}}
local function read_only() W.writes = W.writes + 1; error('mutation during preview') end
local dfhack = {
    isMapLoaded = function() return true end,
    world = {getCurrentSite = function() return site end},
    persistent = {getSiteData = function(_, default) return default end, saveSiteData = read_only},
    buildings = {containsTile = function(z, x, y) return x == z.x1 and y == z.y1 end,
        findAtTile = function(p) if p.x == 8 then return W.door end end,
        findCivzonesAt = function(p)
            local found = {}
            for _, z in ipairs(rooms) do if p.x == z.x1 and p.y == z.y1 and p.z == z.z then found[#found + 1] = z end end
            return found
        end,
        isActive = function() return true end, markedForRemoval = function() return false end, setOwner = read_only},
    maps = {getTileFlags = function() return {}, {building = 0} end, canWalkBetween = function() return true end},
    items = {getContainer = function(it) return it.container end, getHolderUnit = function(it) return it.holder end},
    units = {getPosition = function(u) return u.pos.x, u.pos.y, u.pos.z end, teleport = read_only},
}
local mods = {}
mods['ai-gates'] = gates
mods['ai-util'] = {item_free = function(it) return not it.flags.forbid and not it.flags.trader end,
    item_pos = function(it) return it.pos.x, it.pos.y, it.pos.z end}
mods['ai-overseer-settings'] = {load_settings = function() return {} end,
    for_ai = function() return {traits = {welfare = W.welfare}} end}
mods['ai-society'] = {hospital_zones = function() return {ward} end}
mods['ai-threats'] = {load_state = function() return {cells = {}} end}
mods['ai-killers'] = {state = function() return {cells = {}} end}
mods['ai-court-rooms'] = {royal_zones = function() return {[14] = true} end}
local env = setmetatable({df = df, dfhack = dfhack, xyz2pos = pos, BRIDGE_VERSION = '0.110.0',
    ACTIONS_PART_LOCALS = {}, txt = tostring, int_in = function(n) return n end,
    reject = function(error) return {ok = false, rejected = true, error = error} end,
    reqscript = function(n) return assert(mods[n], n) end}, {__index = _G})
local function load_module(src, name)
    local script = setmetatable({}, {__index = env})
    assert(load(src, name, 't', script))()
    mods[name] = script
    return script
end
load_module(recovery, 'ai-recovery-rooms')
local h = load_module(homes, 'ai-homes')
local bridge = load_module(civic, 'civic')
W.ask = bridge.act_house_dwarves
W.preview = function() return W.ask{recovery_preview = true, dry_run = true} end
W.live = function() return W.ask{recovery_preview = true, house = 1} end
W.invalid = function() return W.ask{recovery_preview = 'true', house = 1} end
W.rooms, W.alert, W.drink, W.gates = rooms, alert, drink, gates.GATES
W.ordinary = function(dry)
    h.house = function(n, upgrade, dry, _, _, place) return {n = n, upgrade = upgrade, dry_run = dry, place = place} end
    return W.ask{house = 2, upgrade = 1, dry_run = dry, place = true}
end
W.lock_door = function(locked)
    W.door = {getType = function() return BT.Door end,
        door_flags = {forbidden = locked, operated_by_mechanisms = false, closed = true}}
end
return W
"""


def world():
    need_lua()
    from lupa.lua53 import LuaRuntime

    recovery = ROOT / "lua/ai-recovery-rooms.lua"
    return LuaRuntime(unpack_returned_tuples=True).execute(
        WORLD, module_src("ai-bridge-actions-civic.lua"), module_src("ai-homes.lua"),
        recovery.read_text(encoding="utf-8") if recovery.is_file() else "",
    )


@test("preview ranks empty finished rooms with three short routes and makes no changes")
def _():
    w = world()
    r = w.preview()
    assert r.ok is True and r.dry_run is True, dict(r)
    assert [room.id for room in r.rooms.values()] == [10, 11]
    assert (r.rooms[1].ward_steps, r.rooms[1].dining_steps, r.rooms[1].drink_steps) == (1, 3, 4)
    w.blocked[8] = True
    assert [room.id for room in w.preview().rooms.values()] == [10]
    w.blocked[8] = False
    w.lock_door(True)
    assert [room.id for room in w.preview().rooms.values()] == [10]
    w.lock_door(False)
    assert [room.id for room in w.preview().rooms.values()] == [10, 11]
    w.unread = 5
    assert not list(w.preview().rooms.values())
    assert w.writes == 0 and w.rooms[4].assigned_unit_id == 9


@test("preview stops on alarm, unread grounds, or no usable drink and ordinary housing keeps its arguments")
def _():
    w = world()
    assert w.live().rejected is True
    assert w.invalid().rejected is True
    w.alert.civ_alert_idx = 1
    assert w.preview().rejected is True
    w.alert.civ_alert_idx = None
    assert w.preview().rejected is True
    w.alert.civ_alert_idx = 0
    w.welfare = 49
    assert w.preview().rejected is True
    w.welfare = 50
    w.gates.scanned = False
    assert w.preview().rejected is True
    w.gates.scanned = True
    w.drink.flags.forbid = True
    assert not list(w.preview().rooms.values())
    w.drink.flags.forbid = False
    w.drink.holder = w.rooms[1]
    assert not list(w.preview().rooms.values())
    w.drink.holder = None
    w.drink.stack_size = 0
    assert not list(w.preview().rooms.values())
    for dry in (False, True):
        ordinary = w.ordinary(dry)
        assert (ordinary.n, ordinary.upgrade, ordinary.dry_run, ordinary.place) == (2, 1, dry, True)
    assert w.writes == 0


if __name__ == "__main__":
    finish()
