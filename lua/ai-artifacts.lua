-- (item 12) The fort's artifacts shown and kept safe. The coverage audit
-- (12 Nov, "should"): the artifacts the moods make (lua/ai-moods.lua; the
-- camera director shows each one made) lay in the stockpiles for good; DF 50+
-- shows them on display furniture (a pedestal, a display case) in a
-- location (temple, library, tavern, guildhall) or a hall, where they add to
-- its value; thieves come for them (the heist lockout, 0.105.24) and other
-- civs claim them (the missions report, 0.105.39).
--
--   report()            the `artifacts` section: the artifacts on the map
--                       (where each is: displayed, loose, carried, in a job,
--                       forbidden, owned; whether it is the AI's to move;
--                       which other civs claim it), the display furniture
--                       (pedestals and display cases: where, how many items,
--                       whether the AI placed it), the AI's own rooms that
--                       could hold one (each location's or hall's zone inside
--                       a level the AI dug: its doors and open ways out,
--                       whether visitors may come in) and the free pedestals
--                       and display cases in store.
--   place_display(o, dry)    a free pedestal or display case built in one of
--                       those rooms (beside a wall, never in front of a door);
--                       remembered as the AI's own.
--   display_artifact(o, dry) an artifact of the AI's put on display in one
--                       of the AI's own display furniture (DF's "put item on
--                       display" job: a hauler carries it there). (item5) Never a
--                       second job while one for the item waits (answered ok,
--                       already); each job made is remembered by item (`tries`)
--                       and the report says for each of the AI's artifacts not
--                       on display why, where readable (`why_not` codes, `why`
--                       words, `display`: the last job, waiting or gone).
--
-- (0.106) The three steps that show one the way the game's own menu does
-- (DFHack's internal/caravan/pedestal.lua): the item ASSIGNED to the display
-- (a BUILDING_DISPLAY_FURNITURE ref on the item, its id in the building's
-- displayed_items) and no job made; DF makes the job itself. A put-on-display
-- job on an item assigned to nothing is what display_artifact made: A, 5 Dec,
-- 37 of them, all gone, none shown.
--   show_artifact(o, dry)     assigned to a display of the AI's.
--   takeout_artifact(o, dry)  an assigned one that no hauler fetched from its
--                             bin, laid on the bin's own tile.
--   unshow_artifact(o, dry)   an assignment that came to nothing taken back.
--
-- Whose artifacts: the AI moves only the ones made since it first looked
-- (an artifact id at or past `first_id`, kept in the save the first time the
-- report runs). An artifact that was in the world before is the player's:
-- reported, never moved. One brought home since (recovered from a mission,
-- taken back from a thief) keeps its old id, below first_id, so it counts as
-- the player's too and is never moved. Never one a dwarf carries or owns,
-- one a job holds, a forbidden one, a book or scroll, or a squad's gear.
-- Never sold, melted, dumped or destroyed: ai-trade, ai-disposal and
-- ai-cleanup each refuse an artifact themselves (tests/test_artifacts.py
-- holds them to it).
--
-- Whose rooms: a location's or hall's zone whose centre lies in a level the
-- AI dug (ai-insane's ai_boxes: its projects' boxes, the same test its own
-- doors use). The player's rooms get no furniture and no artifacts.
--
-- Needs an in-game look (DF 53 names guarded with pcall): the display
-- furniture's building type (DisplayFurniture) and its `displayed_items`; the
-- tools' ids ITEM_TOOL_PEDESTAL / ITEM_TOOL_DISPLAY_CASE; the job type
-- PutItemOnDisplay with the item as Hauled and the furniture as its holder;
-- how many items each holds (CAP below).
--@ module = true

local U = reqscript('ai-util')
-- (0.105.48 r2) constructBuilding is in library/lua/dfhack/buildings.lua, added to
-- dfhack.buildings only by this require (without it, only after buildingplan loaded it)
pcall(function() require('dfhack.buildings') end)

SITE_KEY = 'ai-overseer/artifacts'
KINDS = {pedestal = 'ITEM_TOOL_PEDESTAL', case = 'ITEM_TOOL_DISPLAY_CASE'}
CAP = {pedestal = 1, case = 3}      -- items each holds (a guess until seen in game; the brain has its own)
ROOM_TYPES = {TEMPLE = true, LIBRARY = true, INN_TAVERN = true, GUILDHALL = true}
HALL_LISTS = {DiningHall = 'ZONE_DINING_HALL', MeetingHall = 'ZONE_MEETING_HALL'}
-- writing is a library's, not a pedestal's
WRITTEN_TOOLS = {ITEM_TOOL_SCROLL = true, ITEM_TOOL_QUIRE = true, ITEM_TOOL_CODEX = true}
WRITTEN_TYPES = {BOOK = true, SHEET = true}
ARTIFACTS_MAX = 300      -- artifacts listed in the report at most
ARTIFACTS_FULL = 60      -- (0.112) ...of them with their reasons in words. It was the limit: a fort's 75 in its ninth year (copy of 24 Dec, 258)
                         -- lost the 15 newest (no name in the saga, no age after them)
DISPLAYS_MAX = 40
ROOMS_MAX = 60           -- (0.112: 20, reached in the ninth year; the newest halls were no rooms for a display)
REMEMBER_MAX = 100
TRIES_MAX = 20           -- (item5) the put-on-display jobs made, remembered by item at most

-- swapped by the tests --------------------------------------------------------
function builder() return reqscript('ai-builder') end
function ai_boxes() return reqscript('ai-insane').ai_boxes() end
function danger_spots() return U.danger_spots() end
-- (fix5) the citizens' walk groups ({[g] = true}; nil when the game can't say)
function citizen_groups()
    local ok, g = pcall(function() return builder().citizen_groups() end)
    if ok and type(g) == 'table' and next(g) then return g end
    return nil
