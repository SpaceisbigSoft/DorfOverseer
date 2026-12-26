-- ai-guests (0.112, packages 4.4 and 2.10): the guests of the fort seen one by one, the petitions that ask for a thing or a
-- service, and rooms for those who live here.
--
-- petition(e, d)     what a petition for an artifact (RetrieveArtifact) or an offered service (OfferService) is about, onto
--                    its row: artifact, artifact_name, here (the thing is on our site), who asks (applicant {hf, unit, on_map,
--                    dead}, name), own (one of the fort's citizens asks). df-structures: requesting_party, retrieving_party,
--                    serving_party. (The report looked for a field `applicant` that these two lack, so said nothing of them.)
-- answered()         (0.118) the last petitions to stay or for citizenship here that wait no more, newest first: {id, type,
--                    reason, tick (when it was asked), ok (its "not approved" flag is gone), unit}: what DF's own orders did
-- answerable(kind, accept)   may answer_petition take it: an artifact is never agreed to, only refused (the owner: never
--                    give an artifact away)
-- report()           section guests {residents {n, rooms, taken, spare}, marked = {{id, name, kinds, artifact}}, marked_n}:
--                    marked are visitors who are a vampire, who came to steal an artifact (a plot of the world's
--                    with one of our artifacts), or who go by another's name. Read only; the plots once a game day.
-- rent_rooms(a)      {n, back}: n free bedrooms of the AI's kind put to the tavern as guest rooms (a bedroom zone
--                    with the tavern's location id, as DFHack's quickfort does it), nearest first; DF gives them to residents
--                    itself. back = true: those nobody holds taken off again. No bed moves, no citizen's room is touched.
--@ module = true

local U = reqscript('ai-util')

KEY = 'ai-overseer/guest-rooms'
MARKED_MAX, ROOMS_MOST = 12, 25
PLOTS_TICKS = 1200

