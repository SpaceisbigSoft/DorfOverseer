--@module = true
-- ai-court-rooms (0.111 6.5, for lua/ai-feat-court.lua): what a noble's rooms hold beside statues, and the royal suite.
--
--   pieces(txt)        {free = {Box = {n, best}, ...}, art = {{item_id, what, value}}, asks = {...}, have = {{unit_id, boxes..}}}
--                      asks: DF's own demands (unit.status.demands): {unit_id, name, room, what, item, material_token, metal, met,
--                      free = free pieces of that material (only where a material is named)}
--   court_furnish      {unit_id, what, room, zone_id, material, artifact}: the finest free piece of that kind (an artifact of the
--                      fort's own with artifact = its item id) built in one of the noble's rooms, on a free tile that
--                      leaves the way through it open. Nothing is taken down for it.
--   suite_view()       the latest royal suite the AI dug (ai-layouts royal_suite): {project_id, phase, rooms, ready, owner, split, old}
--   suite_give         {unit_id, project_id}: its four rooms the noble's. The old bedroom is let go at once (one bed a
--                      head); another old room only when the new one is worth as much, so call it again later.
--   royal_zones()      {[zone id] = true}: the rooms of a royal suite nobody has yet: no other noble's, no home
--   royal_zones(true)  nil when the reservation could not be read

local U = reqscript('ai-util')
pcall(function() require('dfhack.buildings') end)
local function B() return reqscript('ai-builder') end
local function no(why) return {ok = false, rejected = true, error = why} end

-- the furniture a room is worth more by: building type, item list, DF's word for the item, the storage it counts for
KINDS = {
    Box = {list = 'BOX', item = 'BOX', store = 'boxes'}, Cabinet = {list = 'CABINET', item = 'CABINET', store = 'cabinets'},
    Weaponrack = {list = 'WEAPONRACK', item = 'WEAPONRACK', store = 'racks'},
    Armorstand = {list = 'ARMORSTAND', item = 'ARMORSTAND', store = 'stands'},
    Table = {list = 'TABLE', item = 'TABLE'}, Chair = {list = 'CHAIR', item = 'CHAIR'}, Statue = {list = 'STATUE', item = 'STATUE'},
    Bed = {list = 'BED', item = 'BED'}, Coffin = {list = 'COFFIN', item = 'COFFIN'},
}
ZONES = {office = 'Office', bedroom = 'Bedroom', dining = 'DiningHall', tomb = 'Tomb'}
ORDER = {'bedroom', 'office', 'dining', 'tomb'}
DEMAND_ROOM = {Office = 'office', Bedroom = 'bedroom', DiningRoom = 'dining', Tomb = 'tomb'}
-- a second bed makes a bedroom two dwarves', a second coffin a tomb two's: never set beside the first
ONCE = {Bed = true, Coffin = true}
ART_MAX = 6
STORE_SHARE = 3                    -- storage takes a third of a room's floor at most: the rest is ways, bed, table and statues

GAME = GAME or {}                  -- (tests replace these)
GAME.items = function(list) return df.global.world.items.other[list] end
GAME.value = function(it) return tonumber(dfhack.items.getValue(it)) or 0 end
-- (0.113) one still in the bench that made it is free, and so is one whose way to the store nobody has begun: B's captain
-- had 12 racks made in nine months and the report saw none of them (5 tables, 5 chairs in store beside it, court 0)
GAME.free = function(it) return U.item_free(it, U.idle_haul(it) and {in_job = true} or nil) and U.item_loose(it) end
GAME.art_free = function(it) return U.item_free(it, {artifact = true}) and U.item_loose(it) end
GAME.let_go = function(it)         -- the haul to the store off, so that the piece can be built with
    if not it.flags.in_job then return true end
    local j = U.idle_haul(it)
    return j ~= nil and dfhack.job.removeJob(j) and not it.flags.in_job
