-- ai-siege-odds: can a siege come to this fort at all? Read-only: nothing in
-- the game or the world is changed, nothing is spawned, no rule acts on it
-- (never a reason to lower a gate or stand a squad down).
--
-- DF 53 sends an army that walks over the world map (docs/sieges.md). So:
--   settings     the difficulty's "civilizations can attack" is on
--   enemy        a civilisation at war with the fort's, or one that snatches
--                children (goblins: they besiege without a war)
--   land         it holds a site on the fort's landmass
--   near         such a site is within REACH world tiles
--   size         population, wealth or exports past the siege level
-- What stays unknown is said (raids still owed before a first siege; a
-- mountain ring round the site).
--
--   report()  the section `siege_odds`: {verdict (possible | blocked |
--     unknown), blocked (the first of attacks_off, no_enemy, no_land_way,
--     too_far, too_small), blockers {all of them}, why, reach, unread {what
--     could not be read},
--     settings {preset, attacks, frequency (% of attacks that are sieges),
--       raids_before, raids_between},
--     levels {pop | wealth | exports = {now, at {the five levels}, level (0-5),
--       df (DF's own count of it)}}, siege_level, met (any | all | none),
--     civs {id, name, race, relation, enemy (war | race), sites, on_land,
--       unknown_land, nearest (tiles), nearest_land (tiles, the fort's
--       landmass), reach (near | far | other_land | unknown), attacks,
--       sieges}: enemies first, then the neighbours within REACH,
--     invasions {n, sieges, by_no_civ}}
--@ module = true

REACH = 30              -- world tiles an army comes from (the wiki's figure; towers 10). No hard limit: on
                        -- 24 Dec 2026 the bench had DF send one whose nearest site by land is 36 off, and it
                        -- came. Whether DF picks so far a fort by itself is not known, so the figure stays
SIEGE_LEVEL = 3         -- of five: the level sieges start at (level 1-2: ambushes)
CIVS_MAX = 12
KEEP_TICKS = 7 * 1200   -- read again after a week: the world hardly moves

local U = reqscript('ai-util')

local function read(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
    return nil
end

local function int(v)
    v = tonumber(v)
    return v and (math.tointeger(v) or v) or nil
end

local function hostile(rel)
    return type(rel) == 'string' and (rel:find('War') ~= nil or rel == 'Skirmishing')
end

-- Pure: how many of the five trigger levels `now` has passed (0: a level
-- switched off); nil when either can't be read.
function level_of(now, at)
    if not now or not at or #at == 0 then return nil end
    local n = 0
    for i, v in ipairs(at) do
        if v > 0 and now >= v then n = i end
    end
    return n
end

-- Pure: the civs' rows of the world's sites. sites: {{civ, dist, land}}, land:
-- true the fort's landmass, false another, nil not known.
function add_sites(civs, sites)
    for _, s in ipairs(sites) do
        local c = civs[s.civ]
        if c then
            c.sites = c.sites + 1
            if not c.nearest or s.dist < c.nearest then c.nearest = s.dist end
            if s.land then
                c.on_land = c.on_land + 1
                if not c.nearest_land or s.dist < c.nearest_land then c.nearest_land = s.dist end
            elseif s.land == nil then
                c.unknown_land = c.unknown_land + 1
                if not c.nearest_unknown or s.dist < c.nearest_unknown then c.nearest_unknown = s.dist end
            end
        end
    end
    for _, c in pairs(civs) do
        if c.nearest_land and c.nearest_land <= REACH then c.reach = 'near'
        elseif c.nearest_unknown and c.nearest_unknown <= REACH then c.reach = 'unknown'
        elseif c.on_land > 0 then c.reach = 'far'
        elseif c.unknown_land > 0 then c.reach = 'unknown'
        elseif c.sites > 0 then c.reach = 'other_land'
        else c.reach = 'no_site' end
        c.nearest_unknown = nil
    end
end

-- Pure: what stands in the way. f: {attacks, civs {rows}, civs_whole (every
-- relation and site was read), levels {pop, wealth, exports}}.
-- Returns verdict, blockers, why.
function judge(f)
    local out, why = {}, {}
    local function block(k, text) out[#out + 1], why[#why + 1] = k, text end
    local unsure = f.attacks == nil
    if f.attacks == false then block('attacks_off', 'the difficulty settings let no civilisation attack') end
    local enemies, near, far, other, dim = 0, 0, nil, nil, 0
    for _, c in ipairs(f.civs) do
        if c.enemy then
            enemies = enemies + 1
            if c.reach == 'near' then near = near + 1
            elseif c.reach == 'far' then far = math.min(far or c.nearest_land, c.nearest_land)
            elseif c.reach == 'other_land' then other = math.min(other or c.nearest, c.nearest)
            elseif c.reach == 'unknown' then dim = dim + 1 end
        end
    end
    if near == 0 then
        if dim > 0 or not f.civs_whole then unsure = true
        elseif enemies == 0 then block('no_enemy', 'no civilisation is at war with the fort\'s, and none is goblin-like')
        elseif far then
            block('too_far', ('the nearest enemy site an army can walk from is %d world tiles off, past about %d, the wiki\'s figure: unlikely, not ruled out (an army DF was made to send came to a fort 36 tiles off)'):format(far, REACH))
        elseif other then
            block('no_land_way', ('every enemy site is on another landmass (the nearest %d tiles off): no army can walk here'):format(other))
        else block('no_enemy', 'the enemy civilisations hold no site') end
    end
    local met, all, known = 0, 0, 0
    for _, k in ipairs({'pop', 'wealth', 'exports'}) do
        local l = f.levels[k] and f.levels[k].level
        if l then
            known = known + 1
            if l >= SIEGE_LEVEL then met = met + 1 end
        end
        all = all + 1
    end
    local how = met == all and 'all' or (met > 0 and 'any' or (known == all and 'none' or nil))
    if how == 'none' then block('too_small', 'neither population, wealth nor exports has reached the level sieges start at')
    elseif not how then unsure = true end
    if #out > 0 then return 'blocked', out, table.concat(why, '; '), how end
    if unsure then return 'unknown', out, 'something it hangs on could not be read', how end
    return 'possible', out, near .. ' enemy civilisation(s) in reach; DF sends smaller raids first, and its dice decide', how
end

-- ---------------------------------------------------------------------------
-- the game's side

local function settings(unread)
    local d = read(function() return df.global.plotinfo.main.custom_difficulty end)
    local out = {
        -- (0.109.2) the bit df-structures calls `sieges` is Bay 12's ALL_ENTITY_ATTACKS_BANNED: set, nobody
        -- may attack. Read the other way round until now, every fort of 24 Dec said "attacks_off"
        attacks = read(function()
            local banned = d.flags.sieges
            if type(banned) == 'boolean' then return not banned end
        end),
        preset = int(read(function() return d.difficulty_enemies end)),
        frequency = int(read(function() return d.siege_frequency end)),
        raids_before = int(read(function() return d.min_raids_before_siege end)),
        raids_between = int(read(function() return d.min_raids_between_sieges end)),
    }
    if out.attacks == nil then table.insert(unread, 'settings') end
    return out, d
end

local function levels(d, unread)
    local function at(f)
        local l = {}
        if not pcall(function() for _, v in ipairs(f()) do l[#l + 1] = int(v) end end) then return {} end
        return l
    end
    local wealth = function() return df.global.plotinfo.tasks.wealth end
    local out = {
        pop = {now = read(function() return #U.report_citizens(true) end), at = at(function() return d.enemy_pop_trigger end),
               df = int(read(function() return df.global.plotinfo.progress_population end))},
        wealth = {now = int(read(function() return wealth().total end)), at = at(function() return d.enemy_prod_trigger end),
                  df = int(read(function() return df.global.plotinfo.progress_production end))},
        exports = {now = int(read(function() return wealth().exported end)), at = at(function() return d.enemy_trade_trigger end),
                   df = int(read(function() return df.global.plotinfo.progress_trade end))},
    }
    for k, r in pairs(out) do
        r.level = level_of(r.now, r.at)
        if not r.level then table.insert(unread, k) end
    end
    return out
end

-- Every civilisation but the fort's that holds a lived-in site or stands in
-- the fort's civ's diplomacy: {id = row}, and whether all of it was read.
local function civilisations(unread)
    local M, R = reqscript('ai-missions'), reqscript('ai-raids')
    local civs, sites, whole = {}, {}, true
    local function miss(what) whole = false; table.insert(unread, what) end
    local own, group = df.global.plotinfo.civ_id, df.global.plotinfo.group_id
    local rel_of = M.resolver(nil, own, group)
    local function row(id)
        if id == nil or id < 0 or id == own or id == group then return nil end
        if civs[id] == nil then
            local ok, c = pcall(function()
                local e = df.historical_entity.find(id)
                if not e or df.historical_entity_type[e.type] ~= 'Civilization' then return false end
                local cr = df.creature_raw.find(e.race)
                local rel = rel_of(id)
                if rel == nil then miss('relation of civ ' .. tostring(id)) end
                local snatch = e.entity_raw.flags.BABYSNATCHER
                return {id = int(id), name = dfhack.translation.translateName(e.name, true), race = cr and cr.creature_id or '?',
                        relation = rel or 'unknown', enemy = hostile(rel) and 'war' or (snatch and 'race') or nil,
                        sites = 0, on_land = 0, unknown_land = 0, attacks = 0, sieges = 0}
            end)
            if not ok then miss('civ ' .. tostring(id)) end
            civs[id] = ok and c or false
        end
        return civs[id] or nil
    end
    if not pcall(function()
        for _, st in ipairs(df.historical_entity.find(own).relations.diplomacy.state) do row(st.group_id) end
    end) then miss('relations') end
    local fort = read(function() return dfhack.world.getCurrentSite() end)
    local fx, fy = read(function() return fort.pos.x end), read(function() return fort.pos.y end)
    local land = fort and M.site_landmass(fort)
    if not (fx and fy) then miss('site') return civs, whole end
    if not land then table.insert(unread, 'landmass') end
    local bad = 0
    if not pcall(function()
        for _, s in ipairs(df.global.world.world_data.sites) do
            local ok = pcall(function()
                if s.id == fort.id or not R.RAID_LIVED_IN[df.world_site_type[s.type]] or read(function() return s.flag.RUINED end) then return end
                local _, civ = M.site_owner(s)
                if not row(civ) then return end
                local there, same = M.site_landmass(s), nil
                if land and there then same = land == there end
                sites[#sites + 1] = {civ = civ, dist = math.max(math.abs(s.pos.x - fx), math.abs(s.pos.y - fy)), land = same}
            end)
            if not ok then bad = bad + 1 end
        end
    end) then miss('sites') end
    if bad > 0 then miss(bad .. ' sites') end
    for id, c in pairs(civs) do if not c then civs[id] = nil end end
    add_sites(civs, sites)
    return civs, whole
end

local function invasions(civs, unread)
    local out = {n = 0, sieges = 0, by_no_civ = 0}
    if not pcall(function()
        for _, v in ipairs(df.global.plotinfo.invasions.list) do
            local siege = v.flags.siege == true
            out.n = out.n + 1
            if siege then out.sieges = out.sieges + 1 end
            local c = civs[v.civ_id]
            if c then
                c.attacks = c.attacks + 1
                if siege then c.sieges = c.sieges + 1 end
            elseif v.civ_id < 0 then out.by_no_civ = out.by_no_civ + 1 end
        end
    end) then table.insert(unread, 'invasions') return nil end
    return out
end

function survey()
    local unread = {}
    local set, d = settings(unread)
    local f = {attacks = set.attacks, levels = levels(d, unread)}
    local civs, whole = civilisations(unread)
    local inv = invasions(civs, unread)
    local rows = {}
    for _, c in pairs(civs) do
        if c.enemy or c.reach == 'near' then rows[#rows + 1] = c end
    end
    local order = {near = 1, unknown = 2, far = 3, other_land = 4, no_site = 5}
    table.sort(rows, function(a, b)
        if (a.enemy ~= nil) ~= (b.enemy ~= nil) then return a.enemy ~= nil end
        if a.reach ~= b.reach then return order[a.reach] < order[b.reach] end
        local da, db = a.nearest_land or a.nearest or 1e9, b.nearest_land or b.nearest or 1e9
        if da ~= db then return da < db end
        return a.id < b.id
    end)
    f.civs, f.civs_whole = rows, whole
    local verdict, blockers, why, met = judge(f)
    local out = {verdict = verdict, blocked = blockers[1], blockers = blockers, why = why, reach = REACH, settings = set,
                 levels = f.levels, siege_level = SIEGE_LEVEL, met = met, civs = {}, invasions = inv}
    for i = 1, math.min(CIVS_MAX, #rows) do out.civs[i] = rows[i] end
    if #rows > CIVS_MAX then out.civs_more = #rows - CIVS_MAX end
    table.sort(unread)
    if #unread > 0 then out.unread = unread end
    return out
end

LAST = LAST or nil
function forget() LAST = nil end

function report()
    local now = U.now_tick()
    if not LAST or now < LAST.tick or now - LAST.tick >= KEEP_TICKS then
        LAST = survey()
        LAST.tick = now
    end
    return LAST
end
