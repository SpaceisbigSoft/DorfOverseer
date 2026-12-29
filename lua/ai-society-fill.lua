-- ai-society-fill: fill_shelter: which tiles of the fort the shelter's burrow covers.
--
-- (0.112) A part of ai-society, not a script of its own: ai-society.lua loads it into its own environment, so
-- every name here is reqscript('ai-society').name and the names defined there are in reach.

if not SOCIETY_PART_LOCALS then qerror('ai-society-fill is a part of ai-society; run ai-society') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-society-fill'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local U, report_citizens, open_tt, fort_levels, near_entrance, entrances_for_block, deep_depot_tiles, drink_and_wells, entrance_keys, ai_surface_boxes = SOCIETY_PART_LOCALS.U, SOCIETY_PART_LOCALS.report_citizens, SOCIETY_PART_LOCALS.open_tt, SOCIETY_PART_LOCALS.fort_levels, SOCIETY_PART_LOCALS.near_entrance, SOCIETY_PART_LOCALS.entrances_for_block, SOCIETY_PART_LOCALS.deep_depot_tiles, SOCIETY_PART_LOCALS.drink_and_wells, SOCIETY_PART_LOCALS.entrance_keys, SOCIETY_PART_LOCALS.ai_surface_boxes   -- (r8) the hub's locals

