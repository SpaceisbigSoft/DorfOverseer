-- ai-camera-finds: what is worth a shot: artifacts, new levels, small scenes, legends, the slow changes; and the tour's stops.
--
-- (0.113) A part of ai-camera, not a script of its own: ai-camera.lua loads it into its own environment, so
-- every name here is reqscript('ai-camera').name and the names defined there are in reach. Split off ai-camera.

if not CAMERA_PART_LOCALS then qerror('ai-camera-finds is a part of ai-camera; run ai-camera') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-camera-finds'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local U, TOUR_ZONES, now, name_of, short_name, v2, taste, HELP, pos_of, remember, elev_offset = CAMERA_PART_LOCALS.U, CAMERA_PART_LOCALS.TOUR_ZONES, CAMERA_PART_LOCALS.now, CAMERA_PART_LOCALS.name_of, CAMERA_PART_LOCALS.short_name, CAMERA_PART_LOCALS.v2, CAMERA_PART_LOCALS.taste, CAMERA_PART_LOCALS.HELP, CAMERA_PART_LOCALS.pos_of, CAMERA_PART_LOCALS.remember, CAMERA_PART_LOCALS.elev_offset   -- the locals of ai-camera

-- (0.104.90) What a mood made: a new artifact on the map.
function find_artifacts()
    local okn, n = pcall(function() return #df.global.world.artifacts.all end)
    if not okn then return end
    if not CAM.art_n then CAM.art_n = n return end
    for i = CAM.art_n, n - 1 do
        pcall(function()
            local a = df.global.world.artifacts.all[i]
            local item = a.item
            local x, y, z = dfhack.items.getPosition(item)
            if not x or x < 0 then return end
            local maker                                       -- (0.106)
            pcall(function()
                for _, u in ipairs(dfhack.units.getCitizens(true)) do
                    if item.maker >= 0 and u.hist_figure_id == item.maker then maker = u; break end
                end
            end)
            local okN, nm = pcall(function()
                local T = dfhack.translation or {}
                local f = T.translateName or dfhack.TranslateName
                return dfhack.df2utf(f(a.name, true))
            end)
            local okD, desc = pcall(function()
                return dfhack.df2utf(dfhack.items.getReadableDescription and dfhack.items.getReadableDescription(item)
                    or dfhack.items.getDescription(item, 0, true))
            end)
            if maker then remember('made', maker.id, (okN and nm and nm ~= '') and nm or 'an artifact') end
            local art_name = (okN and nm and nm ~= '') and nm or 'a masterwork'
            local T = taste()
            if T and type(T.watch_artifact) == 'function' then
                pcall(T.watch_artifact, CAM, a.id, item and item.id or nil, art_name, maker and maker.id or nil)
            end
            local by = maker and v2() and ('by ' .. short_name(maker)) or nil
            add_event({x = x, y = y, z = z, prio = 75, kind = 'event', key = 'art' .. tostring(a.id), cat = 'artifact',
                       unit = maker and maker.id or nil,
                       label = 'An artifact is made: ' .. art_name,
                       sub = okD and desc and (desc .. (by and ', ' .. by or '')) or by})
        end)
    end
    CAM.art_n = n
end

-- (0.118) Words. The seventh game's captions read "The AI starts a workshops level", "A new farms level, dig", "The craftsdwarfs", "AI drill".
local LEVEL_WORDS = {workshops = 'level of workshops', bedrooms = 'level of bedrooms', farms = 'level of farm plots', storage = 'level of stores',
                     tombs = 'level of tombs', suites = 'level for the nobles', dining = 'dining hall', well = 'well', were_cells = 'set of moon cells'}
local PHASE_WORDS = {dig = 'being dug', furnish = 'being furnished'}
local SHOP_WORDS = {Craftsdwarfs = 'The craftsdwarves', MetalsmithsForge = 'The metalsmith\'s forge', MagmaForge = 'The magma forge',
                    Siege = 'The siege workshop', Custom = 'A workshop', Tool = 'The tool shop'}
local ZONE_WORDS = {['AI gate dogs'] = 'The dogs at the gate', ['AI drill'] = 'The training ground'}
local function level_word(kind) return LEVEL_WORDS[kind] or kind .. ' level' end

-- why this level is dug, in the AI's words; kept by the level's id: two workshop levels both ended with the newer one's reason
local function why_level(id, kind)
    CAM.level_why, CAM.why_said = CAM.level_why or {}, CAM.why_said or {}
    -- (0.118) as the keeper says them (overseer_words short): these two kinds never had their reason
    local said = kind == 'were_cells' and 'werebeast cell' or kind == 'memorial' and 'memorial.-' or kind:gsub('%p', '%%%0')
    if CAM.level_why[id] == nil then
        for _, s in ipairs(CAM.brain.news or {}) do
            local why = s:match('^dig a new ' .. said .. ' level: (.+)$')
            -- (0.118) a reason is one level's: a new level seen before its own came was given the last one's
            if why and not CAM.why_said[s] then CAM.level_why[id], CAM.why_said[s] = why, true; break end
        end
    end
    return CAM.level_why[id]
end

-- (0.104.90) The AI's levels: one started, one finished.
function find_levels()
    local ok, list = pcall(function() return reqscript('ai-builder').load_projects().list or {} end)
    if not ok then return end
    local first = CAM.proj == nil
    CAM.proj = CAM.proj or {}
    local phase = {}
    for _, p in ipairs(list) do phase[tostring(p.id)] = p.phase end
    local alone = {}                                         -- open levels of a kind
    local function open(id) return phase[id] ~= nil and phase[id] ~= 'done' and phase[id] ~= 'failed' and phase[id] ~= 'cancelled' end
    for _, p in ipairs(list) do if open(tostring(p.id)) then alone[tostring(p.kind)] = (alone[tostring(p.kind)] or 0) + 1 end end
    for _, p in ipairs(list) do
        local id, a = tostring(p.id), p.area
        local was = CAM.proj[id]
        -- (0.118) asked again while it is dug: the level often stands before the keeper's report of it comes
        if (was == nil and not first or alone[tostring(p.kind)] == 1) and open(id) then why_level(id, tostring(p.kind)) end
        if not first and a and a.x1 then
            local c = {x = (a.x1 + a.x2) // 2, y = (a.y1 + a.y2) // 2, z = a.z}
            local kind = tostring(p.kind or 'new')
            local work = taste() and taste().work_name(CAM, p.id)          -- (0.110) a named work, by its name
            if was == nil and (p.phase == 'dig' or p.phase == 'furnish') then
                add_event({x = c.x, y = c.y, z = c.z, prio = 45, kind = 'event', key = 'start' .. (work or id), cat = 'level',
                           label = work and ('The work on ' .. work .. ' begins') or 'The AI starts ' .. (level_word(kind):find('^[aeiou]') and 'an ' or 'a ') .. level_word(kind), sub = CAM.level_why and CAM.level_why[id], level = id})
            elseif work and was == 'dig' and p.phase == 'furnish' then      -- (0.111) the middle of the story
                taste().dug(CAM, id, work, c, HELP)
            elseif was and was ~= 'done' and p.phase == 'done' and not (work and taste().his(CAM, id)) then
                local whole = work and taste().done_label(CAM, p.id, work, open)
                if work and not whole then goto next end
                local is_gp_heart = p.grand and CAM.gp and CAM.gp.genes
                    and (p.heart == true or tostring(p.kind) == 'dining' or tostring(p.kind) == 'commons'
                         or tostring(p.kind) == 'cloister' or tostring(p.kind) == 'street')
                if is_gp_heart and not work then
                    local g = CAM.gp.genes
                    local shape = g.heart_shape and (g.heart_shape .. ' ') or ''
                    add_event({x = c.x, y = c.y, z = c.z, prio = 66, kind = 'event', key = 'done' .. id, cat = 'gp_heart',
                               unveil = true,
                               label = ('The %s%s stands finished'):format(shape, g.heart or level_word(kind)),
                               sub = (CAM.level_why or {})[id] or ('grand plan %s'):format(g.ways or 'heart')})
                else
                    add_event({x = c.x, y = c.y, z = c.z, prio = work and 63 or 48, kind = 'event', key = 'done' .. id, cat = 'level',
                               unveil = p.grand and true or nil,
                               label = whole or ('The new %s is finished'):format(level_word(kind)), sub = (CAM.level_why or {})[id]})
                end
            end
        end
        ::next::
        CAM.proj[id] = p.phase
    end
end

local function first_unit(ev)
    for _, f in ipairs({function() return ev.participants.units[0] end,
                        function() return ev.participants.free_units[0] end,
                        function() return ev.unit_id end, function() return ev.unit end,
                        function() return ev.groups[0].units[0] end}) do
        local ok, v = pcall(f)
        if ok and tonumber(v) and v >= 0 then return v end
    end
end

-- (0.104.90) Small scenes: performances, worship, lessons, play, sparring.
function find_scenes()
    local ok = pcall(function()
        for _, act in ipairs(df.global.world.activities.all) do
            if not CAM.seen_act[act.id] then
                for _, ev in ipairs(act.events) do
                    local okT, t = pcall(function() return df.activity_event_type[ev:getType()] end)
                    local word = okT and SCENES[t]
                    if word then
                        local uid = first_unit(ev)
                        local u = uid and df.unit.find(uid)
                        local p = u and pos_of(u)
                        if p then
                            CAM.seen_act[act.id] = true
                            add_event({x = p.x, y = p.y, z = p.z, prio = 30, kind = 'scene', key = 'act' .. act.id,
                                       cat = 'scene_' .. t, unit = uid, ttl = 150,
                                       label = taste() and taste().scene_title(HELP, t, u, word) or word})
                            break
                        end
                    end
                end
            end
        end
    end)
    -- weddings: a citizen's spouse set where there was none
    pcall(function()
        local first = CAM.spouse == nil
        CAM.spouse = CAM.spouse or {}
        for _, u in ipairs(dfhack.units.getCitizens(true)) do
            local okS, sp = pcall(function() return u.relationship_ids.Spouse end)
            sp = okS and tonumber(sp) or -1
            local was = CAM.spouse[u.id]
            if not first and sp >= 0 and (was == nil or was < 0) then
                local other = df.unit.find(sp)
                local p = pos_of(u)
                if p and other then
                    local a, b = math.min(u.id, sp), math.max(u.id, sp)
                    add_event({x = p.x, y = p.y, z = p.z, prio = 45, kind = 'event', key = ('wed%d_%d'):format(a, b),
                               cat = 'wedding', unit = u.id, label = name_of(u) .. ' and ' .. name_of(other) .. ' are married'})
                end
            end
            CAM.spouse[u.id] = sp
        end
    end)
    return ok
end

-- (0.106) A legendary dwarf worth a look: one the camera knew before (a migrant
-- comes with the skill), the fort's only one in that skill, one in LEGEND_GAP_S;
-- the others are counted and named in the next one's line.
local function find_legends()
    local first, had = CAM.known == nil, CAM.known or {}
    CAM.known, CAM.legend = {}, CAM.legend or {}
    local holders, fresh_ones = {}, {}
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        CAM.known[u.id], CAM.folk[u.id] = true, true
        local okS, skills = pcall(function() return u.status.current_soul.skills end)
        for _, s in ipairs(okS and skills or {}) do
            if s.rating >= 15 then
                holders[s.id] = (holders[s.id] or 0) + 1
                local k = u.id .. ':' .. s.id
                if not CAM.legend[k] and not first and had[u.id] then table.insert(fresh_ones, {u = u, id = s.id}) end
                CAM.legend[k] = true
            end
        end
    end
    for _, l in ipairs(fresh_ones) do
        local p = pos_of(l.u)
        if p and holders[l.id] == 1 and now() - CAM.legend_at >= LEGEND_GAP_S then
            local okC, cap = pcall(function() return df.job_skill.attrs[l.id].caption_noun end)
            local more = CAM.legends_more
            CAM.legend_at, CAM.legends_more = now(), 0
            add_event({x = p.x, y = p.y, z = p.z, prio = 40, kind = 'event', key = 'leg' .. l.u.id .. ':' .. l.id,
                       cat = 'legend', unit = l.u.id,
                       label = ('%s is now a legendary %s'):format(short_name(l.u),
                           (okC and cap or tostring(df.job_skill[l.id])):lower()),
                       sub = 'the fort\'s first' .. (more > 0 and (' (%d other legends since the last shown)'):format(more) or '')})
        else
            CAM.legends_more = CAM.legends_more + 1
        end
    end
end

-- (0.104.90) A dwarf reaching legendary skill; a new noble in office.
function find_slow()
    if v2() then pcall(find_legends) else
    pcall(function()
        local first = CAM.legend == nil
        CAM.legend = CAM.legend or {}
        for _, u in ipairs(dfhack.units.getCitizens(true)) do
            local okS, skills = pcall(function() return u.status.current_soul.skills end)
            if okS and skills then
                for _, s in ipairs(skills) do
                    if s.rating >= 15 then
                        local k = u.id .. ':' .. s.id
                        if not CAM.legend[k] then
                            CAM.legend[k] = true
                            local p = pos_of(u)
                            if not first and p then
                                local okC, cap = pcall(function() return df.job_skill.attrs[s.id].caption_noun end)
                                add_event({x = p.x, y = p.y, z = p.z, prio = 40, kind = 'event', key = 'leg' .. k,
                                           cat = 'legend', unit = u.id,
                                           label = ('%s is now a legendary %s'):format(short_name(u),
                                               (okC and cap or tostring(df.job_skill[s.id])):lower())})
                            end
                        end
                    end
                end
            end
        end
    end)
    end
    pcall(function()
        local first = CAM.nobles == nil
        CAM.nobles = CAM.nobles or {}
        local ent = U.fort_entity()
        if not ent then return end
        local names = {}
        for _, pos in ipairs(ent.positions.own) do
            local okN, n = pcall(function() return pos.name[0] end)
            names[pos.id] = okN and n ~= '' and n or nil
        end
        for _, asg in ipairs(ent.positions.assignments) do
            local okH, hf = pcall(function() return asg.histfig2 end)
            if not okH or hf == nil then okH, hf = pcall(function() return asg.histfig end) end
            hf = okH and tonumber(hf) or -1
            local was = CAM.nobles[asg.id]
            if not first and hf >= 0 and hf ~= was and names[asg.position_id] then
                local fig = df.historical_figure.find(hf)
                local u = fig and df.unit.find(fig.unit_id)
                local p = u and pos_of(u)
                if p then
                    add_event({x = p.x, y = p.y, z = p.z, prio = 45, kind = 'event', key = 'noble' .. asg.id .. '_' .. hf,
                               cat = 'noble', unit = u.id,
                               label = ('%s is the new %s'):format(short_name(u), dfhack.df2utf(names[asg.position_id]))})
                end
            end
            CAM.nobles[asg.id] = hf
        end
    end)
end

-- The tour ------------------------------------------------------------------------

local function bounds(b) return {x1 = b.x1, x2 = b.x2, y1 = b.y1, y2 = b.y2, z = b.z} end

function build_tour()
    local stops = {}
    local function add(s)
        s.x, s.y = (s.x1 + s.x2) // 2, (s.y1 + s.y2) // 2
        table.insert(stops, s)
    end
    -- the AI's open digs and new levels
    pcall(function()
        local B = reqscript('ai-builder')
        for _, p in ipairs(B.load_projects().list or {}) do
            local a = p.area
            if (p.phase == 'dig' or p.phase == 'furnish') and a and a.x1 then
                add({x1 = a.x1, x2 = a.x2, y1 = a.y1, y2 = a.y2, z = a.z, key = 'project' .. tostring(p.id),
                     project_dig = (p.phase == 'dig'),
                     label = (taste() and taste().work_name(CAM, p.id) or 'A new ' .. level_word(tostring(p.kind)))
                         .. ', ' .. (PHASE_WORDS[p.phase] or 'under way')})
            end
        end
    end)
    local shops, zones_seen, farm_z = {}, {}, {}
    for _, b in ipairs(df.global.world.buildings.all) do
        local t = df.building_type[b:getType()]
        if t == 'Civzone' then
            local zt = df.civzone_type[b.type]
            local word = TOUR_ZONES[zt]
            if word and not zones_seen[zt .. b.z] then
                zones_seen[zt .. b.z] = true
                local s = bounds(b)
                local nm = tostring(b.name or '')
                if nm:sub(1, 3) == 'AI ' then nm = ZONE_WORDS[nm] or '' end      -- the AI's own marks
                s.key, s.label = 'zone' .. b.id, nm ~= '' and nm or (word:sub(1, 1):upper() .. word:sub(2))
                add(s)
            end
        elseif t == 'Workshop' or t == 'Furnace' then
            local ok, sub = pcall(function()
                return t == 'Workshop' and df.workshop_type[b:getSubtype()] or df.furnace_type[b:getSubtype()]
            end)
            sub = ok and sub or t
            -- (0.104.90) one stop for each kind; the busiest of them is shown
            local s = shops[sub]
            if not s then
                s = bounds(b)
                s.key = 'shop' .. sub
                s.label = SHOP_WORDS[sub] or ('The %s'):format(tostring(sub):gsub('(%l)(%u)', '%1 %2'):lower())
                s.bids = {}
                shops[sub] = s
                add(s)
            end
            if #s.bids < 12 then table.insert(s.bids, b.id) end
        elseif t == 'FarmPlot' and not farm_z[b.z] then
            farm_z[b.z] = true
            local s = bounds(b)
            s.key, s.label = 'farm' .. b.z, 'The farms'
            add(s)
        end
    end
    pcall(function()
        local G = reqscript('ai-gates').GATES
        local e = G and G.entrances and G.entrances[1]
        if e and e.x then
            add({x1 = e.x, x2 = e.x, y1 = e.y, y2 = e.y, z = e.z, key = 'gate', label = 'The main gate', always = true})
        end
    end)
    -- (0.104.93) halls of one kind on several levels all read "A meeting hall" (15 of
    -- 96 tour stops on 26 Oct looked like one hall shown over and over): name the place
    local count = {}
    for _, s in ipairs(stops) do count[s.label] = (count[s.label] or 0) + 1 end
    for _, s in ipairs(stops) do
        if count[s.label] > 1 and tostring(s.key):sub(1, 4) == 'zone' then
            local d = district_of(s.z)
            s.label = s.label .. (d and (' in ' .. d) or (', level ' .. (s.z + elev_offset())))
        end
    end
    CAM.tour, CAM.tour_built = stops, now()
    return #stops
end

-- (v4) Phase 9 grand_plan architectural milestones (read-only on ai-builder.grand_report).
function find_grandplan()
    local ok, B = pcall(reqscript, 'ai-builder')
    if not (ok and B and type(B.grand_report) == 'function') then return end
    local okr, gp = pcall(B.grand_report)
    if not (okr and type(gp) == 'table' and gp.genes and gp.stair) then return end
    local first = CAM.gp == nil
    CAM.gp = CAM.gp or {composed = false, void_step = nil, levels_full = {}}
    local g = gp.genes
    CAM.gp.genes = g
    CAM.gp.stair = gp.stair
    local zoff = elev_offset()
    local z_top = gp.elevation_top and (gp.elevation_top - zoff) or nil
    if not first and not CAM.gp.composed and z_top then
        CAM.gp.composed = true
        local shape = g.heart_shape and (g.heart_shape .. ' ') or ''
        add_event({
            x = gp.stair.x, y = gp.stair.y, z = z_top, prio = 56, kind = 'event',
            key = 'gp_composed', cat = 'grandplan', unveil = true, allow_rock = true,
            label = ('Grand plan laid: %s%s, %s ways'):format(shape, g.heart or 'hall', g.ways or 'cross'),
            sub = ('%d levels planned for %d dwarves'):format(#(gp.levels or {}), gp.for_dwarves or 0),
        })
    elseif first then
        CAM.gp.composed = true
    end
    if not first and gp.void and gp.void ~= CAM.gp.void_step
            and (gp.void == 'cutting' or gp.void == 'done') and z_top then
        local shape = g.heart_shape and (g.heart_shape .. ' ') or ''
        add_event({
            x = gp.stair.x, y = gp.stair.y, z = z_top, prio = 64, kind = 'event',
            key = 'gp_void_' .. tostring(gp.void), cat = 'grandplan', unveil = true,
            project_dig = (gp.void == 'cutting'),
            label = gp.void == 'done' and 'The central void opens to the floor below'
                or 'Cutting the central void of the grand plan',
            sub = ('%s%s'):format(shape, g.heart or 'heart'),
        })
    end
    CAM.gp.void_step = gp.void
    for k, lv in ipairs(gp.levels or {}) do
        if (lv.used or 0) > 0 and (lv.free or 0) == 0 and not CAM.gp.levels_full[k] then
            CAM.gp.levels_full[k] = true
            if not first and lv.elevation then
                add_event({
                    x = gp.stair.x, y = gp.stair.y, z = lv.elevation - zoff,
                    prio = 58, kind = 'event', key = 'gp_lvl_' .. k, cat = 'grandplan', unveil = true,
                    label = ('Grand plan %s level %d is complete'):format(lv.family or 'fort', k),
                    sub = ('%s halls, %s symmetry'):format(g.hall_shape or 'square', g.symmetry or 'free'),
                })
            end
        end
    end
end

-- (v4) Waterworks / magma activation beats (read-only on ai-waterworks.report, 30s poll).
local WW_ACTIVE_STAGES = {filling = 'filling', running = 'running', done = 'active'}
function find_waterworks()
    if now() - (CAM.ww_at or 0) < 30 then return end
    CAM.ww_at = now()
    local ok, W = pcall(reqscript, 'ai-waterworks')
    if not (ok and W and type(W.report) == 'function') then return end
    local okr, rep = pcall(W.report)
    if not (okr and type(rep) == 'table' and type(rep.works) == 'table') then return end
    local first = CAM.ww_stages == nil
    CAM.ww_stages = CAM.ww_stages or {}
    local zoff = elev_offset()
    for id, wk in pairs(rep.works) do
        local sid = tostring(id)
        local st = type(wk) == 'table' and wk.stage or nil
        local was = CAM.ww_stages[sid]
        if not first and st and st ~= was and WW_ACTIVE_STAGES[st] then
            local pt = wk.gate_at or wk.lever_at or wk.pos
            local pz = pt and (pt.z or (pt.e and pt.e - zoff))
            if pt and pt.x and pt.y and pz then
                local kind = tostring(wk.kind or 'waterwork'):gsub('_', ' ')
                add_event({
                    x = pt.x, y = pt.y, z = pz, prio = 64, kind = 'event',
                    key = 'ww_' .. sid .. '_' .. st, cat = 'waterworks', unveil = true,
                    label = ('Waterworks %s: %s'):format(WW_ACTIVE_STAGES[st], kind),
                    sub = wk.why or (kind:find('magma', 1, true) and 'magma flows into the works' or 'water flows into the works'),
                })
            end
        end
        CAM.ww_stages[sid] = st
    end
end
