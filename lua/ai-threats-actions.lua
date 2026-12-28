-- ai-threats-actions: what the fort does: fire_guard, the prisoners' room, the moon cell
-- (0.105.119: seal_cavern and the creatures that breathe fire in ai-threats-seal).
--
-- (r8) A part of ai-threats, not a script of its own: ai-threats.lua loads it
-- into its own environment, so every name here is reqscript('ai-threats').name
-- and the names defined there are in reach.

if not PART_LOCALS then qerror('ai-threats-actions is a part of ai-threats; run ai-threats') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-threats-actions'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local report_units, outside_at = PART_LOCALS.report_units, PART_LOCALS.outside_at      -- (0.119) cages_in
local U, report_citizens, now_tick, name_of, save_state, unkey, is, citizens, fire_points, each_job, changed, okey, watcher_held, lure_open_ids = PART_LOCALS.U, PART_LOCALS.report_citizens, PART_LOCALS.now_tick, PART_LOCALS.name_of, PART_LOCALS.save_state, PART_LOCALS.unkey, PART_LOCALS.is, PART_LOCALS.citizens, PART_LOCALS.fire_points, PART_LOCALS.each_job, PART_LOCALS.changed, PART_LOCALS.okey, PART_LOCALS.watcher_held, PART_LOCALS.lure_open_ids   -- (r8) the hub's and earlier parts' locals

-- --- actions ---------------------------------------------------------------------

-- Fire: restricted traffic round each fire (only tiles at Normal, kept in
-- the save) and the jobs beside it taken off (at most max_jobs: DF gives
-- back a designation's job, so it's done again while the fire burns);
-- lift: those tiles back to Normal.
-- (0.105.41) A tile the AI painted High or Low (lua/ai-traffic.lua) is
-- restricted as a Normal one is, and lifted back to what the AI painted.
local function traffic_painted(x, y, z, memo)
    local ok, v = pcall(function() return reqscript('ai-traffic').ai_value(x, y, z, memo) end)
    return ok and v or nil
end

function fire_guard(radius, max_jobs, lift, dry_run)
    local d = load_state()
    local memo = {}
    if lift then
        local n = 0
        for _, k in ipairs(d.fire.tiles) do
            local x, y, z = unkey(k)
            pcall(function()
                local des = dfhack.maps.getTileFlags(x, y, z)
                if des and des.traffic == df.tile_traffic.Restricted then
                    if not dry_run then des.traffic = traffic_painted(x, y, z, memo) or df.tile_traffic.Normal end
                    n = n + 1
                end
            end)
        end
        if not dry_run then
            d.fire.tiles = {}
            save_state(d)
        end
        return {ok = true, lifted = n, dry_run = dry_run or nil}
    end
    local pts = fire_points()
    if #pts == 0 then return {ok = false, rejected = true, nothing_to_do = true, error = 'no fire burns now'} end
    local have = {}
    for _, k in ipairs(d.fire.tiles) do have[k] = true end
    local marked = 0
    for _, k in ipairs(fire_tiles(pts, radius, FIRE_MAX_TILES)) do
        if not have[k] then
            local x, y, z = unkey(k)
            pcall(function()
                local des = dfhack.maps.getTileFlags(x, y, z)
                if des and (des.traffic == df.tile_traffic.Normal
                            or (des.traffic ~= df.tile_traffic.Restricted
                                and des.traffic == traffic_painted(x, y, z, memo))) then
                    if not dry_run then
                        des.traffic = df.tile_traffic.Restricted
                        table.insert(d.fire.tiles, k)
                        have[k] = true
                    end
                    marked = marked + 1
                end
            end)
        end
    end
    local found = {}
    pcall(function()
        each_job(function(j)
            local okp, p = pcall(function() return j.pos end)
            local okt, jt = pcall(function() return df.job_type[j.job_type] end)
            if okp and p and p.x >= 0 and okt and fire_job_ok(jt) and near_any(p.x, p.y, p.z, pts, radius) then
                table.insert(found, j)
                if #found >= max_jobs then return false end
            end
        end)
    end)
    local removed = 0
    if not dry_run then
        for _, j in ipairs(found) do
            if pcall(dfhack.job.removeJob, j) then removed = removed + 1 end
        end
        save_state(d)
    end
    return {ok = true, fires = #pts, restricted = marked, jobs_removed = dry_run and #found or removed,
            dry_run = dry_run or nil}