-- Fills the burrow; returns the tiles in it and what was left out:
-- {excluded, open_entrances, entrances_scanned, fallback, note, why,
-- drink_tiles, well_tiles, deep_depot_tiles, drink_back, surface_out,
-- surface_back, surface_mode, ai_hall_tiles, short}.
--
-- (0.105.30 fixes) The roofed surface. DF's `subterranean` flag is not
-- reliable on a fort's top levels: a dark level under a hill can read as
-- not subterranean, and a fort can read as all not subterranean. The rule:
--   * a sunlit tile (inside, not subterranean, lit) is the roofed surface
--     (a keep's court, a tree's shade): never shelter;
--   * the AI's own hall and keep boxes: never shelter (above);
--   * a dark not-subterranean tile is taken as the fort itself (0.105.29's
--     shelter: the entrances' margins still apply) whenever those tiles
--     are most of the inside, or leaving them out would leave the shelter
--     short. Otherwise (a few stray dark ones) they stay out, the whole
--     lot at once: all or none, so the shelter stays one piece rather
--     than a scatter.
--   * drink and wells: with neither inside, the left-out drink and well
--     tiles come back from the margins and from the not-subterranean ones
--     (dark first, sunlit only when there is nothing else; never the
--     AI's hall or keep), farthest from the open entrances first.
-- (0.105.45) only: a set of z levels (the AI's pick away from the threat):
-- the shelter is drawn over those levels alone; nil: the whole fort.
function fill_shelter(b, only)
    local info = {excluded = 0, margin = SHELTER_MARGIN, margin_levels = SHELTER_MARGIN_Z}
    local lo, hi = fort_levels()
    if not lo then return 0, info end
    local cut                                  -- (0.110) the refuge's hall alone
    if only then
        pcall(function() cut = reqscript('ai-shelter-plan').outside_box() end)
        info.levels = {}
        for z in pairs(only) do
            lo, hi = math.min(lo, z), math.max(hi, z)
            table.insert(info.levels, z)
        end
        table.sort(info.levels)
    end
    local okl, open, scanned = pcall(open_entrances)
    if not okl then open, scanned, info.entrances_error = {}, false, tostring(open):sub(1, 120) end
    info.entrances_scanned = scanned
    info.open_entrances = #open
    pcall(function() U.site_put(SHELTER_OPEN_KEY, {keys = entrance_keys(open), scanned = scanned and true or false}) end)
    local deep, deep_n = deep_depot_tiles()                  -- (0.105.26)
    local okw, water, dunits, wells, food, food_read = pcall(drink_and_wells)
    if not okw then water = nil end
    water, dunits, wells, food = water or {}, dunits or {}, wells or {}, food or {}
    local okh, ai_box = pcall(ai_surface_boxes)
    ai_box = okh and ai_box or nil
    local drink_tiles, well_tiles, deep_out, ai_out = 0, 0, 0, 0
    local drink_units, food_units, food_tiles = 0, 0, 0
    local n = 0
    -- (0.105.33) each well's own tile and its 8 neighbours: "x,y,z" -> wells
    local wkey, blocks = {}, {}
    for _, w in ipairs(wells) do
        w.members = {}
        for dy = -1, 1 do
            for dx = -1, 1 do
                local k = (w.x + dx) .. ',' .. (w.y + dy) .. ',' .. w.z
                wkey[k] = wkey[k] or {}
                table.insert(wkey[k], w)
            end
        end
    end
    -- the tiles left out: {block, x, y, far, kind, light, surface}
    local held = {}          -- near an open entrance
    local dark_surface = {}  -- (0.105.30) inside, not subterranean, dark: {.., near}
    local sunlit = {}        -- inside, not subterranean, sunlit
    local function take(t)
        dfhack.burrows.setAssignedBlockTile(b, t[1], t[2], t[3], true)
        t.taken = true
        n = n + 1
        if t[5] == 'drink' then
            drink_tiles = drink_tiles + 1
            drink_units = drink_units + (dunits[t.k] or 1)
        end
        if food[t.k] then
            food_tiles = food_tiles + 1
            food_units = food_units + food[t.k]
        end
    end
    -- (0.105.33) L6: a well stands on its channelled hole (shape EMPTY), so
    -- the scan never takes the well's own tile, the one DF checks. A well
    -- with a neighbour in the shelter gets its own tile too; `all` (a well
    -- taken back) takes its neighbours as well.
    local function take_well(w, all)
        if w.taken then return end
        if all then
            for _, m in ipairs(w.members) do if not m.taken then take(m) end end
        end
        if not w.self_taken then
            for _, m in ipairs(w.members) do
                if m[1].map_pos.x + m[2] == w.x and m[1].map_pos.y + m[3] == w.y then
                    if not m.taken then take(m) end
                    w.self_taken = true
                end
            end
        end
        if not w.self_taken then
            local blk = blocks[(w.x - w.x % 16) .. ',' .. (w.y - w.y % 16) .. ',' .. w.z]
            if blk then
                dfhack.burrows.setAssignedBlockTile(b, blk, w.x % 16, w.y % 16, true)
                n = n + 1
                w.self_taken = true
            end
        end
        if w.self_taken then
            w.taken = true
            well_tiles = well_tiles + 1
        end
    end
    local function wells_inside()
        for _, w in ipairs(wells) do
            if not w.taken then
                for _, m in ipairs(w.members) do
                    if m.taken then take_well(w, false); break end
                end
            end
        end
    end
    for _, block in ipairs(df.global.world.map.map_blocks) do
        local z = block.map_pos.z
        if z >= lo and z <= hi and (not only or only[z]) then
            local bx, by = block.map_pos.x or 0, block.map_pos.y or 0
            blocks[bx .. ',' .. by .. ',' .. z] = block
            local near_list = #open > 0 and entrances_for_block(open, bx, by, z) or nil
            local des, tts = block.designation, block.tiletype
            for x = 0, 15 do
                local dr, tr = des[x], tts[x]
                for y = 0, 15 do
                    local d = open_tt(tr[y]) and dr[y]      -- (0.111) rock and air by one number: 2 million tiles, 1 s
                    if d and not d.hidden and not d.outside and not d.feature_local and not d.feature_global
                            and d.flow_size == 0 and not (cut and cut(bx + x, by + y)) then
                        local k = (bx + x) .. ',' .. (by + y) .. ',' .. z
                        if deep and deep[k] then
                            deep_out = deep_out + 1
                        elseif ai_box and ai_box[k] then
                            ai_out = ai_out + 1
                        else
                            local near, far = false, nil
                            if near_list then near = near_entrance(near_list, bx + x, by + y, z) end
                            if near then
                                -- how far, from every open entrance (for the fallback)
                                if #open > #near_list then
                                    far = select(2, near_entrance(open, bx + x, by + y, z))
                                else
                                    far = select(2, near_entrance(near_list, bx + x, by + y, z))
                                end
                            elseif #open > 0 and d.subterranean == false then
                                far = select(2, near_entrance(open, bx + x, by + y, z))
                            end
                            local t = {block, x, y, far or 0, water[k] == 'drink' and 'drink' or nil, d.light == true}
                            t.k = k
                            for _, w in ipairs(wkey[k] or {}) do table.insert(w.members, t) end
                            if d.subterranean == false then
                                t.surface, t.near = true, near and true or false
                                table.insert(t[6] and sunlit or dark_surface, t)
                            elseif near then
                                table.insert(held, t)
                            else
                                take(t)
                            end
                        end
                    end
                end
            end
        end
    end
    if deep_out > 0 then info.deep_depot_tiles = deep_out end
    if ai_out > 0 then info.ai_hall_tiles = ai_out end
    local okc, cits = pcall(function() return #report_citizens(true) end)
    local need = math.max(SHELTER_MIN_TILES, SHELTER_TILES_PER_CITIZEN * (okc and cits or 0))
    -- the dark not-subterranean tiles: the fort itself, or left out (above)
    local inside = n + #held + #dark_surface + #sunlit
    local surface_back = 0
    if #dark_surface > 0 then
        local most = (#dark_surface + #sunlit) * 2 > inside
        local short = n < need
        if most or short then
            for _, t in ipairs(dark_surface) do
                if t.near then table.insert(held, t) else take(t); surface_back = surface_back + 1 end
            end
            info.surface_mode = most and 'unflagged' or 'short'
            info.surface_note = most
                and ('%d of %d inside tiles read as not subterranean: the dark ones taken as the fort (only the %d sunlit left out)')
                    :format(#dark_surface + #sunlit, inside, #sunlit)
                or ('only %d tiles under rock (needs %d): the %d dark not-subterranean tiles taken as the fort, the %d sunlit ones not')
                    :format(n - surface_back, need, #dark_surface, #sunlit)
            dark_surface = {}
        end
    end
    -- (0.105.26) B (2 Nov) and A: a shelter with no drink nor well in it
    -- killed by thirst. Neither inside: the left-out drink and well tiles
    -- farthest from the open entrances come back first (a well, and up to
    -- SHELTER_DRINK_BACK drink tiles); (0.105.30 fixes) from the margins and
    -- the dark not-subterranean tiles alike, the sunlit ones last.
    -- (0.105.33) L6: and with too little: a mug is not drink for forty. Under
    -- SHELTER_DRINK_PER_CITIZEN units a citizen and no well, the same.
    wells_inside()
    local okc0, cits0 = pcall(function() return #report_citizens(true) end)
    cits0 = okc0 and cits0 or 0
    local want_drink = math.max(1, SHELTER_DRINK_PER_CITIZEN * cits0)
    local want_food = math.max(1, SHELTER_FOOD_PER_CITIZEN * cits0)
    -- (r1 g3) water enough: the drink, and each well for SHELTER_CIVS_PER_WELL
    -- civilians (a well for any number was water enough before)
    local function watered()
        return well_tiles * SHELTER_CIVS_PER_WELL * SHELTER_DRINK_PER_CITIZEN + drink_units >= want_drink
    end
    local back = 0
    if not watered() then
        local cand = {}
        for _, list in ipairs({held, dark_surface, sunlit}) do
            for _, t in ipairs(list) do
                if t[5] == 'drink' and not t.taken then table.insert(cand, t) end
            end
        end
        for _, w in ipairs(wells) do
            if not w.taken and #w.members > 0 then
                local far, light = nil, true
                for _, m in ipairs(w.members) do
                    if far == nil or m[4] < far then far = m[4] end
                    if not m[6] then light = false end
                end
                table.insert(cand, {nil, nil, nil, far or 0, 'well', light, well = w})
            end
        end
        table.sort(cand, function(a, c)
            if a[6] ~= c[6] then return not a[6] end
            if a[5] ~= c[5] then return a[5] == 'drink' end
            return a[4] > c[4]
        end)
        for _, t in ipairs(cand) do
            -- (a sunlit one only when nothing in the dark gave drink or a well)
            if t[6] and drink_tiles + well_tiles > 0 then break end
            if t[5] == 'drink' and back < SHELTER_DRINK_BACK and drink_units < want_drink then
                take(t); back = back + 1
            elseif t[5] == 'well' and not watered() then
                take_well(t.well, true)
                if t.well.taken then back = back + 1 end
            end
            if watered() then break end
        end
        if back > 0 then
            info.drink_back = back
            info.drink_note = ('no drink nor well away from the open entrances and the surface: %d drink and well tile%s taken back')
                :format(back, back == 1 and '' or 's')
        end
    end
    -- (0.105.33) food the same way: under SHELTER_FOOD_PER_CITIZEN units a
    -- citizen, the left-out food tiles come back, dark and far first
    if food_units < want_food then
        local cand = {}
        for _, list in ipairs({held, dark_surface, sunlit}) do
            for _, t in ipairs(list) do
                if food[t.k] and not t.taken then table.insert(cand, t) end
            end
        end
        table.sort(cand, function(a, c)
            if a[6] ~= c[6] then return not a[6] end
            return a[4] > c[4]
        end)
        local fb = 0
        for _, t in ipairs(cand) do
            if t[6] and food_units > 0 then break end
            if fb >= SHELTER_FOOD_BACK or food_units >= want_food then break end
            take(t); fb = fb + 1
        end
        if fb > 0 then
            info.food_back = fb
            info.food_note = ('too little food away from the open entrances and the surface: %d food tile%s taken back')
                :format(fb, fb == 1 and '' or 's')
        end
    end
    local rest = {}
    for _, t in ipairs(held) do if not t.taken then table.insert(rest, t) end end
    held = rest
    info.excluded = #held
    if #held > 0 then
        local where = {}
        for i, e in ipairs(open) do
            if i <= 4 then
                table.insert(where, ('x%d y%d z%d (%s, %s)'):format(e.x, e.y, e.z, tostring(e.kind), e.why))
            end
        end
        info.why = ('%d tiles left out: within %d tiles (and %d levels) of, or on the stairs of, %d entrance%s not shut: %s')
            :format(#held, SHELTER_MARGIN, SHELTER_MARGIN_Z, #open, #open == 1 and '' or 's',
                    table.concat(where, '; ') .. (#open > 4 and '; ...' or ''))
        if n < need then
            -- too few away from them: the farthest of the left-out tiles back
            table.sort(held, function(a, c) return a[4] > c[4] end)
            local fb = 0
            for _, t in ipairs(held) do
                if n >= need then break end
                take(t)
                fb = fb + 1
                if t.surface then surface_back = surface_back + 1 end
            end
            info.excluded = #held - fb
            info.fallback = true
            info.taken_back = fb
            info.note = ('only %d tiles away from the open entrances (needs %d): the %d farthest of the left-out tiles taken back')
                :format(n - fb, need, fb)
        end
    end
    local surface_out = 0
    for _, list in ipairs({dark_surface, sunlit}) do
        for _, t in ipairs(list) do
            if t.taken then surface_back = surface_back + 1 else surface_out = surface_out + 1 end
        end
    end
    if surface_out > 0 or surface_back > 0 then info.surface_out = surface_out end
    if surface_back > 0 then info.surface_back = surface_back end
    wells_inside()                -- (a well beside the tiles taken back above)
    if n < need then info.short = ('the shelter holds %d tiles (needs %d): the sunlit surface and the AI\'s hall and keep stay out'):format(n, need) end
    info.drink_tiles, info.well_tiles = drink_tiles, well_tiles
    info.drink_units, info.food_units, info.food_tiles = drink_units, food_units, food_tiles
    if drink_tiles + well_tiles == 0 then
        info.no_water = 'the shelter holds no drink and no well'
    elseif well_tiles == 0 and drink_units < want_drink then
        info.drink_short = ('the shelter holds %d drink for %d citizens and no well'):format(drink_units, cits0)
    elseif not watered() then
        info.drink_short = ('the shelter holds %d drink and %d well(s) for %d citizens (a well for every %d)')
            :format(drink_units, well_tiles, cits0, SHELTER_CIVS_PER_WELL)
    end
    info.civs = cits0
    if not watered() then info.water_short = true end
    if food_units == 0 then
        -- (0.119 n5) said only of a whole reading, and of the fort's own floors: a picked level without a pile is the pick's fault
        -- (planner_shelter gives such a one up), no reason to send every squad out at any odds
        local other = 0
        for k, u in pairs(only and food or {}) do
            local x, y, z = k:match('^(%-?%d+),(%-?%d+),(%-?%d+)$')
            z = tonumber(z)
            local okf, f = pcall(dfhack.maps.getTileFlags, tonumber(x), tonumber(y), z)
            if z and not only[z] and not (okf and f and f.outside) then other = other + u end
        end
        if not okw or not food_read then info.food_unread = true
        elseif other > 0 then info.food_elsewhere = other
        else info.no_food = 'the shelter holds no food' end
    end
    -- (0.105.47, J1) a gathering strange mood's workshop and the items it
    -- still needs go in too: I7a, five moods cancelled "Forbidden area" when
    -- the AI's alarm kept the dwarf from them (lua/ai-mood-help.lua)
    pcall(function()
        local r = reqscript('ai-mood-help').add_mood_spots(b, false)
        if r and (r.added or 0) > 0 then n = n + r.added; info.mood_tiles = r.added end
    end)
    -- (R37 item6) an open were_cells level's tiles too, while a curse is
    -- known or the level is urgent (add_were_cells), the margins kept
    local okw, wr = pcall(add_were_cells, b, open, false)
    if okw and type(wr) == 'table' and (wr.levels or 0) > 0 then
        n = n + (wr.added or 0)
        info.were_tiles, info.were_excluded = wr.added, wr.excluded
    end
    return n, info
end
