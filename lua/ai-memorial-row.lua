--@ module = true
-- Places the memorials the burial and slab rules already provide.
VERSION_MARK = '0.110.0'

local ORTHO = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}

function key(x, y, z) return x .. ':' .. y .. ':' .. z end

-- Plan pockets against a straight outer wall, leaving the full hall in front.
-- The chosen side and slot order are saved with the project, including turns.
function layout(L, dig_rect)
    local function floor(x, y) return L.tiles[x] and L.tiles[x][y] end
    local b = L.bounds
    local used, best = {}, nil
    for _, c in ipairs(L.build) do used[c.x .. ':' .. c.y] = true end
    for _, side in ipairs({-1, 1}) do
        local y = side == -1 and b.y1 or b.y2
        local first, door
        for x = math.max(2, b.x1), b.x2 + 1 do
            if floor(x, y) then
                first = first or x
                door = door or (not used[x .. ':' .. y] and floor(x, y - side))
            else
                local width = first and x - first or 0
                if door and width >= 3 and (not best or width > best.width) then
                    best = {x = first, y = y + side, side = side, width = width}
                end
                first, door = nil, nil
            end
        end
    end
    if not best then return end
    dig_rect(L, best.x, best.y, best.width, 1)
    local row = {}
    for x = best.x + 1, best.x + best.width - 2, 2 do
        local y = best.y + best.side
        table.insert(row, {x = x, y = y})
        dig_rect(L, x, y, 1, 1)
    end
    L.summary.memorial_recesses = row
end

local function soldier_at_death(u, hf, year, group)
    local army = reqscript('ai-military')
    local current = u.military.squad_id
    local active, former = df.histfig_entity_link_squadst, df.histfig_entity_link_former_squadst
    local figure = df.historical_figure.find(hf)
    local excludes_current = false
    for _, link in ipairs(figure and figure.entity_links or {}) do
        if group ~= nil and link.entity_id == group then
            if former and former:is_instance(link) then
                -- Former links have years only. A discharge in the year of
                -- death alone does not say which happened first.
                if link.start_year >= 0 and link.start_year <= year and link.end_year > year then return true end
                if current == link.squad_id then excludes_current = true end
            elseif active and active:is_instance(link) and link.start_year >= 0 then
                if link.start_year <= year then
                    if current == link.squad_id then return true end
                    local sq = army.fort_squad(link.squad_id)
                    local pos = sq and sq.positions[link.squad_position]
                    if pos and pos.occupant == hf then return true end
                elseif current == link.squad_id then
                    excludes_current = true
                end
            end
        end
    end
    return not excludes_current and current >= 0 and not not army.fort_squad(current)
end

local function unit_death(u)
    if not u then return end
    local ok, d = pcall(function()
        local hf = u.hist_figure_id
        local inc = df.incident.find(u.counters.death_id)
        local plot = df.global.plotinfo
        local race, civ, group = plot.race_id, plot.civ_id, plot.group_id
        if not inc or inc.victim ~= u.id or not hf or hf < 0
                or inc.event_year < 0 or inc.event_time < 0 then return end
        local own = u.race == race and u.civ_id == civ
        if not own then
            local U = reqscript('ai-util')
            own = U.corpse_record({unit_id = u.id}, {group = group}) == 'own'
        end
        if not own then return end
        local read, soldier = pcall(soldier_at_death, u, hf, inc.event_year, group)
        return {hf = hf, year = inc.event_year, tick = inc.event_time, soldier = read and soldier or false}
    end)
    return ok and d or nil
end

local function death(hf)
    local ok, u = pcall(function()
        return df.unit.find(df.historical_figure.find(hf).unit_id)
    end)
    if ok and u and u.hist_figure_id == hf then return unit_death(u) end
end

local function earlier(a, b)
    if a.year ~= b.year then return a.year < b.year end
    if a.tick ~= b.tick then return a.tick < b.tick end
    return a.hf < b.hf
end

