"""Read-only recovery-bedroom preview through the normal housing action."""
from __future__ import annotations

import re

from harness import ROOT, finish, need_lua, test
from lua_modules_util import module_src

WORLD = r"""
local civic, homes, recovery, court, projects = ...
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
local site = {buildings = {{getContents = function()
    if W.unread_location then error('location unread') end
    return {building_ids = W.empty_locations and {} or {15, 20}}
end}}}
local function key(x, y, z) return (z * 4096 + y) * 4096 + x end
local gates = {GATES = {scanned = true, inside = {}, entrances = {{porch = {[key(2, 2, 1)] = true}}}}, key = key}
for x = 1, 16 do for y = 1, 5 do gates.GATES.inside[key(x, y, 1)] = true end end
local scanned_gates = gates.GATES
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
    tile_building_occ = {None = 0, Passable = 2, Dynamic = 7}}
local function read_only() W.writes = W.writes + 1; error('mutation during preview') end
local function site_data(key, default)
    if W.unread_key == key then error('site data unread') end
    return W[key] or default
end
local dfhack = {
    isMapLoaded = function() return true end,
    world = {getCurrentSite = function() return site end},
    persistent = {getSiteData = site_data, saveSiteData = read_only,
        getSiteDataString = function(key) if key == 'projects' then return W.project_raw end end},
    buildings = {containsTile = function(z, x, y) return x == z.x1 and y == z.y1 end,
        findAtTile = function(p) if p.x == 8 then return W.door end end,
        findCivzonesAt = function(p)
            local found = {}
            for _, z in ipairs(rooms) do if p.x == z.x1 and p.y == z.y1 and p.z == z.z then found[#found + 1] = z end end
            return #found > 0 and found or nil
        end,
        isActive = function() return true end, markedForRemoval = function() return false end, setOwner = read_only},
    maps = {getTileFlags = function(x) return {}, {building = W.dynamic and x == 8 and 7 or 0} end,
        canWalkBetween = function() return true end},
    items = {getContainer = function(it) return it.container end, getHolderUnit = function(it) return it.holder end},
    units = {getPosition = function(u) if not W.unread_occupants then return u.pos.x, u.pos.y, u.pos.z end end,
        teleport = read_only},
}
local mods = {}
mods['ai-gates'] = gates
mods['ai-util'] = {item_free = function(it) return not it.flags.forbid and not it.flags.trader end,
    item_pos = function(it) return it.pos.x, it.pos.y, it.pos.z end,
    site_get_status = function(key, default)
        local ok, value = pcall(site_data, key, default)
        return ok and value or default, ok
    end}
mods['ai-overseer-settings'] = {load_settings = function() return {} end,
    for_ai = function() return {traits = {welfare = W.welfare}} end}
mods['ai-society'] = {hospital_zones = function() return {ward} end}
mods['ai-threats'] = {STATE_KEY = 'threats', load_state = function() return {cells = {}} end}
mods['ai-killers'] = {SITE_KEY = 'killers', state = function() return {cells = {}} end}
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
local builder = load_module(projects, 'ai-builder')
local builder_util = {deep_copy = function(d) return d end}
builder.PROJECTS_KEY = 'projects'
builder.util_module = function() return builder_util end
builder.site_get = function(key)
    assert(key == 'projects')
    if W.unread_projects then return {}, false end
    if W.absent_projects then return {}, true end
    if W.legacy_projects then return {next_id = 2}, true end
    if W.malformed_list ~= nil then return {list = W.malformed_list}, true end
    local area = {x1 = 5, x2 = 5, y1 = 2, y2 = 2, z = 1}
    if W.bad_area == 'missing' then area = nil end
    if W.bad_area == 'scalar' then area = 'unknown' end
    if W.bad_area == 'partial' then area.z = nil end
    if W.bad_area == 'reversed' then area.x1 = 6 end
    local suite = {id = 1, summary = {royal = true}, area = area, phase = W.royal_phase or 'done'}
    return {list = W.empty_royal and {} or {suite}}, true
end
load_module(recovery, 'ai-recovery-rooms')
local royals = load_module(court, 'ai-court-rooms')
local suite_zones = royals.GAME.zones_in
royals.GAME.zones_in = function(area)
    if W.unread_royal then error('royal suite unread') end
    return suite_zones(area)
end
local h = load_module(homes, 'ai-homes')
local bridge = load_module(civic, 'civic')
W.ask = bridge.act_house_dwarves
W.preview = function() return W.ask{recovery_preview = true, dry_run = true} end
W.live = function() return W.ask{recovery_preview = true, house = 1} end
W.invalid = function() return W.ask{recovery_preview = 'true', house = 1} end
W.rooms, W.alert, W.drink, W.gates = rooms, alert, drink, gates.GATES
W.homes, W.royal_zones = h, royals.royal_zones
W.builder = builder
W.report_context = function() builder_util.REPORT_CTX = {} end
W.seed_unchecked_cache = function(raw) builder.PROJECTS_RAW_CACHE = {raw = raw, data = {list = {}}} end
W.reset_gates = function() gates.GATES = {scanned = false} end
W.rescan = function() gates.GATES = scanned_gates end
W.reservations = function(group, field, id) return {[group] = {{[field] = id}}} end
W.ordinary = function(dry)
    h.house = function(n, upgrade, dry, _, _, place)
        return {ok = true, n = n, upgrade = upgrade, dry_run = dry, place = place}
    end
    return W.ask{house = 2, upgrade = 1, dry_run = dry, place = true}
end
W.lock_door = function(locked, mechanism, closed)
    W.dynamic = true
    W.door = {getType = function() return BT.Door end,
        door_flags = {forbidden = locked, operated_by_mechanisms = mechanism == true, closed = closed ~= false}}
end
return W
"""


