-- ai-builder-projects-start: start_project: a new project's site, its plan laid and its dig ordered.
--
-- (0.112) A part of ai-builder, not a script of its own: ai-builder.lua loads it into its own environment, right after
-- ai-builder-projects, so every name here is reqscript('ai-builder').name and the names defined there are in reach.

PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-projects-start'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local ez, stair_cells, site_dig_cells, extra_list, plain_rooms = PROJECTS_START_LOCALS.ez, PROJECTS_START_LOCALS.stair_cells, PROJECTS_START_LOCALS.site_dig_cells, PROJECTS_START_LOCALS.extra_list, PROJECTS_START_LOCALS.plain_rooms   -- the locals of ai-builder-projects

local function check_dig(L, site, params, own_place, dry_run)
    local kind = params.kind
    -- Dry run: Quickfort must agree that every tile can be designated.
    local dig = site_dig_cells(L, site.extra)
    if params.urgent == true then dig = prioritized(dig, URGENT_DIG_PRIORITY) end   -- (0.104.128)
    if own_place then dig = ruler_dig(dig) end      -- (0.109) after the fort's own digging
    local expected = count(L.tiles) + count(site.extra)
    local a, stair = site.anchor, site.stair
    -- (p2b) centred on a wide staircase: its steps, dug or planned, are no floor of the level's
    local own_steps = a.x == stair.x and a.y == stair.y and steps_here(a.x, a.y, site.z) or nil
    if own_steps then
        dig = floor_cells_without(dig, own_steps)
        for x, col in pairs(own_steps) do for y in pairs(col) do if has(L.tiles, x, y) or has(site.extra, x, y) then expected = expected - 1 end end end
    end
    local dry = quickfort_apply('dig', dig, site.z, a.x, a.y, 'run', true)
    if stat(dry, 'dig_designated') ~= expected or stat(dry, 'dig_invalid_tiles') > 0
            or stat(dry, 'out_of_bounds') > 0 or stat(dry, 'invalid_keys') > 0 then
        local again = type(dry) == 'table' and dry.dig_guard_retry == true      -- (0.114) no fault of the place
        if not dry_run and not again then pcall(mark_refused_site, site.area) end
        return nil, {ok = false, error = ('dry run disagreed: %d of %d tiles designatable'):format(
            stat(dry, 'dig_designated'), expected)
            .. dig_guard_note(dry)}   -- (0.105.40b) the dig guard's
    end

    local stairs_cells = site.extend and stair_cells(stair, site.z) or {}
    -- (r35a) the stairs tried too before anything is designated: a refused stair tile
    -- (an old bottom DF won't re-dig, a tile already marked) undid the whole level every
    -- time and the search chose the same site again (D, 26 Nov: 19 times since 11:50)
    for _, c in ipairs(stairs_cells) do
        local s = quickfort_apply('dig', {{x = 0, y = 0, text = c.text}}, c.z, stair.x + (c.dx or 0), stair.y + (c.dy or 0), 'run', true)
        if stat(s, 'dig_designated') ~= 1 then
            local okt, tt = pcall(function() return df.tiletype[dfhack.maps.getTileType(stair.x + (c.dx or 0), stair.y + (c.dy or 0), c.z)] end)
            local okf, fl = pcall(function() return dfhack.maps.getTileFlags(stair.x + (c.dx or 0), stair.y + (c.dy or 0), c.z) end)
            if not okf then fl = nil end
            local why = ('%s at x%d y%d z%d%s'):format(okt and tostring(tt) or 'unreadable tile', stair.x, stair.y, ez(c.z),
                (fl and fl.dig ~= df.tile_dig_designation.No) and ', already marked for digging' or '')
            if not dry_run then pcall(mark_bad_extension, stair.x, stair.y, why) end
            return nil, {ok = false, error = ('the stairs down can\'t be dug (%s): that staircase isn\'t extended for a season; another site next time'):format(why)}
        end
    end
    -- (0.120, package 1) each stage of the cut: the search has shown rock all round (check_site), not that every tile is reached
    local cut = stage_cells({}, dig, site.z, a.x, a.y)
    for _, c in ipairs(stairs_cells) do stage_cells(cut, {{x = 0, y = 0, text = c.text}}, c.z, stair.x + (c.dx or 0), stair.y + (c.dy or 0)) end
    local unsafe = stage_refusal(kind, cut, {proved = {WATER = true}, area = site.area, stair = stair, stair_cells = #stairs_cells > 0, dry_run = dry_run,
                                             more_stairs = {{x = stair.x, y = stair.y, z_top = stair.z_top, z_bottom = math.min(stair.z_bottom, site.z), steps = stair.steps}}})
    if unsafe then return nil, unsafe end
    return {dig = dig, stairs = stairs_cells, expected = expected}
end

-- params: kind + layout params (rooms, room_size, tables, piles, shops).
-- dry_run: find the site and check it with Quickfort, but change nothing.
function start_project(params, now, dry_run)
    local began = os.clock()
    OFFSET = elevation_offset()
    local kind = params.kind
    -- (0.105.54) a workshops level is planned for several shops (workshop_spares)
    if kind == 'workshops' then
        params.spare, params.spare_for = workshop_spares(params)
    end
    local L, err = layouts.make(kind, params)
    if not L then return {ok = false, rejected = true, error = err} end
    local data = load_projects()
    local cottage = kind == 'bedrooms' and params.cottage_court and reqscript('ai-cottage-court')
    if cottage and cottage.row(data) then
        return {ok = false, rejected = true, error = 'this fort already has a cottage court'}
    end
    local shrine = params.shrine_season and reqscript('ai-shrine')
    if shrine and shrine.used(data, now, landmarks_data()) then
        return {ok = false, rejected = true, error = 'a prayer room was already started this season'}
    end
    local open = open_projects(data)
    -- (a farm level gets one more slot: food comes before everything else)
    -- (urgent: what a well or a strange mood is waiting for; a dwarf's
    -- sanity or the fort's water doesn't wait for a bedroom level)
    -- (0.104.12) two urgent ones beyond the two (Enxah: soap for festering
    -- wounds and tombs for 35 dead both waited on one extra slot)
    -- (R1 g6) a workshops level a strange mood waits for (params.mood) takes no
    -- slot: R-AD, A's jeweller's refused 19 times and D's 15 by "already N
    -- unfinished building projects" while moods wanted a cut gem; two died
    -- (urgent workshops levels open at most MOOD_SHOP_OPEN_MAX: one stuck
    -- furnishing is no "coming" shop to the brain, so another would follow)
    -- (R2 h3) one pool with the other small needs (need_slot_free): a paper shop, a
    -- well, a still or kitchen while drink or meals are short
    local mood_shop = need_slot_free(open, params, kind)
    -- (r2h4) the crossbow squad's Bowyer's workshop (params.crossbows, the bridge
    -- lets it through for a lone Bowyers) takes no slot either: one such level
    -- open at a time, and not past MOOD_SHOP_OPEN_MAX urgent workshops levels
    local bowyer_shop = params.crossbows == true and kind == 'workshops'
    if bowyer_shop then
        local n = 0
        for _, q in ipairs(open) do
            local qp = type(q.params) == 'table' and q.params or {}
            if q.kind == 'workshops' and (q.crossbows == true or qp.crossbows == true) then
                bowyer_shop = false
            elseif q.kind == 'workshops' and (q.urgent == true or qp.urgent == true) then
                n = n + 1
            end
        end
        bowyer_shop = bowyer_shop and n < MOOD_SHOP_OPEN_MAX
        mood_shop = mood_shop or bowyer_shop
    end
    -- (0.109) the ruler's lease: its own place beside the fort's, one, none in danger (ai-builder-ruler)
    local own_place = params.ruler == true
    if own_place then
        local no = ruler_refusal(open)
        if no then return no end
    end
    if not mood_shop and not own_place and #open >= slot_cap(open) + (params.urgent == true and URGENT_EXTRA or (kind == 'farms' and 1 or 0))
        + (kind == 'were_cells' and 2 or 0) then
        return {ok = false, rejected = true,
                error = ('already %d unfinished building projects'):format(#open)}
    end
    -- (0.118b) a royal suite long waited for is urgent for its place alone: dug at the ordinary level, never beside the tombs
    -- and the hospital, nor its row told as urgent (the brain raised it to 2 and then 1, and held every other level behind it)
    if params.royal == true then params.urgent = nil end
    -- (layout B) hallway-first floors: a new level is offered to its floor's main hall first
    -- (floor_site, ai-builder-floors.lua), and placed as before when the floor says no. Off
    -- (the Rules switch at classic, a kind that stays classic, the floor parts absent, the
    -- settings unreadable) nothing below runs differently.
    local floors_on = not (params.ward_zone or params.shrine_role or cottage)
        and type(floor_site) == 'function' and type(floor_mode) == 'function'
        and FLOOR_KINDS and FLOOR_KINDS[kind] and params.floor ~= false and params.join ~= false
        and floor_mode() == 'hallway'
    -- (0.105.54) a workshop goes into a standing workshops level first (join_workshop_level)
    -- (layout B) with the floors on only into a free room now; the level is extended after the floor refused
    local join_why
    if floors_on and kind == 'workshops' then params.join_steps = {'free'} end
    if kind == 'workshops' then
        local ceil0 = math.tointeger(params.max_elev)
        local okj, jr, jwhy = pcall(join_workshop_level, params, data, now, dry_run, open,
                                    ceil0 and (ceil0 - OFFSET) or nil)
        if okj and jr then return jr end
        if okj then join_why = jwhy else join_why = 'failed: ' .. tostring(jr) end
    end
    params.join_steps = nil
    -- (0.111 6.4) then rooms that stand empty, before new rock
    if not (params.ward_zone or params.ward_layout or shrine or cottage) then
        local oke, er = pcall(function() return reqscript('ai-feat-reuse').take(params, data, now, dry_run) end)
        if oke and er then return er end
    end
    local stairs, why = find_stairs(STAIRS_TO_TRY)
    -- (0.107 firstyear) the dwarves all away from the stairs (out gathering, in the shelter)
    if not stairs and params.near_stairs_only ~= true and type(known_stairs) == 'function' then
        local okk, ks = pcall(known_stairs, data.list)
        if okk then stairs = ks end
    end
    if not stairs then return {ok = false, error = why} end
    if not dry_run then clear_orphan_stairs(stairs) end      -- (0.118d)
    local reserved = {}
    for _, p in ipairs(open) do table.insert(reserved, p.area) end
    -- (0.105.22) nor where a level was given up as out of reach lately
    local banned = {}
    for _, p in ipairs(data.list) do
        if p.unreached and type(p.area) == 'table' and tonumber(p.cancelled_year)
                and df.global.cur_year - p.cancelled_year < UNREACHED_YEARS then
            table.insert(reserved, p.area)
            if type(p.stair) == 'table' and math.tointeger(p.stair.x) and math.tointeger(p.stair.y) then
                banned[math.tointeger(p.stair.x) * 100000 + math.tointeger(p.stair.y)] = true
            end
        end
    end
    for _, r in ipairs(refused_sites()) do table.insert(reserved, r) end
    add_work_boxes(reserved)            -- (0.110 3.5)
    if params.urgent == true then       -- (0.118v) what can't wait may cross the depot's planned way
        for i = #reserved, 1, -1 do if reserved[i].depot_way then table.remove(reserved, i) end end
    end
    -- (0.105.26) the area reserve holds on its own level only: B's stair
    -- column nobody reached was still offered at every other level. A stair
    -- a level was given up on as out of reach isn't used again, at any
    -- level, while no citizen can walk to it (its walk group isn't one of
    -- theirs; unknown counts as not reached)
    if next(banned) then
        stairs = unreached_stairs_dropped(stairs, banned)
        if #stairs == 0 then
            return {ok = false, error = 'every staircase near the dwarves leads only to levels given up as '
                                        .. 'out of reach (no citizen can walk to it)'}
        end
    end
    -- (0.105.47, R2 item 3) a hospital off the stairs (ai-builder-sites stair_gap_ok):
    -- its own stair's and the main stair's (the most used, the first listed)
    if kind == 'hospital' then
        L.stair_gap = HOSPITAL_STAIR_GAP
        L.main_stair = stairs[1]
    end
    local plan = type(params.plan) == 'table' and params.plan or nil
    -- (0.105.23, 14.1 step 4c) max_elev: no level above it (the Deep mine keeps under the surface)
    local ceil = math.tointeger(params.max_elev)
    local site, why2, floor_why, floor_marks, floor_big
    -- (0.109 u1) the fort's own plan first (params.grand); every other level keeps off its ground
    local grand_why
    local ward_location, ward_remote
    local shrine_home
    if cottage then
        for _, box in ipairs(stair_column(stairs[1])) do table.insert(reserved, box) end
        if type(grand_boxes) == 'function' then
            for _, box in ipairs(grand_boxes()) do table.insert(reserved, box) end
        end
        if type(floor_keep_boxes) == 'function' and type(floor_mode) == 'function' and floor_mode() == 'hallway' then
            for _, box in ipairs(floor_keep_boxes(params, stairs)) do table.insert(reserved, box) end
        end
        local searching
        site, L, why2, searching = cottage.site(reqscript('ai-builder'), layouts, L, params, data, stairs, reserved,
                                               ceil and (ceil - OFFSET), began, dry_run)
        if not site then return {ok = false, rejected = not searching, searching = searching, error = why2} end
    end
    if params.shrine_role or params.ward_zone then
        if type(grand_boxes) == 'function' then
            for _, box in ipairs(grand_boxes()) do table.insert(reserved, box) end
        end
        if type(floor_keep_boxes) == 'function' and type(floor_mode) == 'function'
                and select(2, pcall(floor_mode)) == 'hallway' then
            local ok, boxes = pcall(floor_keep_boxes, params, stairs)
            if ok and type(boxes) == 'table' then
                for _, box in ipairs(boxes) do table.insert(reserved, box) end
            end
        end
        for _, box in ipairs(stair_column(stairs[1])) do table.insert(reserved, box) end
    end
    if params.shrine_role then
        site, why2, shrine_home = shrine.site(reqscript('ai-builder'), L, params, data, stairs, reserved, ceil and (ceil - OFFSET))
        if not site then return {ok = false, rejected = true, error = why2} end
    end
    if params.ward_zone then
        local W = reqscript('ai-wards')
        local ward, loc = W.find(params.ward_zone)
        if not ward then return {ok = false, rejected = true, error = 'the first ward is gone'} end
        for _, p in ipairs(data.list) do
            if p.ward_from == ward.id and p.phase ~= 'cancelled' then
                return {ok = false, rejected = true, error = 'the ward already has its expansion'}
            end
        end
        local builder = reqscript('ai-builder')
        local full = L
        ward_remote = function() return W.second_site(builder, full, stairs, reserved, ceil and (ceil - OFFSET)), full end
        local bay
        if not ceil or ward.z <= ceil - OFFSET then
            site, bay = W.bay_site(builder, ward, stairs, reserved, params.style)
        end
        if site then
            L, ward_location = bay, loc.id
        else
            site, L = ward_remote()
            if not site then
                return {ok = false, rejected = true, error = 'no safe bay beside the ward or second stair with nearby water'}
            end
        end
    end
    if not site and not shrine and params.grand == true and type(grand_site) == 'function' then
        local okg, s1, L1 = pcall(grand_site, params, reserved, data, ceil and (ceil - OFFSET) or nil)
        if okg and s1 then site, L = s1, L1 else grand_why = tostring(okg and L1 or s1):sub(1, 200) end
    end
    if not site and type(grand_boxes) == 'function' then
        for _, r in ipairs(grand_boxes()) do table.insert(reserved, r) end
    end
    if floors_on and not site then
        local okf, s2, L2, marks, big = pcall(floor_site, params, stairs, reserved, data, ceil and (ceil - OFFSET) or nil)
        -- (dev109) a charter's clusters found no place: the usual rows, on a floor or the classic way
        if not (okf and s2) then
            local plain = plain_rooms(kind, params)
            if plain then
                L = plain
                okf, s2, L2, marks, big = pcall(floor_site, params, stairs, reserved, data, ceil and (ceil - OFFSET) or nil)
            end
        end
        if okf and s2 then
            site, L = s2, L2      -- everything below reads the floor's composed layout
        else
            floor_why = tostring(okf and L2 or s2):sub(1, 300)      -- (nil, why, marks) or the error
            floor_marks = okf and marks or nil
            floor_big = okf and type(big) == 'table' and big or nil   -- (r3 g2) too big for a run: for the brain
        end
    end
    if not site and floors_on and kind == 'workshops' then          -- the classic way: a standing level extended
        params.join_steps = nil
        local okj, jr, jwhy = pcall(join_workshop_level, params, data, now, dry_run, open, ceil and (ceil - OFFSET) or nil)
        if okj and jr then jr.not_on_floor = floor_why; jr.floor_big = floor_big; return jr end
        if okj then join_why = jwhy or join_why else join_why = 'failed: ' .. tostring(jr) end
    end
    -- (r3 g2) with the floors on, the classic level keeps clear of the floors' hubs and planned halls
    local reserved_open = reserved
    -- (r3 V2) a level sent classic on purpose (floor = false: too big for any run, a holy level with only
    -- soil left, a field custom, a landmark) keeps clear too, while the fort's floors are on
    local keep_on = floors_on or (type(floor_mode) == 'function' and FLOOR_KINDS ~= nil and FLOOR_KINDS[kind]
        and (params.floor == false or params.join == false)
        and select(2, pcall(floor_mode)) == 'hallway')
    if not site and keep_on and type(floor_keep_boxes) == 'function' then
        local okk, keep = pcall(floor_keep_boxes, params, stairs)
        if okk and type(keep) == 'table' and #keep > 0 then
            reserved = {}
            for _, r in ipairs(reserved_open) do table.insert(reserved, r) end
            for _, r in ipairs(keep) do table.insert(reserved, r) end
        end
    end
    local core_alternate
    if not site then
        local kept = stair_column(stairs[1])      -- (0.119) a level off another staircase leaves the main one its way down
        for _, r in ipairs(reserved) do table.insert(kept, r) end
        reserved = kept
        site, why2 = choose_site(L, stairs, reserved, plan, ceil and (ceil - OFFSET) or nil)
        site = site and quiet_classic(params, data, site, L, stairs, reserved, plan, ceil and (ceil - OFFSET) or nil)     -- (0.120)
        local plain = not site and plain_rooms(kind, params) or nil      -- (dev109) as above
        if plain then
            L = plain
            site, why2 = choose_site(L, stairs, reserved, plan, ceil and (ceil - OFFSET) or nil)
        end
        -- A tight landing can still take its ordinary tombs or barracks.
        if not site and params.memorial_row and (L.summary or {}).memorial_recesses then
            params.memorial_row = nil
            L = layouts.make(kind, params)
            site, why2 = choose_site(L, stairs, reserved, plan, ceil and (ceil - OFFSET) or nil)
        end
        if site and params.core_site and not core_site_levels(params.core_site, {site})[site.z] then
            local ok, better = pcall(choose_site, L, stairs, reserved, plan, ceil and (ceil - OFFSET) or nil, params.core_site)
            if ok and better and (not site.in_district or better.in_district) then core_alternate = better end
        end
    end
    -- (0.111) what the fort can't wait for finds no other place: the plan's ground gives way (ai-builder-grandplan)
    local give = not site and type(grand_gives_way) == 'function' and grand_gives_way(params, reserved)
    if give then site, why2 = choose_site(L, stairs, give, plan, ceil and (ceil - OFFSET) or nil) end
    -- (0.120, mends) nor so: size, form, the second staircase's ground, last the planned side steps (ai-builder-giveway)
    if not site and params.giveway ~= false and type(give_way_site) == 'function' then
        local okw, s3, L3, p3 = pcall(give_way_site, params, {stairs = stairs, reserved = give or reserved, open = reserved_open, data = data, plan = plan,
                                                          ceil_z = ceil and (ceil - OFFSET) or nil, floors_on = floors_on, dry_run = dry_run,
                                                          seconds = math.max(0.8, math.min(2.0, 9.0 - (os.clock() - began)))})
        if okw and s3 then site, L, params = s3, L3, p3 end
    end
    -- (0.120) nor anywhere clear of the second staircase's ground: that gives way, and the record says so
    if not site and params.giveway == false then
        local rest, held = {}, nil
        for _, r in ipairs(give or reserved) do if r.shaft_kept then held = r.shaft_kept else table.insert(rest, r) end end
        if held then
            site = choose_site(L, stairs, rest, plan, ceil and (ceil - OFFSET) or nil)
            if site and not dry_run then
                pcall(function() local S = shafts(); local rec = S.load(); S.give_way(rec, held, 'no other place for ' .. kind); S.save(rec) end)
            end
        end
    end
    reserved = reserved_open
    if site and site.quiet and not dry_run then pcall(function() reqscript('ai-quiet').log_choice({kind = kind}, site.quiet, now_tick()) end) end
    if not site and floor_big then return {ok = false, error = why2, not_on_floor = floor_why, floor_big = floor_big} end
    if not site then return {ok = false, error = why2, not_on_floor = floor_why} end

    local dig_plan, failure = check_dig(L, site, params, own_place, dry_run)
    if not dig_plan and ward_location and not failure.searching then
        local remote, full = ward_remote()
        if remote then
            site, L, ward_location = remote, full, nil
            dig_plan, failure = check_dig(L, site, params, own_place, dry_run)
        end
    end
    if not dig_plan then return failure end
    if core_alternate then
        local ok, checked = pcall(check_dig, L, core_alternate, params, own_place, true)
        if ok and checked then site, dig_plan = core_alternate, checked end
    end
    local dig, stairs_cells, expected = dig_plan.dig, dig_plan.stairs, dig_plan.expected
    local a, stair = site.anchor, site.stair
    local build, furniture = entry_door(L, site, params.style)
    local decor = decoration_cells(L, site, build)
    -- (group 6) the open ground over the level's middle (the scorecard's surface for it)
    local gx, gy = a.x, a.y
    if type(site.area) == 'table' and site.area.x1 and site.area.x2 and site.area.y1 and site.area.y2 then
        gx, gy = (site.area.x1 + site.area.x2) // 2, (site.area.y1 + site.area.y2) // 2
    end
    local okg, gz = pcall(ground_above, gx, gy, site.z)
    if not okg then gz = nil end
    local ground = gz and {ground_z = gz, ground_elevation = ez(gz), cover = gz - site.z - 1} or {}
    local where = {stair = {x = stair.x, y = stair.y, z_top = stair.z_top, z_bottom = stair.z_bottom,
                            elevation_top = ez(stair.z_top), elevation_bottom = ez(stair.z_bottom)},
                   anchor = a, corridor = site.corridor, new_corridor = site.new_corridor}
    if dry_run then
        return {ok = true, dry_run = true, kind = kind, z = site.z, elevation = ez(site.z), not_joined = join_why,
                extends_stairs = site.extend, in_district = site.in_district,
                stair = where.stair, anchor = a, corridor = site.corridor, new_corridor = site.new_corridor,
                area = site.area, tiles = expected, summary = L.summary, furniture = furniture,
                decoration = {smooth = #decor.smooth, engrave = #decor.engrave},
                ground_z = ground.ground_z, ground_elevation = ground.ground_elevation, cover = ground.cover,
                grand = site.grand and {level = site.grand.level, family = site.grand.family}, not_in_plan = grand_why,
                floor = site.floor_result, not_on_floor = floor_why}     -- (layout B)
    end

    -- The level first, then the stairs; if anything goes wrong part-way,
    -- take back everything this call designated.
    local done, result = pcall(function()
        local real = quickfort_apply('dig', dig, site.z, a.x, a.y)
        local n = stat(real, 'dig_designated')
        if (params.ward_zone or shrine or cottage) and n ~= expected then error('the room dig was only partly designated') end
        for _, c in ipairs(stairs_cells) do
            local s = quickfort_apply('dig', {{x = 0, y = 0, text = c.text}}, c.z, stair.x + (c.dx or 0), stair.y + (c.dy or 0))
            if stat(s, 'dig_designated') ~= 1 then
                pcall(mark_bad_extension, stair.x, stair.y, ('refused on z%d'):format(ez(c.z)))   -- (r35a)
                error(('could not designate the stairs on z%d'):format(ez(c.z)))
            end
        end
        return n
    end)
    if not done then
        undo_dig(dig, stairs_cells, site.z, a, stair)
        return {ok = false, error = 'designating failed and was undone: ' .. tostring(result)}
    end
    local p = {
        id = data.next_id, kind = kind, phase = 'dig',
        urgent = params.urgent == true or nil,     -- (0.105.48, A3 14) the report's row carries it
        crossbows = params.crossbows == true or nil,   -- (r2h4) the crossbow squad's Bowyer's: one open at a time
        ward_from = params.ward_zone, ward_location = ward_location, ward_layout = params.ward_layout,
        ward_entry = site.ward_entry,
        shrine_claim = shrine and true or nil,
        cottage_court = cottage and true or nil,
        shrine_walk = site.shrine_walk,
        params = {rooms = params.rooms, room_size = params.room_size, tables = params.tables, beds = params.beds,
                  dormitory = params.dormitory,
                  piles = params.piles, shops = params.shops, size = params.size,
                  plots = params.plots, plot_w = params.plot_w,
                  name = params.name, style = params.style,
                  spare = params.spare, spare_for = params.spare_for,   -- (0.105.54) its free rooms
                  deity_hf = params.deity_hf, religion = params.religion, profession = params.profession,
                  prayer_exact = params.prayer_exact},
        stair = {x = stair.x, y = stair.y}, anchor = {x = a.x, y = a.y},
        z = site.z, area = site.area, corridor = site.corridor, new_corridor = site.new_corridor,
        stairs = stairs_cells, summary = L.summary, furniture = furniture,
        links = extra_list(site.extra),   -- (0.105.41) the corridor to the level: ai-traffic's High tiles
        areas = site.areas,               -- (layout B) the new hall's box, kept beside the rooms' (project_areas)
        floor = site.floor,               -- (layout B) {id, slots, hall, piles}: the floor this level is part of
        -- the exact cells, so later steps never depend on regenerating the layout
        cells = {dig = dig, build = build, place = L.place, zone = L.zone,
                 smooth = decor.smooth, engrave = decor.engrave,
                 were = kind == 'were_cells' and L.rooms_at or nil},   -- (0.105.115 item24) ai-werecells' cells
        started = now, designated = result,
        plan = plan, in_district = site.in_district,   -- the overseer's hint, and whether it was met
        -- (0.105.54) its free rooms; (V4) none on a floor: unit_params drops the spares there and
        -- join_workshop_level skips floor levels, so save_projects must not keep it as a "free level"
        free_left = (kind == 'workshops' and not site.floor and (params.spare or 0) > 0) and params.spare or nil,
    }
    if kind == 'tavern' and params.style and params.style.dance_floor then
        local ok, floor = pcall(function() return reqscript('ai-working-halls').project_dance(L, a, site.z) end)
        if ok then p.dance_floor = floor end
    end
    -- (layout B) a floor's level: its new hall tiles are its links (links = site.links or extra_list(site.extra))
    if site.links then p.links = site.links end
    if site.grand then p.grand = {level = site.grand.level, family = site.grand.family}; p.cells.dig = site.grand.all end   -- (0.109 u1)
    data.next_id = data.next_id + 1
    table.insert(data.list, p)
    if shrine then
        data.shrine_season = shrine.season(now)
        data.shrine_home = data.shrine_home or shrine_home
    end
    local saved = save_projects(data)
    if not saved then
        undo_dig(dig, stairs_cells, site.z, a, stair)
        return {ok = false, error = 'could not save the project with the fort, so it was undone'}
    end
    if site.grand and not grand_commit(site, p.id) then      -- (0.109 u1) not booked: its rooms would be given twice
        for i = #data.list, 1, -1 do if data.list[i].id == p.id then table.remove(data.list, i) end end
        if not save_projects(data) then
            return {ok = false, project_id = p.id, error = 'the plan could not be saved, and its project could not be taken back'}
        end
        undo_dig(dig, stairs_cells, site.z, a, stair)
        return {ok = false, error = 'the fort\'s plan could not be saved, so the level was undone'}
    end
    if site.extend then
        shaft_put{x = stair.x, y = stair.y, steps = stair.steps and foot_steps(stair) or nil, z_top = stair.z_top, z_bottom = site.z,
                  state = 'marked', from = 'extension'}      -- (0.120)
    end
    -- (layout B) the floor's record: the level booked on it, or why it went the classic way
    if site.floor and type(floor_commit) == 'function' then
        pcall(floor_commit, site, p.id)
    elseif floors_on and floor_why and type(floor_fallback) == 'function' then
        pcall(floor_fallback, kind, floor_why, ez(site.z), floor_marks)
    end
    return {ok = true, project_id = p.id, kind = kind, z = site.z, elevation = ez(site.z),
            grand = p.grand, not_in_plan = grand_why,                -- (0.109 u1)
            quiet = site.quiet,                                      -- (0.120) the beds its digging wakes, when any were weighed
            work = site.work,                                        -- (0.120 p5) the walk of an average load: {steps, weighed, over}
            floor = site.floor_result, not_on_floor = floor_why,     -- (layout B)
            floor_big = floor_big,                                   -- (r3 g2) {need, run_max, kind}: too big for a run
            extends_stairs = site.extend, in_district = site.in_district,
            stair = {x = stair.x, y = stair.y},
            anchor = a, corridor = site.corridor, new_corridor = site.new_corridor,   -- (0.105.33) Spacing
            tiles = expected, designated = result, summary = L.summary,
            ground_z = ground.ground_z, ground_elevation = ground.ground_elevation, cover = ground.cover,  -- (group 6)
            not_joined = join_why,     -- (0.105.54) why no standing workshops level took the shops
            warning = (result ~= expected) and ('only %d of %d tiles designated'):format(result, expected) or nil}
end

-- (0.120, package 4) A level placed the old way, weighed the same: when its digging wakes more than a bed or two, one shorter
-- search more with the ground round the beds in use reserved; the less dear of the two places is taken.
QUIET_SECONDS = 1
function quiet_classic(params, data, site, L, stairs, reserved, plan, ceil_z)
    local ctx = type(quiet_context) == 'function' and quiet_context(params, data)       -- (a builder without its floor parts)
    if not ctx then return site end
    local Q = reqscript('ai-quiet')
    local first = Q.weigh(ctx, site, site.z)
    if ctx.work then work_weigh(ctx, first, site, L) end      -- (0.120 p5) a fallback shop asks the same walking limit
    local far = first.walk and first.walk > ctx.work.ask.limit
    local noisy = first.points > Q.TOLERATE
    if noisy or far and ctx.work.budget.left > 0 then
        local more, whole = {}, SEARCH_SECONDS
        for _, r in ipairs(reserved) do more[#more + 1] = r end
        for _, b in ipairs(Q.noisy_boxes(ctx)) do more[#more + 1] = b end
        for _, b in ipairs(far and Q.site_boxes(site) or {}) do more[#more + 1] = b end
        local began = os.clock()
        SEARCH_SECONDS = math.min(whole, QUIET_SECONDS, noisy and QUIET_SECONDS or ctx.work.budget.left)
        local ok, s2 = pcall(choose_site, L, stairs, more, plan, ceil_z)
        SEARCH_SECONDS = whole
        if not noisy then ctx.work.budget.left = math.max(0, ctx.work.budget.left - (os.clock() - began)) end
        if ok and s2 then
            local second = Q.weigh(ctx, s2, site.z)
            if ctx.work then work_weigh(ctx, second, s2, L) end
        end
    end
    if ctx.work then work_settle(ctx) end
    local got = ctx.cands[Q.best(ctx.cands) or 1]
    if ctx.role ~= 'none' then got.site.quiet = {points = got.points, why = got.why, looked = #ctx.cands} end
    got.site.work = ctx.work and work_note(got, ctx.work.ask.limit) or nil
    return got.site
end

-- (R2 h3) start_project_level, and the small need it was started for (params.need,
-- NEED_KINDS) kept on the new project (`need`): it is counted in the needs' pool
-- (need_slot_free) and not in the ordinary cap (slot_cap). The level is made by
-- several paths (a new level, a standing level's free room, an extension, a
-- floor), so the mark is put on once the project exists.
start_project_level = start_project
function start_project(params, now, dry_run)
    GAVE = nil
    if type(work_begin) == 'function' then work_begin(params) end
    local r = start_project_level(params, now, dry_run)
    if GAVE and type(r) == 'table' and r.ok then give_way_done(r, dry_run) end      -- (0.120, mends)
    if type(params) == 'table' and params.ruler == true and not dry_run then mark_ruler(r) end   -- (0.109)
    note_level(params, r, dry_run)                                                               -- (0.120) the works' book
    local need = type(params) == 'table' and project_need(params, params.kind) or nil
    if need and not dry_run and type(r) == 'table' and r.ok and math.tointeger(r.project_id) then
        pcall(function()
            local data = load_projects()
            local p
            for _, q in ipairs(data.list) do if q.id == r.project_id then p = q end end
            if p and p.need == nil then
                p.need = need
                save_projects(data, true)
            end
        end)
        r.need = need
    end
    return r
end