end
function walk_group(x, y, z)
    local ok, g = pcall(function() return builder().walk_group(x, y, z) end)
    return ok and tonumber(g) or nil
end

-- (fix5) why no hauler is sent for the artifact to the display (nil: go), as
-- the disposal actions guard: near a danger, or out of the citizens' reach
-- (fix148 X6) the item's own side alone (no display named): a refused try
-- makes no job and no try, so the report read nothing of it before
function item_guard(it, spots, groups)
    local x, y, z = U.item_pos(it)
    if not x then return nil end
    if U.near_danger(spots, x, y, z) then return 'near a danger' end
    if groups then
        local g = walk_group(x, y, z)
        if g and not groups[g] then return 'out of the citizens\' reach' end
    end
    return nil
end

function haul_guard(it, b)
    local spots = (function() local ok, s = pcall(danger_spots); return ok and s or {} end)()
    local groups = citizen_groups()
    local ig = item_guard(it, spots, groups)
    if ig then return ig end
    if U.near_danger(spots, b.centerx, b.centery, b.z) then return 'near a danger (the display)' end
    if groups then
        -- the furniture's own tile may not be walkable: it or a tile beside it in reach
        local seen, near = false, false
        for dx = -1, 1 do
            for dy = -1, 1 do
                local gb = walk_group(b.centerx + dx, b.centery + dy, b.z)
                if gb then seen = true; if groups[gb] then near = true end end
            end
        end
        if seen and not near then return 'out of the citizens\' reach (the display)' end
    end
    return nil
end

local function int(v)
    local n = tonumber(v)
    return n and math.tointeger(n) or nil
end

local function words(name)
    local ok, s = pcall(function() return dfhack.df2utf(dfhack.translation.translateName(name, true)) end)
    if ok and type(s) == 'string' and s ~= '' then return s:sub(1, 60) end
    ok, s = pcall(function() return dfhack.TranslateName(name, true) end)
    if ok and type(s) == 'string' and s ~= '' then return s:sub(1, 60) end
    return nil
end

-- --- the save's record ---------------------------------------------------------

function registry()
    local d = U.site_get(SITE_KEY, {})
    if type(d) ~= 'table' then d = {} end
    if type(d.displays) ~= 'table' then d.displays = {} end
    if type(d.tries) ~= 'table' then d.tries = {} end
    if type(d.shows) ~= 'table' then d.shows = {} end      -- (0.106) [item id as text] = the display the AI assigned it to
    return d
end

local function save(d)
    while #d.displays > REMEMBER_MAX do table.remove(d.displays, 1) end
    return U.site_put(SITE_KEY, d)
end

-- The artifact records, in id order (DF appends): a list of the game's.
local function all_records()
    local ok, v = pcall(function() return df.global.world.artifacts.all end)
    return ok and v or nil
end