end
GAME.own_art = function(it)        -- made in this fort (ai-artifacts' own reading)
    local A = reqscript('ai-artifacts')
    local a = A.record_of(it)
    return a ~= nil and a.id >= A.first_id() and not A.assigned_to(it)
end
GAME.bag = function(it) local m = dfhack.matinfo.decode(it).material.flags; return m.LEATHER or m.THREAD_PLANT or m.SILK or m.YARN or false end
GAME.token = function(it) return dfhack.matinfo.decode(it):getToken() end
GAME.kind_of = function(z) return df.civzone_type[z.type] end
GAME.type_of = function(b) return df.building_type[b:getType()] end
GAME.reach = function(it, x, y, z)
    local ix, iy, iz = dfhack.items.getPosition(it)
    return ix == nil or dfhack.maps.canWalkBetween(xyz2pos(ix, iy, iz), xyz2pos(x, y, z))
end
GAME.build = function(what, it, x, y, z)
    return dfhack.buildings.constructBuilding({type = df.building_type[what], pos = xyz2pos(x, y, z), items = {it}})
end
GAME.projects = function(checked)
    if checked then
        local data, read = B().projects_read_only(true)
        assert(read == true and type(data.list) == 'table', 'royal projects unreadable')
        return data.list
    end
    return (B().projects_read_only or B().load_projects)().list or {}
end
GAME.unit = function(id) return df.unit.find(id) end
GAME.gone = function(u) return dfhack.units.isDead(u) end                        -- (0.112)
GAME.tick = function() return reqscript('ai-util').abs_tick() end                 -- (0.112)
GAME.give = function(z, u) return dfhack.buildings.setOwner(z, u) ~= false and z.assigned_unit_id == (u and u.id or -1) end
GAME.zones_in = function(a)
    local out = {}
    for _, b in ipairs(df.global.world.buildings.all) do
        if b.z == a.z and b.x1 >= a.x1 and b.x2 <= a.x2 and b.y1 >= a.y1 and b.y2 <= a.y2
                and b:getType() == df.building_type.Civzone then table.insert(out, b) end
    end
    return out
end
GAME.worth = function(z)
    local N = reqscript('ai-noble-demands')
    return (N.zone_worth(z, N.engravings_on({[z.z] = true})))
end
GAME.name = function(u, txt) return (txt or tostring)(dfhack.units.getReadableName(u)) end
GAME.nobles = function()
    local out = {}
    for _, u in ipairs(U.report_citizens(true)) do
        local ok, l = pcall(dfhack.units.getNoblePositions, u)
        if ok and l and #l > 0 then table.insert(out, u) end
    end
    return out
end
GAME.demands = function(u)         -- {{room, item, material_token}}
    local out = {}
    for _, d in ipairs(u.status.demands) do
        -- (unit_demand.place is a df.demand_room in 53.17; a name that is gone shows as asks_unread, not as no room)
        local e = {room = DEMAND_ROOM[df.demand_room[d.place]], item = df.item_type[d.item_type]}
        if d.mat_type >= 0 then
            local mi = dfhack.matinfo.decode(d.mat_type, d.mat_index)
            e.material_token = mi and mi:getToken() or '?'
            pcall(function() e.metal = mi.material.flags.IS_METAL == true end)      -- (0.115: a steel rack was ordered of stone)
        end
        table.insert(out, e)
    end
    return out
end

-- a kind's free pieces, the finest first: {{it, value}}; token: of that material only
function free_pieces(what, token)
    local out, k = {}, KINDS[what]
    for _, it in ipairs(k and GAME.items(k.list) or {}) do
        local ok, free = pcall(function()
            return GAME.free(it) and (what ~= 'Box' or not GAME.bag(it)) and (token == nil or GAME.token(it) == token)
        end)
        if ok and free then table.insert(out, {it = it, value = GAME.value(it)}) end
    end
    table.sort(out, function(a, b) return a.value > b.value or a.value == b.value and a.it.id < b.it.id end)
    return out
end

-- the fort's own artifacts one furnishes a room with, that stand nowhere yet
function free_artifacts()
    local out = {}
    for what, k in pairs(KINDS) do
        for _, it in ipairs(GAME.items(k.list) or {}) do
            local ok, free = pcall(function() return it.flags.artifact and GAME.art_free(it) and (what ~= 'Box' or not GAME.bag(it)) and GAME.own_art(it) end)
            if ok and free then table.insert(out, {it = it, what = what, value = GAME.value(it)}) end
        end
    end
    table.sort(out, function(a, b) return a.value > b.value or a.value == b.value and a.it.id < b.it.id end)
    return out
end

-- a noble's own rooms of a kind (nil: of every kind): {{z, kind}}, in ORDER; the royal suite's before an older one
function rooms_of(u, kind, new)
    local out = {}
    new = new or suite_ids()
    for i, k in ipairs(ORDER) do
        if kind == nil or kind == k then
            for _, z in ipairs(u.owned_buildings) do
                local ok, zk = pcall(GAME.kind_of, z)            -- (his bed or coffin is no zone)
                if ok and zk == ZONES[k] then table.insert(out, {z = z, kind = k, rank = i * 2 - (new[z.id] and 1 or 0)}) end
            end
        end
    end
    table.sort(out, function(a, b) return a.rank < b.rank or a.rank == b.rank and a.z.id < b.z.id end)
    return out
end

-- how many of a building kind stand (or are being built) in the rooms
local function count(rooms, what, token)
    local n = 0
    for _, r in ipairs(rooms) do
        for _, b in ipairs(r.z.contained_buildings) do
            local ok, yes = pcall(function()
                if GAME.type_of(b) ~= what then return false end
                if not token then return true end
                -- (0.118: what it is made of, 2 = PERM; not what lies in it: a steel axe in a wooden rack met the demand)
                for _, ci in ipairs(b.contained_items) do if (ci.use_mode == nil or ci.use_mode == 2) and GAME.token(ci.item) == token then return true end end
                for _, j in ipairs(b.jobs) do for _, ji in ipairs(j.items) do if GAME.token(ji.item) == token then return true end end end
                return false
            end)
            if ok and yes then n = n + 1 end
        end
    end
    return n
end

local WHAT_OF = {}
for what, k in pairs(KINDS) do WHAT_OF[k.item] = what end

function pieces(txt)
    local out = {free = {}, art = {}, asks = {}, have = {}}
    for what in pairs(KINDS) do
        local l = free_pieces(what)
        if #l > 0 then out.free[what] = {n = #l, best = l[1].value} end
    end
    for i, a in ipairs(free_artifacts()) do
        if i > ART_MAX then break end
        table.insert(out.art, {item_id = a.it.id, what = a.what, value = a.value})
    end
    local new = suite_ids()                  -- (looked up once a report)
    for _, u in ipairs(GAME.nobles()) do
        local rooms = rooms_of(u, nil, new)
        if #rooms > 0 then
            local h = {unit_id = u.id}
            for what, k in pairs(KINDS) do if k.store then h[k.store] = count(rooms, what) end end
            table.insert(out.have, h)
        end
        local ok, list = pcall(GAME.demands, u)
        for _, d in ipairs(ok and list or {}) do
            local what = WHAT_OF[d.item]
            local mine = d.room and rooms_of(u, d.room, new) or {}
            table.insert(out.asks, {unit_id = u.id, name = GAME.name(u, txt), room = d.room, item = d.item, what = what,
                                    material_token = d.material_token, metal = d.metal,
                                    free = what and d.material_token and #free_pieces(what, d.material_token) or nil, no_room = #mine == 0 or nil,
                                    met = what ~= nil and count(mine, what, d.material_token) > 0 or nil})
        end
        if not ok then out.asks_unread = tostring(list):sub(1, 120) end
    end
    return out
end

function court_furnish(a, open_tiles, still_whole)
    local dry = a.dry_run == true
    local k, u = KINDS[a.what], GAME.unit(tonumber(a.unit_id) or -1)
    if not k then return no('unknown furniture: ' .. tostring(a.what)) end
    if not u then return no('no such noble') end
    local list = {}
    if a.artifact then
        for _, p in ipairs(free_artifacts()) do if p.it.id == tonumber(a.artifact) and p.what == a.what then list = {p} end end
    else
        list = free_pieces(a.what, a.material)
    end
    if #list == 0 then return no('no free ' .. a.what:lower() .. (a.artifact and ' of that kind among the artifacts' or a.material and ' of that material' or '')) end
    local rooms = rooms_of(u, a.room)
    if tonumber(a.zone_id) then            -- (0.118) for the worth of one room: he may have an old and a new one of the kind
        local one = {}
        for _, r in ipairs(rooms) do if r.z.id == tonumber(a.zone_id) then table.insert(one, r) end end
        rooms = one
    end
    if #rooms == 0 then return no('the noble has no such room') end
    local cut, last, once, bad = 0, nil, false, {}
    for _, r in ipairs(rooms) do
        local area = B().zone_area(r.z.id)
        if area and not a.room and #r.z.contained_buildings * STORE_SHARE >= (area.x2 - area.x1 + 1) * (area.y2 - area.y1 + 1) then area = nil end
        if area and ONCE[a.what] and count({r}, a.what) > 0 then once, area = true, nil end
        if area then
            local open = open_tiles(area)
            for _, sp in ipairs(B().zone_spots(area)) do
                if not still_whole(open, sp.x, sp.y) then cut = cut + 1
                else
                    for i, p in ipairs(list) do
                        local okr, can = pcall(GAME.reach, p.it, sp.x, sp.y, area.z)
                        if not okr or can then
                            local out = {ok = true, unit_id = u.id, zone_id = r.z.id, room = r.kind, what = a.what, value = p.value,
                                         item_id = p.it.id, x = sp.x, y = sp.y, dry_run = dry or nil}
                            if dry then return out end
                            local okl, gone = pcall(GAME.let_go, p.it)
                            local ok, b, err = false, 'its way to the store could not be stopped', nil
                            if okl and gone then ok, b, err = pcall(GAME.build, a.what, p.it, sp.x, sp.y, area.z) end
                            if ok and b then return out end
                            last = tostring(ok and err or b):sub(1, 120)
                            if okl and gone then      -- (this tile; else that piece only: the next one here)
                                -- (0.113) refused at a second tile too: the piece, not the floor; the others first from now on
                                bad[p] = (bad[p] or 0) + 1
                                if bad[p] >= 2 then table.insert(list, table.remove(list, i)) end
                                break
                            end
                        end
                    end
                end
            end
        end
    end
    if last then return {ok = false, error = 'the game took it at no tile of the rooms: ' .. last} end
    return no(once and 'one stands there already' or cut > 0 and 'every free tile left is somebody\'s way through the rooms'
              or 'no free floor in the noble\'s rooms, or nobody can carry it there')
end

-- --- the royal suite ------------------------------------------------------------------------

local function royal_area_readable(a)
    return type(a) == 'table' and type(a.z) == 'number'
        and type(a.x1) == 'number' and type(a.x2) == 'number' and a.x1 <= a.x2
        and type(a.y1) == 'number' and type(a.y2) == 'number' and a.y1 <= a.y2
end

-- the latest one: its project, its zones {office = z, ...} and how many
local function latest(checked)
    local best
    for _, p in ipairs(GAME.projects(checked)) do
        if type(p.summary) == 'table' and p.summary.royal and p.phase ~= 'cancelled' then
            assert(not checked or royal_area_readable(p.area), 'royal project area unreadable')
            if type(p.area) == 'table' and (not best or p.id > best.id) then best = p end
        end
    end
    if not best then return nil end
    local zones, n = {}, 0
    for _, z in ipairs(GAME.zones_in(best.area)) do
        local ok, zk = pcall(GAME.kind_of, z)
        assert(not checked or ok and type(zk) == 'string', 'royal zone type unreadable')
        for k, name in pairs(ZONES) do
            if ok and zk == name and not zones[k] then zones[k] = z; n = n + 1 end
        end
    end
    return best, zones, n
end

function suite_ids()
    local ok, out = pcall(function()
        local ids, _, zones = {}, latest()
        for _, z in pairs(zones or {}) do ids[z.id] = true end
        return ids
    end)
    return ok and out or {}
end

-- (0.112) whose a room is: the id of a living unit, or nil (nobody's, or a dead one's name still on it)
local function whose(z, checked)
    local id = z.assigned_unit_id
    assert(not checked or type(id) == 'number', 'royal zone owner unreadable')
    if id == -1 then return nil end
    local u = GAME.unit(id)
    local ok, gone = pcall(GAME.gone, u)
    assert(not checked or not u or ok and type(gone) == 'boolean', 'royal zone owner unreadable')
    if not u or ok and gone then return nil end
    return id
end

-- (0.112) Kept for one noble no more: rooms of it are two dwarves' (it can't be given), or it stood a year and nobody
-- asked for it. The rooms nobody has are anybody's then: another noble's, a household's. (The first of them given away
-- after that year holds the other three for nobody: whoever has it, the date alone decides.)
KEPT_DAYS = 336
local function let_out(p, zones, checked)
    local one
    for _, z in pairs(zones or {}) do
        local id = whose(z, checked)
        if id and one and id ~= one then return true end
        one = one or id
    end
    local f = p and p.furnish_started
    local ok, now = pcall(GAME.tick)
    if checked and type(f) == 'table' and tonumber(f.year) then
        assert(ok and type(now) == 'number', 'royal reservation date unreadable')
    end
    if not ok or type(f) ~= 'table' or not tonumber(f.year) then return false end
    return now - (f.year * 403200 + (tonumber(f.tick) or 0)) >= KEPT_DAYS * 1200