local function projects(data)
    local out = {}
    for _, p in ipairs(data.old_areas or {}) do
        if p.memorial_project then table.insert(out, p.memorial_project) end
    end
    for _, p in ipairs(data.list or {}) do
        if p.phase ~= 'cancelled' then table.insert(out, p) end
    end
    table.sort(out, function(a, b) return (a.id or 0) < (b.id or 0) end)
    return out
end

local function protect(out, p, c)
    out[key(p.anchor.x + c.x, p.anchor.y + c.y, p.z)] = true
end

local function protected(data)
    local out = {}
    for _, p in ipairs(data.list or {}) do
        if p.phase ~= 'cancelled' and p.z and p.anchor then
            if p.stair then out[key(p.stair.x, p.stair.y, p.z)] = true end
            for _, c in ipairs(p.links or {}) do protect(out, p, c) end
            if p.kind == 'temple' then
                local walk = p.shrine_walk
                if walk == nil and (p.summary or {}).shrine_role then
                    local ok, cells = pcall(function() return reqscript('ai-shrine').legacy_walk(p) end)
                    if ok then walk = cells end
                end
                for _, c in ipairs(walk or {}) do protect(out, p, c) end
                for _, c in ipairs(p.cells and p.cells.dig or {}) do
                    local w, h = c.text:match('%((%d+)x(%d+)%)$')
                    for dx = 0, (tonumber(w) or 1) - 1 do
                        for dy = 0, (tonumber(h) or 1) - 1 do
                            protect(out, p, {x = c.x + dx, y = c.y + dy})
                        end
                    end
                end
            end
        end
    end
    return out
end

local function open(t)
    return t and t.shape == 'FLOOR' and not (t.hidden or t.outside or t.liquid or t.designated or t.track)
end

-- One mouth onto a lane with floor on both sides. Read the map again before
-- building: an old pocket can become a corridor or be claimed by another work.
local function pocket(B, p)
    local x, y, z = p.x, p.y, p.z
    if not open(B.tile_info(x, y, z)) then return false end
    local mouth
    for _, d in ipairs(ORTHO) do
        local t = B.tile_info(x + d[1], y + d[2], z)
        if not t then return false end
        if t.shape ~= 'WALL' then
            if mouth or not open(t) or t.building then return false end
            mouth = d
        end
    end
    if not mouth then return false end
    local dx, dy = mouth[1], mouth[2]
    for _, side in ipairs({-1, 1}) do
        local lane = B.tile_info(x + dx + side * dy, y + dy + side * dx, z)
        local back = B.tile_info(x - dx + side * dy, y - dy + side * dx, z)
        if not open(lane) or lane.building or not back or back.shape ~= 'WALL' then return false end
    end
    return true
end

local function usable(B, p, no)
    if no[key(p.x, p.y, p.z)] or not pocket(B, p) or B.tile_taken(p.x, p.y, p.z) then return false end
    local t = B.tile_info(p.x, p.y, p.z)
    if t.building or t.items then return false end
    local des = dfhack.maps.getTileFlags(p.x, p.y, p.z)
    return des and des.traffic ~= df.tile_traffic.High
        and dfhack.buildings.checkFreeTiles(xyz2pos(p.x, p.y, p.z), {x = 1, y = 1})
end

local function known_slabs()
    local known = {}
    local function add(hf)
        if type(hf) == 'number' and not known[hf] then known[hf] = death(hf) or false end
    end
    for _, it in ipairs(df.global.world.items.other.SLAB) do
        if it.engraving_type == df.slab_engraving_type.Memorial then add(it.topic) end
    end
    pcall(function()
        for _, o in ipairs(df.global.world.manager_orders.all) do
            if o.job_type == df.job_type.EngraveSlab then add(o.specdata.hist_figure_id) end
        end
    end)
    local ordered = {}
    for _, d in pairs(known) do if d then table.insert(ordered, d) end end
    table.sort(ordered, earlier)
    return ordered
end

local function add_slot(out, claimed, p)
    local k = key(p.x,p.y,p.z)
    if claimed[k] then return end
    claimed[k] = true
    table.insert(out, p)