-- The first artifact id that is the AI's: set (and saved) the first time it
-- is asked: the next id the game will give (the last record's + 1).
function first_id()
    local d = registry()
    if int(d.first_id) then return int(d.first_id) end
    -- walked once in a fort's life (then kept in the save)
    local list = all_records()
    local ok, n = pcall(function()
        local top = -1
        for _, a in ipairs(list) do if a.id > top then top = a.id end end
        return top + 1
    end)
    -- the records unread: nothing is the AI's this time (asked again next report)
    if not ok or int(n) == nil then return math.maxinteger end
    d.first_id = int(n)
    save(d)
    return d.first_id
end

local function is_mine_display(d, id)
    for _, v in ipairs(d.displays) do if v == id then return true end end
    return false
end

-- --- reading the game -----------------------------------------------------------

-- the artifact items in play (items.other.ANY_ARTIFACT; else each record's item)
function artifact_items()
    local ok, list = pcall(function() return df.global.world.items.other.ANY_ARTIFACT end)
    if ok and list then
        local out = {}
        for _, it in ipairs(list) do table.insert(out, it) end
        return out
    end
    local out = {}
    pcall(function()
        for _, a in ipairs(all_records()) do
            local it = a.item
            if it and U.item_pos(it) then table.insert(out, it) end
        end
    end)
    return out
end

-- the artifact record of an item, or nil
function record_of(it)
    local ok, a = pcall(function()
        local ref = dfhack.items.getGeneralRef(it, df.general_ref_type.IS_ARTIFACT)
        return ref and df.artifact_record.find(ref.artifact_id)
    end)
    return ok and a or nil
end

-- the display furniture standing (buildings.other.DISPLAY_CASE, df-structures' name for the display furniture list; else every building)
function display_buildings()
    local ok, list = pcall(function() return df.global.world.buildings.other.DISPLAY_CASE end)
    local out = {}
    if ok and list then
        for _, b in ipairs(list) do table.insert(out, b) end
        return out
    end
    pcall(function()
        local want = df.building_type.DisplayFurniture
        for _, b in ipairs(df.global.world.buildings.all) do
            if b:getType() == want then table.insert(out, b) end
        end
    end)
    return out
end

-- a tool's kind: 'pedestal', 'case' or nil
function tool_kind(it)
    local ok, id = pcall(function() return it.subtype.id end)
    if not ok then return nil end
    for k, v in pairs(KINDS) do if v == id then return k end end
    return nil
end

-- (kind, items shown) of a display furniture building
function display_state(b)
    local kind, n, contained = nil, nil, 0
    pcall(function()
        for _, ci in ipairs(b.contained_items) do
            contained = contained + 1
            kind = kind or tool_kind(ci.item)
        end
    end)
    pcall(function() n = #b.displayed_items end)
    if n == nil then n = math.max(0, contained - 1) end
    return kind or '?', n
end

local function built(b)
    local ok, yes = pcall(function() return b:getBuildStage() >= b:getMaxBuildStage() end)
    return ok and yes == true
end

-- the civzone (id) at a tile that is in `zones` (a set), or nil
local function zone_at(zones, x, y, z)
    local ok, list = pcall(dfhack.buildings.findCivzonesAt, xyz2pos(x, y, z))
    for _, zn in ipairs(ok and list or {}) do
        if zones[zn.id] then return zn.id end
    end
    return nil
end

-- The fort's locations and halls whose zone could hold a display:
-- {{zone_id, location_id, type, visitors, x1, y1, x2, y2, z}}.
function room_candidates()
    local out = {}
    pcall(function()
        local site = dfhack.world.getCurrentSite()
        for _, loc in ipairs(site and site.buildings or {}) do
            pcall(function()
                if loc.flags.DOES_NOT_EXIST then return end
                local t = df.abstract_building_type[loc:getType()]
                if not ROOM_TYPES[t] then return end
                -- (0.110) a tavern dug for visitors, and what an open fort lets them into (ai-feat-taverns)
                local okn, never = pcall(function() return reqscript('ai-feat-taverns').no_artifacts(loc.id, t) end)
                if okn and never == true then return end
                local visitors = false
                pcall(function() visitors = loc.flags.VISITORS_ALLOWED == true end)
                for _, bid in ipairs(loc:getContents().building_ids) do
                    local z = df.building.find(bid)
                    if z then
                        table.insert(out, {zone_id = z.id, location_id = loc.id, type = t, visitors = visitors,
                                           x1 = z.x1, y1 = z.y1, x2 = z.x2, y2 = z.y2, z = z.z})
                    end
                end
            end)
        end
    end)
    local seen = {}
    for _, r in ipairs(out) do seen[r.zone_id] = true end
    for t, list in pairs(HALL_LISTS) do
        pcall(function()
            for _, z in ipairs(df.global.world.buildings.other[list]) do
                if not seen[z.id] then
                    seen[z.id] = true
                    table.insert(out, {zone_id = z.id, type = t, visitors = false,
                                       x1 = z.x1, y1 = z.y1, x2 = z.x2, y2 = z.y2, z = z.z})
                end
            end
        end)
    end
    table.sort(out, function(a, b) return a.zone_id < b.zone_id end)
    return out
end

local function in_boxes(boxes, x, y, z)
    for _, a in ipairs(boxes) do
        if a.z == z and x >= a.x1 and x <= a.x2 and y >= a.y1 and y <= a.y2 then return true end
    end
    return false
end

-- The ways out of a zone's box: the ring of tiles round it, each a wall
-- (shut), a door or hatch, or an open way (anything else that isn't wall
-- or fortification). (doors, openings)
function ways_out(r, B)
    local doors, open, unread = 0, 0, 0
    local function look(x, y)
        local t = B.tile_info(x, y, r.z)
        if not t then unread = unread + 1 end                -- (0.106) said, for f_artifacts
        if not t or t.shape == 'WALL' or t.shape == 'FORTIFICATION' then return end
        if t.building and B.door_at(x, y, r.z) then doors = doors + 1 else open = open + 1 end
    end
    for x = r.x1 - 1, r.x2 + 1 do look(x, r.y1 - 1); look(x, r.y2 + 1) end
    for y = r.y1, r.y2 do look(r.x1 - 1, y); look(r.x2 + 1, y) end
    return doors, open, unread
end

-- The candidate rooms that are the AI's own (centre in a level the AI dug),
-- with their ways out and whether open to the sky.
function ai_rooms(B)
    B = B or builder()
    local okb, boxes = pcall(ai_boxes)
    boxes = okb and boxes or {}
    local out = {}
    for _, r in ipairs(room_candidates()) do
        local cx, cy = (r.x1 + r.x2) // 2, (r.y1 + r.y2) // 2
        if in_boxes(boxes, cx, cy, r.z) then
            local okw, doors, open, unread = pcall(ways_out, r, B)
            r.doors, r.openings = okw and doors or nil, okw and open or nil
            local okt, t = pcall(B.tile_info, cx, cy, r.z)
            if okt and t then r.outside = t.outside == true end       -- (0.106) nil: not read
            r.unread = (not okw or unread > 0) or nil
            r.secure = okw and doors > 0 and open == 0 or false
            table.insert(out, r)
            if #out >= ROOMS_MAX then break end
        end
    end
    return out
end

-- the squads' assigned gear (a set of item ids)
local function assigned_ids()
    local set = {}
    pcall(function()
        for _, v in pairs(df.global.plotinfo.equipment.items_assigned) do
            pcall(function() for _, id in ipairs(v) do set[id] = true end end)
        end
    end)
    return set
end

local function written(it, kind)
    if WRITTEN_TYPES[kind] then return true end
    if kind == 'TOOL' then
        local ok, id = pcall(function() return it.subtype.id end)
        return ok and WRITTEN_TOOLS[id] == true
    end
    return false
end

-- Where an artifact item is: 'displayed', 'in_building', 'carried', 'in_job',
-- 'forbidden', 'owned', 'away', 'gear', 'written' or 'loose' (free to show),
-- and the building holding it (displayed / in_building).
function state_of(it, kind, assigned, displays)
    local f = it.flags
    if not U.item_pos(it) then return 'away' end
    local okb, hb = pcall(dfhack.items.getHolderBuilding, it)
    if okb and hb then
        if displays[hb.id] then return 'displayed', hb.id end
        return 'in_building', hb.id
    end
    if f.in_job then return 'in_job' end
    local okh, u = pcall(dfhack.items.getHolderUnit, it)
    if okh and u then return 'carried' end
    if f.owned then return 'owned' end
    if f.forbid then return 'forbidden' end
    if written(it, kind) then return 'written' end
    if assigned[it.id] then return 'gear' end
    if f.trader or f.hostile or f.removed or f.garbage_collect or f.in_building or f.construction then
        return 'in_building'
    end
    return 'loose'
end

-- (0.106) the display furniture an item is assigned to (its id), or nil
function assigned_to(it)
    local ok, id = pcall(function()
        local ref = dfhack.items.getGeneralRef(it, df.general_ref_type.BUILDING_DISPLAY_FURNITURE)
        return ref and ref.building_id
    end)
    return ok and int(id) or nil
end

-- (0.106) the bin, chest or bag an item lies in, or nil
function container_of(it)
    local ok, c = pcall(dfhack.items.getContainer, it)
    return ok and c or nil
end

-- the entity ids that claim an artifact other than the fort's group and civ
function claims_of(a)
    local out = {}
    pcall(function()
        local civ, group = df.global.plotinfo.civ_id, df.global.plotinfo.group_id
        for _, eid in ipairs(a.entity_claims) do
            if eid ~= civ and eid ~= group then table.insert(out, eid) end
        end
    end)
    return out
end

-- (r1 g7) how many historical figures from afar claim an artifact
-- (artifact_record.remote_claims: DF's claiming_hfid). B and F (16 Nov):
-- heroes came as guests for Nettlewalk and Pillartoned, which no civ claimed,
-- and killed 24 citizens and the last 4; a figure's claim sends a hero
function hf_claims_of(a)
    local ok, n = pcall(function() return #a.remote_claims end)
    return (ok and type(n) == 'number') and n or 0
end

local function entity_name(eid)
    local ok, e = pcall(df.historical_entity.find, eid)
    return ok and e and words(e.name) or ('entity ' .. tostring(eid))
end

-- --- (item5) the put-on-display jobs made and followed ------------------------------
-- Fort C (30 Nov): one artifact was given a new put-on-display job about 44
-- times an hour, each answered ok, each job gone by the next report (cancelled,
-- or the item never placed). Each job made is remembered by item (`tries`);
-- a second one is never made while one waits; the report says, for each of the
-- AI's artifacts not on display, why where the game lets it be read.

local function is_display_job(j)
    local ok, yes = pcall(function() return j.job_type == df.job_type.PutItemOnDisplay end)
    return ok and yes == true
end

local function job_has_item(j, item_id)
    local ok, yes = pcall(function()
        for _, ref in ipairs(j.items) do
            if ref.item and ref.item.id == item_id then return true end
        end
        return false
    end)
    return ok and yes == true
end

-- the fort's put-on-display jobs by item ({[item_id] = job_id}); nil when the job list is unreadable
function display_jobs_by_item()
    local ok, out = pcall(function()
        local t, link, n = {}, df.global.world.jobs.list.next, 0
        while link and n < 200000 do
            n = n + 1
            local j = link.item
            if j and is_display_job(j) then
                for _, ref in ipairs(j.items) do
                    if ref.item then t[ref.item.id] = j.id end
                end
            end
            link = link.next
        end
        return t
    end)
    return ok and type(out) == 'table' and out or nil
end

function try_of(d, item_id)
    for i, t in ipairs(type(d.tries) == 'table' and d.tries or {}) do
        if type(t) == 'table' and int(t.item) == item_id then return t, i end
    end
    return nil
end

-- a job made for item_id onto building_id remembered (the count of jobs made for it goes up)
function note_try(item_id, building_id, job_id)
    local d = registry()
    local t, i = try_of(d, item_id)
    if i then table.remove(d.tries, i) end
    local at
    pcall(function() at = U.abs_tick() end)
    local rec = {item = item_id, building = building_id, job = job_id, at = at, n = (t and int(t.n) or 0) + 1}
    table.insert(d.tries, rec)
    while #d.tries > TRIES_MAX do table.remove(d.tries, 1) end
    save(d)
    return rec
end

-- job `jid` still waiting: true / false / nil (can't tell). DF takes a cancelled
-- job off its building's jobs, so the building's list answers when readable.
function job_alive(jid, b, by_item, item_id)
    jid = int(jid)
    if not jid then return nil end
    if by_item and by_item[item_id] == jid then return true end
    if b then
        local ok, found = pcall(function()
            for _, j in ipairs(b.jobs) do if j.id == jid then return true end end
            return false
        end)
        if ok then return found end
    end
    if by_item then return false end
    return nil
end

-- the id of a put-on-display job waiting for this item (onto b or anywhere), else nil
function pending_job(it, b, by_item, d)
    local found
    pcall(function()
        for _, j in ipairs(b.jobs) do
            if is_display_job(j) and job_has_item(j, it.id) then found = j.id; return end
        end
    end)
    if found then return found end
    if by_item and by_item[it.id] then return by_item[it.id] end
    local t = try_of(d or registry(), it.id)
    if t and int(t.job) then
        local tb = int(t.building) and df.building.find(int(t.building)) or nil
        if job_alive(t.job, tb, by_item, it.id) then return int(t.job) end
    end
    return nil
end

WHY_WORDS = {
    job_pending = 'its put-on-display job waits for a hauler',
    job_gone = 'its put-on-display job is gone (cancelled, or the item never placed)',
    in_container = 'it lies in a container (a bin or chest)',
    held = 'someone holds it',
    in_job = 'another job holds it',
    forbidden = 'it is forbidden',
    owned = 'a dwarf owns it',
    written = 'it is a book or scroll: a bookcase is for those, not a pedestal',
    gear = 'it is a squad\'s gear',
    in_building = 'a building holds it',
    unreachable = 'it is out of the citizens\' reach',
    near_danger = 'it is near a danger',
    display_unreachable = 'its display is out of the citizens\' reach',       -- (fix148 X6)
    display_near_danger = 'its display is near a danger',
    assigned = 'it is assigned to a display and waits for a hauler',             -- (0.106)
}
local STATE_WHY = {carried = 'held', in_job = 'in_job', forbidden = 'forbidden', owned = 'owned',
                   written = 'written', gear = 'gear', in_building = 'in_building'}

-- (item5) why one of the AI's artifacts is not on display: (codes, the try's facts); readable parts only
function why_not(it, st, d, by_item)
    local codes, info = {}, {}
    local t = try_of(d, it.id)
    local tb = t and int(t.building) and df.building.find(int(t.building)) or nil
    local pend = by_item and by_item[it.id] or nil
    if not pend and t and job_alive(t.job, tb, by_item, it.id) then pend = int(t.job) end
    if t then
        info.tries, info.job_id, info.building_id, info.at = int(t.n), int(t.job), int(t.building), int(t.at)
    end
    if pend then
        info.pending, info.job_id = true, pend
        table.insert(codes, 'job_pending')
    elseif t and job_alive(t.job, tb, by_item, it.id) == false then
        info.pending = false
        table.insert(codes, 'job_gone')
    end
    if STATE_WHY[st] and not (st == 'in_job' and pend) then table.insert(codes, STATE_WHY[st]) end
    if st == 'loose' then
        local okc, c = pcall(dfhack.items.getContainer, it)
        if okc and c then table.insert(codes, 'in_container') end
        -- (fix148 X6) the item's side read with or without a try: a refused one
        -- ("out of the citizens' reach") left no try, so none was said; the
        -- display's side apart (the brain holds the item on the item's side only)
        local okg, g
        if tb then
            okg, g = pcall(haul_guard, it, tb)
        else
            okg, g = pcall(function()
                local okd, sp = pcall(danger_spots)
                return item_guard(it, okd and sp or {}, citizen_groups())
            end)
        end
        if okg and g then
            local side = g:find('the display', 1, true) and 'display_' or ''
            table.insert(codes, side .. (g:find('danger') and 'near_danger' or 'unreachable'))
        end
    end
    return codes, info
end

-- --- the report ----------------------------------------------------------------

-- (0.112) Sorted as report() does. Past ARTIFACTS_MAX the fort's oldest on display or built in go, then strangers',
-- never one that lies about, is claimed or is new; past ARTIFACTS_FULL no reasons in words (their codes stay).
function cut_list(arts)
    local over, i = #arts - ARTIFACTS_MAX, 1
    while over > 0 and i <= #arts do
        local r = arts[i]
        if r.claimed_by or r.sought or r.state == 'loose' then i = i + 1 else table.remove(arts, i); over = over - 1 end
    end
    while #arts > ARTIFACTS_MAX do table.remove(arts, 1) end
    for k = ARTIFACTS_FULL + 1, #arts do arts[k].why = nil end
end

function report()
    local d = registry()
    local first = first_id()
    local B = builder()
    local rooms = ai_rooms(B)
    local room_of = {}
    for _, r in ipairs(rooms) do room_of[r.zone_id] = r end
    -- every zone of a location or hall (the player's too), to place display furniture
    local all_zones, zone_info = {}, {}
    for _, r in ipairs(room_candidates()) do all_zones[r.zone_id] = true; zone_info[r.zone_id] = r end

    local displays, dset, by_zone = {}, {}, {}
    for _, b in ipairs(display_buildings()) do
        local kind, n = display_state(b)
        local zid = zone_at(all_zones, b.centerx or b.x1, b.centery or b.y1, b.z)
        local zi = zid and zone_info[zid]
        local row = {id = b.id, kind = kind, items = n, cap = CAP[kind], x = b.centerx or b.x1, y = b.centery or b.y1,
                     z = b.z, built = built(b), ai = is_mine_display(d, b.id), zone_id = zid,
                     location = zi and zi.type or nil, ai_room = zid ~= nil and room_of[zid] ~= nil}
        dset[b.id] = row
        if zid then by_zone[zid] = (by_zone[zid] or 0) + 1 end
        if #displays < DISPLAYS_MAX then table.insert(displays, row) end
    end
    for _, r in ipairs(rooms) do r.displays = by_zone[r.zone_id] or 0 end

    local assigned = assigned_ids()
    local by_item = display_jobs_by_item()          -- (item5) the put-on-display jobs waiting
    local arts, counts = {}, {total = 0, mine = 0, displayed = 0, loose = 0, mine_loose = 0, claimed = 0,
                                 displayed_open = 0, at_risk = 0, display_pending = 0, display_gone = 0}
    for _, it in ipairs(artifact_items()) do
        local a = record_of(it)
        local aid = a and int(a.id)
        local kind = U.item_kind(it)
        local st, bid = state_of(it, kind, assigned, dset)
        if st ~= 'away' then
            counts.total = counts.total + 1
            local mine = aid ~= nil and aid >= first
            local row = {id = aid, item_id = it.id, kind = kind, state = st, mine = mine, building_id = bid}
            local x, y, z = U.item_pos(it)
            row.x, row.y, row.z = x, y, z
            if mine then                                     -- (0.106)
                row.assigned = assigned_to(it)
                row.assigned_by_ai = row.assigned ~= nil and int(d.shows[tostring(it.id)]) == row.assigned or nil
                local c = st == 'loose' and container_of(it) or nil
                row.in_container = c and c.id or nil
            end
            row.name = a and words(a.name) or nil
            local cl = a and claims_of(a) or {}
            if #cl > 0 then
                row.claimed_by = {}
                for i = 1, math.min(3, #cl) do table.insert(row.claimed_by, entity_name(cl[i])) end
                counts.claimed = counts.claimed + 1
            end
            -- (r1 g7) claimed by a figure from afar (a hero may come for it)
            local nh = a and hf_claims_of(a) or 0
            if nh > 0 then row.sought = nh end
            if #cl > 0 or nh > 0 then counts.at_risk = counts.at_risk + 1 end
            if mine then counts.mine = counts.mine + 1 end
            -- (item5) why the AI's one isn't on display, where readable
            if mine and st ~= 'displayed' then
                local okw, codes, info = pcall(why_not, it, st, d, by_item)
                if okw and type(codes) == 'table' and row.assigned then table.insert(codes, 1, 'assigned') end
                if okw and type(codes) == 'table' and #codes > 0 then
                    row.why_not = codes
                    local w = {}
                    for i = 1, math.min(3, #codes) do table.insert(w, WHY_WORDS[codes[i]] or codes[i]) end
                    row.why = table.concat(w, '; ')
                end
                if okw and type(info) == 'table' and next(info) then row.display = info end
                if okw and info and info.pending then counts.display_pending = counts.display_pending + 1 end
                if okw and codes and (codes[1] == 'job_gone' or codes[2] == 'job_gone') then counts.display_gone = counts.display_gone + 1 end
            end
            if st == 'displayed' then
                counts.displayed = counts.displayed + 1
                local disp = dset[bid]
                local r = disp and disp.zone_id and (room_of[disp.zone_id] or zone_info[disp.zone_id])
                if r and r.visitors then counts.displayed_open = counts.displayed_open + 1 end
            end
            if st == 'loose' then
                counts.loose = counts.loose + 1
                if mine then counts.mine_loose = counts.mine_loose + 1 end
            end
            table.insert(arts, row)
        end
    end
    -- the AI's loose ones first, then the claimed, then by id
    table.sort(arts, function(p, q)
        local pa, qa = p.mine and p.state == 'loose', q.mine and q.state == 'loose'
        if pa ~= qa then return pa end
        if (p.claimed_by ~= nil) ~= (q.claimed_by ~= nil) then return p.claimed_by ~= nil end
        if (p.sought ~= nil) ~= (q.sought ~= nil) then return p.sought ~= nil end    -- (r1 g7)
        return (p.id or -1) < (q.id or -1)
    end)
    cut_list(arts)

    local free = {pedestal = 0, case = 0}
    pcall(function()
        for _, it in ipairs(df.global.world.items.other.TOOL) do
            local k = tool_kind(it)
            if k and U.item_free(it) then free[k] = free[k] + 1 end
        end
    end)
    local api = {display_job = false}
    pcall(function() api.display_job = df.job_type.PutItemOnDisplay ~= nil end)
    local read_at
    pcall(function() read_at = U.abs_tick() end)     -- (item5) when read (the brain: a later report than its try)
    return {artifacts = arts, counts = counts, displays = displays, rooms = rooms, free = free,
            first_id = first < math.maxinteger and first or nil, api = api, read_at = read_at,
            jobs_read = by_item ~= nil}
end

-- --- the actions -----------------------------------------------------------------

local function reject(msg, extra)
    local out = {ok = false, rejected = true, error = msg}
    for k, v in pairs(extra or {}) do out[k] = v end
    return out
end

-- o: {zone_id, kind = 'pedestal'|'case'}
function place_display(o, dry_run)
    local kind = o.kind or 'pedestal'
    if not KINDS[kind] then return reject('place_display: kind is pedestal or case') end
    local B = builder()
    local room
    for _, r in ipairs(ai_rooms(B)) do if r.zone_id == o.zone_id then room = r end end
    if not room then
        return reject(('zone %s is no location or hall in a level the AI dug: the player\'s rooms are '
            .. 'left as they are'):format(tostring(o.zone_id)))
    end
    local item
    pcall(function()
        for _, it in ipairs(df.global.world.items.other.TOOL) do
            if tool_kind(it) == kind and U.item_free(it) then item = it; break end
        end
    end)
    if not item then return reject('no free ' .. (kind == 'case' and 'display case' or 'pedestal') .. ' in store') end
    local okA, area = pcall(B.zone_area, room.zone_id)
    if not okA or not area then return reject('no zone ' .. tostring(room.zone_id)) end
    local okS, spots = pcall(B.zone_spots, area)
    spots = okS and spots or {}
    if #spots == 0 then return reject('no free floor beside a wall in zone ' .. room.zone_id) end
    if dry_run then
        return {ok = true, dry_run = true, zone_id = room.zone_id, kind = kind, x = spots[1].x, y = spots[1].y}
    end
    local last
    for i = 1, math.min(#spots, 12) do
        local sp = spots[i]
        local ok, b, err = pcall(dfhack.buildings.constructBuilding,
                                 {type = df.building_type.DisplayFurniture, pos = xyz2pos(sp.x, sp.y, area.z),
                                  items = {item}})
        if ok and b then
            local d = registry()
            table.insert(d.displays, b.id)
            save(d)
            return {ok = true, building_id = b.id, zone_id = room.zone_id, kind = kind, x = sp.x, y = sp.y,
                    location = room.type}
        end
        last = ok and tostring(err) or tostring(b)
    end
    return {ok = false, error = 'the game took the ' .. kind .. ' at none of the spots: ' .. tostring(last):sub(1, 120)}
end

-- o: {item_id, building_id}
function display_artifact(o, dry_run)
    local it = df.item.find(o.item_id)
    if not it then return reject('no item ' .. tostring(o.item_id)) end
    if not it.flags.artifact then return reject('item ' .. it.id .. ' is no artifact') end
    local a = record_of(it)
    if not a or int(a.id) == nil or int(a.id) < first_id() then
        return reject('that artifact was the fort\'s before the AI came: the player\'s to place')
    end
    local d = registry()
    local b = df.building.find(o.building_id)
    if not b or not is_mine_display(d, b.id) then
        return reject('building ' .. tostring(o.building_id) .. ' is no display furniture the AI placed')
    end
    if not built(b) then return reject('that display is not built yet') end
    local kind, n = display_state(b)
    -- (item5) one job at a time for an item: a second one is never made while one waits
    local pj = pending_job(it, b, display_jobs_by_item(), d)
    if pj then
        return {ok = true, already = true, job_id = pj, item_id = it.id, building_id = b.id, kind = kind,
                note = 'its put-on-display job ' .. tostring(pj) .. ' still waits: no second one made'}
    end
    local cap = CAP[kind] or 1
    local waiting = 0
    pcall(function()
        for _, j in ipairs(b.jobs) do
            if j.job_type == df.job_type.PutItemOnDisplay then waiting = waiting + 1 end
        end
    end)
    if n + waiting >= cap then return reject(('that %s holds %d already'):format(kind, n + waiting)) end
    local st = state_of(it, U.item_kind(it), assigned_ids(), {})
    if st ~= 'loose' then return reject('that artifact is ' .. st .. ': left where it is') end
    local guard = haul_guard(it, b)
    if guard then return reject('that artifact lies ' .. guard .. ': no hauler sent') end
    local okj = pcall(function() return df.job_type.PutItemOnDisplay end)
    if not (okj and df.job_type.PutItemOnDisplay and dfhack.job.attachJobItem and dfhack.job.linkIntoWorld) then
        return reject('this DF version has no put-on-display job')
    end
    -- (r1 g7) the hauled role is df.job_role_type.Hauled in DFHack 53.17
    -- (df.job_item_ref.T_role is nil there: A, 16 Nov, "ai-artifacts.lua:562:
    -- attempt to index a nil value (field 'T_role')" 45 times, each leaving
    -- an allocated job behind); read before any job is made
    local okr, role = pcall(function() return df.job_role_type.Hauled end)
    if not (okr and role ~= nil) then return reject('this DF version has no hauled job role') end
    if dry_run then return {ok = true, dry_run = true, item_id = it.id, building_id = b.id, kind = kind} end
    local job = df.job:new()
    job.job_type = df.job_type.PutItemOnDisplay
    job.pos = xyz2pos(b.centerx, b.centery, b.z)
    dfhack.job.addGeneralRef(job, df.general_ref_type.BUILDING_HOLDER, b.id)
    if not dfhack.job.attachJobItem(job, it, role, -1, -1) then
        dfhack.job.linkIntoWorld(job, true)
        dfhack.job.removeJob(job)
        return {ok = false, error = 'the game would not attach the artifact to the display job'}
    end
    dfhack.job.linkIntoWorld(job, true)
    b.jobs:insert('#', job)
    local okt, t = pcall(note_try, it.id, b.id, job.id)      -- (item5) followed in the next reports
    return {ok = true, job_id = job.id, item_id = it.id, building_id = b.id, kind = kind,
            name = words(a.name), tries = okt and t and t.n or nil}
end

-- --- (0.106) shown the way the game's menu does it ---------------------------------

-- the artifact and what must be true of it before the AI touches it: (item, record) or (nil, refusal)
local function own_artifact(item_id)
    local it = df.item.find(item_id)
    if not it then return nil, reject('no item ' .. tostring(item_id), {gone = true}) end
    if not it.flags.artifact then return nil, reject('item ' .. it.id .. ' is no artifact') end
    local a = record_of(it)
    if not a or int(a.id) == nil or int(a.id) < first_id() then
        return nil, reject('that artifact was the fort\'s before the AI came: the player\'s to place')
    end
    return it, a
end

local function own_display(building_id)
    local b = df.building.find(building_id)
    if not b or not is_mine_display(registry(), b.id) then
        return nil, reject('building ' .. tostring(building_id) .. ' is no display furniture the AI placed')
    end
    return b
end

-- As haul_guard, but what could not be read refuses too (nil: go).
local function strict_guard(it, b)
    local oks, spots = pcall(danger_spots)
    if not oks or type(spots) ~= 'table' then return 'where the dangers could not be read' end
    local groups = citizen_groups()
    if not groups then return 'where the citizens\' reach could not be read' end
    local x, y, z = U.item_pos(it)
    local g = x and walk_group(x, y, z)
    if not g or not groups[g] then return 'out of the citizens\' reach' end
    if U.near_danger(spots, x, y, z) then return 'near a danger' end
    if U.near_danger(spots, b.centerx, b.centery, b.z) then return 'near a danger (the display)' end
    for dx = -1, 1 do
        for dy = -1, 1 do
            local gb = walk_group(b.centerx + dx, b.centery + dy, b.z)
            if gb and groups[gb] then return nil end
        end
    end
    return 'out of the citizens\' reach (the display)'
end

-- the assignment on record as the AI's own, or cleared (building nil)
local function note_show(item_id, building_id)
    local d = registry()
    d.shows[tostring(item_id)] = building_id
    save(d)
end

-- The artifact's live assignment is the one the AI made to building_id: nil;
-- else the refusal, with gone = true (nothing of the AI's is left to undo).
local function not_ours(it, building_id)
    local at = assigned_to(it)
    if at ~= nil and at == int(building_id) and int(registry().shows[tostring(it.id)]) == at
            and is_mine_display(registry(), at) then return nil end
    return reject(at and 'that artifact\'s place on a display is not the one the AI gave it: left to the player'
        or 'that artifact is assigned to no display', {gone = true})
end

-- every assignment of the item to a display taken back (its ref and its id in displayed_items)
local function unassign(it)
    local n = 0
    for i = #it.general_refs - 1, 0, -1 do
        local ref = it.general_refs[i]
        if ref:getType() == df.general_ref_type.BUILDING_DISPLAY_FURNITURE then
            local b = df.building.find(ref.building_id)
            for k = b and #b.displayed_items - 1 or -1, 0, -1 do
                if b.displayed_items[k] == it.id then b.displayed_items:erase(k) end
            end
            it.general_refs:erase(i)
            ref:delete()
            n = n + 1
        end
    end
    return n
end

-- o: {item_id, building_id}: the artifact assigned to that display. No job is
-- made here: the game sends a hauler itself, to a bin too.
function show_artifact(o, dry_run)
    local it, a = own_artifact(o.item_id)
    if not it then return a end
    local b, no = own_display(o.building_id)
    if not b then return no end
    if not built(b) then return reject('that display is not built yet') end
    local st = state_of(it, U.item_kind(it), assigned_ids(), {})
    if st ~= 'loose' then return reject('that artifact is ' .. st .. ': left where it is') end
    local kind, n = display_state(b)
    local c = container_of(it)
    local out = {ok = true, item_id = it.id, building_id = b.id, kind = kind, name = words(a.name),
                 in_container = c and c.id or nil}
    local at = assigned_to(it)
    if at and not_ours(it, at) then return reject('the player gave that artifact a place on a display: left to it') end
    if at == b.id then out.already = true; return out end
    if n >= (CAP[kind] or 1) then return reject(('that %s holds %d already'):format(kind, n)) end
    local guard = strict_guard(it, b)
    if guard then return reject('that artifact lies ' .. guard .. ': no hauler sent') end
    if dry_run then out.dry_run = true; return out end
    if at then unassign(it) end
    local ref = df.general_ref_building_display_furniturest:new()
    ref.building_id = b.id
    it.general_refs:insert('#', ref)
    b.displayed_items:insert('#', it.id)
    if assigned_to(it) ~= b.id then
        return {ok = false, error = 'the game did not keep the assignment of the artifact to the display'}
    end
    note_show(it.id, b.id)
    return out
end

-- o: {item_id, building_id}: an artifact assigned to a display of the AI's that still lies
-- in a container laid on the ground where the container stands.
function takeout_artifact(o, dry_run)
    local it, a = own_artifact(o.item_id)
    if not it then return a end
    local no = not_ours(it, o.building_id)
    if no then return no end
    local at = int(o.building_id)
    local b = df.building.find(at)
    if not b or not built(b) then return reject('its display no longer stands: left in its container') end
    local st = state_of(it, U.item_kind(it), assigned_ids(), {})
    if st ~= 'loose' then return reject('that artifact is ' .. st .. ': left where it is') end
    local c = container_of(it)
    if not c then return {ok = true, already = true, item_id = it.id, building_id = at} end
    -- the container in a dwarf's hands, a job or a building (a room's chest): left alone
    local okh, u = pcall(dfhack.items.getHolderUnit, c)
    if not okh or u or c.flags.in_job or c.flags.in_building or container_of(c) then
        return reject('its container is in use: left where it is')
    end
    local x, y, z = U.item_pos(it)
    local guard = strict_guard(it, b)
    if not x or guard then return reject('that artifact lies ' .. (guard or 'nowhere on the map') .. ': left in its container') end
    local out = {ok = true, item_id = it.id, building_id = at, container_id = c.id, name = words(a.name), x = x, y = y, z = z}
    if dry_run then out.dry_run = true; return out end
    if dfhack.items.moveToGround(it, xyz2pos(x, y, z)) ~= true or container_of(it) then
        return {ok = false, error = 'the game would not take the artifact out of its container'}
    end
    return out
end

-- o: {item_id, building_id}: the assignment to a display of the AI's taken back, with DF's
-- own put-on-display job for it; one shown already stays shown.
function unshow_artifact(o, dry_run)
    local it, a = own_artifact(o.item_id)
    if not it then return a end
    local no = not_ours(it, o.building_id)
    if no then
        if not dry_run and registry().shows[tostring(it.id)] then note_show(it.id, nil) end
        return no
    end
    local at = int(o.building_id)
    local okb, hb = pcall(dfhack.items.getHolderBuilding, it)
    if not okb then return reject('where the artifact is could not be read: left as it is') end
    if hb and hb.id == at then return {ok = true, shown = true, item_id = it.id, building_id = at} end
    if dry_run then return {ok = true, dry_run = true, item_id = it.id, building_id = at} end
    if it.flags.in_job then
        local ref = dfhack.items.getSpecificRef(it, df.specific_ref_type.JOB)
        local j = ref and ref.data.job
        if not j or not is_display_job(j) then return reject('another job holds that artifact: asked again later') end
        dfhack.job.removeJob(j)
    end
    unassign(it)
    if assigned_to(it) == nil then note_show(it.id, nil) end
    return {ok = assigned_to(it) == nil, item_id = it.id, building_id = at}
end