def world(lua=None):
    need_lua()
    from lupa.lua53 import LuaRuntime

    recovery = ROOT / "lua/ai-recovery-rooms.lua"
    lua = lua or LuaRuntime(unpack_returned_tuples=True)
    return lua.execute(
        WORLD, module_src("ai-bridge-actions-civic.lua"), module_src("ai-homes.lua"),
        recovery.read_text(encoding="utf-8") if recovery.is_file() else "", module_src("ai-court-rooms.lua"),
        (ROOT / "lua/ai-builder-projects.lua").read_text(encoding="utf-8"),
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
    w.lock_door(False, True)
    assert [room.id for room in w.preview().rooms.values()] == [10]
    w.lock_door(False, True, False)
    assert [room.id for room in w.preview().rooms.values()] == [10, 11]
    w.door.door_flags.operated_by_mechanisms = None
    assert [room.id for room in w.preview().rooms.values()] == [10]
    w.door.door_flags = None
    assert [room.id for room in w.preview().rooms.values()] == [10]
    w.door = None
    assert [room.id for room in w.preview().rooms.values()] == [10]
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


@test("preview refuses unread exclusions and distinguishes valid empty exclusions")
def _():
    for unread in ("unread_location", "unread_royal", "unread_projects", "unread_occupants"):
        w = world()
        w[unread] = True
        refusal = w.preview()
        assert refusal.rejected, (unread, dict(refusal))
        assert w.writes == 0
    for key in ("ai-overseer/calm-burrow", "threats", "killers"):
        w = world()
        w.unread_key = key
        refusal = w.preview()
        assert refusal.rejected, (key, dict(refusal))
        assert w.homes.held_rooms()[14] is True and w.writes == 0
    w = world()
    w.unread_location = True
    assert not list(w.homes.PART_LOCALS.location_zone_ids().values())
    w.unread_location = False
    w.unread_royal = True
    assert not list(w.royal_zones().values()) and not list(w.homes.held_rooms().values())
    w.unread_royal = False
    w.empty_royal = w.empty_locations = True
    assert set(room.id for room in w.preview().rooms.values()) == {10, 11, 14, 15}
    for key, group, member in (("ai-overseer/calm-burrow", "members", "room"),
                               ("threats", "cells", "zone"), ("killers", "cells", "zone")):
        w[key] = w.reservations(group, member, w.rooms[1].id)
        assert set(room.id for room in w.preview().rooms.values()) == {11, 14, 15}
        w[key] = None
    assert w.writes == 0


@test("numbered act and batch read the preview again after alarm, unload, and assignment")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    w = world(lua)
    lua_dir = ROOT / "lua"
    hygiene = (ROOT / "tests/test_hygiene_bridge.py").read_text(encoding="utf-8")
    harness = re.search(r'HARNESS = r"""(.*?)"""', hygiene, re.S).group(1)
    h = lua.execute(harness, module_src("ai-bridge.lua"), str(lua_dir))
    h.scripts["ai-homes"] = w.homes
    h.scripts["ai-action-book"] = lua.execute("""local src = ...
        local e = setmetatable({}, {__index = _G})
        assert(load(src, 'ai-action-book', 't', e))()
        return e""", module_src("ai-action-book.lua"))
    bridge = h.module()

    def ask(batch=False, version=bridge.BRIDGE_VERSION, **fields):
        a = lua.table_from({"type": "house_dwarves", "_n": "preview-1", "_v": version,
                            "recovery_preview": True, "dry_run": True, **fields})
        if batch:
            h.action = lua.table(a)
            return bridge.cmd_batch(lua.table("[]")).results[1]
        return h.act(bridge, a)

    assert [room.id for room in ask().rooms.values()] == [10, 11]
    w.alert.civ_alert_idx = 1
    assert ask(batch=True).rejected
    w.alert.civ_alert_idx = 0
    w.reset_gates()
    assert ask().rejected
    w.rescan()
    w.rooms[2].assigned_unit_id = 77
    latest = ask(batch=True)
    assert [room.id for room in latest.rooms.values()] == [10] and not latest.again
    assert ask(version="old").other_version and ask(batch=True, version="old").other_version
    w.ordinary(False)
    first = ask(recovery_preview=False, dry_run=False, house=2)
    again = ask(batch=True, recovery_preview=False, dry_run=False, house=5)
    assert first.n == again.n == 2 and again.again
    assert w.writes == 0 and w.rooms[2].assigned_unit_id == 77


@test("malformed saved project lists stay unreadable through cached and ordinary reads")
def _():
    for malformed in ("undecoded project list", False):
        w = world()
        w.malformed_list = malformed
        w.project_raw = "saved malformed list"
        w.seed_unchecked_cache(w.project_raw)
        assert not list(w.builder.load_projects().list.values())
        result = w.preview()
        assert result.rejected, (malformed, [r.id for r in result.rooms.values()])
        w.report_context()
        assert not list(w.builder.projects_read_only().list.values())
        data, read = w.builder.projects_read_only(True)
        assert read is False and not list(data.list.values())
        assert w.preview().rejected and w.writes == 0


@test("checked project reads refuse keyed and sparse lists without changing their ordinary keys")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    royal = lua.execute("return {id=1, summary={royal=true}, area={x1=5,x2=5,y1=2,y2=2,z=1}, phase='done'}")
    # DFHack decodes a JSON object key as a string and drops a null array element while keeping later indices.
    for key, value in (("1", royal), (2, royal), (1, "invalid project row")):
        w = world(lua)
        projects = lua.table_from({key: value})
        w.malformed_list = projects
        w.project_raw = "saved non-sequence"
        result = w.preview()
        assert result.rejected, (key, [room.id for room in result.rooms.values()])
        cached, readable = w.builder.projects_read_only(True)
        assert readable is False and list(cached.list.keys()) == [key]
        # The branch can be reloaded with a cache that checked only the outer table type.
        w.builder.PROJECTS_RAW_CACHE = lua.table_from({
            "raw": w.project_raw, "data": lua.table_from({"list": projects}), "list_readable": True,
        })
        assert list(w.builder.load_projects().list.keys()) == [key]
        w.report_context()
        plain = w.builder.projects_read_only()
        checked, readable = w.builder.projects_read_only(True)
        assert readable is False and lua.eval("rawequal")(plain, checked)
        assert list(plain.list.keys()) == [key]
        assert w.preview().rejected and w.writes == 0


@test("active royal projects need valid areas, while absent and empty records permit previews")
def _():
    for malformed in ("missing", "scalar", "partial", "reversed"):
        w = world()
        w.bad_area = malformed
        result = w.preview()
        assert result.rejected, (malformed, [r.id for r in result.rooms.values()])
        assert not list(w.royal_zones().values()) and w.writes == 0
    for empty in ("absent_projects", "legacy_projects", "empty_royal"):
        w = world()
        w[empty] = True
        data, read = w.builder.projects_read_only(True)
        assert read is True and not list(data.list.values())
        assert set(room.id for room in w.preview().rooms.values()) == {10, 11, 14}
    w = world()
    w.bad_area = "missing"
    w.royal_phase = "cancelled"
    assert set(room.id for room in w.preview().rooms.values()) == {10, 11, 14}
    assert w.writes == 0


if __name__ == "__main__":
    finish()