end

local function approach_slots(B, out, claimed, no, p)
    local a, spots = p.anchor, {}
    local stair = p.stair or a
    for _, c in ipairs(p.links or {}) do
        for _, d in ipairs(ORTHO) do
            local spot = {x = a.x + c.x + d[1], y = a.y + c.y + d[2], z = p.z}
            if pocket(B, spot) then
                spot.distance = math.abs(spot.x - stair.x) + math.abs(spot.y - stair.y)
                table.insert(spots, spot)
            end
        end
    end
    table.sort(spots, function(a, b)
        if a.distance ~= b.distance then return a.distance < b.distance end
        if a.x ~= b.x then return a.x < b.x end
        return a.y < b.y
    end)
    for _, spot in ipairs(spots) do
        if not no[key(spot.x, spot.y, spot.z)] then add_slot(out, claimed, spot) end
    end
end

local function drill_slots(B, out, claimed, no)
    local zones = reqscript('ai-military').barracks_report()
    table.sort(zones, function(a, b)
        if (a.drill == true) ~= (b.drill == true) then return a.drill == true end
        return a.id < b.id
    end)
    for _, r in ipairs(zones) do
        if r.drill or next(r.squads or {}) then
            local b = df.building.find(r.id)
            if b then
                local function consider(x, y)
                    local p = {x = x, y = y, z = b.z}
                    if not no[key(x, y, b.z)] and pocket(B, p) then add_slot(out, claimed, p) end
                end
                for x = b.x1, b.x2 do consider(x, b.y1 - 1); consider(x, b.y2 + 1) end
                for y = b.y1, b.y2 do consider(b.x1 - 1, y); consider(b.x2 + 1, y) end
            end
        end
    end
end

local function slab_locations()
    local placed = {}
    for _, b in ipairs(df.global.world.buildings.other.SLAB) do
        local function read(it)
            if it.engraving_type == df.slab_engraving_type.Memorial then
                placed[it.topic] = b.centerx and key(b.centerx, b.centery, b.z) or nil
            end
        end
        pcall(function()
            for _, c in ipairs(b.contained_items) do read(c.item) end
            for _, j in ipairs(b.jobs) do
                for _, c in ipairs(j.items) do read(c.item) end
            end
        end)
    end
    return placed
end

local function name_row(B, row, dead, placed, no, named)
    local by_pos, upper, limit = {}, {}, #row + 1
    for i, p in ipairs(row) do by_pos[key(p.x, p.y, p.z)] = i end
    -- A completed or planned slab fixes the order on both sides. Keep room
    -- for an older death whose slab or order exists but is not ready to haul.
    for i = #dead, 1, -1 do
        upper[i] = limit
        local at = placed[dead[i].hf]
        if at and by_pos[at] then limit = by_pos[at] end
    end
    local i = 1
    for j, d in ipairs(dead) do
        local at = placed[d.hf]
        if at and by_pos[at] then
            i = math.max(i, by_pos[at] + 1)
        elseif not at and i < upper[j] then
            local p = row[i]
            if usable(B, p, no) then named[d.hf] = p end
            i = i + 1
        end
    end
end

function slabs(B, mode)
    local data = B.projects_read_only()
    local rows, claimed, no = {tombs = {}, barracks = {}}, {}, protected(data)
    if mode.military then pcall(drill_slots, B, rows.barracks, claimed, no) end
    for _, p in ipairs(projects(data)) do
        local row = ((p.kind == 'tombs' and mode.piety) or (p.kind == 'barracks' and mode.military)) and rows[p.kind]
        if row and p.anchor and p.z and p.phase ~= 'dig' then
            local planned = (p.summary or {}).memorial_recesses
            if planned then
                for _, c in ipairs(planned) do
                    add_slot(row, claimed, {x = p.anchor.x + c.x, y = p.anchor.y + c.y, z = p.z})
                end
            elseif p.kind == 'tombs' then
                approach_slots(B, row, claimed, no, p)
            end
        end
    end
    local named = {}
    if #rows.tombs > 0 or #rows.barracks > 0 then
        local dead = {tombs = {}, barracks = {}}
        local placed = slab_locations()
        for _, d in ipairs(known_slabs()) do
            local group = d.soldier and #rows.barracks > 0 and 'barracks' or (#rows.tombs > 0 and 'tombs')
            if group then table.insert(dead[group], d) end
        end
        name_row(B, rows.tombs, dead.tombs, placed, no, named)
        name_row(B, rows.barracks, dead.barracks, placed, no, named)
    end
    for k in pairs(no) do claimed[k] = true end
    return named, claimed