end

function royal_zones(checked)
    local ok, out = pcall(function()
        local ids, p, zones = {}, latest(checked)
        if let_out(p, zones, checked) then return ids end
        for _, z in pairs(zones or {}) do if z.assigned_unit_id == -1 then ids[z.id] = true end end
        return ids
    end)
    if ok then return out end
    if not checked then return {} end
end

local function older(u, zones, kind)
    local out = {}
    for _, r in ipairs(rooms_of(u, kind, {})) do if r.z.id ~= zones[kind].id then table.insert(out, r.z) end end
    return out
end
local function goes(kind, old, new) return kind == 'bedroom' or GAME.worth(new) >= GAME.worth(old) end

function suite_view()
    local p, zones, n = latest()
    if not p then return nil end
    local out = {project_id = p.id, phase = p.phase, rooms = n, ready = n == 4 and (p.phase == 'done' or p.phase == 'decorate') or nil}
    local owner
    for _, z in pairs(zones) do
        local id = whose(z)                   -- (0.112: a dead one's is nobody's: suite_give takes it as such already)
        if id then owner = owner == nil and id or owner == id and owner or false end
        if not id then out.unowned = (out.unowned or 0) + 1 end
    end
    out.owner = owner or nil
    out.split = owner == false or nil        -- rooms of it are two dwarves': it can't be given
    local u = owner and GAME.unit(owner)
    if u and n == 4 and not out.unowned then
        for k in pairs(ZONES) do
            for _, z in ipairs(older(u, zones, k)) do if goes(k, z, zones[k]) then out.old = (out.old or 0) + 1 end end
        end
    end
    return out