local function try(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
    return nil
end
local function reject(why) return {ok = false, rejected = true, error = why} end
local function text(s) return try(dfhack.df2utf, s) or tostring(s) end
local function called(u) return text(try(dfhack.units.getReadableName, u) or u.id) end
local function site() return dfhack.world.getCurrentSite() end

-- --- petitions ------------------------------------------------------------------------------

ASKS = {RetrieveArtifact = {'requesting_party', 'retrieving_party'}, OfferService = {'requesting_party', 'serving_party'}}

local function person(a, party)
    for _, pt in ipairs(a.parties) do
        if pt.id == party and #pt.histfig_ids > 0 then
            local hfid = pt.histfig_ids[0]
            local hf = df.historical_figure.find(hfid)
            local u = hf and hf.unit_id >= 0 and df.unit.find(hf.unit_id) or nil
            return {hf = hfid, unit = u and u.id or nil, on_map = u and dfhack.units.isActive(u) or false,
                    dead = u and dfhack.units.isDead(u) or (hf and hf.died_year ~= -1) or nil}, u
        end
    end
    return nil
end

local function artifact_name(art)
    return text(try(function() return dfhack.translation.translateName(art.name, true) end) or art.id)
end

-- is the thing here: on the map now
local function on_map(art)
    return try(function() return art.item ~= nil and dfhack.items.getPosition(art.item) ~= nil end) == true
end

function petition(e, a, d)
    local fields = ASKS[e.type]
    if not fields then return e end
    local data = d.data[e.type]
    for _, f in ipairs(fields) do
        local ok, who, u = pcall(person, a, data[f])
        if not ok then who, u = nil, nil end
        if who and (not e.applicant or not e.applicant.unit) then
            e.applicant, e.name = who, u and called(u) or nil
        end
        if u and try(dfhack.units.isCitizen, u) then e.own = true end
    end
    if e.type == 'RetrieveArtifact' then
        local art = df.artifact_record.find(data.artifact)
        e.artifact = data.artifact
        if art then e.artifact_name, e.here = artifact_name(art), on_map(art) end
    end
    return e
end

ANSWERED_MAX, ANSWERED_LOOK = 12, 600
function answered()
    local out, waits, all = {}, {}, df.global.world.agreements.all
    local here = df.global.plotinfo.site_id
    for _, id in ipairs(df.global.plotinfo.petitions) do waits[id] = true end
    for i = #all - 1, math.max(0, #all - ANSWERED_LOOK), -1 do
        try(function()
            local a = all[i]
            local d = #a.details > 0 and a.details[0] or nil
            local kind = d and df.agreement_details_type[d.type]
            if (kind ~= 'Residency' and kind ~= 'Citizenship') or waits[a.id] then return end
            local data = d.data[kind]
            if data.site ~= here then return end
            local who = person(a, data.applicant)
            table.insert(out, {id = a.id, type = kind, tick = d.year * 403200 + d.year_tick, ok = not a.flags.petition_not_accepted,
                               reason = kind == 'Residency' and df.history_event_reason[data.reason] or nil, unit = who and who.unit or nil})
        end)
        if #out >= ANSWERED_MAX then break end
    end
    return out
end

function answerable(kind, accept)
    return ASKS[kind] ~= nil and not (kind == 'RetrieveArtifact' and accept)
end

-- --- who is among the guests ------------------------------------------------------------------

local plots = nil            -- {at = tick, by = {[hf] = artifact id}} of this session

-- the artifacts here that somebody of the world plots to steal: {[his figure's id] = artifact id}
local function thieves(now)
    if plots and now >= plots.at and now - plots.at < PLOTS_TICKS then return plots.by end
    local by, kind = {}, df.agreement_details_type.PlotStealArtifact
    for _, a in ipairs(df.agreement.get_vector()) do
        local d = #a.details > 0 and a.details[0] or nil
        if d and d.type == kind and not try(function() return a.flags.convicted_accepted end) then
            local p = d.data.PlotStealArtifact
            local art = df.artifact_record.find(p.artifact_id)
            if art and on_map(art) then
                for _, pt in ipairs(a.parties) do
                    if pt.id == p.actor_index then
                        for _, hf in ipairs(pt.histfig_ids) do by[hf] = p.artifact_id end
                    end
                end
            end
        end
    end
    plots = {at = now, by = by}
    return by
end

-- does he go by another's name (dfhack.units.getIdentity: the identity a figure has assumed)
local function disguised(u) return try(function() return dfhack.units.getIdentity(u) ~= nil end) == true end

local function visitors()
    local out = {}
    for _, u in ipairs(U.report_units()) do
        if dfhack.units.isActive(u) and dfhack.units.isAlive(u) and dfhack.units.isVisiting(u) and not dfhack.units.isMerchant(u)
                and not dfhack.units.isDiplomat(u) and not dfhack.units.isCitizen(u) and not try(dfhack.units.isResident, u) then
            table.insert(out, u)
        end
    end
    return out
end

local function marked()
    local out, guests = {}, visitors()
    if #guests == 0 then return out end
    local by = try(thieves, U.now_tick(0)) or {}
    for _, u in ipairs(guests) do
        local kinds, art = {}, by[u.hist_figure_id]
        if try(dfhack.units.isBloodsucker, u) then table.insert(kinds, 'vampire') end
        if art then table.insert(kinds, 'thief') end
        if disguised(u) then table.insert(kinds, 'disguised') end
        if #kinds > 0 then
            local rec = art and df.artifact_record.find(art)
            table.insert(out, {id = u.id, name = called(u), kinds = kinds, artifact = rec and artifact_name(rec) or nil,
                               x = u.pos.x, y = u.pos.y, z = u.pos.z})
        end
    end
    return out
end

-- --- rooms for those who live here ---------------------------------------------------------------

local function book()
    local d = U.site_get(KEY, {})
    d = type(d) == 'table' and d or {}
    d.rooms = type(d.rooms) == 'table' and d.rooms or {}
    return d
end

local function residents()
    local out = {}
    for _, u in ipairs(U.report_units()) do
        if dfhack.units.isActive(u) and dfhack.units.isAlive(u) and not dfhack.units.isCitizen(u) and dfhack.units.isResident(u) then
            table.insert(out, u)
        end
    end
    return out
end

local function is_bedroom(z)
    return try(function() return z:getType() == df.building_type.Civzone and df.civzone_type[z.type] == 'Bedroom' end) == true
end

-- the bedrooms that belong to a tavern: {zone, taken}
local function guest_rooms()
    local out = {}
    for _, loc in ipairs(site() and site().buildings or {}) do
        if df.abstract_building_type[loc:getType()] == 'INN_TAVERN' then
            for _, id in ipairs(try(function() return loc:getContents().building_ids end) or {}) do
                local z = df.building.find(id)
                if z and is_bedroom(z) then table.insert(out, {zone = z, loc = loc, taken = z.assigned_unit_id ~= -1}) end
            end
        end
    end
    return out
end

function report()
    local out = {marked = {}, marked_n = 0}
    local res = residents()
    local r = {n = #res, rooms = 0, taken = 0, roomless = 0}
    for _, g in ipairs(guest_rooms()) do
        if not g.loc.flags.DOES_NOT_EXIST then       -- (a tavern given up houses nobody; rent_rooms{back} still frees its rooms)
            r.rooms = r.rooms + 1
            if g.taken then r.taken = r.taken + 1 end
        end
    end
    for _, u in ipairs(res) do
        local has = try(function() for _, b in ipairs(u.owned_buildings) do if is_bedroom(b) then return true end end end)
        if not has then r.roomless = r.roomless + 1 end
    end
    out.residents = r
    local rows = marked()
    out.marked_n = #rows
    for i = 1, math.min(#rows, MARKED_MAX) do out.marked[i] = rows[i] end
    return out
end

local function drop_id(v, id)
    for i = #v - 1, 0, -1 do if v[i] == id then v:erase(i) end end
end

-- a bedroom zone put to a location, or taken off it (loc nil): quickfort's set_location, internal/quickfort/zone.lua
local function put(z, loc)
    for _, l in ipairs(site().buildings) do
        if l.id == z.location_id then try(function() drop_id(l:getContents().building_ids, z.id) end) end
    end
    z.site_id = loc and site().id or -1
    z.location_id = loc and loc.id or -1
    z:uncategorize()
    z:categorize(true)
    if loc then
        local ids, there = loc:getContents().building_ids, false
        for _, id in ipairs(ids) do there = there or id == z.id end
        if not there then ids:insert('#', z.id) end
    end
    return z.location_id == (loc and loc.id or -1)
end

local function gap(p, q) return math.max(math.abs(p.x - q.x), math.abs(p.y - q.y)) + 3 * math.abs(p.z - q.z) end
local function mid(z) return {x = z.centerx or z.x1, y = z.centery or z.y1, z = z.z} end

-- the fort's taverns that let those who live here in: {loc, at}
local function taverns()
    local out = {}
    for _, loc in ipairs(site() and site().buildings or {}) do
        if df.abstract_building_type[loc:getType()] == 'INN_TAVERN' and not loc.flags.DOES_NOT_EXIST and loc.flags.NON_CITIZENS_ALLOWED then
            for _, id in ipairs(loc:getContents().building_ids) do
                local z = df.building.find(id)
                if z and not is_bedroom(z) then table.insert(out, {loc = loc, at = mid(z)}) break end
            end
        end
    end
    return out
end

-- a zone with a finished bed in it, and no statue (a suite is kept for the nobles)
local function bedded(z)
    return try(function()
        local bed = false
        for _, b in ipairs(z.contained_buildings) do
            local t = b:getType()
            if t == df.building_type.Statue then return false end
            bed = bed or t == df.building_type.Bed and b:getBuildStage() >= b:getMaxBuildStage()
        end
        return bed
    end) == true
end

function rent_rooms(a)
    local n, dry = math.tointeger(tonumber(a.n)), a.dry_run == true or nil
    if not n or n < 1 or n > ROOMS_MOST then return reject('rent_rooms needs n, 1 to ' .. ROOMS_MOST) end
    local d, out = book(), {ok = true, rooms = {}, dry_run = dry}
    if a.back == true then
        for _, g in ipairs(guest_rooms()) do
            local key = tostring(g.zone.id)
            if #out.rooms < n and d.rooms[key] and not g.taken and (dry or put(g.zone, nil)) then
                table.insert(out.rooms, g.zone.id)
                if not dry then d.rooms[key] = nil end
            end
        end
        if #out.rooms == 0 then return reject('no guest room of the AI\'s stands empty') end
        if not dry then U.site_put(KEY, d) end
        return out
    end
    local inns = taverns()
    if #inns == 0 then return reject('no tavern lets residents in') end
    local H = reqscript('ai-homes')
    local held, free = H.held_rooms(), {}
    for _, z in ipairs(df.global.world.buildings.other.ZONE_BEDROOM) do
        if is_bedroom(z) and z.assigned_unit_id == -1 and (tonumber(z.location_id) or -1) < 0 and not held[z.id] and bedded(z) then
            local best, inn
            for _, t in ipairs(inns) do
                local at = mid(z)
                if try(dfhack.maps.canWalkBetween, at, t.at) then
                    local g = gap(at, t.at)
                    if not best or g < best then best, inn = g, t.loc end
                end
            end
            if inn then table.insert(free, {z = z, loc = inn, gap = best}) end
        end
    end
    table.sort(free, function(p, q) return p.gap < q.gap or p.gap == q.gap and p.z.id < q.z.id end)
    for _, f in ipairs(free) do
        if #out.rooms >= n then break end
        if dry or put(f.z, f.loc) then
            table.insert(out.rooms, f.z.id)
            d.rooms[tostring(f.z.id)] = f.loc.id
        end
    end
    if #out.rooms == 0 then return reject('no free bedroom within reach of a tavern') end
    if not dry then U.site_put(KEY, d) end
    return out
end
