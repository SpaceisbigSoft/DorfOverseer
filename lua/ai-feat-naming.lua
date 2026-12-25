--@module = true
PART_VERSION = '0.109.5'
-- ai-feat-naming (dev109): the ruler's two naming decrees. Both change a name the game shows and nothing else.
--   name_hall  {zone_id = n | location_id = n, name, dry_run}  the zone's own name (a location's: all its zones)
--   name_squad {squad_id = n, name, dry_run}                   the squad's alias (what the squad list shows)
-- Only halls in the AI's own levels and squads of this fort. A name the player gave stays: the names set here are
-- kept with the save (NAMES_KEY), and one that is neither ours, nor empty, nor the builder's own is his.
-- A location's name on DF's location screen is made of DF's own words and is left as it is.
--
-- Nothing may find a hall or squad by a name set here. Code does find the AI's own zones by theirs ('AI pasture',
-- 'AI drill', 'AI winter cistern', 'AI cell larder', the gates): 'AI ...' is neither taken away nor given. The
-- mission steps read a squad's row off the screen by its name (ai-mission-send-steps squad_row, by its id and place
-- too): a squad's name is unlike the others' and holds none of that screen's words.

NAMES_KEY = 'ai-overseer/names'
NAME_MAX = 40
HALL_TYPES = {MeetingHall = true, DiningHall = true, Barracks = true, ArcheryRange = true, Dormitory = true, Dungeon = true}
SCREEN_WORDS = {'make contact', 'make peace', 'raid', 'pillage', 'raze', 'demand', 'conquer', 'explore', 'remove',
                'rescue', 'recover', 'free captives', 'release other prisoners', 'done assigning', 'no specific orders'}
-- the letters beyond a-z in DF's font (CP437): one it lacks would show as another sign
LETTERS = {}
for _, c in utf8.codes('ÇüéâäàåçêëèïîìÄÅÉæÆôöòûùÿÖÜáíóúñÑß') do LETTERS[c] = true end

local function reject(why) return {ok = false, rejected = true, error = why} end
local function U() return reqscript('ai-util') end
local function whole(v) return type(v) ~= 'boolean' and math.tointeger(tonumber(v)) or nil end

-- The name as it will stand (single spaces), or nil and why not. Letters, digits, spaces, apostrophes, hyphens.
function clean_name(name)
    if type(name) ~= 'string' or #name > 4 * NAME_MAX or not utf8.len(name) then return nil, 'the name must be text' end
    local n, letters = 0, 0
    for _, c in utf8.codes(name) do
        n = n + 1
        local ascii = c < 128 and string.char(c) or nil
        if LETTERS[c] or (ascii and ascii:match('%a')) then letters = letters + 1
        elseif not (ascii and ascii:match("[%d '%-]")) then
            return nil, 'a name has letters the game can show, digits, spaces, apostrophes and hyphens only'
        end
    end
    if n > NAME_MAX then return nil, ('the name is longer than %d letters'):format(NAME_MAX) end
    name = name:gsub(' +', ' '):gsub('^ ', ''):gsub(' $', '')
    if letters == 0 then return nil, 'the name has no letter' end
    if name:lower():match('^ai%f[^%w]') then return nil, "a name can't begin with AI: the AI finds its own zones by it" end
    return name
end

local function names()
    local d = U().site_get(NAMES_KEY, {})
    for _, k in ipairs({'zones', 'squads'}) do if type(d[k]) ~= 'table' then d[k] = {} end end
    return d
end

local function shown(v) return dfhack.df2utf(tostring(v or '')) end

-- May the AI put a name over this one? '' and what it set itself, and the builder's own two patterns.
local function ours(kind, id, now)
    if now == '' or names()[kind][tostring(id)] == now then return true end
    return kind == 'zones' and (now:match('^Hall of .+$') or now:match('^The .+ Garden$')) ~= nil
end

-- Written, read back and kept: true, or false and why.
local function write(kind, id, obj, field, name)
    local before = obj[field]
    local ok, err = pcall(function() obj[field] = dfhack.utf2df(name) end)
    if not ok or shown(obj[field]) ~= name then
        pcall(function() obj[field] = before end)
        return false, 'the game did not take the name' .. (ok and '' or ': ' .. tostring(err):sub(1, 120))
    end
    local d = names()
    d[kind][tostring(id)] = name
    local kept, why = U().site_put(NAMES_KEY, d)
    if not kept then                        -- else the next change would take it for the player's
        pcall(function() obj[field] = before end)
        return false, 'the name could not be kept with the fort: ' .. tostring(why):sub(1, 120)
    end
    return true
