-- ai-util-doors: doors, hatches and the walk map: every door or hatch flag the
-- AI writes goes through lock_door / shut_door here, and DF is asked to redo
-- its walk map (repath, door_changed); and module_flags_reset (a module
-- DFHack refused as "Cannot be used as a module" read again next time).
--
-- (r9) A part of ai-util, not a script of its own: ai-util.lua loads it into
-- its own environment, so every name here is reqscript('ai-util').name and
-- the helpers defined there and in the parts before it are in reach.

if not PARTS then qerror('ai-util-doors is a part of ai-util; run ai-util') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-util-doors'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

-- --- doors, hatches and the walk map (0.105.47, J16) ------------------------------
--
-- Live 14 Nov (War-hold, the player: "the dwarves lock themselves in"): the
-- AI's two surface hatches were unlocked by a bare `door_flags.forbidden =
-- false` write and read open, yet the citizens' walk group (6712) still
-- reached no map-edge tile: DF doesn't redo its walk groups for a flag
-- written from Lua. world.reindex_pathfinding asks it to. So every place the
-- AI locks or unlocks a door or hatch, or sets one open or shut, does it
-- through lock_door / shut_door here, and anything else the AI changes
-- directly (a lever pulled at once) calls door_changed: DF is asked to redo
-- its walk map, once a game tick (one report or action is one tick: the
-- game stands still for a dfhack-run call). A pull by a dwarf's job goes
-- through DF and needs nothing. No other file writes these flags
-- (tests/test_r47_way_out.py greps for it).
REPATH = REPATH or {n = 0, writes = 0}

-- DF asked to redo its walk map (the field set, pcall'd), at most once a
-- tick. true if asked (now or already this tick). why: a word for the record.
function repath(why)
    local okt, t = pcall(abs_tick)
    t = okt and t or nil
    if t ~= nil and REPATH.tick == t and REPATH.ok then return true end
    local ok = pcall(function()
        if df.global.world.reindex_pathfinding == nil then error('no such field') end
        df.global.world.reindex_pathfinding = true
    end) == true
    REPATH.tick, REPATH.ok = t, ok
    if ok then
        REPATH.n = (REPATH.n or 0) + 1
        REPATH.last_tick, REPATH.why = t, why and tostring(why):sub(1, 40) or nil
    end
    return ok
end

-- A door, hatch, bridge or floodgate the AI changed directly: the walk map redone.
function door_changed(b, why)
    return repath(why)
end

-- (0.109.5) the AI's own last change of each door's lock since the load: id -> {locked, why, tick}
DOOR_LAST = DOOR_LAST or {}
function door_last(id) return DOOR_LAST[id] end

local function set_door_flag(b, name, v, why)
    v = v == true
    local ok, changed = pcall(function()
        if b.door_flags[name] == v then return false end
        b.door_flags[name] = v
        return true
    end)
    if ok and changed then
        REPATH.writes = (REPATH.writes or 0) + 1
        repath(why)
        if name == 'forbidden' then       -- (0.109.5) for ai-seal-doors: was it the AI that opened it?
            pcall(function() DOOR_LAST[b.id] = {locked = v, why = tostring(why or '?'):sub(1, 20), tick = abs_tick()} end)
        end
    end
    return ok and changed or false, ok
end

-- (0.105.115 item18) The doors of the werebeast moon cells while a cell is
-- locked: no other rule unlocks one. E, 25 Nov 07:31:55: Litast's cell was
-- locked and read unlocked 29 s later with no rule logged (the cell's doors
-- touch corridors, other rooms and entrances that the gate watcher, the
-- insane guard, the killers' cells, thirst and the unstick step also work).
-- ai-threats sets the list (hold_cell_doors) at each report and each
-- moon_cell; an unlock by any other `why` is refused (changed false, ok
-- false) and counted by who asked (cell_door_guard()). Only 'cell' (the
-- moon cell's own release) unlocks them.
CELL_HELD = CELL_HELD or {ids = {}, refused = {}, n = 0}

function hold_cell_doors(ids)
    local set = {}
    for id in pairs(type(ids) == 'table' and ids or {}) do
        local n = tonumber(id)
        if n then set[n] = true end
    end
    CELL_HELD.ids = set
end

function cell_door_held(b)
    local ok, id = pcall(function() return b.id end)
    return ok and id ~= nil and CELL_HELD.ids[id] == true or false
end

function cell_door_guard()
    local n = 0
    for _ in pairs(CELL_HELD.ids or {}) do n = n + 1 end
    return {held = n, refused = next(CELL_HELD.refused or {}) and CELL_HELD.refused or nil,
            last = CELL_HELD.last}
end

-- (r140 G7) The cavern seal's locked doors and hatches while the seal is
-- in place: no other rule unlocks one. B, 29 Nov 15:46: the seal locked door
-- 609 (the one way up from the cavern) three times, each time read "1 open"
-- again a minute later; a forgotten beast came up it and killed 21. ai-threats
-- sets the list (hold_seal_doors) at each seal call and watcher beat, and
-- clears it before the seal opens; an unlock by any other `why` than 'seal'
-- (or 'lure': a lure pocket opens its own cavern door on purpose, the beast
-- shut in behind it) is refused (changed false, ok false) and counted by who
-- asked (seal_door_guard()).
SEAL_HELD = SEAL_HELD or {ids = {}, refused = {}, n = 0}
-- (r140 verifier) a map unloaded (an earlier save loaded next): the seal's
-- list goes with it (ai-threats sets it again from the save's own record)
if dfhack and dfhack.onStateChange then   -- (in the game a userdata-wrapped event, not a table)
    pcall(function()
        dfhack.onStateChange['ai-util-seal-held'] = function(sc)
            if sc == SC_MAP_UNLOADED or sc == SC_WORLD_UNLOADED then SEAL_HELD.ids, SEAL_HELD.known, DOOR_LAST = {}, nil, {} end
        end
    end)
end

function hold_seal_doors(ids)
    local set = {}
    for id in pairs(type(ids) == 'table' and ids or {}) do
        local n = tonumber(id)
        if n then set[n] = true end
    end
    SEAL_HELD.ids, SEAL_HELD.known = set, true
end

function seal_door_held(b)
    local ok, id = pcall(function() return b.id end)
    return ok and id ~= nil and SEAL_HELD.ids[id] == true or false
end

function seal_door_guard()
    local n = 0
    for _ in pairs(SEAL_HELD.ids or {}) do n = n + 1 end
    return {held = n, refused = next(SEAL_HELD.refused or {}) and SEAL_HELD.refused or nil, last = SEAL_HELD.last}
end

-- Lock (true) or unlock (false) a door or hatch: (changed, ok). ok false:
-- the building or its flags couldn't be read or written (nothing changed).
function lock_door(b, locked, why)
    if not locked and not SEAL_HELD.known then
        -- (0.109.4) after a load the list was empty until the next seal call: F, 24 Dec 11:01:06, the well step
        -- unlocked a door of the standing seal, found open at 11:01:25 with a forgotten beast below. Read from the save first
        pcall(function() reqscript('ai-threats').hold_seal_doors() end)
    end
    if not locked and why ~= 'seal' and why ~= 'lure' and b and seal_door_held(b) then
        local w = tostring(why or '?'):sub(1, 20)
        SEAL_HELD.refused[w] = (SEAL_HELD.refused[w] or 0) + 1
        local okt, t = pcall(abs_tick)
        SEAL_HELD.last = {why = w, id = b.id, tick = okt and t or nil}
        return false, false
    end
    -- (0.115, on trial: caverns_far_rescue_on) the inner barrier of a far rescue: whoever is thirsty or stuck behind it, no other rule
    -- opens it while the cavern may be open below. (Read from the save: it holds after a load too)
    if not locked and b then
        local okf, held = pcall(function() return reqscript('ai-far-rescue').holds(b.id) end)
        if okf and held == true then return false, false end
    end
    if not locked and why ~= 'cell' and b and cell_door_held(b) then
        local w = tostring(why or '?'):sub(1, 20)
        CELL_HELD.refused[w] = (CELL_HELD.refused[w] or 0) + 1
        local okt, t = pcall(abs_tick)
        CELL_HELD.last = {why = w, id = b.id, tick = okt and t or nil}
        return false, false
    end
    return set_door_flag(b, 'forbidden', locked, why)
end

-- Set a door or hatch shut (true) or open (false) by its flag: (changed, ok).
function shut_door(b, closed, why) return set_door_flag(b, 'closed', closed, why) end

-- (0.115, on trial: gates_call_back_on) A bridge under way (its signal taken, not moved yet) told to stay as it is.
-- (The names are a bridge's own: df-structures 53.17-r1, df.building.xml:1166-1172; closing and opening are a floodgate's.)
-- Its tiles have not changed, so the walk map stays as well. True when it reads as standing still.
function bridge_still(b)
    return pcall(function() b.gate_flags.raising, b.gate_flags.lowering = false, false end)
        and not (b.gate_flags.raising or b.gate_flags.lowering)
end

-- What the report shows (the `way_out` section's `repaths`)
function repath_summary()
    return {n = REPATH.n or 0, writes = REPATH.writes or 0, last_tick = REPATH.last_tick, why = REPATH.why}
end

-- (0.105.51) DFHack's reqscript refused a module it read no `--@ module = true`
-- line in: "<name>: Cannot be used as a module". R3 (F, 14 Nov 22:52, the
-- industry section): the scripts were copied over while the game ran
-- (0.105.48 to 0.105.49) and DFHack read ai-builder.lua half written; it
-- keeps the flags it read until the file's time changes (whole seconds), so
-- a write within the same second left them wrong. err: the error text. The
-- module's cached flags are dropped (dfhack.lua's Script: flags_mtime,
-- _flags), so the next reqscript reads the file again. Returns the module's
-- name when it did, else nil.
function module_flags_reset(err)
    local name = type(err) == 'string' and err:match('([%w_%-/]+): Cannot be used as a module') or nil
    if not name then return nil end
    local ok = pcall(function()
        local path = dfhack.findScript(name)
        local sc = path and dfhack.internal.scripts[path]
        if not sc then error('not loaded') end
        sc.flags_mtime = nil
        sc._flags = {}
    end)
    return ok and name or nil
end
