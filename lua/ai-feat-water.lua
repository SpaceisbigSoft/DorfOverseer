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
    pcall(ponds_first)
end

FEATURE = {
    name = 'water',
    actions = {
        lake_cistern = function(a)
            return reqscript('ai-lake-cistern').step({dry_run = a.dry_run == true, open_caverns = a.open_caverns == true, close = a.close == true, tanks = a.tanks, seal = a.seal == true, caverns = a.caverns})
        end,
    },
    dry_ok = {'lake_cistern'},
    sections = {lake_cistern = function() return reqscript('ai-lake-cistern').report() end},
    pulse = {'lake_cistern'},
    on_load = watch,
    ensure = watch,
    on_unload = function() S.ponds, S.dirty, S.at = nil, nil, nil; pcall(function() reqscript('ai-util').dig_keep_off('lake_cistern', nil) end) end,
}
