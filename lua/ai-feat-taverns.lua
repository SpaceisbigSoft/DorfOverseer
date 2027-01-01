-- ai-feat-taverns (0.110): one more tavern for visitors, by the way in, beside the fort's own.
-- The rules are in brain/planner_taverns.py; who may enter is set by location_access.
--@module = true
PART_VERSION = '0.110.0'
--   action public_tavern {tables, lo, hi, plan, style}: the level dug (kind tavern) on elevations lo..hi only,
--                 never beside bedrooms, tombs, cells, a display or a hoard; its box is kept in the site data.
--   action tavern_drink {id}: a small pile for drink alone on free floor of that tavern (or the pile's settings put right).
--   section taverns: {public = {location ids}, levels = {{project, phase, z, x1, y1, x2, y2, id, drink, floor}}}
-- What is public is told by the box, so a level that leaves the list of projects is still known.

local U = reqscript('ai-util')

SITE_KEY = 'ai-overseer/taverns'
APART = 3                 -- tiles between the public tavern and a room of the inner halls on its level
PILE_NAME = 'AI tavern drink'
DRINKS = {drink_plant = true, drink_animal = true}
MONTHS = {'Granite', 'Slate', 'Felsite', 'Hematite', 'Malachite', 'Galena', 'Limestone', 'Sandstone', 'Timber',
          'Moonstone', 'Opal', 'Obsidian'}
INNER = {bedrooms = true, suites = true, hospital = true, tombs = true, jail = true, were_cells = true, barracks = true}
INNER_ZONES = {'Bedroom', 'Dormitory', 'Tomb', 'Office', 'Barracks', 'Dungeon'}

local function B() return reqscript('ai-builder') end
local function int(v) return math.tointeger(tonumber(v)) end

function book()
    local d = U.site_get(SITE_KEY, {})
    d = type(d) == 'table' and d or {}
    d.levels = type(d.levels) == 'table' and d.levels or {}
    return d
end

local function setting()
    local ok, v = pcall(function() return reqscript('ai-overseer-settings').load_settings().taverns end)
    return ok and v or 'private'
end

-- the fort's taverns: {id, zones = {building...}}
local function taverns()
    local out = {}
    local site = dfhack.world.getCurrentSite()
    for _, loc in ipairs(site and site.buildings or {}) do
        pcall(function()
            if loc.flags.DOES_NOT_EXIST or df.abstract_building_type[loc:getType()] ~= 'INN_TAVERN' then return end
            local e = {id = loc.id, zones = {}}
            for _, bid in ipairs(loc:getContents().building_ids) do
                local z = df.building.find(bid)
                if z then table.insert(e.zones, z) end
            end
            table.insert(out, e)
        end)
    end
    return out
end

function dance_floors(z)
    local out, unknown, W = {}, {}, reqscript('ai-working-halls')
    for _, t in ipairs(taverns()) do for _, zone in ipairs(t.zones) do
        if zone.z == z then
            local floor, uncertain = W.live_dance(zone, t.id)
            if floor then out[#out + 1] = floor end
            if uncertain then unknown[#unknown + 1] = zone end
        end
    end end
    return out, unknown
end

local function within(box, z)
    local x, y = (z.x1 + z.x2) // 2, (z.y1 + z.y2) // 2
    return z.z == box.z and x >= box.x1 and x <= box.x2 and y >= box.y1 and y <= box.y2
end

-- The levels dug as public taverns, each with its location (nil while it is dug); one given up is left out.
function levels()
    local out, d, phase, all = {}, book(), {}, nil
    if #d.levels == 0 then return out end
    pcall(function() for _, p in ipairs(B().load_projects().list) do phase[p.id] = p.phase end end)
    all = taverns()
    for _, box in ipairs(d.levels) do
        local r = {project = box.project, phase = phase[box.project] or 'done', z = box.z,
                   x1 = box.x1, y1 = box.y1, x2 = box.x2, y2 = box.y2}
        for _, t in ipairs(all) do
            for _, z in ipairs(t.zones) do
                if within(box, z) then r.id, r.zone = t.id, z end
            end
        end
        if r.phase ~= 'cancelled' or r.id then table.insert(out, r) end
    end
    return out
end

-- (0.120, 8a) The visitors' tavern dug beside the depot's court (ai-receiving) is one of these too, with no project of the builder's.
function adopt(box)
    local d = book()
    for _, r in ipairs(d.levels) do if r.project == 'court' then return true end end
    table.insert(d.levels, {project = 'court', x1 = box.x1, y1 = box.y1, x2 = box.x2, y2 = box.y2, z = box.z})
    return U.site_put(SITE_KEY, d) ~= false
end

-- (0.118) The book kept true (once a report). A level given up leaves it at once: its project leaves the builder's list
-- 20 closed ones later, was read as done from then on, and no other public tavern was ever dug; or another tavern dug on
-- that spot was taken for the visitors'. So does one that is off the list and has had no tavern for LOST_DAYS. And a level
-- whose place could not be saved is written down at the next look.
UNSAVED = UNSAVED or {}
LOST_DAYS = 28
function tidy()
    local d, phase, keep, changed = book(), {}, {}, false
    if #d.levels == 0 and #UNSAVED == 0 then return end
    if not pcall(function() for _, p in ipairs(B().load_projects().list) do phase[p.id] = p.phase end end) then return end
    local has, now = {}, U.abs_tick()
    for _, r in ipairs(levels()) do if r.id then has[r.project] = true end end
    for _, box in ipairs(d.levels) do
        local lost = not has[box.project] and phase[box.project] == nil
        if not lost then
            if box.lost then box.lost, changed = nil, true end
        elseif not box.lost or now < box.lost then box.lost, changed = now, true end
        if phase[box.project] == 'cancelled' and not has[box.project] or lost and now - box.lost >= LOST_DAYS * 1200 then changed = true
        else table.insert(keep, box) end
    end
    for _, box in ipairs(UNSAVED) do
        if phase[box.project] and phase[box.project] ~= 'cancelled' then table.insert(keep, box); changed = true end
    end
    if not changed then UNSAVED = {} return end
    d.levels = keep
    if U.site_put(SITE_KEY, d) ~= false then UNSAVED = {} end
end

-- {[location id] = true}: the taverns dug for visitors, whatever the Rules line says now. The recreation burrow, the
-- drawing together of the taverns and the artifacts leave these alone.
function public_ids()
    local out = {}
    for _, r in ipairs(levels()) do if r.id then out[r.id] = true end end
    return out
end

-- Is this location no place for an artifact? A public tavern, whether open or shut for a while; in a fort open to
-- visitors every tavern, temple and library.
function no_artifacts(id, kind)
    local how = setting()
    if how == 'open' then return kind == 'INN_TAVERN' or kind == 'TEMPLE' or kind == 'LIBRARY' end
    return kind == 'INN_TAVERN' and public_ids()[id] == true
end

local function near(a, b)
    return a.z == b.z and a.x1 - APART <= b.x2 and a.x2 + APART >= b.x1 and a.y1 - APART <= b.y2 and a.y2 + APART >= b.y1
end

-- The ground round the public taverns, for the builder: no later level (a dormitory, a vault) is dug beside one.
function boxes()
    local out = {}
    for _, r in ipairs(levels()) do
        table.insert(out, {x1 = r.x1 - APART, y1 = r.y1 - APART, x2 = r.x2 + APART, y2 = r.y2 + APART, z = r.z})
    end
    return out
end

-- What of the inner halls lies beside the box, or nil. Throws when it can't be read: no level then.
function inner_beside(box)
    for _, p in ipairs(B().load_projects().list) do
        if INNER[p.kind] and p.phase ~= 'cancelled' then
            for _, a in ipairs(B().project_areas(p)) do if near(box, a) then return p.kind end end
        end
    end
    local kinds = {}
    for _, k in ipairs(INNER_ZONES) do if df.civzone_type[k] ~= nil then kinds[df.civzone_type[k]] = k end end
    for _, z in ipairs(df.global.world.buildings.other.ANY_ZONE) do
        if kinds[z.type] and near(box, z) then return kinds[z.type] end
    end
    for _, b in ipairs(df.global.world.buildings.all) do
        if b:getType() == df.building_type.DisplayFurniture and near(box, b) then return 'a display' end
    end
    return nil
end

local DIRS = {north = true, south = true, east = true, west = true}

local function clean_plan(p, lo, hi)
    p = type(p) == 'table' and p or {}
    local out = {elev_lo = lo, elev_hi = hi, elev_target = hi, avenue = math.max(1, math.min(3, int(p.avenue) or 2)),
                 corridors = p.corridors == 'dog-leg' and 'dog-leg' or 'straight', doors = 'doored', district = 'way in'}
    local sp = type(p.spine) == 'table' and p.spine or {}
    if int(sp.x) and int(sp.y) then out.spine = {x = int(sp.x), y = int(sp.y)} end
    for _, d in ipairs(type(p.dirs) == 'table' and p.dirs or {}) do
        if DIRS[d] then out.dirs = out.dirs or {}; table.insert(out.dirs, d) end
    end
    return out
end

local function no(why) return {ok = false, rejected = true, error = why} end

-- the date as the bridge gives it (get_date): the project's `started`
function today()
    local tick = df.global.cur_year_tick
    local m = tick // 33600
    return {year = df.global.cur_year, tick = tick, month = MONTHS[m + 1], day = tick % 33600 // 1200 + 1,
            season = ({'spring', 'summer', 'autumn', 'winter'})[m // 3 + 1]}
end

function public_tavern(a)
    local lo, hi, tables = int(a.lo), int(a.hi), int(a.tables)
    if not lo or not hi or lo > hi or hi - lo > 12 then return no('public_tavern needs elevations lo..hi, 12 apart at most') end
    if not tables or tables < 4 or tables > 20 then return no('public_tavern needs tables 4-20') end
    if #levels() > 0 or #UNSAVED > 0 then return no('the fort has its public tavern') end
    local function params()          -- (made anew: the builder writes into them)
        return {kind = 'tavern', tables = tables, floor = false, join = false, max_elev = hi,
                urgent = a.urgent == true or nil,
                plan = clean_plan(a.plan, lo, hi),
                style = {spacing = type(a.style) == 'table' and int(a.style.spacing) or nil, dance_floor = a.dance_floor == true or nil}}
    end
    local day = today()
    local dry = B().start_project(params(), day, true)
    if type(dry) ~= 'table' or not dry.ok then
        return {ok = false, rejected = type(dry) == 'table' and dry.rejected or nil,
                error = tostring(type(dry) == 'table' and dry.error or 'the builder gave no answer')}
    end
    if not int(dry.elevation) or dry.elevation < lo or dry.elevation > hi then
        return {ok = false, room = false, error = ('no free room by the way in: the nearest is at elevation %s, not %d to %d'):format(
            tostring(dry.elevation), lo, hi)}
    end
    local ar = type(dry.area) == 'table' and dry.area or {}
    local box = {x1 = int(ar.x1), y1 = int(ar.y1), x2 = int(ar.x2), y2 = int(ar.y2), z = int(dry.z)}
    if not (box.x1 and box.y1 and box.x2 and box.y2 and box.z) then return {ok = false, error = 'the room\'s box could not be read'} end
    local okb, beside = pcall(inner_beside, box)
    if not okb then return {ok = false, error = 'the rooms beside it could not be read'} end
    if beside then
        return {ok = false, room = false, error = ('the free room by the way in lies beside %s'):format(tostring(beside))}
    end
    if a.dry_run == true then
        return {ok = true, dry_run = true, elevation = dry.elevation, z = box.z, tiles = dry.tiles, area = box}
    end
    local r = B().start_project(params(), day, false)
    if type(r) ~= 'table' or not r.ok or not int(r.project_id) then return type(r) == 'table' and r or {ok = false, error = 'no answer'} end
    -- the same search a moment later: the box is the project's own
    local mine
    for _, p in ipairs(B().load_projects().list) do if p.id == r.project_id then mine = p.area end end
    mine = type(mine) == 'table' and mine or box
    local d = book()
    local level = {project = r.project_id, x1 = mine.x1, y1 = mine.y1, x2 = mine.x2, y2 = mine.y2, z = mine.z or r.z}
    table.insert(d.levels, level)
    r.public = U.site_put(SITE_KEY, d) ~= false
    if not r.public then
        table.insert(UNSAVED, level)
        r.warning = 'its place could not be kept: a private tavern until it can (tried again at each report)'
    end
    return r
end

-- --- its drink ---------------------------------------------------------------------------

local function pile_in(zone)
    for _, sp in ipairs(df.global.world.buildings.other.STOCKPILE) do
        if tostring(sp.name or '') == PILE_NAME and sp.z == zone.z and sp.x1 >= zone.x1 and sp.x2 <= zone.x2
                and sp.y1 >= zone.y1 and sp.y2 <= zone.y2 then return sp end
    end
end

local function on(v) return v == true or v == 1 end
local function put(t, k, want) if type(t[k]) == 'number' then t[k] = want and 1 or 0 else t[k] = want end end

-- each list of the pile's food settings: fn(name, list)
local function lists(sp, fn)
    for k, v in pairs(sp.settings.food) do
        if type(v) == 'userdata' or type(v) == 'table' then fn(k, v) end
    end
end

-- true when it takes drink and nothing else (a new pile's lists may still be empty: not yet).
-- quick: each list's first and last switch only (the meat list alone is 14,800 long), for the report
function drink_only(sp, quick)
    local ok, right = pcall(function()
        local some, good = false, sp.settings.flags.food == true
        for k, v in pairs(sp.settings.flags) do if type(v) == 'boolean' and k ~= 'food' and v then good = false end end
        if on(sp.settings.food.prepared_meals) then good = false end
        lists(sp, function(k, v)
            local n, want = #v, DRINKS[k] == true
            if want and n > 0 then some = true end
            local step = quick and math.max(1, n - 1) or 1
            for i = 0, n - 1, step do if on(v[i]) ~= want then good = false break end end
        end)
        return good and some
    end)
    return ok and right == true
end

local function set_drink(sp)
    pcall(function()
        lists(sp, function(k, v) for i = 0, #v - 1 do put(v, i, DRINKS[k] == true) end end)
        put(sp.settings.food, 'prepared_meals', false)
        for k, v in pairs(sp.settings.flags) do if type(v) == 'boolean' then sp.settings.flags[k] = k == 'food' end end
        sp.settings.flags.food = true
    end)
    pcall(function() sp.storage.max_bins = 0; sp.storage.max_barrels = (sp.x2 - sp.x1 + 1) * (sp.y2 - sp.y1 + 1) end)
    return drink_only(sp)
end

local function free(x, y, z)
    local t = B().tile_info(x, y, z)
    if not t or t.shape ~= 'FLOOR' or t.building or t.hidden or t.liquid or t.designated or t.outside then return false end
    return not dfhack.maps.getTileFlags(x, y, z).pile
end

-- a 3x2 of free floor in the zone, away from its middle row, where they stand and dance
local function corner(zone, reserve)
    local mid = (zone.y1 + zone.y2) // 2
    local best, far
    for y = zone.y1, zone.y2 - 1 do for x = zone.x1, zone.x2 - 2 do
        local good = true
        for dy = 0, 1 do for dx = 0, 2 do
            local xx, yy = x + dx, y + dy
            good = good and free(xx, yy, zone.z) and (not reserve or reserve(xx, yy))
        end end
        local d = math.abs(y - mid) + math.abs(x - (zone.x1 + zone.x2) // 2)
        if good and (not far or d > far) then best, far = {x = x, y = y}, d end
    end end
    return best
end

function tavern_drink(a)
    local lv
    for _, r in ipairs(levels()) do if r.id and r.id == int(a.id) then lv = r end end
    if not lv then return no('no public tavern of the AI\'s with that id') end
    if lv.phase == 'dig' or lv.phase == 'furnish' then return no('the tavern is still being furnished') end
    local sp, placed = pile_in(lv.zone), false
    if sp and drink_only(sp) then return no('its drink pile stands') end
    if not sp then
        local reserve
        if a.dance_floor == true then
            local ok, W, floor, uncertain = pcall(function()
                local halls = reqscript('ai-working-halls')
                local patch, bad = halls.live_dance(lv.zone, lv.id)
                return halls, patch, bad
            end)
            if not ok or uncertain then return no('the tavern floor could not be verified') end
            if floor then reserve = function(x, y)
                return dfhack.buildings.containsTile(lv.zone, x, y) and not W.in_dance(floor, x, y, lv.zone.z)
            end end
        end
        local at = corner(lv.zone, reserve)
        if not at then return {ok = false, room = false, error = 'no free floor in the tavern for a drink pile'} end
        local good = B().qf_try('place', {{x = 0, y = 0, text = ('f{name="%s"}(3x2)'):format(PILE_NAME)}}, lv.z, at.x, at.y, a.dry_run == true)
        if not good then return {ok = false, error = 'the game refused the drink pile'} end
        if a.dry_run == true then return {ok = true, dry_run = true, x = at.x, y = at.y} end
        sp, placed = pile_in(lv.zone), true
        if not sp then return {ok = false, error = 'the drink pile was placed and not found'} end
    elseif a.dry_run == true then return {ok = true, dry_run = true, pile_id = sp.id} end
    local right = set_drink(sp)
    -- (0.111) a new pile's lists may still be empty: set at the next asking. One that stands and won't take it: no "ok"
    if not right and not placed then return {ok = false, pile_id = sp.id, error = 'the drink pile would not take its settings'} end
    return {ok = true, pile_id = sp.id, placed = placed or nil, drink_only = right}
end

function report()
    local out = {public = {}, levels = {}, how = setting()}
    pcall(tidy)
    pcall(function() out.study = reqscript('ai-society-study').tend() end)     -- (0.111) the scholars' terms
    for _, r in ipairs(levels()) do
        local zone = r.zone
        r.zone = nil
        if zone then
            r.zone_id = zone.id
            table.insert(out.public, r.id)
            local sp = pile_in(zone)
            r.drink = sp and (drink_only(sp, true) and 'drink' or 'wrong') or 'none'
        end
        table.insert(out.levels, r)
    end
    return out
end

FEATURE = {
    name = 'taverns',
    actions = {public_tavern = public_tavern, tavern_drink = tavern_drink,
               study_term = function(a) return reqscript('ai-society-study').study_term(a) end,     -- (0.111)
               rent_rooms = function(a) return reqscript('ai-guests').rent_rooms(a) end},           -- (0.112)
    dry_ok = {'public_tavern', 'tavern_drink', 'study_term', 'rent_rooms'},
    on_load = function() UNSAVED = {} end,
    on_unload = function() UNSAVED = {} end,
    sections = {taverns = report, guests = function() return reqscript('ai-guests').report() end},
}
