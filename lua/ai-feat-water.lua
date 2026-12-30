--@module = true
PART_VERSION = '0.110.0'
-- (0.110 2.1) The fort's water that stays: the sealed cistern beside a cavern lake (lua/ai-lake-cistern.lua).
-- The hatch by reach (lua/ai-shaft-reach.lua) goes with the well_shaft action and the wells' own rows.

-- (0.115) The buckets that fill a winter cistern go before other work, one job after the other. The first new fort
-- (25 Dec, `found`) dug two in good time: 0/7 after 98 warm days and after 83, for its one Fill pond job stood waiting
-- behind 159 fruits to pick, and its first winter was dry. Not in an alarm: the water lies outside.
PONDS_EVERY = 100
S = S or {}
GAME = GAME or {}
GAME.tick = function() return reqscript('ai-util').abs_tick() end
GAME.alarm = function() return df.global.plotinfo.alerts.civ_alert_idx ~= 0 end
-- the open winter cisterns: {x1, y1, x2, y2, z, depth}
GAME.ponds = function()
    local B, out = reqscript('ai-builder'), {}
    for _, b in ipairs(df.global.world.buildings.other.ANY_ZONE) do
        if b.type == df.civzone_type.Pond and b.name == B.FILLED_WELL_ZONE and b.zone_settings.pond.flag.keep_filled then
            local t = B.tile_info(b.centerx, b.centery, b.z - 1)
            table.insert(out, {id = b.id, x1 = b.x1, y1 = b.y1, x2 = b.x2, y2 = b.y2, z = b.z, depth = t and t.liquid and tonumber(t.depth) or 0,
                               unread = not t or t.liquid and not tonumber(t.depth) or nil})
        end
    end
    return out