end

-- Coffins already built in tomb projects. Rank the existing places from the
-- stair and include owned/filled tombs in the geometry when ranking bodies.
local function coffin(z)
    if z.x1 ~= z.x2 or z.y1 ~= z.y2 then return false end
    for _, b in ipairs(z.contained_buildings) do
        if b:getType() == df.building_type.Coffin then return true end
    end
    return false
end

local function tomb_rows(data, zones)
    local rows, sites = {}, {}
    for _, p in ipairs(projects(data)) do
        if p.kind == 'tombs' and p.stair and p.anchor then
            for _, c in ipairs(p.cells and p.cells.zone or {}) do
                if c.text:match('^T') then
                    local x, y = p.anchor.x + c.x, p.anchor.y + c.y
                    sites[key(x, y, p.z)] = p
                end
            end
        end
    end
    for _, zone in ipairs(zones) do
        local p = sites[key(zone.x1, zone.y1, zone.z)]
        if p and coffin(zone) then
            table.insert(rows, {id = zone.id, zone = zone, project = p.id, x = zone.x1, y = zone.y1,
                               distance = math.abs(zone.x1 - p.stair.x) + math.abs(zone.y1 - p.stair.y)})
        end
    end
    table.sort(rows, function(a, b)
        if a.project ~= b.project then return a.project < b.project end
        if a.distance ~= b.distance then return a.distance < b.distance end
        if a.y ~= b.y then return a.y < b.y end
        if a.x ~= b.x then return a.x < b.x end
        return a.id < b.id
    end)
    return rows
end

function burials(B, zones, corpses)
    local rows = tomb_rows(B.projects_read_only(), zones)
    local wanted, by_unit = {}, {}
    local function add(id)
        if not id or id < 0 or by_unit[id] ~= nil then return end
        local d = unit_death(df.unit.find(id))
        by_unit[id] = d or false
        if d then table.insert(wanted, d) end
    end
    local sorted = {}
    for _, it in ipairs(corpses) do
        add(it.unit_id)
        table.insert(sorted, it)
    end
    for _, row in ipairs(rows) do add(row.zone.assigned_unit_id) end
    table.sort(wanted, earlier)
    local preferred, rank, reserved = {}, {}, {}
    for i, d in ipairs(wanted) do
        preferred[d.hf] = rows[i] and rows[i].id
        rank[d.hf] = i
        if rows[i] then reserved[rows[i].id] = true end
    end
    table.sort(sorted, function(a, b)
        local da, db = by_unit[a.unit_id], by_unit[b.unit_id]
        local ia, ib = da and rank[da.hf] or math.huge, db and rank[db.hf] or math.huge
        if ia ~= ib then return ia < ib end
        return a.id < b.id
    end)
    return preferred, sorted, reserved
end

function report()
    local data = reqscript('ai-builder').projects_read_only()
    local n, free = 0, 0
    for _, p in ipairs(projects(data)) do
        n = n + #((p.summary or {}).memorial_recesses or {})
    end
    pcall(function()
        local W = reqscript('ai-welfare')
        for _, row in ipairs(tomb_rows(data, df.global.world.buildings.other.ZONE_TOMB)) do
            if W.tomb_free(row.zone) then free = free + 1 end
        end
    end)
    return {recesses_planned = n, free_tombs = free}
end

return _ENV
