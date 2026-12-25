-- ai-threats-weather: evil weather: the clouds, the rain, DF's own list of it, the report section and the event watch.
--
-- (0.113) A part of ai-threats, not a script of its own: ai-threats.lua loads it into its own environment, so
-- every name here is reqscript('ai-threats').name and the names defined there are in reach. Split off ai-threats.

if not PART_LOCALS then qerror('ai-threats-weather is a part of ai-threats; run ai-threats') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-threats-weather'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local report_units, is, outside_at, citizens, loose = PART_LOCALS.report_units, PART_LOCALS.is, PART_LOCALS.outside_at, PART_LOCALS.citizens, PART_LOCALS.loose   -- the locals of ai-threats

-- (0.105.40b) evil weather: the clouds on the map's surface (a flow with a
-- guide, or any cloud whose material carries a syndrome), DF's own list of
-- evil weather (world.world_data.region_weather: creeping clouds with their
-- in-game coordinates, falling material - blood or syndrome rain - with its
-- region tile, and DF's `announced` flag), the plain rain over the map
-- (current_weather) and, while any of it is about, the hostile units
-- standing out under the sky (the squads aren't sent out to them).
-- Bounded: a few names, at most WEATHER_MAX_FLOWS flows read, the
-- citizens' distances measured from at most WEATHER_MAX_NEAR_TILES cloud tiles.
-- (fix41) its own report section (weather_section), in the pulse too: a
-- cloud can cross from the map's edge in hours, the daily report was late.
WEATHER_MAX_FLOWS = 20000
-- a region cloud this close to the map's edge counts as near the fort (the
-- brain's planner_config weather_edge_near, 150: about a day's drift, so the
-- pulse and the event below see it while there is time to call everyone in)
WEATHER_EDGE_NEAR = 150
-- region clouds reported up to this far (the brain applies its own
-- weather_edge_near, which may be set wider than the default above)
WEATHER_EDGE_REPORT = 400
WEATHER_EVENT_NEAR = 120      -- a cloud this close (or DF's announcement) is an event: a cycle now
WEATHER_WATCH_TICKS = 50      -- the event watch reads DF's weather list at most once a game hour
WEATHER_MAX_NEAR_TILES = 300
WEATHER_MAX_IDS = 40
local WEATHER_FLOWS = {MaterialDust = true, MaterialGas = true, MaterialVapor = true, ItemCloud = true}
local BLOOD_IDS = {BLOOD = true, ICHOR = true, GOO = true, PUS = true}

-- a material's first syndrome, its effects (CE types, up to 6), whether it is blood
local SYN_MEMO = {}
local function material_facts(mt, mi)
    local key = tostring(mt) .. ':' .. tostring(mi)
    if SYN_MEMO[key] ~= nil then return SYN_MEMO[key] end
    local out = {}
    pcall(function()
        local info = dfhack.matinfo.decode(mt, mi)
        if not info then return end
        pcall(function() out.name = tostring(info:toString()):sub(1, 60) end)
        local m = info.material
        local id = m and tostring(m.id or '') or ''
        out.blood = BLOOD_IDS[id] or (out.name and out.name:lower():find('blood', 1, true)) and true or nil
        pcall(function()
            for _, syn in ipairs(m.syndrome.syndrome) do
                out.syndrome = out.syndrome or tostring(syn.syn_name or ''):sub(1, 60)
                out.effects = out.effects or {}
                for _, e in ipairs(syn.ce) do
                    if #out.effects >= 6 then break end
                    local okt, ty = pcall(function() return df.creature_interaction_effect_type[e:getType()] end)
                    if okt and ty then table.insert(out.effects, tostring(ty)) end
                end
                if out.syndrome == '' then out.syndrome = 'unnamed syndrome' end
            end
        end)
    end)
    SYN_MEMO[key] = out
    return out
end

-- (pure) DF's evil weather records against the fort's map: rows are
-- {kind = 'cloud'|'rain', gx, gy (clouds: global map tiles), rx, ry (rain:
-- its world tile, or region tile), announced, left, mx, my, mat = facts};
-- map = {rx, ry (the map's corner in region tiles, 48 map tiles each), w, h
-- (map tiles), ww, wh (the world's size in world tiles)}. Returns {clouds,
-- rains, cloud_edge (tiles from the map's edge, 0 on it: the nearest cloud
-- drifting this way within edge_near, else the nearest one), approaching,
-- rain_here, announced, left, cloud_mat, rain_mat}
function weather_rows_summary(rows, map, edge_near)
    local out = {clouds = 0, rains = 0}
    edge_near = edge_near or WEATHER_EDGE_NEAR
    local ox, oy = map.rx * 48, map.ry * 48
    local wx, wy = map.rx // 16, map.ry // 16
    local tiles_x, tiles_y = math.max(1, map.w // 48), math.max(1, map.h // 48)
    local best_appr
    for _, r in ipairs(rows) do
        if r.kind == 'cloud' and r.gx and r.gx > -30000 then
            local lx, ly = r.gx - ox, r.gy - oy
            local dx = math.max(0, -lx, lx - (map.w - 1))
            local dy = math.max(0, -ly, ly - (map.h - 1))
            local d = math.max(dx, dy)
            out.clouds = out.clouds + 1
            if d <= edge_near then
                local cx, cy = map.w // 2, map.h // 2
                local appr = d == 0 or ((r.mx or 0) ~= 0 and (r.mx > 0) == (lx < cx))
                    or ((r.my or 0) ~= 0 and (r.my > 0) == (ly < cy)) or false
                -- (fix41) a nearer cloud drifting away doesn't hide one coming
                local better = not out.cloud_edge or (appr and not best_appr)
                    or (appr == best_appr and d < out.cloud_edge)
                if better then
                    out.cloud_edge, out.cloud_mat, best_appr = d, r.mat, appr
                    out.approaching = appr or nil
                end
                if r.announced then out.announced = true end
                if r.left and (not out.left or r.left > out.left) then out.left = r.left end
            end
        elseif r.kind == 'rain' and r.rx then
            -- (probe) DF calls it the world tile. (fix41) Read as a region
            -- tile only when it can't be a world tile (past the world's
            -- width or height): a small world tile's number can be a region
            -- tile's number too, and rain on the wrong tile would be taken
            -- for the fort's
            local here = (r.rx == wx and r.ry == wy)
            if not here and map.ww and map.wh and (r.rx >= map.ww or r.ry >= map.wh) then
                here = r.rx >= map.rx and r.rx < map.rx + tiles_x and r.ry >= map.ry and r.ry < map.ry + tiles_y
            end
            if here then
                out.rains = out.rains + 1
                out.rain_here = true
                if not out.rain_mat or (r.mat and r.mat.syndrome and not out.rain_mat.syndrome) then out.rain_mat = r.mat end
                if r.announced then out.announced = true end
                if r.left and (not out.left or r.left > out.left) then out.left = r.left end
            end
        end
    end
    return out
end

-- the fort's map against the world: its corner in region tiles, its size,
-- the world's size in world tiles (nil when unreadable)
local function weather_map()
    local okm, map = pcall(function()
        local m = df.global.world.map
        return {rx = m.region_x, ry = m.region_y, w = m.x_count, h = m.y_count}
    end)
    if not (okm and map) then return nil end
    pcall(function()
        local wd = df.global.world.world_data
        map.ww, map.wh = wd.world_width, wd.world_height
    end)
    return map
end

local function weather_rows()
    local rows = {}
    pcall(function()
        for _, w in ipairs(df.global.world.world_data.region_weather) do
            if #rows >= 50 then break end
            local t = df.region_weather_type[w.type]
            local row = {announced = w.flags.announced and true or nil, left = w.remaining_duration,
                         mat = material_facts(w.mat_type, w.mat_index)}
            if t == 'FallingMaterial' then
                row.kind, row.rx, row.ry = 'rain', w.region_x, w.region_y
            elseif t == 'CreepingGas' or t == 'CreepingVapor' or t == 'CreepingDust' then
                row.kind, row.gx, row.gy = 'cloud', w.world_in_game_x, w.world_in_game_y
                row.mx, row.my = w.cloud_x_movement, w.cloud_y_movement
            end
            if row.kind then table.insert(rows, row) end
        end
    end)
    return rows
end

function weather_report(cit)
    SYN_MEMO = {}                 -- one report's lookups (another save has other materials)
    local out = {evil_cloud = 0}
    local flows_read = 0
    -- (fix41) the citizens' positions read once (all, and those outside),
    -- and measured from at most WEATHER_MAX_NEAR_TILES cloud tiles
    local all_p, out_p = {}, {}
    for _, p in ipairs(cit or {}) do
        local q = {p.x, p.y, p.z}
        all_p[#all_p + 1] = q
        if p.outside then out_p[#out_p + 1] = q end
    end
    local function nearest(pos, list, best)
        local x, y, z = pos.x, pos.y, pos.z
        for i = 1, #list do
            local q = list[i]
            local d = math.max(math.abs(q[1] - x), math.abs(q[2] - y)) + 3 * math.abs(q[3] - z)
            if not best or d < best then best = d end
        end
        return best
    end
    local measured = 0
    pcall(function()
        for _, f in ipairs(df.global.flows) do
            flows_read = flows_read + 1
            if flows_read > WEATHER_MAX_FLOWS then out.flows_capped = true break end
            if f.density > 0 and WEATHER_FLOWS[df.flow_type[f.type]] and outside_at(f.pos.x, f.pos.y, f.pos.z) then
                local okg, gid = pcall(function() return f.guide_id end)
                local facts = material_facts(f.mat_type, f.mat_index)
                if (okg and gid and gid ~= -1) or facts.syndrome then
                    out.evil_cloud = out.evil_cloud + 1
                    if measured < WEATHER_MAX_NEAR_TILES then
                        measured = measured + 1
                        out.cloud_near = nearest(f.pos, all_p, out.cloud_near)
                        out.cloud_outside_near = nearest(f.pos, out_p, out.cloud_outside_near)
                    else
                        out.near_capped = true
                    end
                    if not out.material or (facts.syndrome and not out.syndrome) then
                        out.material, out.syndrome, out.effects = facts.name, facts.syndrome, facts.effects
                    end
                end
            end
        end
    end)
    local map = weather_map()
    local region = {clouds = 0, rains = 0}
    if map then
        local oks, r = pcall(weather_rows_summary, weather_rows(), map, WEATHER_EDGE_REPORT)
        if oks and r then region = r end
    end
    out.region = {clouds = region.clouds, rains = region.rains, cloud_edge = region.cloud_edge,
                  approaching = region.approaching, announced = region.announced, left = region.left,
                  cloud_material = region.cloud_mat and region.cloud_mat.name or nil,
                  cloud_syndrome = region.cloud_mat and region.cloud_mat.syndrome or nil,
                  edge_near = WEATHER_EDGE_NEAR}
    if region.rain_here then
        local m = region.rain_mat or {}
        out.rain = m.blood and not m.syndrome and 'blood' or 'evil'
        out.rain_material, out.rain_syndrome = m.name, m.syndrome
        out.rain_effects = m.effects
        if not out.syndrome then out.syndrome, out.effects = m.syndrome, m.effects end
    end
    if not out.syndrome and region.cloud_mat then out.syndrome = region.cloud_mat.syndrome end
    pcall(function()
        for i = 0, 4 do
            for j = 0, 4 do
                if df.global.current_weather[i][j] == df.weather_type.Rain then out.raining = true end
            end
        end
    end)
    -- (fix41-ff) near: a region cloud within WEATHER_EDGE_NEAR (the brain's
    -- weather_edge_near), not every one reported out to WEATHER_EDGE_REPORT:
    -- the walk of the units below runs only then
    out.near_fort = out.evil_cloud > 0 or (region.cloud_edge ~= nil and region.cloud_edge <= WEATHER_EDGE_NEAR)
        or region.rain_here or false
    -- the hostile units out under the sky, while any of it is about
    if out.near_fort then
        out.enemies_outside = {}
        pcall(function()
            for _, u in ipairs(report_units()) do
                if #out.enemies_outside >= WEATHER_MAX_IDS then break end
                if loose(u) and not is(dfhack.units.isCitizen, u)
                        and (is(dfhack.units.isInvader, u) or is(dfhack.units.isUndead, u)
                             or is(dfhack.units.isGreatDanger, u) or is(dfhack.units.isDanger, u))
                        and outside_at(u.pos.x, u.pos.y, u.pos.z) then
                    table.insert(out.enemies_outside, u.id)
                end
            end
        end)
    end
    return out
end

-- (fix41) The report's own `weather` section (lua/ai-bridge.lua SECTIONS
-- and PULSE_SECTIONS): weather_report with the citizens read here
function weather_section()
    local cit = citizens()
    return weather_report(cit)
end

-- (fix41) The event watch (lua/ai-bridge.lua cmd_status, polled every few
-- seconds by the overseer): at most once a game hour DF's weather list is
-- read (no flows, no units: at most 50 rows), and an event is returned when
-- an evil cloud comes within WEATHER_EVENT_NEAR tiles of the map's edge
-- drifting this way (or is over the map), DF announces evil weather near
-- the fort, or evil rain falls on it - once each time it begins, so the
-- overseer runs a cycle (the pulse's weather section) now, not tomorrow.
-- now: the absolute tick; site: the save's key (another save starts afresh).
WEATHER_WATCH = WEATHER_WATCH or {}
function weather_watch(now, site)
    local w = WEATHER_WATCH
    if w.site ~= site or not w.tick or now < w.tick then
        WEATHER_WATCH = {site = site}
        w = WEATHER_WATCH
    elseif now - w.tick < WEATHER_WATCH_TICKS then
        return nil
    end
    w.tick = now
    local map = weather_map()
    if not map then return nil end
    local ok, r = pcall(weather_rows_summary, weather_rows(), map, WEATHER_EVENT_NEAR)
    if not ok or not r then return nil end
    local near = r.cloud_edge ~= nil and r.approaching == true
    local rain = r.rain_here == true
    local announced = r.announced == true
    local ev
    if (near and not w.near) or (rain and not w.rain) or (announced and not w.announced) then
        ev = {kind = 'weather', cloud_edge = near and r.cloud_edge or nil, rain = rain or nil,
              announced = announced or nil,
              material = (near and r.cloud_mat and r.cloud_mat.name) or (rain and r.rain_mat and r.rain_mat.name) or nil}
    end
    w.near, w.rain, w.announced = near, rain, announced
    return ev
end
