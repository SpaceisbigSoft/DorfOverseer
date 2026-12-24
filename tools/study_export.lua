-- (0.109 s16) The game's half of tools/study_save.py: a fort read out whole, for study.
--
-- Only reads. It is no installed script: study_save.py runs it from its own folder, each call
-- one short slice, so the game never waits long:
--     dfhack-run lua "assert(loadfile([[...\study_export.lua]]))([[...\request.json]])"
-- The request: {"op":"check"|"calm"|"meta"|"tiles"|"list", "out":<file>, "cursor":N, "ms":N, "kind":<list>}.
-- The answer is one printed line of JSON; what was read goes into the file `out`, a JSON value a line,
-- the last line {"legend":...,"errors":...}. The caller keeps the place (`next`): nothing is kept here.
--
-- Every reader stands in its own pcall: a save of 2023 may lack what a newer one has. What could not be
-- read is counted under its name in `errors`, never guessed.
--
-- `calm` alone writes to the game: the pause, and DF's own autosave off, in memory, on the copy.

local json = require('json')
local ERR = {}

local function note(what, why)
    local e = ERR[what]
    if not e then ERR[what] = {n = 1, first = tostring(why):sub(1, 200)} else e.n = e.n + 1 end
end

-- f's value, or nil and a line in the errors
local function read(what, f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
    note(what, v)
end

local function try(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
end

local function utf(s)
    if s == nil then return nil end
    s = tostring(s)
    return try(dfhack.df2utf, s) or (s:gsub('[\128-\255]', '?'))
end

local function name_of(n, english)
    if n == nil then return nil end
    local s = try(function() return dfhack.translation.translateName(n, english) end)
        or try(function() return dfhack.TranslateName(n, english) end)
    s = utf(s)
    return s ~= '' and s or nil
end

local function enum(e, v)
    if v == nil then return nil end
    return try(function() return e[v] end) or v
end

-- a bitfield's set flags, by name (nil: none)
local function flags(bits, names)
    local out
    for _, k in ipairs(names) do
        local v = read('flag ' .. k, function() return bits[k] end)
        if v == true or (type(v) == 'number' and v ~= 0) then out = out or {} out[#out + 1] = k end
    end
    return out
end

local function ints(vec, max)
    if not vec then return nil end
    local out = {}
    for i = 0, math.min(#vec, max or 500) - 1 do out[#out + 1] = vec[i] end
    return #out > 0 and out or nil
end

-- names given a number for this call: the caller joins the calls' lists
local LEGEND, LEGEND_N = {}, {}
local function legend(name)
    local i = LEGEND[name]
    if not i then
        LEGEND_N[#LEGEND_N + 1] = name
        i = #LEGEND_N
        LEGEND[name] = i
    end
    return i
end

local MATS = {}
local function mat_code(t, i)
    if t == nil or t < 0 then return 0 end
    local key = t .. ':' .. tostring(i)
    local c = MATS[key]
    if c == nil then
        local m = read('material', function()
            local info = dfhack.matinfo.decode(t, i)
            return info and info:getToken()
        end)
        c = m and legend(utf(m)) or 0
        MATS[key] = c
    end
    return c
end

local function now_ms() return dfhack.getTickCount() end

local function tick_now() return df.global.cur_year * 403200 + df.global.cur_year_tick end

-- --- check and calm --------------------------------------------------------

local function check()
    local r = {ok = true, loaded = dfhack.isMapLoaded() and true or false}
    r.df = try(function() return dfhack.DF_VERSION or dfhack.getDFVersion() end)
    r.dfhack = try(function() return dfhack.VERSION or dfhack.getDFHackVersion() end)
    r.df_path = try(dfhack.getDFPath)
    if r.loaded then
        r.save_dir = utf(df.global.world.cur_savegame.save_dir)
        r.fort = try(dfhack.world.isFortressMode)
        r.tick = try(tick_now)
        r.paused = try(function() return df.global.pause_state end)
        r.blocks = try(function() return #df.global.world.map.map_blocks end)
    end
    return r
end

local function calm()
    df.global.pause_state = true
    local r = check()
    r.autosave = 'not read'
    pcall(function()
        df.global.d_init.feature.autosave = df.d_init_autosave.NONE
        r.autosave = df.global.d_init.feature.autosave == df.d_init_autosave.NONE and 'off' or 'still on'
    end)
    return r
end

-- --- the tiles --------------------------------------------------------------
-- tile_designation's bits (df-structures 53.17, df.d_basics.xml): the whole word is read once a tile.
-- `bits_ok` compares them with the named fields of real tiles first.
local BITS = {hidden = 9, light = 14, subterranean = 15, outside = 16, liquid_type = 21, water_table = 22,
              flow_forbid = 26, liquid_static = 27, feature_local = 28, feature_global = 29,
              water_stagnant = 30, water_salt = 31}
local function mask(...)
    local m = 0
    for _, k in ipairs({...}) do m = m | (1 << BITS[k]) end
    return m
end
local STATIC = mask('hidden', 'light', 'subterranean', 'outside', 'water_table', 'feature_local', 'feature_global')
    | (7 << 4)          -- a dig order standing there
local LIQUID = 7 | mask('liquid_type', 'flow_forbid', 'liquid_static', 'water_stagnant', 'water_salt')

local function bits_ok()
    local blocks = df.global.world.map.map_blocks
    local bad = {}
    for i = 0, #blocks - 1, math.max(1, #blocks // 40) do
        local d = blocks[i].designation[i % 16][(i * 7) % 16]
        local w = d.whole
        for k, bit in pairs(BITS) do
            local v = d[k]
            if type(v) == 'boolean' then v = v and 1 or 0 end
            if ((w >> bit) & 1) ~= v then bad[k] = true end
        end
        if (w & 7) ~= d.flow_size then bad.flow_size = true end
        if ((w >> 10) & 15) ~= d.geolayer_index then bad.geolayer_index = true end
        if ((w >> 17) & 15) ~= d.biome then bad.biome = true end
    end
    local out = {}
    for k in pairs(bad) do out[#out + 1] = k end
    return out
end

local M_LAYER, M_VEIN = 1, 2
local CLASS = {}
local function class_of(tt)
    local c = CLASS[tt]
    if c == nil then
        c = 0
        local m = read('tiletype', function() return df.tiletype_material[df.tiletype.attrs[tt].material] end)
        if m == 'STONE' or m == 'SOIL' then c = M_LAYER elseif m == 'MINERAL' then c = M_VEIN end
        CLASS[tt] = c
    end
    return c
end

local function inorganic(i)
    return read('inorganic', function() return df.global.world.raws.inorganics.all[i].id end)
end

local function layer_code(bx, by, bz, x, y, biome, geo, cache)
    local key = biome * 16 + geo
    local c = cache[key]
    if c == nil then
        c = 0
        local id = read('layer stone', function()
            local rx, ry = dfhack.maps.getTileBiomeRgn(bx + x, by + y, bz)
            if type(rx) == 'table' or type(rx) == 'userdata' then rx, ry = rx.x, rx.y end
            local region = try(dfhack.maps.getRegionBiome, rx, ry) or dfhack.maps.getRegionBiome(xy2pos(rx, ry))
            return inorganic(df.world_geo_biome.find(region.geo_index).layers[geo].mat_index)
        end)
        if id then c = legend(utf(id)) end
        cache[key] = c
    end
    return c
end

-- values[1..256] as {value, how many, value, how many ...}; a block all of one value: that value alone
local function rle(v)
    local out, last, n = {}, v[1], 0
    for i = 1, 256 do
        if v[i] == last then n = n + 1
        else
            out[#out + 1] = last
            out[#out + 1] = n
            last, n = v[i], 1
        end
    end
    if #out == 0 then return tostring(last) end
    out[#out + 1] = last
    out[#out + 1] = n
    return '[' .. table.concat(out, ',') .. ']'
end

local function tile_block(b)
    local p = b.map_pos
    local bx, by, bz = p.x, p.y, p.z
    local T, D, veins = {}, {}, nil
    local tiles, desig = b.tiletype, b.designation
    for x = 0, 15 do T[x], D[x] = tiles[x], desig[x] end
    local t, s, l, m, f = {}, {}, {}, {}, nil
    local cache, i = {}, 0
    for y = 0, 15 do
        for x = 0, 15 do
            i = i + 1
            local tt, w = T[x][y], D[x][y].whole
            t[i], s[i] = tt, w & STATIC
            if w & 7 ~= 0 then
                l[i] = w & LIQUID
                f = f or {}
                f[i] = true
            else
                l[i] = 0
            end
            local c, code = class_of(tt), 0
            if c == M_VEIN then
                if not veins then
                    veins = {}
                    read('veins', function()
                        for _, ev in ipairs(b.block_events) do
                            if df.block_square_event_mineralst:is_instance(ev) then
                                local rows = {}
                                for r = 0, 15 do rows[r] = ev.tile_bitmask.bits[r] end
                                veins[#veins + 1] = {rows = rows, id = ev.inorganic_mat}
                            end
                        end
                    end)
                end
                for k = #veins, 1, -1 do
                    if (veins[k].rows[y] >> x) & 1 == 1 then
                        local v = veins[k]
                        if not v.code then
                            local id = inorganic(v.id)
                            v.code = id and legend(utf(id)) or 0
                        end
                        code = v.code
                        break
                    end
                end
            elseif c == M_LAYER then
                code = layer_code(bx, by, bz, x, y, (w >> 17) & 15, (w >> 10) & 15, cache)
            end
            m[i] = code
        end
    end
    local flow = '0'
    if f then
        flow = read('liquid flow', function()
            local F, LF = {}, b.liquid_flow
            for x = 0, 15 do F[x] = LF[x] end
            local out, k = {}, 0
            for y = 0, 15 do
                for x = 0, 15 do
                    k = k + 1
                    out[k] = f[k] and F[x][y].whole or 0
                end
            end
            return rle(out)
        end) or '0'
    end
    local bf = b.flags
    local fl = 0
    if try(function() return bf.update_liquid end) then fl = fl | 1 end
    if try(function() return bf.has_aquifer end) then fl = fl | 2 end
    return ('[%d,%d,%d,%s,%s,%s,%s,%s,%d,%d,%d]'):format(bx, by, bz, rle(t), rle(s), rle(l), rle(m), flow, fl,
        try(function() return b.local_feature end) or -1, try(function() return b.global_feature end) or -1)
end

-- --- buildings ---------------------------------------------------------------

local function general_ref(item, kind)
    local t = df.general_ref_type[kind]
    for _, ref in ipairs(item.general_refs) do
        if ref:getType() == t then
            local id = try(function() return ref.building_id end)
            if id and id >= 0 then return id end
            local b = ref:getBuilding()
            if b then return b.id end
        end
    end
end

-- the buildings a lever or plate works: through the mechanisms in it
local function targets(b)
    local out, seen = {}, {}
    for _, item in ipairs(b.linked_mechanisms) do
        local id = general_ref(item, 'BUILDING_HOLDER') or general_ref(item, 'BUILDING_TRIGGERTARGET')
        if id and id ~= b.id and not seen[id] then seen[id] = true out[#out + 1] = id end
    end
    return #out > 0 and out or nil
end

local GATE = {'closed', 'closing', 'opening'}
local DOOR = {'forbidden', 'closed', 'operated_by_mechanisms', 'taken_by_invaders'}
local function gate_state(b) return {state = flags(b.gate_flags, GATE)} end
local function door_state(b) return {state = flags(b.door_flags, DOOR)} end
local function facing(b) return enum(df.screw_pump_direction, b.direction) end

local PARTS = {
    Trap = function(b)
        local r = {sub = enum(df.trap_type, b.trap_type), pulled = b.state, targets = targets(b)}
        if r.sub == 'PressurePlate' then
            r.plate = read('plate', function()
                local p, out = b.plate_info, {}
                for _, k in ipairs({'unit_min', 'unit_max', 'water_min', 'water_max', 'magma_min', 'magma_max',
                                    'track_min', 'track_max'}) do out[k] = p[k] end
                out.on = flags(p.flags, {'units', 'water', 'magma', 'citizens', 'resets', 'track'})
                return out
            end)
        elseif r.sub == 'TrackStop' then
            r.stop = read('track stop', function()
                local p = b.track_stop_info
                return {friction = p.friction, dump = p.track_flags.use_dump, dx = p.dump_x_shift, dy = p.dump_y_shift}
            end)
        end
        return r
    end,
    ScrewPump = function(b) return {dir = facing(b), by_hand = b.pump_manually, energy = b.pump_energy} end,
    Rollers = function(b) return {dir = facing(b), speed = b.speed} end,
    GearAssembly = function(b) return {state = flags(b.gear_flags, {'disengaged'})} end,
    AxleHorizontal = function(b) return {dir = b.is_vertical and 'NS' or 'EW'} end,
    WaterWheel = function(b) return {dir = b.is_vertical and 'NS' or 'EW', turns = b.gives_power} end,
    Windmill = function(b) return {ox = b.orient_x, oy = b.orient_y, turns = b.is_working} end,
    Bridge = function(b)
        return {dir = b.direction == -1 and 'Retracting' or ({[0] = 'Left', 'Right', 'Up', 'Down'})[b.direction],
                state = flags(b.gate_flags, {'raised', 'raising', 'lowering'})}
    end,
    Floodgate = gate_state, GrateFloor = gate_state, GrateWall = gate_state, BarsFloor = gate_state,
    BarsVertical = gate_state, Door = door_state, Hatch = door_state,
    Well = function(b) return {bucket_z = b.bucket_z} end,
    Workshop = function(b)
        local r = {sub = enum(df.workshop_type, b.type), used = b.times_used}
        if r.sub == 'Custom' then
            r.custom = read('custom workshop', function() return utf(df.building_def.find(b.custom_type).code) end)
        end
        return r
    end,
    Furnace = function(b) return {sub = enum(df.furnace_type, b.type), used = b.times_used} end,
    SiegeEngine = function(b) return {sub = enum(df.siegeengine_type, b.type), dir = tostring(b.facing)} end,
    FarmPlot = function(b)
        return {crops = {b.plant_id[0], b.plant_id[1], b.plant_id[2], b.plant_id[3]}}
    end,
    Stockpile = function(b)
        local r = {number = b.stockpile_number}
        r.groups = flags(b.settings.flags, {'animals', 'food', 'furniture', 'corpses', 'refuse', 'stone', 'ammo',
            'coins', 'bars_blocks', 'gems', 'finished_goods', 'leather', 'cloth', 'wood', 'weapons', 'armor', 'sheet'})
        r.links = read('pile links', function()
            local l, out, any = b.links, {}, false
            for _, k in ipairs({'give_to_pile', 'take_from_pile', 'give_to_workshop', 'take_from_workshop'}) do
                local ids = {}
                for _, x in ipairs(l[k]) do ids[#ids + 1] = x.id end
                if #ids > 0 then out[k], any = ids, true end
            end
            return any and out or nil
        end)
        r.boxes = read('pile boxes', function()
            return {b.storage.max_barrels, b.storage.max_bins, b.storage.max_wheelbarrows}
        end)
        r.links_only = read('pile flag', function() return b.stockpile_flag.use_links_only end)
        return r
    end,
    Civzone = function(b)
        local r = {sub = enum(df.civzone_type, b.type), number = b.zone_num}
        r.active = read('zone active', function() return b.spec_sub_flag.active end)
        r.owner = read('zone owner', function()
            local u = b.assigned_unit_id >= 0 and df.unit.find(b.assigned_unit_id)
            return u and utf(dfhack.units.getProfessionName(u)) or nil
        end)
        r.units = read('zone units', function() return #b.assigned_units > 0 and #b.assigned_units or nil end)
        if r.sub == 'Pond' then
            r.fill = read('pond', function() return b.zone_settings.pond.flag.keep_filled end)
        end
        r.place = b.location_id >= 0 and b.location_id or nil
        return r
    end,
}
local SHAPED = {Stockpile = true, Civzone = true, FarmPlot = true, RoadDirt = true, RoadPaved = true}

-- the tiles of a building that fills less than its box, one string of 0 and 1 a row (nil: all of it)
local function extent(b)
    local r = b.room
    local e = r.extents
    if not e then return nil end
    local w, h = b.x2 - b.x1 + 1, b.y2 - b.y1 + 1
    if r.width ~= w or r.height ~= h or r.x ~= b.x1 or r.y ~= b.y1 then
        w, h = r.width, r.height
    end
    if w * h > 60000 then error('a shape of ' .. w .. 'x' .. h .. ' left out') end
    local rows, full = {}, true
    for y = 0, h - 1 do
        local row = {}
        for x = 0, w - 1 do
            local v = e[y * w + x]
            v = type(v) == 'number' and v or (df.building_extents_type[v] or 0)
            if v == 0 then full = false end
            row[#row + 1] = v == 0 and '0' or '1'
        end
        rows[#rows + 1] = table.concat(row)
    end
    if full and w == b.x2 - b.x1 + 1 and h == b.y2 - b.y1 + 1 then return nil end
    return {x = r.x, y = r.y, rows = rows}
end

local function building(b)
    local kind = df.building_type[b:getType()]
    local r = {id = b.id, type = kind, x1 = b.x1, y1 = b.y1, x2 = b.x2, y2 = b.y2, z = b.z, cx = b.centerx, cy = b.centery}
    r.mat = read('building material', function() return mat_code(b.mat_type, b.mat_index) end)
    r.name = read('building name', function() return b.name ~= '' and utf(b.name) or nil end)
    if kind ~= 'Stockpile' and kind ~= 'Civzone' then
        read('build stage', function()
            local s, m = b:getBuildStage(), b:getMaxBuildStage()
            if s < m then r.unbuilt = s .. '/' .. m end
        end)
    end
    r.machine = try(function() return b.machine.machine_id end)
    if r.machine and r.machine < 0 then r.machine = nil end
    local part = PARTS[kind]
    if part then
        local more = read(kind, part, b)
        for k, v in pairs(more or {}) do r[k] = v end
    end
    if SHAPED[kind] then r.shape = read('shape of ' .. kind, extent, b) end
    -- the zones it stands in, by id
    if kind ~= 'Civzone' then
        r.zones = read('zones of a building', function()
            local ids = {}
            for _, z in ipairs(b.relations) do ids[#ids + 1] = z.id end
            return #ids > 0 and ids or nil
        end)
    end
    return r
end

-- --- the other lists -----------------------------------------------------------

local LISTS = {
    buildings = {function() return df.global.world.buildings.all end, building},
    constructions = {function() return df.global.world.event.constructions end, function(c)
        return {c.pos.x, c.pos.y, c.pos.z, mat_code(c.mat_type, c.mat_index), try(function() return c.item_type end) or -1,
                try(function() return c.original_tile end) or -1, try(function() return c.flags.reinforced end) and 1 or 0}
    end},
    engravings = {function() return df.global.world.event.engravings end, function(e)
        return {e.pos.x, e.pos.y, e.pos.z, e.flags.floor and 1 or 0, try(function() return e.quality end) or -1}
    end},
    machines = {function() return df.global.world.machines.all end, function(m)
        local parts = {}
        for _, c in ipairs(m.components) do parts[#parts + 1] = {c.building_id, ints(c.connections, 12)} end
        return {id = m.id, power = m.cur_power, need = m.min_power, parts = parts,
                state = flags(m.flags, {'active', 'frozen'})}
    end},
    burrows = {function() return df.global.plotinfo.burrows.list end, function(b)
        local r = {id = b.id, name = utf(b.name), units = read('burrow units', function() return #b.units end)}
        r.blocks = read('burrow tiles', function()
            local out = {}
            for n, block in ipairs(dfhack.burrows.listBlocks(b)) do
                if n > 4000 then note('burrow tiles', 'more than 4000 blocks: the rest left out') break end
                local p, rows = block.map_pos, {}
                for y = 0, 15 do
                    local row = 0
                    for x = 0, 15 do
                        if dfhack.burrows.isAssignedBlockTile(b, block, x, y) then row = row | (1 << x) end
                    end
                    rows[#rows + 1] = row
                end
                out[#out + 1] = {p.x, p.y, p.z, rows}
            end
            return out
        end)
        return r
    end},
    squads = {function()
        local out = {}
        local ent = df.historical_entity.find(df.global.plotinfo.group_id)
        for _, id in ipairs(ent.squads) do out[#out + 1] = df.squad.find(id) end
        return out
    end, function(s)
        local r = {id = s.id}
        r.name = utf(try(function() return s.alias end))
        if not r.name or r.name == '' then r.name = name_of(try(function() return s.name end), true) end
        r.men = read('squad men', function()
            local n = 0
            for _, p in ipairs(s.positions) do if p.occupant >= 0 then n = n + 1 end end
            return n
        end)
        r.rooms = read('squad rooms', function()
            local out = {}
            for _, x in ipairs(s.rooms) do
                out[#out + 1] = {id = x.building_id, use = flags(x.mode, {'sleep', 'train', 'indiv_eq', 'squad_eq'})}
            end
            return #out > 0 and out or nil
        end)
        return r
    end},
    locations = {function() return dfhack.world.getCurrentSite().buildings end, function(l)
        local r = {id = l.id, kind = enum(df.abstract_building_type, l:getType())}
        r.name = name_of(try(function() return l:getName() end) or try(function() return l.name end), true)
        local c = try(function() return l:getContents() end) or try(function() return l.contents end)
        if c then
            r.zones = read('location zones', function() return ints(c.building_ids) end)
            r.value = try(function() return c.location_value end)
            r.tier = try(function() return c.location_tier end)
        end
        return r
    end},
    routes = {function() return df.global.plotinfo.hauling.routes end, function(h)
        local r = {id = h.id, name = utf(h.name), carts = read('route carts', function() return #h.vehicle_ids end), stops = {}}
        for _, s in ipairs(h.stops) do
            local st = {id = s.id, name = utf(s.name), x = s.pos.x, y = s.pos.y, z = s.pos.z}
            st.piles = read('stop piles', function()
                local out = {}
                for _, l in ipairs(s.stockpiles) do
                    out[#out + 1] = {id = l.building_id, use = flags(l.mode, {'take', 'give'})}
                end
                return #out > 0 and out or nil
            end)
            st.go = read('stop conditions', function()
                local out = {}
                for _, c in ipairs(s.conditions) do
                    out[#out + 1] = {dir = ({[0] = 'North', 'South', 'East', 'West'})[c.direction] or c.direction,
                                     how = ({[0] = 'Push', 'Ride', 'Guide'})[c.mode] or c.mode,
                                     load = c.load_percent, wait = c.timeout}
                end
                return #out > 0 and out or nil
            end)
            r.stops[#r.stops + 1] = st
        end
        return r
    end},
    features = {function()
        local out = {}
        local fs = df.global.world.features
        for i = 0, #fs.map_features - 1 do out[#out + 1] = {f = fs.map_features[i], i = i, fs = fs} end
        return out
    end, function(x)
        return {index = x.i, kind = enum(df.feature_type, x.f:getType()),
                layer = enum(df.layer_type, x.f.start_depth), seen = try(function() return x.f.flags.Discovered end) and true or false,
                rx = try(function() return x.fs.feature_x[x.i] end), ry = try(function() return x.fs.feature_y[x.i] end),
                loc = try(function() return x.fs.feature_local_idx[x.i] end),
                glob = try(function() return x.fs.feature_global_idx[x.i] end)}
    end},
}

-- --- the fort as a whole ----------------------------------------------------------

local function meta()
    local r = {}
    r.save_dir = utf(df.global.world.cur_savegame.save_dir)
    r.versions = {df = check().df, dfhack = check().dfhack}
    r.saved_by = read('the save\'s own version', function() return df.global.version end)
    r.size = read('map size', function()
        local m = df.global.world.map
        return {x = m.x_count, y = m.y_count, z = m.z_count, region_z = m.region_z, blocks = #m.map_blocks}
    end)
    r.date = {year = df.global.cur_year, tick = df.global.cur_year_tick}
    local site = read('site', function() return dfhack.world.getCurrentSite() end)
    r.fort = site and name_of(site.name, false)
    r.fort_english = site and name_of(site.name, true)
    r.world = read('world name', function() return name_of(df.global.world.world_data.name, true) end)
    r.citizens = read('citizens', function() return #dfhack.units.getCitizens(true) end)
    r.adults = read('adults', function()
        local n = 0
        for _, u in ipairs(dfhack.units.getCitizens(true)) do if dfhack.units.isAdult(u) then n = n + 1 end end
        return n
    end)
    r.age = read('fort age', function() return df.global.plotinfo.fortress_age end)
    r.wealth = read('wealth', function()
        local out = {}
        for k, v in pairs(df.global.plotinfo.tasks.wealth) do
            if type(v) == 'number' then out[tostring(k)] = v end
        end
        return out
    end)
    r.excavated = read('excavated', function() return df.global.plotinfo.tasks.excavated_tiles end)
    r.artifacts = read('artifacts', function() return df.global.plotinfo.tasks.num_artifacts end)
    r.bits_wrong = read('designation bits', bits_ok)
    -- each tile type: name, shape, material, special, direction
    r.tiletypes = {}
    for id, nm in ipairs(df.tiletype) do
        local ok, row = pcall(function()
            local a = df.tiletype.attrs[id]
            return {nm, df.tiletype_shape[a.shape], df.tiletype_material[a.material], df.tiletype_special[a.special],
                    tostring(a.direction or '')}
        end)
        if ok then r.tiletypes[tostring(id)] = row else note('tiletype', row) end
    end
    r.lists = {}
    for k, l in pairs(LISTS) do r.lists[k] = read('list ' .. k, function() return #l[1]() end) or -1 end
    return r
end

-- --- one slice -----------------------------------------------------------------

-- items cursor.. of `list` written one a line until `ms` is over (at least one); next (nil: done), total, written
local function slice(file, list, visit, what, cursor, ms)
    local start, n, i = now_ms(), 0, cursor
    local base = #list > 0 and list[0] == nil and 1 or 0    -- a Lua table counts from 1, a DF list from 0
    while i < #list do
        local ok, line = pcall(visit, list[i + base])
        if ok and line then
            file:write(line, '\n')
            n = n + 1
        else
            note(what, line)
        end
        i = i + 1
        if now_ms() - start >= ms then break end
    end
    return i < #list and i or nil, #list, n
end

local function run(q)
    if q.op == 'check' then return check() end
    if q.op == 'calm' then return calm() end
    if not dfhack.isMapLoaded() then return {ok = false, error = 'no map is loaded'} end
    if type(q.save) ~= 'string' or utf(df.global.world.cur_savegame.save_dir) ~= q.save then
        return {ok = false, error = 'another save is loaded: ' .. tostring(utf(df.global.world.cur_savegame.save_dir))}
    end
    if df.global.pause_state ~= true then return {ok = false, error = 'the game is not paused'} end
    local r = {ok = true, tick = tick_now()}
    local file = assert(io.open(q.out, 'w'))
    local ok, err = pcall(function()
        if q.op == 'meta' then
            file:write(json.encode(meta(), {pretty = false}), '\n')
        elseif q.op == 'tiles' then
            r.next, r.total, r.n = slice(file, df.global.world.map.map_blocks, tile_block, 'block', q.cursor or 0, q.ms or 300)
        elseif q.op == 'list' then
            local l = LISTS[q.kind]
            if not l then error('no list called ' .. tostring(q.kind)) end
            local items = read('list ' .. q.kind, l[1])
            if items then
                r.next, r.total, r.n = slice(file, items, function(x)
                    return json.encode(l[2](x), {pretty = false})
                end, q.kind, q.cursor or 0, q.ms or 300)
            else
                r.unread = true
            end
        else
            error('unknown op ' .. tostring(q.op))
        end
        local last = {errors = ERR}
        if #LEGEND_N > 0 then last.legend = LEGEND_N end
        file:write(json.encode(last, {pretty = false}), '\n')
    end)
    file:close()
    if not ok then return {ok = false, error = tostring(err):sub(1, 400)} end
    return r
end

local path = ...
local ok, r = pcall(function()
    local f = assert(io.open(path, 'r'))
    local text = f:read('*a')
    f:close()
    return run(json.decode(text))
end)
if not ok then r = {ok = false, error = tostring(r):sub(1, 400)} end
print((json.encode(r, {pretty = false}):gsub('[\128-\255]+', '?')))