end

-- A hall the AI may name: the zone, or nil and why.
local function hall(id)
    local z = df.building.find(id)
    if not z or z:getType() ~= df.building_type.Civzone then return nil, ('building %d is not a zone'):format(id) end
    local kind = df.civzone_type[z.type]
    if not HALL_TYPES[kind] then return nil, ('zone %d is no hall (%s)'):format(id, tostring(kind)) end
    local N = reqscript('ai-noble-demands')
    if not N.inside_areas({x1 = z.x1, y1 = z.y1, x2 = z.x2, y2 = z.y2, z = z.z}, N.ai_areas()) then
        return nil, ("zone %d is not in a level the AI dug: the player's rooms keep their names"):format(id)
    end
    local now = shown(z.name)
    if now:lower():match('^ai%f[^%w]') then return nil, ("zone %d is one the AI finds by its name '%s'"):format(id, now) end
    if not ours('zones', id, now) then return nil, ("zone %d is called '%s', a name the AI did not give"):format(id, now) end
    return z
end

local function zones_of(location_id)
    local site = dfhack.world.getCurrentSite()
    for _, loc in ipairs(site and site.buildings or {}) do
        if loc.id == location_id then
            local out = {}
            local c = loc:getContents()              -- (nil for a building of the site that is no location)
            for _, id in ipairs(c and c.building_ids or {}) do table.insert(out, id) end
            return out
        end
    end
    return nil
end

function name_hall(a)
    local name, why = clean_name(a.name)
    if not name then return reject('name_hall: ' .. why) end
    local zid, lid = whole(a.zone_id), whole(a.location_id)
    if (zid == nil) == (lid == nil) then return reject('name_hall needs zone_id or location_id (one of them)') end
    local ids = zid and {zid} or zones_of(lid)
    if not ids or #ids == 0 then return reject(('the fort has no location %d with a zone'):format(lid)) end
    local halls = {}
    for _, id in ipairs(ids) do
        local z, no = hall(id)
        if not z then return reject('name_hall: ' .. no) end
        table.insert(halls, z)
    end
    local out = {ok = true, name = name, was = shown(halls[1].name), zones = ids, location_id = lid,
                 dry_run = a.dry_run or nil}
    if a.dry_run then return out end
    for i, z in ipairs(halls) do
        local done, err = write('zones', z.id, z, 'name', name)
        if not done then return {ok = false, error = 'name_hall: ' .. err, named = i - 1} end
    end
    return out
end

function name_squad(a)
    local name, why = clean_name(a.name)
    if not name then return reject('name_squad: ' .. why) end
    local id = whole(a.squad_id)
    if not id then return reject('name_squad needs squad_id') end
    local low = name:lower()
    if select(2, name:gsub('%a', '')) < 3 then return reject("name_squad: a squad's name needs three plain letters") end
    for _, w in ipairs(SCREEN_WORDS) do
        if low:find(w, 1, true) then
            return reject(("name_squad: '%s' is a word of the mission screen, which the AI reads"):format(w))
        end
    end
    local sq
    local fort = U().fort_entity()
    for _, sid in ipairs(fort and fort.squads or {}) do
        local s = df.squad.find(sid)
        if s and sid == id then sq = s
        elseif s then
            local other = shown(dfhack.military.getSquadName(sid)):lower()
            if other ~= '' and (other:find(low, 1, true) or low:find(other, 1, true)) then
                return reject(("name_squad: too like squad %d's name, '%s'"):format(sid, other))
            end
        end
    end
    if not sq then return reject(('the fort has no squad %d'):format(id)) end
    local now = shown(sq.alias)
    if not ours('squads', id, now) then return reject(("squad %d is called '%s', a name the AI did not give"):format(id, now)) end
    local out = {ok = true, squad_id = id, name = name, was = now, dry_run = a.dry_run or nil}
    if a.dry_run then return out end
    local done, err = write('squads', id, sq, 'alias', name)
    if not done then return {ok = false, error = 'name_squad: ' .. err} end
    return out
end

FEATURE = {
    name = 'naming',
    actions = {name_hall = name_hall, name_squad = name_squad},
    dry_ok = {'name_hall', 'name_squad'},
}