end

-- (0.105.0 review) the jobs the fire guard may take off: digging, building
-- (constructions and buildings) and hauling. Never eating, drinking,
-- sleeping, fetching the wounded or any care.
-- (ConstructX jobs other than ConstructBuilding are workshop crafts: kept)
local FIRE_JOB_PREFIX = {'Dig', 'Carve', 'Store', 'Haul', 'Bring', 'Remove', 'Dump'}
local FIRE_JOB_EXACT = {ConstructBuilding = true, DetailWall = true, DetailFloor = true, SmoothWall = true,
                        SmoothFloor = true, DestroyBuilding = true, StoreItemInHospital = false}
local FIRE_JOB_NEVER = {Eat = true, Drink = true, Drink2 = true, Sleep = true, RecoverWounded = true,
                        DiagnosePatient = true, ImmobilizeBreak = true, DressWound = true, CleanPatient = true,
                        Surgery = true, Suture = true, SetBone = true, PlaceInTraction = true,
                        BringCrutch = true, ApplyCast = true, GiveFood = true, GiveWater = true,
                        BringItemToPatient = true, Rest = true, SeekInfant = true}
function fire_job_ok(jt)
    if type(jt) ~= 'string' or FIRE_JOB_NEVER[jt] then return false end
    if FIRE_JOB_EXACT[jt] ~= nil then return FIRE_JOB_EXACT[jt] end
    for _, p in ipairs(FIRE_JOB_PREFIX) do
        if jt:sub(1, #p) == p then return true end
    end
    return false
end

local function interior_floor(x, y, z)
    local ok, yes = pcall(function()
        local tt = dfhack.maps.getTileType(x, y, z)
        if not tt then return false end
        local a = df.tiletype.attrs[tt]
        if df.tiletype_shape[a.shape] ~= 'FLOOR' then return false end
        local des = dfhack.maps.getTileFlags(x, y, z)
        if not des or des.outside or des.hidden or des.flow_size > 0 then return false end
        if des.feature_global or des.feature_local then return false end      -- not in a cavern
        if dfhack.buildings.findAtTile(xyz2pos(x, y, z)) then return false end
        return dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) ~= 0
    end)
    return ok and yes or false
end

