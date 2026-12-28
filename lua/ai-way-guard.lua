-- (fix2way, 29 Nov) The cavern way's gate opened for its drawbridge's builders
-- (ai-cavern-way open_for_bridge, kept under 60 KB): when it may open, and
-- for how long.
--
-- The 0.105.141 re-verification: with Shoreperplex loose in Cavern1 and the
-- caverns not sealed (the recall's wait, a seal that can't lock, a lure
-- holding the way's door), the gate opened for the builders, the gate rules
-- shut it ("Shoreperplex is in the caverns"), and it opened again the next
-- cycle: open and shut on alternate cycles with a beast about. Now:
--   * blocked(st): no opening while an uncaged great beast stands on a
--     cavern tile (any layer: the caverns aren't sealed against it yet) or a
--     lure holds the way's door open;
--   * an opening lasts at most OPEN_MAX_TICKS (about 2 game days) while the
--     build or link isn't done (over(): the way shuts it, paused), then the
--     next opening waits REOPEN_AFTER_TICKS (paused_wait()).
--
--   blocked(st, beasts, held)   why the gate may not open for the builders, or nil
--   over(d, t)                  true: the builders' opening has lasted long enough
--   paused_wait(d, t)           why the next opening waits, or nil
--@module = true

OPEN_MAX_TICKS = 2 * 1200        -- the builders' opening at most this long at a stretch
REOPEN_AFTER_TICKS = 2 * 1200    -- then shut this long before the next opening

local function beasts_now()
    local ok, l = pcall(function() return reqscript('ai-lure').great_beasts() end)
    return ok and type(l) == 'table' and l or {}
end

local function held_now()
    local ok, h = pcall(function() return reqscript('ai-lure').held_open() end)
    return ok and type(h) == 'table' and h or {}
end

-- (0.111) a beast that whole levels of rock part from the way's cavern
local function apart(b)
    local ok, v = pcall(function()
        local d = reqscript('ai-util').site_get(reqscript('ai-cavern-way').SITE_KEY, {})
        return reqscript('ai-cavern-apart').beast(b, d)
    end)
    return ok and v == true
end

-- beasts: ai-lure great_beasts() rows; held: ai-lure held_open() (both read
-- here when nil). st: ai-cavern-way's status (its door).
function blocked(st, beasts, held)
    for _, b in ipairs(beasts or beasts_now()) do
        if type(b) == 'table' and b.cavern and not b.caged and not apart(b) then
            return ('%s is in the caverns: the drawbridge\'s builders wait'):format(tostring(b.name or 'a great beast'))
        end
    end
    local door = type(st) == 'table' and st.door and st.door.id
    if door and (held or held_now())[door] then
        return 'a lure holds the way\'s door open: the drawbridge\'s builders wait'
    end
    return nil
end

function over(d, t)
    if type(d) ~= 'table' or d.open_for ~= 'build' then return false end
    local since = tonumber(d.opened_tick)
    return since ~= nil and (tonumber(t) or 0) - since >= OPEN_MAX_TICKS
end

function paused_wait(d, t)
    local p = type(d) == 'table' and tonumber(d.build_paused) or nil
    if not p then return nil end
    local left = REOPEN_AFTER_TICKS - ((tonumber(t) or 0) - p)
    if left > 0 then
        return ('the gate was open %d days for the drawbridge\'s builders: shut %d more tick(s)')
            :format(OPEN_MAX_TICKS // 1200, left)
    end
    return nil
end

-- (0.105.145) C 29 Nov: the traps rule had put a cage or weapon trap on every tile of
-- the way's tunnel, so its drawbridge was refused for good ("the tunnel's first tile
-- takes no drawbridge") and a forgotten beast broke the door and came up the column.
-- A trap that isn't a lever on the bridge's tile p is taken down (the traps rule now
-- leaves the way's own tiles alone): the step's answer, or nil when there is none.
function clear_trap(p, dry_run)
    local ok, b = pcall(dfhack.buildings.findAtTile, xyz2pos(p.x, p.y, p.z))
    if not ok or not b then return nil end
    local okt, ty = pcall(function() return df.building_type[b:getType()] end)
    local okl, lever = pcall(function() return b.trap_type == df.trap_type.Lever end)
    if not okt or ty ~= 'Trap' or (okl and lever) then return nil end
    if dry_run then return {ok = true, dry_run = true, stage = 'bridge_clearing'} end
    local marked, id = false, b.id                       -- (0.118) read first: a trap not built yet is freed at once
    pcall(function() marked = dfhack.buildings.markedForRemoval(b) end)
    if not marked and not pcall(dfhack.buildings.deconstruct, b) then
        return {ok = false, error = "the trap on the tunnel's first tile would not come down"}
    end
    return {ok = true, stage = 'bridge_clearing', trap_id = id, waiting = marked or nil}
end

-- (0.119) A door kept for the way's cavern end. The War-hold, 250 to 254: its last tile waited 1,028 days for a door in
-- store, while 95 were made and hung elsewhere: buildingplan gives each to a level that waits. So once the last tile is
-- all that is left, the first free door seen is set aside (forbidden: buildingplan passes it over) and is hung there by name;
-- it is let go when the way no longer needs it.
DOOR_KEY = 'ai-overseer/way-door'
KEEPS = {breach = true, breaching = true, breach_unmark = true, door = true}
DOORS = {
    item = function(id) return df.item.find(id) end,
    all = function() return df.global.world.items.other.DOOR end,
    build = function(it, p)
        return require('dfhack.buildings').constructBuilding{type = df.building_type.Door, pos = xyz2pos(p.x, p.y, p.z), items = {it}}
    end,
}
local function util() return reqscript('ai-util') end

-- The door set aside, still there and free but for our own mark; or nil.
function kept_door()
    local id = tonumber(util().site_get(DOOR_KEY, {}).id)
    local it = id and DOORS.item(id) or nil
    return it and it.flags.forbid and util().item_free(it, {forbid = true}) and it or nil
end

-- One set aside, or let go, as the way's state asks. Returns it.
function keep_door(state)
    local it = kept_door()
    if not KEEPS[state] then
        if it then it.flags.forbid = false end
        if util().site_get(DOOR_KEY, {}).id then util().site_put(DOOR_KEY, {}) end
        return nil
    end
    if it then return it end
    for _, d in ipairs(DOORS.all()) do
        if util().item_free(d) then
            d.flags.forbid = true
            util().site_put(DOOR_KEY, {id = d.id})
            return d
        end
    end
end

-- The kept door hung at p: true; false: none is kept, or the game would not (then it is let go for the plan placed instead).
function lay_door(p)
    local ok, done = pcall(function()
        local it = kept_door()
        if not it then return false end
        it.flags.forbid = false
        util().site_put(DOOR_KEY, {})
        return DOORS.build(it, p) and true or false
    end)
    return ok and done
end