end
-- (0.115) The pond zone a Fill pond job is for, as far as it can be told: the one it names, else the one it stands in;
-- nil: neither (whether DF's job names its zone no game has shown us)
GAME.pond_of = function(j, p)
    local pond = df.civzone_type.Pond
    local ok, id = pcall(function()
        local b = dfhack.job.getHolder(j)
        return b and b:getType() == df.building_type.Civzone and b.type == pond and b.id or nil
    end)
    if ok and id then return id end
    local found = nil
    for _, z in ipairs(df.global.world.buildings.other.ANY_ZONE) do
        if z.type == pond and z.z == j.pos.z and j.pos.x >= z.x1 and j.pos.x <= z.x2 and j.pos.y >= z.y1 and j.pos.y <= z.y2 then
            if z.id == p.id then return z.id end
            found = z.id
        end
    end
    return found
end
local function of_pond(j, p)
    local ok, id = pcall(GAME.pond_of, j, p)
    if ok and id ~= nil and p.id ~= nil then return id == p.id end
    return j.pos.x >= p.x1 - 1 and j.pos.x <= p.x2 + 1 and j.pos.y >= p.y1 - 1 and j.pos.y <= p.y2 + 1 and math.abs(j.pos.z - p.z) <= 1
end
GAME.jobs = function()
    local out, link = {}, df.global.world.jobs.list.next
    while link do
        local j = link.item
        if j and j.job_type == df.job_type.FillPond then table.insert(out, j) end
        link = link.next
    end
    return out
end
FULL = 6                           -- (ai-builder-wells-place FILL_FULL: the well goes over it then)

-- (0.118y) A cistern that no longer rises goes before nothing: 25 new forts of 26 and 27 Dec, 24 first cisterns stood at 0 to 3/7
-- after 30 to 56 days of buckets and none was ever at 6/7 (their wells were built when the 112 days were over); its one job
-- stayed first in 210 of 229 season reports, for years: one of the two places a fort of seven has, and one dwarf in seven.
-- So STALL_DAYS of work without a rise and it is ordinary work for REST_DAYS, then it is tried again. Only the time a job stands
-- there counts (no alarm, no ice).
KEY = 'ai-overseer/ponds-first'
DAY, STALL_DAYS, REST_DAYS = 1200, 28, 84
GAME.load = function() return reqscript('ai-util').site_get(KEY, {}) end
GAME.save = function(d) return reqscript('ai-util').site_put(KEY, d) end
-- What can't be read (the depth, the book) never takes the mark away: no time counts then, and ponds_first takes an error for a yes.
local function rises(p, t, past)
    if p.unread or type(p.depth) ~= 'number' then return true end
    local d = S.ponds
    if not d then d = GAME.load(); d = type(d) == 'table' and d or {}; S.ponds = d end
    local k = tostring(p.id)
    local r = d[k]
    if type(r) ~= 'table' or type(r.best) ~= 'number' or type(r.tried) ~= 'number' or r.rest and (type(r.rest) ~= 'number' or t >= r.rest or r.rest - t > REST_DAYS * DAY) then
        r = {best = p.depth, tried = 0}
        d[k], S.dirty = r, true
    end
    if r.rest then return false end
    if p.depth > r.best then r.best, r.tried, S.dirty = p.depth, 0, true
    else
        local days = r.tried // DAY
        r.tried = r.tried + past
        if r.tried // DAY ~= days then S.dirty = true end
        if r.tried >= STALL_DAYS * DAY then r.rest = t + REST_DAYS * DAY end
    end
    return not r.rest
end

-- (buckets) A bucket tank under its own well was filled from itself: DF fetches from the source with the shortest way (bug
-- 0000649, 1409 and 7548), and that is the well over it. 27 Dec, f599: 3/7 from autumn 250 to spring 252, a hauler at it 4 to 7
-- days a week in the winters too, with the pond frozen, no zone and no other well on the map; tanks filled up only where a second
-- well stood. So with its well built: not filled while it holds WELL_MIN or more; under that its well is shut (its parts
-- forbidden, that thread's own way) and it is filled from elsewhere, till FULL, or WELL_MIN when somebody needs it.
-- Nothing else to fill it from (winter): nobody carries. No rise in STALL_DAYS: REST_DAYS of rest.
WELL_MIN = 3
THIRSTY = 25000
local function well_at(x, y, z)
    for _, w in ipairs(df.global.world.buildings.other.WELL) do
        if w.centerx == x and w.centery == y and w.z == z and w:getBuildStage() >= w:getMaxBuildStage() then return w end
    end
end
local function forbid(w, on)
    for _, c in ipairs(w.contained_items) do c.item.flags.forbid = on end
end
-- the tanks with their well built: {id, x, y, z, depth, keep}
GAME.tanks = function()
    local B, out = reqscript('ai-builder'), {}
    for _, b in ipairs(df.global.world.buildings.other.ANY_ZONE) do
        if b.type == df.civzone_type.Pond and b.name == B.FILLED_WELL_ZONE and well_at(b.centerx, b.centery, b.z) then
            local t = B.tile_info(b.centerx, b.centery, b.z - 1)
            table.insert(out, {id = b.id, x = b.centerx, y = b.centery, z = b.z, keep = b.zone_settings.pond.flag.keep_filled and true or false,
                               depth = t and t.liquid and tonumber(t.depth) or 0})
        end
    end
    return out
end
GAME.keep = function(p, on) df.building.find(p.id).zone_settings.pond.flag.keep_filled = on end
GAME.shut = function(p, on) local w = well_at(p.x, p.y, p.z); if w then forbid(w, on) end end
-- liquid water a bucket can be filled at that is none of the tanks: a water source zone, or a well with WELL_MIN under it
GAME.source = function(tanks)
    local B = reqscript('ai-builder')
    local function own(x, y, z)
        for _, p in ipairs(tanks) do
            if math.abs(p.x - x) <= 2 and math.abs(p.y - y) <= 2 and (z == p.z or z == p.z - 1) then return true end
        end
    end
    for _, b in ipairs(df.global.world.buildings.other.ANY_ZONE) do
        if b.type == df.civzone_type.WaterSource and not own(b.centerx, b.centery, b.z) then
            for x = b.x1, b.x2 do
                for y = b.y1, b.y2 do
                    local t = B.tile_info(x, y, b.z)
                    if t and t.liquid and not t.magma then return true end
                end
            end
        end
    end
    for _, w in ipairs(df.global.world.buildings.other.WELL) do
        if not own(w.centerx, w.centery, w.z) and w:getBuildStage() >= w:getMaxBuildStage() then
            local what, _, depth = reqscript('ai-hazards').well_water({x = w.centerx, y = w.centery, z = w.z})
            if what == 'water' and (tonumber(depth) or 0) >= WELL_MIN then return true end
        end
    end
    return false
end
-- somebody needs the water now: an alarm, winter, a thirsty citizen
GAME.need = function()
    if GAME.alarm() or df.global.cur_season == 3 then return true end
    for _, u in ipairs(dfhack.units.getCitizens(false, true)) do
        if u.counters2.thirst_timer >= THIRSTY then return true end
    end
    return false
end
-- the lake reserve gives the water: the tanks are given up (ai-lake-cistern tanks)
GAME.given_up = function()
    local ok, d = pcall(function() return reqscript('ai-util').site_get(reqscript('ai-lake-cistern').KEY, {}) end)
    return ok and type(d) == 'table' and d.tanks_off == true
end
TANKS_KEY = 'ai-overseer/bucket-tanks'
GAME.tanks_load = function() return reqscript('ai-util').site_get(TANKS_KEY, {}) end
GAME.tanks_save = function(d) return reqscript('ai-util').site_put(TANKS_KEY, d) end

function tanks_watch()
    local t = GAME.tick()
    if S.tanks_at and t >= S.tanks_at and t - S.tanks_at < PONDS_EVERY then return end
    S.tanks_at = t
    local tanks = GAME.tanks()
    if #tanks == 0 and S.tanks_none then return end
    S.tanks_none = #tanks == 0
    local book = GAME.tanks_load()
    book = type(book) == 'table' and book or {}
    local changed, off, source, need = false, GAME.given_up(), nil, nil
    -- (0.119) a tank whose pond zone is gone: the well shut for it is opened, nobody else would
    local there = {}
    for _, p in ipairs(tanks) do there[tostring(p.id)] = true end
    for k, r in pairs(book) do
        if not there[k] and type(r) == 'table' and r.since and r.x then GAME.shut(r, false); book[k], changed = nil, true end
    end
    -- (0.119) another tank whose well gives water would be the nearest source: one tank filled out of the other
    local function other_gives(p)
        for _, q in ipairs(tanks) do
            local r = book[tostring(q.id)]
            if q.id ~= p.id and (q.depth >= FULL or q.depth >= WELL_MIN and not (type(r) == 'table' and r.since)) then return true end
        end
        return false
    end
    for _, p in ipairs(tanks) do
        local k = tostring(p.id)
        local r = type(book[k]) == 'table' and book[k] or {}
        -- r.off: not kept filled by this watch; r.since: its well is shut and it fills; best, at: the last rise; rest: till when
        local function set(keep, since)
            if p.keep ~= keep then GAME.keep(p, keep); changed = true end
            if (r.since ~= nil) ~= (since ~= nil) then changed = true end
            if since == nil and r.since then GAME.shut(p, false) end
            r.off, r.since = not keep or nil, since
            r.x, r.y, r.z = p.x, p.y, p.z
            book[k] = r
        end
        if off or not p.keep and not r.off then
            -- given up by somebody else (an old one replaced, the reserve, the player): left so, its well opened
            if r.since then GAME.shut(p, false); r.since, changed = nil, true; book[k] = r end
        elseif p.depth >= FULL or p.depth >= WELL_MIN and not r.since then set(false, nil)
        else
            if source == nil then source = GAME.source(tanks) end
            if need == nil then need = GAME.need() end
            if r.rest and (t >= r.rest or r.rest - t > REST_DAYS * DAY) then r.rest, r.best, changed = nil, nil, true end
            if not source or r.rest or other_gives(p) or p.depth >= WELL_MIN and need then set(false, nil)
            else
                if not r.since or not r.best or p.depth > r.best or r.at > t then r.best, r.at, changed = p.depth, t, true end
                if t - r.at >= STALL_DAYS * DAY then r.rest, changed = t + REST_DAYS * DAY, true; set(false, nil)
                else set(true, r.since or t); GAME.shut(p, true) end
            end
        end
    end
    if changed then GAME.tanks_save(book) end
end

function ponds_first()
    local t = GAME.tick()
    -- (0.115) an alarm: those marked before go behind again at once. After a load the ledger may hold some: asked once
    if GAME.alarm() then
        if not S.off then S.off = pcall(function() reqscript('ai-feat-donow').want('ponds', {}, {whole = true}) end) end
        return 0
    end
    S.off = nil
    if S.at and t >= S.at and t - S.at < PONDS_EVERY then return 0 end
    local past = S.at and t > S.at and math.min(t - S.at, 3 * PONDS_EVERY) or 0
    S.at = t
    local low = {}
    for _, p in ipairs(GAME.ponds()) do if p.unread or type(p.depth) ~= 'number' or p.depth < FULL then table.insert(low, p) end end
    if #low == 0 then return 0 end
    local jobs, up = {}, {}
    for _, j in ipairs(GAME.jobs()) do
        for i, p in ipairs(low) do
            if of_pond(j, p) then
                if up[i] == nil then
                    local ok, yes = true, true
                    if p.id ~= nil then ok, yes = pcall(rises, p, t, past) end
                    up[i] = not ok or yes ~= false
                end
                if up[i] then table.insert(jobs, j) end
                break
            end
        end
    end
    if S.dirty then S.dirty = nil; pcall(GAME.save, S.ponds) end
    if #jobs == 0 then return 0 end
    return reqscript('ai-feat-donow').want('ponds', jobs).first
end

-- Whatever the AI left open is watched from the map's load on, brain or no brain: the shafts' hatches that go by reach,
-- the reserve's gate. It also keeps every dig and site search off the reserve's rock.
local function watch()
    if reqscript('ai-shaft-reach').on() then reqscript('ai-builder').shaft_watch_start() end
    reqscript('ai-lake-cistern').ensure()
    pcall(function() reqscript('ai-cistern-swim').ensure() end)      -- (0.116) an ordinary cistern's, while it fills
    pcall(tanks_watch)
    pcall(ponds_first)
end

-- (0.119 n4) A map just loaded: a hatch a spell left open is shut, and open hatches have their watcher again (it began with
-- the brain's first well_shaft step).
function shafts()
    local R, b = reqscript('ai-shaft-reach'), reqscript('ai-builder')
    R.spell_beat()
    if R.on() and #b.shaft_linked(b.load_projects()) > 0 then b.shaft_watch_start() end
end

FEATURE = {
    name = 'water',
    actions = {
        lake_cistern = function(a)
            return reqscript('ai-lake-cistern').step({
                dry_run = a.dry_run == true, open_caverns = a.open_caverns == true, close = a.close == true,
                tanks = a.tanks, seal = a.seal == true, caverns = a.caverns, second_gate = a.second_gate ~= false,
            })
        end,
    },
    dry_ok = {'lake_cistern'},
    sections = {lake_cistern = function() return reqscript('ai-lake-cistern').report() end},
    pulse = {'lake_cistern'},
    on_load = function() pcall(shafts); return watch() end,
    ensure = function() pcall(function() reqscript('ai-shaft-reach').spell_beat() end); return watch() end,
    on_unload = function() S.ponds, S.dirty, S.at, S.tanks_at, S.tanks_none = nil, nil, nil, nil, nil; pcall(function() reqscript('ai-util').dig_keep_off('lake_cistern', nil) end) end,
}