-- A cage room: an animal stockpile (where full cages go) on free floor
-- inside the fort, near where most citizens are, 3x3.
function prisoner_room(dry_run)
    local cit = citizens()
    if #cit == 0 then return {ok = false, error = 'no citizens'} end
    local byz = {}
    for _, p in ipairs(cit) do
        if not p.outside then byz[p.z] = byz[p.z] or {} table.insert(byz[p.z], p) end
    end
    local z, best = nil, 0
    for zz, l in pairs(byz) do if #l > best then z, best = zz, #l end end
    if not z then return {ok = false, error = 'no citizen is inside the fort'} end
    local xs, ys = {}, {}
    for _, p in ipairs(byz[z]) do table.insert(xs, p.x) table.insert(ys, p.y) end
    table.sort(xs) table.sort(ys)
    local cx, cy = xs[(#xs + 1) // 2], ys[(#ys + 1) // 2]
    local spot = find_rect(function(x, y) return interior_floor(x, y, z) end, cx, cy, 30, 3, 3)
    if not spot then return {ok = false, error = 'no free 3x3 floor inside the fort near the dwarves'} end
    local out = {ok = true, x = spot.x, y = spot.y, z = z, dry_run = dry_run or nil}
    local qf = reqscript('quickfort')
    local function put(dry)
        local ok, stats = pcall(qf.apply_blueprint, {mode = 'place', data = {[z] = {[spot.y] = {[spot.x] = 'a(3x3)'}}},
                                                     pos = {x = 0, y = 0, z = 0}, command = 'run', dry_run = dry})
        return ok and stats and stats.place_designated and stats.place_designated.value > 0
    end
    if not put(true) then return {ok = false, error = ('the game would not take a stockpile at x%d y%d'):format(spot.x, spot.y)} end
    if dry_run then return out end
    if not put(false) then return {ok = false, error = 'the game refused the cage stockpile'} end
    pcall(function()
        local b = dfhack.buildings.findAtTile(xyz2pos(spot.x, spot.y, z))
        if b and b:getType() == df.building_type.Stockpile then b.name = 'AI prisoners' end
    end)
    return out
end

-- (0.119) The full cages lying outside forbidden, let go: the haulers bring them to the cage room. 28 Dec, the armies' forts: every
-- caught enemy lay on his trap's tile forbidden and without a job for one to four seasons, a cage room ready inside; the next
-- siege had one of them loose and in the fort (Utes, 24 Granite 258; Aban, Sandstone 258). No code of the AI forbids them.
CAGES_IN_MAX = 9
function cages_in(dry_run)
    local out = {ok = true, n = 0, cages = {}, dry_run = dry_run or nil}
    for _, u in ipairs(report_units()) do
        if out.n >= CAGES_IN_MAX then break end
        pcall(function()
            if not u.flags1.caged or not dfhack.units.isActive(u) or dfhack.units.isDead(u) or dfhack.units.isCitizen(u)
                    or not (dfhack.units.isInvader(u) or dfhack.units.isDanger(u)) then return end
            local cage = dfhack.units.getContainer(u)
            local f = cage.flags
            if not f.forbid or f.in_building or f.in_inventory or f.in_job or f.dump or f.trader then return end
            local x, y, z = dfhack.items.getPosition(cage)
            if not x or not outside_at(x, y, z) then return end
            if not dry_run then f.forbid = false end
            out.n = out.n + 1
            table.insert(out.cages, {unit = u.id, item = cage.id, x = x, y = y, z = z})
        end)
    end
    if out.n == 0 then return {ok = false, rejected = true, error = 'no full cage lies forbidden outside'} end
    return out
end

local function burrow_named(name, make)
    for _, b in ipairs(df.global.plotinfo.burrows.list) do
        if tostring(b.name) == name then return b end
    end
    if not make then return nil end
    local b = df.burrow:new()
    b.id = df.global.plotinfo.burrows.next_id
    df.global.plotinfo.burrows.next_id = b.id + 1
    b.name = name
    df.global.plotinfo.burrows.list:insert('#', b)
    return b
end

-- (0.105.115 item24) the werebeast cells behind drawbridges (lua/ai-werecells.lua)
local function W() return reqscript('ai-werecells') end
local function were_zone(key)
    local ok, z = pcall(function()
        local c = W().find(key)
        return c and W().zone_of(c)
    end)
    return ok and z or nil
end

-- (0.106 weres) the vault cells: rock and a wall, run by the watcher in ai-feat-weres
local function V() return reqscript('ai-feat-weres') end

function zone_by_id(id)      -- (R37) global: the report's cell_pos
    if type(id) == 'string' and id:sub(1, 6) == 'vault:' then
        local ok, z = pcall(function() return V().zone(id) end)
        return ok and z or nil
    end
    -- (0.105.119 item31) a side cell dug for a cursed dwarf: its key
    if type(id) == 'string' and id:sub(1, 4) == 'dig:' then
        local rec = load_state().digs[id]
        return type(rec) == 'table' and rec.ready and W().side_zone(id, rec) or nil
    end
    if type(id) == 'string' then return were_zone(id) end   -- (item24) a were cell's key
    for _, b in ipairs(df.global.world.buildings.all) do
        if b.id == id then return b end
    end
end

local function in_zone(z, x, y, zz)
    if zz ~= z.z or x < z.x1 or x > z.x2 or y < z.y1 or y > z.y2 then return false end
    -- (item24) a were cell's or (item31) a side cell's box: a plain table. (0.105.119
    -- item31) A DF zone is userdata and `z.were` on it threw ("Cannot read field
    -- building_civzonest.were"), so since 0.105.115 cell_room saw no jail or bedroom
    -- at all: A, 25 Nov 16:33-16:44, 39 calls "no jail zone or free bedroom" with 2 jails
    if type(z) == 'table' then return true end
    local ok, yes = pcall(dfhack.buildings.containsTile, z, x, y)
    return not ok or yes
end

-- (0.105.0 review) a tile on the zone or beside one of its own tiles (not
-- just in the ring round its bounding box: a bedroom need not be square)
function touches_zone(inz, x, y)
    for dy = -1, 1 do
        for dx = -1, 1 do
            if inz(x + dx, y + dy) then return true end
        end
    end
    return false
end

-- The doors and hatches on a zone's edge (its tiles and the tiles touching them).
local function zone_doors(z)
    local out = {}
    local function inz(x, y) return in_zone(z, x, y, z.z) end
    for y = z.y1 - 1, z.y2 + 1 do
        for x = z.x1 - 1, z.x2 + 1 do
            if touches_zone(inz, x, y) then pcall(function()
                local b = dfhack.buildings.findAtTile(xyz2pos(x, y, z.z))
                if b and (b:getType() == df.building_type.Door or b:getType() == df.building_type.Hatch) then
                    out[b.id] = b
                end
            end) end
        end
    end
    return out
end

-- (0.106 weres) c is the baby of the mother uid: it goes where she goes (a cursed
-- mother "waited" for ever, her baby being "someone else in the cell"; the
-- owner's word: the two are held together)
local function own_baby(c, uid)
    local ok, yes = pcall(function() return dfhack.units.isBaby(c) and c.relationship_ids.Mother == tonumber(uid) end)
    return ok and yes == true
end

-- (0.105.0 review) another citizen in the zone (never locked in with a werebeast)
local function other_in_zone(z, uid)
    local ok, yes = pcall(function()
        for _, c in ipairs(report_citizens(true)) do
            if c.id ~= uid and in_zone(z, c.pos.x, c.pos.y, c.pos.z) and not own_baby(c, uid) then return true end
        end
        return false
    end)
    return not ok or yes
end

-- A room for a cell: a jail zone, else a free bedroom; the nearest to pos,
-- never one another cell holds.
-- (0.105.76, verifier) only a room with a door to lock (a doorless room was
-- "locked" with no door: the beast held by its burrow alone); the werebeast's
-- own bedroom too (a fort without a jail or a free bedroom had no cell)
-- a floor tile of the cell a dwarf can stand on (no building but the zone
-- and its bed, chest or cabinet), the zone's own walk group: nil if none
local CELL_FURNITURE = {Bed = true, Box = true, Cabinet = true, Chair = true, Table = true}
function cell_spot(z)
    local best
    for y = z.y1, z.y2 do
        for x = z.x1, z.x2 do
            if not best and in_zone(z, x, y, z.z) then pcall(function()
                local tt = dfhack.maps.getTileType(x, y, z.z)
                local a = tt and df.tiletype.attrs[tt]
                if not a or df.tiletype_shape[a.shape] ~= 'FLOOR' then return end
                local p = xyz2pos(x, y, z.z)
                if dfhack.maps.getWalkableGroup(p) == 0 then return end
                local b = dfhack.buildings.findAtTile(p)
                if b and b:getType() ~= df.building_type.Civzone
                        and not CELL_FURNITURE[df.building_type[b:getType()]] then return end
                best = p
            end) end
        end
    end
    return best
end

local SPARE_KINDS = {Office = true, Tomb = true, Bedroom = true}
SPARE_MAX_TILES = 36

-- (R37) the nearest ready were cell nobody holds or stands in (one cursed dwarf each)
local function ready_were_room(pos, taken, uid)
    local best, bd
    pcall(function()
        local links = W().lever_links()
        for _, c in ipairs(W().cells()) do
            pcall(function()
                local z = W().zone_of(c)
                if taken[z.id] or not W().ready(c, links) or other_in_zone(z, uid) then return end
                local dd = math.abs(z.x1 - pos.x) + math.abs(z.y1 - pos.y) + 3 * math.abs(z.z - pos.z)
                if not bd or dd < bd then best, bd = z, dd end
            end)
        end
    end)
    return best
end

local function cell_room(pos, taken, uid, d)
    local best, bd, bkind
    local function try(z, were, kind, alone)
        pcall(function()
            if taken[z.id] then return end
            local dd = math.abs(z.x1 - pos.x) + math.abs(z.y1 - pos.y) + 3 * math.abs(z.z - pos.z)
            if bd and dd >= bd then return end
            if not were and next(zone_doors(z)) == nil then return end
            if alone and other_in_zone(z, uid) then return end
            best, bd, bkind = z, dd, kind
        end)
    end
    local function each(list, fn) pcall(function() for _, z in ipairs(list) do fn(z) end end) end
    local other = df.global.world.buildings.other
    -- (0.105.115 item24) a were cell first: built, its lever linked, its bridge
    -- down, nobody inside (a changed werebeast breaks doors; a raised bridge holds)
    local zw = ready_were_room(pos, taken, uid)
    if zw then return zw, 'were' end
    each(other.ZONE_DUNGEON, function(z) try(z, false, 'jail') end)
    if best then return best, bkind end
    each(other.ZONE_BEDROOM, function(z)
        if z.assigned_unit_id == -1 or (uid and z.assigned_unit_id == uid) then try(z, false, 'bedroom') end
    end)
    if best then return best, bkind end
    -- (0.105.119 item31) any other room with a door to lock: an office, a tomb,
    -- another's bedroom (nobody inside: never locked in with them), or a side
    -- cell dug for this before; small rooms only (no hall)
    each(other.ANY_ZONE, function(z)
        local okk, k = pcall(function() return df.civzone_type[z.type] end)
        if okk and SPARE_KINDS[k] and (z.x2 - z.x1 + 1) * (z.y2 - z.y1 + 1) <= SPARE_MAX_TILES then
            try(z, false, 'room', true)
        end
    end)
    for key, rec in pairs(d and d.digs or {}) do
        if type(rec) == 'table' and rec.ready then try(W().side_zone(key, rec), false, 'side', true) end
    end
    if best then return best, bkind end
    -- (item31) a were cell dug but not lockable yet (its lever unlinked, its
    -- bridge not built): its burrow holds them, and it is locked once linked
    pcall(function()
        for _, c in ipairs(W().cells()) do
            local z = W().zone_of(c)
            if not taken[z.id] and cell_spot(z) then try(z, true, 'were_open', true) end
        end
    end)
    return best, bkind
end

-- (0.105.40b fix) The doors ai-insane holds locked for the insane: {id = true}.
local function insane_held()
    local ok, ids = pcall(function() return reqscript('ai-insane').held_ids() end)
    return ok and type(ids) == 'table' and ids or {}
end

-- (0.105.40b fix 2) The doors the threats rules have taken over and will
-- open themselves: the werebeast cells' locked doors (c.doors) and the
-- cavern seal's (locked, or shut by their lever). ai-insane drops its lock
-- on one of these without opening it; a door the rules only could need
-- (claimed_doors) it frees as usual, or it would stay locked for good.
function adopted_doors()
    local d = load_state()
    local out = {}
    for _, c in pairs(d.cells) do
        if type(c) == 'table' then
            for _, id in ipairs(type(c.doors) == 'table' and c.doors or {}) do out[tonumber(id) or id] = true end
        end
    end
    for id in pairs(seal_holds(d).ids) do out[id] = true end
    return out
end

-- (0.105.40b fix) The doors and hatches the threats rules hold or could
-- need: the werebeast cells' (those they locked, and every door of a cell's
-- room), the cavern seal's (locked, or shut by their lever), the openings on
-- record (the ways down to the caverns the seal locks), and the entrances'
-- the gate watcher holds shut now. ai-insane never locks one of these (only
-- 'don't lock'; what it drops unopened is adopted_doors).
function claimed_doors()
    local d = load_state()
    local out = {}
    for _, c in pairs(d.cells) do
        if type(c) == 'table' then
            for _, id in ipairs(type(c.doors) == 'table' and c.doors or {}) do out[tonumber(id) or id] = true end
            pcall(function()
                local z = c.zone and zone_by_id(c.zone)
                if z then for id in pairs(zone_doors(z)) do out[id] = true end end
            end)
        end
    end
    for id in pairs(seal_holds(d).ids) do out[id] = true end
    for _, o in pairs(d.openings) do
        if type(o) == 'table' and o.x and o.y and o.z then
            pcall(function()
                local b = dfhack.buildings.findAtTile(xyz2pos(o.x, o.y, o.z))
                if b then out[b.id] = true end
            end)
        end
    end
    for id in pairs(watcher_held()) do out[id] = true end
    -- (0.105.115 item24) the were cells' bridges and levers: never opened by another rule
    pcall(function() for id in pairs(W().piece_ids()) do out[id] = true end end)
    return out
end

-- (0.105.103) a cell's doors still locked in the game: every door on its
-- record there and forbidden. E, 24 Nov 14:00: three cells on record as
-- locked had their doors unlocked. A cell whose doors aren't held counts as
-- not locked, and is locked again.
function cell_doors_held(c)
    if type(c) == 'table' and c.kind == 'vault' then
        local ok, yes = pcall(function() return V().key_shut(c.zone) end)
        return ok and yes == true
    end
    -- (0.105.115 item24) a were cell is held by its raised bridge
    if type(c) == 'table' and c.kind == 'were' then
        local ok, up = pcall(function()
            local wc = W().find(c.zone)
            return wc and W().cell_state(wc).raised
        end)
        return (ok and up) and true or false
    end
    if type(c) ~= 'table' or type(c.doors) ~= 'table' or #c.doors == 0 then return false end
    for _, id in ipairs(c.doors) do
        local b = df.building.find(tonumber(id) or id)
        local ok, f = pcall(function() return b.door_flags.forbidden end)
        if not (b and ok and f) then return false end
    end
    return true
end

-- (0.105.103) who else stands in a werebeast's locked cell: names (at most
-- 3). E, 24 Nov 08:31: two killed inside Urvad's locked cell, no rule had
-- unlocked the door (ai-feat-weres lock_watch now logs each lock lost).
function cell_others(c, uid, txt)
    if type(c) ~= 'table' or not c.zone then return nil end
    local z = type(c.zone) == 'string' and zone_by_id(c.zone) or df.building.find(c.zone)
    if not z then return nil end
    local out = {}
    pcall(function()
        for _, u in ipairs(report_citizens(true)) do
            if tostring(u.id) ~= tostring(uid) and in_zone(z, u.pos.x, u.pos.y, u.pos.z) and #out < 3 and not own_baby(u, uid) then
                table.insert(out, name_of(u, txt))
            end
        end
    end)
    return #out > 0 and out or nil
end

-- (0.105.115 item18) the doors of every locked cell, handed to ai-util's
-- door guard: no other rule unlocks them (lock_door refuses its unlock)
function hold_cell_doors(d)
    local ids = {}
    for _, c in pairs((d or load_state()).cells or {}) do
        if type(c) == 'table' and c.locked then
            for _, id in ipairs(type(c.doors) == 'table' and c.doors or {}) do
                local n = tonumber(id)
                if n then ids[n] = true end
            end
        end
    end
    pcall(function() U.hold_cell_doors(ids) end)
    return ids
end

-- (0.105.115 item18) A cursed dwarf confined: the cell's burrow is their only
-- one (the others kept on its record to give back; never "AI near gates": its
-- list has them no more). DF's civilian alarm sends every civilian to its own
-- burrows, so the move below (CELL_MOVE_TICKS) gets them in at last.
CELL_MOVE_TICKS = 1200        -- a day placed and still outside: moved in
CELL_SWAP_AFTER = 3           -- (0.105.136) moves refused for another dwarf inside: another room
local NEAR = 'AI near gates'
local function confine(u, c)
    local own = CELL_PREFIX .. tostring(u.id)
    c.burrows_left = type(c.burrows_left) == 'table' and c.burrows_left or {}
    local n = 0
    pcall(function()
        for _, b in ipairs(df.global.plotinfo.burrows.list) do
            if tostring(b.name) ~= own then
                local okm, member = pcall(dfhack.burrows.isAssignedUnit, b, u)
                if okm and member and pcall(dfhack.burrows.setAssignedUnit, b, u, false) then
                    -- (not given back)
                    if b.name == NEAR then pcall(function() reqscript('ai-near-gates').forget({u}) end) else table.insert(c.burrows_left, b.id) end
                    n = n + 1
                end
            end
        end
    end)
    return n
end

-- the burrows a released dwarf was taken out of, given back (those still there)
local function unconfine(u, c)
    if not u or type(c.burrows_left) ~= 'table' then return end
    for _, bid in ipairs(c.burrows_left) do
        pcall(function()
            for _, b in ipairs(df.global.plotinfo.burrows.list) do
                if b.id == tonumber(bid) and b.name ~= NEAR then dfhack.burrows.setAssignedUnit(b, u, true) end
            end
        end)
    end
end

-- (0.105.115 item18) Moved into the cell at once (DFHack's units.teleport: a
-- direct move, not a walk; the same call the caravans' 'edge' step uses):
-- a cursed dwarf placed CELL_MOVE_TICKS ago and still outside, or any once
-- the brain says the change is close (move_in). Never one in beast form, in
-- a fight, caged or chained; never with anyone else in the cell. Their job is
-- dropped first (ai-util drop_job) so they don't walk off to it.
-- Returns true when moved, or nil and why not.
-- (R30b) DFHack's units.teleport sets the
-- position and leaves the unit's path (unit.path) as it was: DF walks the unit
-- on along the old path's next steps from wherever it stands, out through the
-- wall. The old path and its goal dropped (DF finds a new one, inside).
function drop_path(u)
    local ok = pcall(function()
        local pp = u.path.path
        pp.x:resize(0); pp.y:resize(0); pp.z:resize(0)
        u.path.dest.x, u.path.dest.y, u.path.dest.z = -30000, -30000, -30000
        pcall(function() u.path.goal = df.unit_path_goal.None end)
    end)
    return ok
end

local function move_in(u, z, uid)
    if changed(u) then return nil, 'in beast form' end
    local okf, fight = pcall(function() return u.opponent.unit_id ~= -1 end)
    if okf and fight then return nil, 'in a fight' end
    local okc, held = pcall(function() return u.flags1.caged or u.flags1.chained end)
    if okc and held then return nil, 'caged' end
    if other_in_zone(z, uid) then return nil, 'someone else in the cell' end
    local p = cell_spot(z)
    if not p then return nil, 'no floor in the cell to stand on' end
    pcall(function() U.drop_job(u, true) end)
    local ok, done = pcall(dfhack.units.teleport, u, p)
    if not ok or done == false then return nil, 'the move was refused: ' .. tostring(done):sub(1, 60) end
    drop_path(u)
    return true
end

-- a cell's own door locks taken off (never one locked before the cell)
function unlock_cell(c)
    local was = {}
    for _, id in ipairs(type(c.pre) == 'table' and c.pre or {}) do was[tostring(id)] = true end
    for _, id in ipairs(type(c.doors) == 'table' and c.doors or {}) do
        if not was[tostring(id)] then pcall(function()
            local b = df.building.find(tonumber(id) or id)
            if b then U.lock_door(b, false, 'cell') end
        end) end
    end
end

-- (0.106 weres) a room or bridge cell left for a vault: doors, burrow and bridge given back
function undo_cell(uid, c, u)
    unlock_cell(c)
    pcall(function()
        local b = burrow_named(CELL_PREFIX .. tostring(uid), false)
        if b then
            if u then dfhack.burrows.setAssignedUnit(b, u, false) end
            dfhack.burrows.clearTiles(b)
        end
    end)
    if u then unconfine(u, c) end
    if c.kind ~= 'were' then return true end
    local ok, down = pcall(function() local wc = W().find(c.zone) return not wc or W().set_raised(wc, false, false) end)
    return ok and down == true       -- false: the bridge is still up (the caller tries again)
end

-- (0.105.119 item34/31) is the cell's dwarf inside it? true, false, or nil (can't tell)
function cell_has(c, u)
    if type(c) ~= 'table' or not c.zone or not u then return nil end
    local ok, yes = pcall(function()
        local z = zone_by_id(c.zone)
        if not z then return nil end
        return in_zone(z, u.pos.x, u.pos.y, u.pos.z)
    end)
    if ok then return yes end
    return nil
end

-- (R30b) Is the cell's werebeast held by stone and a raised bridge now? A
-- were cell on record as locked, its bridge raised and still, its shell
-- sealed (ai-werecells sealed: wall all round, roof above), DF's walk map
-- parting the cell from the lever's tile in front of it (joined false, not
-- unread), and the dwarf inside it: `sealed` in the report, no squad is sent.
function cell_sealed(c, u)
    if type(c) == 'table' and c.kind == 'vault' and u then
        local ok, yes = pcall(function() return V().holds(u.id, u) end)
        return ok and yes == true
    end
    if type(c) ~= 'table' or c.kind ~= 'were' or not c.locked or c.reserved or not u then return false end
    local ok, yes = pcall(function()
        local wc = W().find(c.zone)
        if not wc then return false end
        local st = W().cell_state(wc)
        if not st.raised or st.moving or st.joined then return false end
        if W().sealed(wc) ~= true then return false end
        if W().joined(wc) ~= false then return false end
        return cell_has(c, u) == true
    end)
    return ok and yes == true
end

-- (r33a) A were cell (kind 'were') whose drawbridge can't hold anyone now:
-- no bridge on its doorway (never built, or gone), no lever, not built, or
-- the cell itself gone from the AI's levels. The reason, or nil (worked as a
-- were cell; B, 26 Nov: a dead one's record never cleared). Can't tell: nil.
function were_unworkable(c)
    if type(c) ~= 'table' or c.kind ~= 'were' then return nil end
    local ok, why = pcall(function()
        local wc = W().find(c.zone)
        if not wc then return 'the cell is gone' end
        local st = W().cell_state(wc)
        if type(st) ~= 'table' or st.built then return nil end     -- built: both stand there
        if not st.bridge_id then return 'no drawbridge on the cell\'s doorway' end
        if not st.lever_id then return 'no lever in front of the cell' end
        return 'the cell\'s bridge or lever is not built'
    end)
    return ok and why or nil
end

-- (0.112) moon_cell is in ai-threats-cells.lua, loaded right after this file.

-- (0.105.119) seal_cavern and the fire breathers: in ai-threats-seal.lua (loaded
-- after it), which takes this part's insane_held back
-- (0.112) the others for ai-threats-cells
PART_LOCALS.burrow_named, PART_LOCALS.W, PART_LOCALS.in_zone, PART_LOCALS.zone_doors, PART_LOCALS.other_in_zone, PART_LOCALS.ready_were_room, PART_LOCALS.cell_room, PART_LOCALS.confine, PART_LOCALS.unconfine, PART_LOCALS.move_in, PART_LOCALS.insane_held = burrow_named, W, in_zone, zone_doors, other_in_zone, ready_were_room, cell_room, confine, unconfine, move_in, insane_held