end

function suite_give(a)
    local p, zones, n = latest()
    if not p or p.id ~= tonumber(a.project_id) then return no('no royal suite of that number') end
    if n < 4 or not (p.phase == 'done' or p.phase == 'decorate') then return {ok = false, rejected = true, waiting = true, error = 'the suite is not finished'} end
    local u = GAME.unit(tonumber(a.unit_id) or -1)
    if not u then return no('no such noble') end
    for _, z in pairs(zones) do
        if z.assigned_unit_id ~= -1 and z.assigned_unit_id ~= u.id and whose(z) then return no('somebody else has a room of it') end
    end
    local out = {ok = true, project_id = p.id, unit_id = u.id, given = 0, let_go = 0, dry_run = a.dry_run == true or nil}
    for _, k in ipairs(ORDER) do
        local z = zones[k]
        if z.assigned_unit_id ~= u.id then
            if out.dry_run then out.given = out.given + 1
            elseif GAME.give(z, u) then out.given = out.given + 1
            else return {ok = false, given = out.given, error = 'the game did not give the noble the ' .. k} end
        end
    end
    for _, k in ipairs(ORDER) do
        for _, z in ipairs(older(u, zones, k)) do
            if goes(k, z, zones[k]) and (out.dry_run or GAME.give(z, nil)) then out.let_go = out.let_go + 1 end
        end
    end
    if out.given + out.let_go == 0 then return no('the suite is the noble\'s already, and no old room is to be let go') end
    return out
end
