-- ai-builder-sites-stairwell: a new stairwell for a district of the master plan: its cells, the search, the way down.
--
-- (0.113) A part of ai-builder, not a script of its own: ai-builder.lua loads it into its own environment, so
-- every name here is reqscript('ai-builder').name and the names defined there are in reach. Split off ai-builder-sites.

if not PART_VERSIONS then qerror('ai-builder-sites-stairwell is a part of ai-builder; run ai-builder') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-sites-stairwell'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local info, ez = info, ez

-- (0.104.82) A new stairwell for a district of the master plan: a down stair
-- in a free floor tile of a level the main stair reaches, `dir` of it and
-- min_dist..max_dist tiles out (never within min_dist of another stair),
-- up/down stairs through untouched rock and an up stair on the district's
-- lowest level (elev_lo); (R29 W8) constructed ones where it crosses a dug floor. The builder then grows the district's levels from
-- it. params: dir, elev_lo, elev_hi, min_dist, max_dist, spine {x, y}.
local STAIR_DIRS = {north = {0, -1}, south = {0, 1}, east = {1, 0}, west = {-1, 0}}

local stairwell_search

-- (R29 W8) D, 25 Nov 17:03-21:14 (29 refusals, "stairs down to z38: not solid
-- rock (already dug or open) at x104 y139 z39"): the shaft had to be untouched
-- rock all the way, beside nothing dug. Now a level where the stair tile is the
-- fort's own dug floor takes a CONSTRUCTED stair (Cx; Cu at the bottom), and a
-- rock tile may have the fort's walkable space beside it (it opens onto it).
-- Still refused: open space, the sky, water, caverns, aquifers, buildings.
local FORT_WALK = {FLOOR = true, RAMP = true, STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}
function fort_space(t)
    return t ~= nil and FORT_WALK[t.shape] == true and not t.outside and not t.liquid and not t.feature
        and not t.aquifer and not t.hidden
end
-- The stairwell's cells from its top (z, a floor: 'j') down to lo_z, each
-- {z, key, mode = 'dig' | 'build'}; or nil and why.
function stairwell_cells(x, y, z, lo_z)
    local cells = {{z = z, key = 'j', mode = 'dig'}}
    for zz = z - 1, lo_z, -1 do
        local t, low = info(x, y, zz), zz == lo_z
        if fort_space(t) and t.shape == 'FLOOR' and not t.building and not t.designated
                and not tile_taken(x, y, zz) then
            table.insert(cells, {z = zz, key = low and 'Cu' or 'Cx', mode = 'build'})
        else
            local ok, w = natural_wall(t)
            local up = info(x, y, zz + 1)
            if ok and up and (up.aquifer or up.liquid) then ok, w = false, 'water or aquifer above' end
            local bx, by = x, y
            for dx = -1, 1 do
                for dy = -1, 1 do
                    if ok and (dx ~= 0 or dy ~= 0) then
                        local n = info(x + dx, y + dy, zz)
                        local okn, wn = natural_wall(n)
                        if not okn and not fort_space(n) then ok, w, bx, by = false, wn, x + dx, y + dy end
                    end
                end
            end
            if not ok then
                return nil, ('stairs down to z%d: %s at x%d y%d z%d'):format(ez(lo_z), w, bx, by, ez(zz))
            end
            table.insert(cells, {z = zz, key = low and 'u' or 'i', mode = 'dig'})
        end
    end
    return cells
end

function dig_stairwell(params, dry_run)
    OFFSET = elevation_offset()
    -- (0.105.33) the tile cache only for this search, cleared on every way
    -- out (it was left live: every later info() read answered stale tiles)
    CACHE = {}
    local ok, r = pcall(stairwell_search, params, dry_run)
    CACHE = nil
    if not ok then return {ok = false, error = 'the stairwell search failed: ' .. tostring(r):sub(1, 160)} end
    return r
end

stairwell_search = function(params, dry_run)
    local v = STAIR_DIRS[params.dir]
    if not v then return {ok = false, rejected = true, error = 'dir must be north, east, south or west'} end
    local stairs = find_stairs(10) or {}
    local spine
    if type(params.spine) == 'table' then
        for _, s in ipairs(stairs) do
            if s.x == params.spine.x and s.y == params.spine.y then spine = s break end
        end
    end
    spine = spine or stairs[1]
    if not spine then return {ok = false, rejected = true, error = 'no main stair found'} end
    local lo_z = params.elev_lo - OFFSET
    local hi_z = (params.elev_hi or params.elev_lo) - OFFSET
    local min_d, max_d = params.min_dist or 10, params.max_dist or 40
    -- the levels to start from: on the main stair, from the district's top
    -- (or the nearest above it) upward, at least 2 levels above its bottom
    local tops = {}
    for z = spine.z_top, spine.z_bottom, -1 do
        if z - lo_z >= 2 and z - lo_z <= 10 then table.insert(tops, z) end
    end
    table.sort(tops, function(a, b)
        local pa, pb = (a < hi_z) and 100 or 0, (b < hi_z) and 100 or 0
        if pa ~= pb then return pa < pb end
        return math.abs(a - hi_z) < math.abs(b - hi_z)
    end)
    -- (0.120, mends) the district lies farther down than one shaft goes: as deep as it does (goblins1: water-bearing rock under
    -- the main stair at 170, the district from 157, and "reaches no level" for three years)
    if #tops == 0 and spine.z_bottom - lo_z > 10 then
        lo_z = spine.z_bottom - 8
        hi_z = math.max(hi_z, lo_z)
        for z = spine.z_bottom, math.min(spine.z_top, lo_z + 10) do table.insert(tops, z) end
    end
    if #tops == 0 then
        return {ok = false, rejected = true, error = ('the main stair reaches no level 2-10 above elevation %d')
            :format(params.elev_lo)}
    end
    local deadline, why = os.clock() + 0.4, 'no free floor tile there'
    local px, py = -v[2], v[1]
    local W, H = map_size()
    for i = 1, math.min(#tops, 6) do
        local z = tops[i]
        local group = walk_group(spine.x, spine.y, z)
        -- every stair on this level within reach of the search (not only
        -- those where the dwarves stand): none may be within min_dist
        local near = {}
        local r = max_d + min_d
        for x = math.max(0, spine.x - r), math.min(W - 1, spine.x + r) do
            for y = math.max(0, spine.y - r), math.min(H - 1, spine.y + r) do
                if stair_shape(x, y, z) then table.insert(near, {x = x, y = y}) end
            end
        end
        for d = min_d, max_d do
            for s = 0, d // 2 do
                for _, sg in ipairs(s == 0 and {1} or {1, -1}) do
                    if os.clock() > deadline then
                        return {ok = false, rejected = true, error = 'search cut short: ' .. why, timed_out = true}
                    end
                    local x, y = spine.x + v[1] * d + px * s * sg, spine.y + v[2] * d + py * s * sg
                    local tt = info(x, y, z)
                    local ok = tt and tt.shape == 'FLOOR' and not tt.liquid and not tt.outside and not tt.building
                        and not tt.designated and group ~= 0 and walk_group(x, y, z) == group
                        and not tile_taken(x, y, z)
                    if ok then
                        for _, st in ipairs(near) do
                            if math.max(math.abs(st.x - x), math.abs(st.y - y)) < min_d then ok = false end
                        end
                        if not ok then why = 'too near another stair' end
                    end
                    local cells
                    if ok then
                        local w
                        cells, w = stairwell_cells(x, y, z, lo_z)     -- (R29 W8) built over dug floors
                        if not cells then ok, why = false, w end
                    end
                    if ok then
                        local all, built = true, 0
                        for _, c in ipairs(cells) do
                            local dr = quickfort_apply(c.mode, {{x = 0, y = 0, text = c.key}}, c.z, x, y, 'run', true)
                            if stat(dr, c.mode .. '_designated') ~= 1 then
                                all = false
                                why = c.mode == 'build' and 'the game would not build a stair there' or 'the game would not dig it'
                                break
                            end
                            if c.mode == 'build' then built = built + 1 end
                        end
                        -- (0.120, package 1) no water, nothing left hanging, no way cut: else the next place
                        if all then
                            local cut = {}
                            for _, c in ipairs(cells) do stage_cells(cut, {{x = 0, y = 0, text = c.key}}, c.z, x, y) end
                            local no = stage_refusal('stairwell', cut, {dry_run = dry_run, more_stairs = {spine}})
                            if no and no.searching then return no end
                            if no then all, why = false, no.error end
                        end
                        if all then
                            local out = {ok = true, x = x, y = y, elev_top = ez(z), elev_bottom = ez(lo_z),
                                         levels = #cells, built = built > 0 and built or nil,
                                         dir = params.dir, turned_from = params.turned_from, dry_run = dry_run or nil}
                            if dry_run then return out end
                            -- (0.105.48, A3 19) each level checked; a miss undoes the rest
                            for i, c in ipairs(cells) do
                                local okr, rs = pcall(quickfort_apply, c.mode, {{x = 0, y = 0, text = c.key}}, c.z, x, y)
                                if not (okr and stat(rs, c.mode .. '_designated') == 1) then
                                    for j = 1, i do
                                        pcall(quickfort_apply, cells[j].mode, {{x = 0, y = 0, text = cells[j].key}}, cells[j].z, x, y, 'undo')
                                    end
                                    return {ok = false, rejected = true,
                                            error = ('the game would not dig the stairwell at elevation %d: undone'):format(ez(c.z))}
                                end
                            end
                            shaft_put{x = x, y = y, z_top = z, z_bottom = lo_z, state = 'marked', role = 'second', from = 'stairwell'}   -- (0.120)
                            stage_note('stairwell', {need = 'a second way down for the ' .. params.dir .. ' district', x = x, y = y, z = lo_z})
                            return out
                        end
                    end
                end
            end
        end
    end
    -- (R29 W8) D's north was the open hillside (25 Nov): the two sides tried
    -- before refusing (never the opposite way), the result saying so
    if not params.turned_from then
        local side = (params.dir == 'north' or params.dir == 'south') and {'east', 'west'} or {'north', 'south'}
        for _, d2 in ipairs(side) do
            local p2 = {}
            for k, val in pairs(params) do p2[k] = val end
            p2.dir, p2.turned_from = d2, params.dir
            local r2 = stairwell_search(p2, dry_run)
            if r2 and r2.ok then return r2 end
        end
    end
    return {ok = false, rejected = true, error = ('no place for a stairwell %s of the main stair: %s'):format(params.dir, why)}
end
