--@ module = true
-- Survey the inner core, keep its stores, and rehearse an alarm.
VERSION_MARK = '0.110.0'
KEY = 'ai-overseer/inner-core'

local function U() return reqscript('ai-util') end
local function G() return reqscript('ai-gates') end
local function I() return reqscript('ai-inner-game') end
local function D() return reqscript('ai-defence-works') end
local function B() return reqscript('ai-builder') end
local function P() return reqscript('ai-core-plan') end

local function try(f, ...)
    local ok, a, b = pcall(f, ...)
    if ok then return a, b end
    return nil, tostring(a)
end

local DAY, FRESH, RETRY = 1200, 6000, 28 * 1200
local MOST, WALK_MAX = 160, 30000
local S, CORE

local PILES = {
    {n = 'drink', name = 'AI refuge core drink', kind = 'DRINK', each = 15, low = 2, high = 8},
    {n = 'meals', name = 'AI refuge core meals', kind = 'FOOD', each = 5, low = 4, high = 16},
}

function owns_store(name)
    for _, spec in ipairs(PILES) do
        if name == spec.name then return true end
    end
    return false
end

local function tab(v) return type(v) == 'table' and v or {} end
local function text(v) if type(v) == 'string' and v ~= '' then return v end end
local function whole(v)
    if type(v) == 'number' and v >= 0 then return math.tointeger(v) end
end

local function point(p)
    if type(p) == 'table' and whole(p.x) and whole(p.y) and whole(p.z) then
        return {x = p.x, y = p.y, z = p.z}
    end
end

local function built(b) return b:getBuildStage() >= b:getMaxBuildStage() end
local function recent(now, tick, age) return tick and now >= tick and now - tick <= age end
local function rejected(why) return {ok = false, rejected = true, error = why} end
local function waiting(why) return {ok = false, rejected = true, waiting = true, error = why} end
local function searching(stage) return {ok = true, searching = true, stage = stage} end

GAME = GAME or {}

function GAME.tick() return try(function() return U().abs_tick() end) end
function GAME.load() return try(function() return U().site_get(KEY, {}) end) end
function GAME.save(d) return U().site_put(KEY, d, true) end

function GAME.gates()
    return try(function()
        local g = G()
        local entrances = g.GATES and g.GATES.entrances
        if type(entrances) ~= 'table' then return nil end
        local out, seen = {}, {}
        for _, e in ipairs(entrances) do
            if true then                          -- (e.sealed says that the gates can close it: they are the ones wanted)
                for _, b in ipairs(e.equipment or {}) do
                    local kind = b.kind
                    if b.id and not seen[b.id] and (kind == 'bridge' or kind == 'door' or kind == 'hatch') then
                        local levers = {}
                        for _, l in ipairs(b.levers or {}) do
                            levers[#levers + 1] = {id = l.id, x = l.x, y = l.y, z = l.z}
                        end
                        local up = try(function()
                            local live = df.building.find(b.id)
                            if live and g.piece_shut then return g.piece_shut(b, live) end
                        end)
                        if up == nil then up = b.closed == true end
                        seen[b.id] = true
                        out[#out + 1] = {id = b.id, entrance = e.id, what = 'gate', kind = kind, up = up,
                            x = b.x or b.x1, y = b.y or b.y1, z = b.z, x1 = b.x1, y1 = b.y1, x2 = b.x2, y2 = b.y2,
                            players = b.players_lever, levers = levers}
                    end
                end
            end
        end
        return out
    end)
end

function GAME.inner()
    return try(function()
        local gm = I()
        local d, why = gm.load()
        if not d then return nil, why end
        local out, first = {}, nil
        for _, w in ipairs(d.list) do
            if w.tested and not w.given_up then
                local p = gm.pieces(w)
                if p.br and p.br.built and w.tested then
                    local span, levers = p.span, {}
                    if w.lever and p.lv then
                        local l = w.lever
                        levers[1] = {id = p.lv.id, x = l.x, y = l.y, z = l.z}
                    end
                    local z = w.site.z
                    out[#out + 1] = {id = p.br.id, what = 'inner', kind = 'bridge', up = gm.GAME.up(p.br) == true,
                        players = false, x = span.x, y = span.y, z = z, x1 = span.x, y1 = span.y,
                        x2 = span.x + span.w - 1, y2 = span.y + span.h - 1, tiles = span.tiles, levers = levers}
                    first = first or {d = d, w = w, span = span}
                end
            end
        end
        return out, first
    end)
end

function GAME.flood(starts, blocked)
    return try(function() return I().GAME.flood(starts, blocked) end)
end

local function tile_text(p) return p.x .. ',' .. p.y .. ',' .. p.z end

-- A cold sides() reads both rows. The survey can read its home row alone.
function GAME.home(first)
    return try(function()
        local gm, w, span = I(), first.w, first.span
        local site = w.site
        local row = site.home == 'far' and span.far or span.near
        local blocked = gm.set_tiles(first.d, w)
        local memo = gm.MEM and gm.MEM[w.id]
        local cached = memo and memo.sides
        local now = gm.GAME.tick()
        if cached and recent(now, cached.at, DAY - 1) then
            local marks = {tile_text(site), site.dx, site.dy, site.half, tostring(site.even), site.home or 'near'}
            for _, p in ipairs(blocked) do marks[#marks + 1] = tile_text(p) end
            if memo.sides_key == table.concat(marks, '|') then
                local sides = gm.sides(first.d, w)
                if sides and sides.home then return {row = row, blocked = blocked, has = sides.home.has} end
            end
        end
        return {row = row, blocked = blocked}
    end)
end

local function count_buildings(side, kind)
    return try(function()
        local n = 0
        for _, b in ipairs(df.global.world.buildings.other[kind]) do
            if side.has((b.x1 + b.x2) // 2, (b.y1 + b.y2) // 2, b.z) and built(b) then n = n + 1 end
        end
        return n
    end) or 0
end

local function count_seats(side)
    return try(function()
        local other = df.global.world.buildings.other
        local chairs, n = {}, 0
        local sides = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}
        local function at(b, dx, dy)
            return tile_text({x = b.x1 + dx, y = b.y1 + dy, z = b.z})
        end
        for _, b in ipairs(other.CHAIR) do
            if side.has(b.x1, b.y1, b.z) and built(b) then chairs[at(b, 0, 0)] = {} end
        end

        -- A table already seated may have another chair free.
        local function seat(t, seen)
            for _, d in ipairs(sides) do
                local c = chairs[at(t, d[1], d[2])]
                if c and not seen[c] then
                    seen[c] = true
                    if not c.at or seat(c.at, seen) then
                        c.at = t
                        return true
                    end
                end
            end
            return false
        end
        for _, b in ipairs(other.TABLE) do
            if side.has(b.x1, b.y1, b.z) and built(b) and seat(b, {}) then n = n + 1 end
        end
        return n
    end) or 0
end

local function count_zones(side, kind)
    return try(function()
        local n, sites = 0, {}
        for _, zone in ipairs(df.global.world.buildings.other.ANY_ZONE) do
            if zone.site_id >= 0 and zone.location_id >= 0 and side.has((zone.x1 + zone.x2) // 2, (zone.y1 + zone.y2) // 2, zone.z) then
                local by_id = sites[zone.site_id]
                if not by_id then
                    by_id = {}
                    local site = df.world_site.find(zone.site_id)
                    for _, loc in ipairs(site and site.buildings or {}) do by_id[loc.id] = loc end
                    sites[zone.site_id] = by_id
                end
                local loc = by_id[zone.location_id]
                local name = loc and df.abstract_building_type[loc:getType()]
                if type(name) == 'string' and name:upper() == kind then n = n + 1 end
            end
        end
        return n
    end) or 0
end

function GAME.count(side)
    local base = try(function() return I().GAME.count(side, true) end)
    if not base then return nil end
    return {beds = base.beds, food = base.food, drink = base.drink,
        seats = count_seats(side), field = count_buildings(side, 'FARM_PLOT'),
        wells = base.wells or 0, prayer = count_zones(side, 'TEMPLE'),
        hospital = count_zones(side, 'HOSPITAL')}
end

function GAME.folk()
    return try(function()
        local out = {}
        for _, u in ipairs(U().citizens(false)) do
            local at = try(function()
                local p = u.pos
                return {x = p.x, y = p.y, z = p.z}
            end) or {}
            at.id = try(function() return u.id end)
            at.name = try(function() return dfhack.units.getReadableName(u) end)
            at.stays = try(function() return D().who_stays(u, nil) end)
            at.thirst = try(function() return u.counters2.thirst_timer end)
            at.hunger = try(function() return u.counters2.hunger_timer end)
            out[#out + 1] = at
        end
        return out
    end)
end

function GAME.starts()
    return try(function()
        local g = G()
        g.cache, g.edge_cache = {}, {}
        local starts = try(function()
            if g.fort_starts and g.citizen_starts then return g.fort_starts(g.citizen_starts()) end
        end)
        starts = starts or GAME.folk()
        if not starts then return nil end
        local out, seen = {}, {}
        for _, v in ipairs(starts) do
            local p = point(v)
            if p and try(function() return g.interior(g.T(p.x, p.y, p.z)) end) == true then
                local k = g.key(p.x, p.y, p.z)
                if not seen[k] then out[#out + 1], seen[k] = p, true end
            end
        end
        return out
    end)
end

function GAME.water_safe()
    -- (package 7's checks of each water work: one standing work that fails is water that could flood the core)
    return try(function()
        local r, safe = reqscript('ai-water-safe-works').report(), nil
        if not r.on then return nil end
        for _, w in pairs(r.works or {}) do
            if w.standing and (w.ok == false or w.broken) then return false end
            if w.standing and w.ok == true then safe = true end
        end
        return safe
    end)
end

function GAME.steps(starts, most, blocked, targets)
    return try(function()
        local g, steps, queue, stop = G(), {}, {}, {}
        local remaining = targets and 0 or nil
        if targets then for _ in pairs(targets) do remaining = remaining + 1 end end
        g.cache, g.edge_cache = {}, {}
        most = math.min(MOST, whole(most) or MOST)
        for _, p in ipairs(blocked or {}) do stop[g.key(p.x, p.y, p.z)] = true end
        local function add(x, y, z, n, start)
            if #queue >= WALK_MAX then return end
            local k = g.key(x, y, z)
            if steps[k] or (n > 0 and stop[k]) then return end
            local t = g.T(x, y, z)
            if not t or n > 0 and not t.walk or t.hidden then return end      -- (a raised bridge's own tiles)
            steps[k] = {n = n, start = start}
            if targets and targets[k] then remaining = remaining - 1 end
            queue[#queue + 1] = {x = x, y = y, z = z, t = t, n = n, start = start}
        end
        for i, p in ipairs(starts) do add(p.x, p.y, p.z, 0, i) end
        local i = 1
        while i <= #queue and #queue < WALK_MAX and (not remaining or remaining > 0) do
            local p = queue[i]
            if p.n >= most then break end
            g.moves(p.x, p.y, p.z, p.t, function(x, y, z) add(x, y, z, p.n + 1, p.start) end)
            i = i + 1
        end
        return steps
    end)
end

function GAME.near(side)
    return try(function()
        for _, b in ipairs(df.global.world.buildings.other.BED) do
            if side.has(b.x1, b.y1, b.z) and built(b) then return {x = b.x1, y = b.y1, z = b.z} end
        end
    end)
end

function GAME.court() return tab(try(function() return B().court_ground() end)) end

function GAME.free(x, y, z, court)
    return try(function()
        local game = D().GAME
        local t = game.read(x, y, z)
        if not t or t.shape ~= 'FLOOR' or t.building or t.occupied or t.designated or t.smoothing or t.liquid or t.magma then
            return false
        end
        if game.forbid(x, y, z) then return false end
        for _, b in ipairs(court or GAME.court()) do
            if z == b.z and x >= b.x1 and x <= b.x2 and y >= b.y1 and y <= b.y2 then return false end
        end
        return true
    end) == true
end

function GAME.place(p)
    return try(function()
        local game = D().GAME
        local ok, why = game.build({mode = 'place', text = ('f(%dx%d)'):format(p.w, p.h),
            x = p.x, y = p.y, z = p.z, w = p.w, h = p.h, name = p.name, kind = 'Stockpile', n = p.n}, false)
        if not ok then return false, why end
        game.placed(p)
        return true
    end)
end

function GAME.pile(name)
    return try(function()
        for _, b in ipairs(df.global.world.buildings.other.STOCKPILE) do
            if b.name == name then return b end
        end
    end)
end

function GAME.stock(b, kind) return try(function() return D().GAME.stock(b, kind) end) end
function GAME.fill(rec, rows) return try(function() return reqscript('ai-defence-audit').fill(rec, rows, false) end) end
-- (switched off: the piles stay, what feeds them ends)
function GAME.shut()
    for _, spec in ipairs({{'drink', 'DRINK'}, {'meals', 'FOOD'}}) do
        local b = GAME.pile('AI refuge core ' .. spec[1])
        if b then reqscript('ai-defence-audit').FILL.shut(b, spec[2]) end
    end
end
function GAME.alarm()
    return try(function() return df.global.plotinfo.alerts.civ_alert_idx ~= 0 end)
end

function GAME.lever_at(at, target)
    return try(function()
        local game = D().GAME
        local p = game.look({kind = 'Trap', trap = 'Lever', mode = 'build', x = at.x, y = at.y, z = at.z})
        if not p then return nil end
        return {id = p.id, built = p.built,
            linked = try(function() return game.linked(p.id, target) end),
            linking = try(function() return game.linking(p.id) end)}
    end)
end

function GAME.link(lever, target, dry)
    return try(function() return G().link_lever(lever, target, dry) end)
end

function GAME.place_lever(entrance, dry, starts)
    return try(function() return G().place_gate_lever(entrance, dry, starts) end)
end

local function plain(v, seen)
    local kind = type(v)
    if kind == 'boolean' or kind == 'string' then return v end
    if kind == 'number' and v > -math.huge and v < math.huge then return v end
    if kind ~= 'table' then return nil end
    seen = seen or {}
    if seen[v] then return nil end
    seen[v] = true
    local out = {}
    for k, value in pairs(v) do
        if type(k) == 'string' or (type(k) == 'number' and math.tointeger(k)) then out[k] = plain(value, seen) end
    end
    seen[v] = nil
    return out
end

local function clean_store(raw)
    local store, fill, want = {fill = {}}, tab(raw.fill), tab(raw.want)
    store.fill.why = text(fill.why)
    store.want = {drink = whole(want.drink), meals = whole(want.meals)}
    for _, spec in ipairs(PILES) do
        local n = 'core ' .. spec.n
        local r = fill[n]
        if type(r) == 'table' then
            store.fill[n] = {ordered = whole(r.ordered) or 0, had = whole(r.had),
                hands = r.hands == true or nil, gave = whole(r.gave), linked = whole(r.linked),
                vain = whole(r.vain), feeds = whole(r.feeds)}
        end
    end
    return store
end

local function load()
    local raw = try(GAME.load)
    if raw == nil then return nil, 'the record can\'t be read' end
    raw = tab(raw)
    if (tonumber(raw.v) or 0) > 1 then return nil, 'a newer record' end
    local switches, look, no = tab(raw.switches), tab(raw.look), tab(raw.no)
    local d = {v = 1, switches = {on = switches.on == true, alarm = switches.alarm == true},
        store = clean_store(tab(raw.store)), levers = {}}
    if whole(look.tick) and type(look.core) == 'table' then
        d.look = {tick = look.tick, core = plain(look.core), alarm = type(look.alarm) == 'table' and plain(look.alarm) or nil}
    end
    if text(no.why) and whole(no.tick) then d.no = {why = no.why, tick = no.tick} end
    for k, r in pairs(tab(raw.levers)) do
        local id = type(k) == 'string' and whole(tonumber(k))
        local at = point(r)
        if id and tostring(id) == k and at and whole(r.tick) then
            at.tick, at.linked = r.tick, r.linked == true
            at.made = math.max(1, whole(r.made) or 1)
            d.levers[k] = at
        end
    end
    return d
end

local function save(d)
    return try(function() return GAME.save(d) ~= false end) == true
end

function set_switches(t, dry)
    local d, why = load()
    if not d then return rejected(why) end
    if type(t) ~= 'table' then return rejected('switches must be a table') end
    local changed = {}
    for _, name in ipairs({'on', 'alarm'}) do
        if type(t[name]) == 'boolean' and t[name] ~= d.switches[name] then
            d.switches[name] = t[name]
            changed[#changed + 1] = name
        end
    end
    if not dry and #changed > 0 then
        if not save(d) then return rejected('the switches could not be saved') end
        if not d.switches.on and not d.switches.alarm then S = nil end
        if not d.switches.on then try(GAME.shut) end
    end
    return {ok = true, changed = changed, dry_run = dry and true or nil}
end

local function signature(gates, inner)
    local ids = {}
    for _, g in ipairs(gates) do ids[#ids + 1] = 'gate:' .. g.id end
    for _, b in ipairs(inner) do ids[#ids + 1] = 'inner:' .. b.id end
    table.sort(ids)
    return table.concat(ids, '|')
end

local function tiles_of(b)
    if b.tiles then return b.tiles end
    local out = {}
    for y = b.y1 or b.y, b.y2 or b.y do
        for x = b.x1 or b.x, b.x2 or b.x do out[#out + 1] = {x = x, y = y, z = b.z} end
    end
    return out
end

local function add_tiles(out, bridges)
    for _, b in ipairs(bridges) do
        for _, p in ipairs(tiles_of(b)) do out[#out + 1] = p end
    end
end

local function level_counts(side, unkey)
    local out = {}
    for k, yes in pairs(side.seen) do
        if yes then
            local _, _, z = unkey(k)
            out[z] = (out[z] or 0) + 1
        end
    end
    return out
end

local function level_list(r, counts)
    local levels, seen = {}, {}
    for _, v in ipairs(tab(r.levels or r)) do
        local z = whole(type(v) == 'table' and v.z or v)
        if z and counts[z] and not seen[z] then levels[#levels + 1], seen[z] = z, true end
    end
    if #levels == 0 then
        for z in pairs(counts) do levels[#levels + 1] = z end
    end
    table.sort(levels)
    return levels
end

local function count_core(s, gates, inner)
    return try(function()
        local f, folk = GAME.count(s.core), GAME.folk()
        if not f or not folk then return nil end
        f.folk, f.water_safe = #folk, GAME.water_safe(s.core)
        local plan, unkey = P(), G().unkey
        local verdict = plain(plan.judge(f))
        if type(verdict) ~= 'table' then return nil end
        local core, all = level_counts(s.core, unkey), level_counts(s.all, unkey)
        local levels = level_list(plan.levels(core, all), core)
        local offset, elevs = try(function() return B().OFFSET end), {}
        if type(offset) ~= 'number' then return nil, 'the elevation offset can\'t be read' end
        for _, z in ipairs(levels) do elevs[#elevs + 1] = z + offset end
        verdict.tiles, verdict.levels, verdict.elevs = s.core.n, levels, elevs
        verdict.inner, verdict.gates = #inner, #gates
        return verdict
    end)
end

local function lever_inside(side, p)
    if not point(p) then return false end
    for dy = -1, 1 do
        for dx = -1, 1 do
            if p.x + dx >= 0 and p.y + dy >= 0 and side.has(p.x + dx, p.y + dy, p.z) then return true end
        end
    end
    return false
end

local function alarm_report(s, gates, inner)
    return try(function()
        local f, starts, from = {folk = {}, bridges = {}}, {}, {}
        local function add(b)
            local row = {what = b.what, id = b.id, x = b.x, y = b.y, z = b.z,
                up = b.up == true, players = b.players == true, levers = {}}
            for _, l in ipairs(b.levers or {}) do
                row.levers[#row.levers + 1] = {id = l.id, inside = lever_inside(s.core, l)}
            end
            f.bridges[#f.bridges + 1] = row
            for _, p in ipairs(tiles_of(b)) do
                starts[#starts + 1], from[#from + 1] = p, b.what
            end
        end
        for _, b in ipairs(gates) do if b.kind == 'bridge' then add(b) end end
        for _, b in ipairs(inner) do add(b) end
        for _, o in pairs(s.core.openings or {}) do          -- (a way in no gate closes: one gets in there too)
            if o.x and o.kind ~= 'cavern' then starts[#starts + 1], from[#from + 1] = {x = o.x, y = o.y, z = o.z}, 'gate' end
        end
        local folk = GAME.folk()
        if not folk then return nil end
        local key, targets, outside = G().key, {}, {}
        for _, u in ipairs(folk) do
            local at = point(u)
            local inside = at ~= nil and s.core.has(u.x, u.y, u.z) == true
            local i = #f.folk + 1
            if at and not inside then
                local k = key(at.x, at.y, at.z)
                targets[k], outside[i] = true, k
            end
            f.folk[i] = {id = u.id, name = u.name, inside = inside, stays = not not u.stays}
        end
        if next(targets) then
            local steps = GAME.steps(starts, MOST, s.blocked, targets)
            if not steps then return nil end
            for i, k in pairs(outside) do
                local step = steps[k]
                if step then f.folk[i].steps, f.folk[i].last = step.n, from[step.start] end
            end
        end
        return plain(P().alarm(f))
    end)
end

local function finish(d, s, now)
    d.look = {tick = now, core = s.verdict, alarm = d.switches.alarm and s.alarm or nil}
    if not save(d) then return rejected('the look could not be saved') end
    CORE = {has = s.core.has, seen = s.core.seen, tick = now, near = s.near}
    S = nil
    return {ok = true, stage = 'done'}
end

function look(dry)
    local d, why = load()
    if not d then return rejected(why) end
    if not (d.switches.on or d.switches.alarm) then return rejected('switched off') end
    if dry then return {ok = true, dry_run = true} end
    local now, gates = whole(try(GAME.tick)), try(GAME.gates)
    if not now then return rejected('the game tick can\'t be read') end
    if not gates then S = nil; return rejected('the entrances are not mapped yet') end
    local inner, first = try(GAME.inner)
    if not inner then S = nil; return rejected(text(first) or 'the inner bridges can\'t be read') end
    local ids = signature(gates, inner)
    if S and (not recent(now, S.tick, FRESH) or S.ids ~= ids) then S = nil end

    if not S then
        local starts = try(GAME.starts)
        if not starts then return rejected('the fort starts can\'t be read') end
        local blocked = {}
        add_tiles(blocked, gates)
        local all = try(GAME.flood, starts, blocked)
        if not all then return rejected('the fort can\'t be walked') end
        add_tiles(blocked, inner)
        S = {tick = now, ids = ids, starts = starts, all = all, blocked = blocked, stage = 'core'}
        return searching('all')
    end

    local s = S
    if s.stage == 'core' then
        if #inner == 0 then
            s.core, s.core_starts = s.all, s.starts
        else
            local home = s.home
            if not home then
                home = first and try(GAME.home, first)
                if not home then return rejected('the home side can\'t be read') end
                if not home.has and #s.starts > 0 then
                    local side = try(GAME.flood, home.row, home.blocked)
                    if not side then return rejected('the home side can\'t be walked') end
                    home.has, s.home = side.has, home
                    return searching('core')
                end
                s.home = home
            end
            local starts, stop = {}, {}
            for _, p in ipairs(s.blocked) do stop[tile_text(p)] = true end
            for _, p in ipairs(s.starts) do
                if home.has and home.has(p.x, p.y, p.z) and not stop[tile_text(p)] then starts[#starts + 1] = p end
            end
            s.core_starts = #starts > 0 and starts or home.row
            s.core = try(GAME.flood, s.core_starts, s.blocked)
            if not s.core then return rejected('the core can\'t be walked') end
        end
        s.stage = 'count'
        return searching('core')
    end

    if s.stage == 'count' then
        s.verdict, why = count_core(s, gates, inner)
        if not s.verdict then return rejected(why or 'the core can\'t be counted') end
        s.near = try(GAME.near, s.core)
        if not s.near then
            for _, p in ipairs(s.core_starts) do
                if s.core.has(p.x, p.y, p.z) then s.near = p; break end
            end
        end
        if d.switches.alarm then
            s.stage = 'alarm'
            return searching('count')
        end
        s.stage = 'save'
    elseif s.stage == 'alarm' then
        if d.switches.alarm then
            s.alarm, why = alarm_report(s, gates, inner)
            if not s.alarm then return rejected(why or 'the alarm can\'t be judged') end
        end
        s.stage = 'save'
    end
    return finish(d, s, now)
end

local function fresh(d, now)
    return CORE and d.look and d.look.tick == CORE.tick and recent(now, CORE.tick, FRESH)
end

local function look_first()
    local r = rejected('look first')
    r.needs_look = true
    return r
end

local function store_spot(core, levels, spec, want)
    return try(function()
        local allowed, tiles, unkey = {}, {}, G().unkey
        for _, z in ipairs(tab(levels)) do allowed[z] = true end
        for k, yes in pairs(core.seen) do
            if yes then
                local x, y, z = unkey(k)
                if allowed[z] then tiles[#tiles + 1] = {x = x, y = y, z = z} end
            end
        end
        local w, h = 2, math.ceil(math.max(spec.low, math.min(spec.high, math.ceil(want / spec.each))) / 2)
        local court = {table.unpack(GAME.court())}
        local room = tab(try(function() return U().site_get('ai-overseer/dormuse', {}).now end))
        if whole(room.x1) and whole(room.y1) and whole(room.x2) and whole(room.y2) and whole(room.z) then
            court[#court + 1] = room
        end
        for _, other in ipairs(PILES) do                     -- (never over its own other pile)
            local b = try(GAME.pile, other.name)
            if b and b.x1 and b.x2 then court[#court + 1] = {x1 = b.x1, y1 = b.y1, x2 = b.x2, y2 = b.y2, z = b.z} end
        end
        local function free(x, y, z)
            if type(x) == 'table' then x, y, z = x.x, x.y, x.z end
            return allowed[z] and core.has(x, y, z) and GAME.free(x, y, z, court)
        end
        table.sort(tiles, function(a, b)
            if a.z ~= b.z then return a.z > b.z end
            if a.y ~= b.y then return a.y < b.y end
            return a.x < b.x
        end)
        local box = P().spots(tiles, free, w, h, core.near)
        local at = point(box)
        if not at then return nil end
        w, h = whole(box.w) or w, whole(box.h) or h          -- (it may lie turned)
        for y = at.y, at.y + h - 1 do
            for x = at.x, at.x + w - 1 do if not free(x, y, at.z) then return nil end end
        end
        at.w, at.h, at.n, at.name, at.kind = w, h, spec.n, spec.name, 'Stockpile'
        return at
    end)
end

function store(want, dry)
    local d, why = load()
    if not d then return rejected(why) end
    if not d.switches.on then return rejected('the core store is switched off') end
    want = {drink = whole(tab(want).drink), meals = whole(tab(want).meals)}
    if not want.drink or not want.meals then return rejected('give whole amounts of drink and meals') end
    local up = try(GAME.alarm)
    if up == true then return rejected('the alarm is up') end
    if up == nil then return rejected('the alarm can\'t be read') end
    local now = whole(try(GAME.tick))
    if not now then return rejected('the game tick can\'t be read') end
    local old = d.store.want
    local changed = old.drink ~= want.drink or old.meals ~= want.meals
    d.store.want = want
    local piles = {}
    for _, spec in ipairs(PILES) do
        local b, err = try(GAME.pile, spec.name)
        if err then return rejected(err) end
        if not b then
            if not fresh(d, now) then return look_first() end
            if d.no and recent(now, d.no.tick, RETRY - 1) then return rejected(d.no.why) end
            local p, fault = store_spot(CORE, d.look.core.levels, spec, want[spec.n])
            if fault then return rejected(fault) end
            if not p then
                why = 'no free floor in the core for its ' .. spec.n .. ' pile'
                if not dry then
                    d.no = {why = why, tick = now}
                    if not save(d) then return rejected('the store refusal could not be saved') end
                end
                return rejected(why)
            end
            if not dry then
                local ok, said = try(GAME.place, p)
                if not ok then return rejected(said or 'the game would not place the pile') end
                d.no = nil
                if not save(d) then return rejected('the pile was placed but the store record could not be saved') end
            end
            return {ok = true, dry_run = dry and true or nil, placed = spec.n, x = p.x, y = p.y, z = p.z}
        end
        piles[spec.n] = b
    end

    local rows = {}
    for _, spec in ipairs(PILES) do
        local b, n = piles[spec.n], want[spec.n]
        local have = try(GAME.stock, b, spec.kind)
        if type(have) ~= 'number' then return rejected('the ' .. spec.n .. ' pile can\'t be counted') end
        local rec = tab(d.store.fill['core ' .. spec.n])
        if have < n or rec.linked then rows[#rows + 1] = {n = 'core ' .. spec.n, kind = spec.kind, b = b, want = n} end
    end
    if #rows == 0 then
        if changed and not dry and not save(d) then return rejected('the store targets could not be saved') end
        local r = rejected('its piles hold what they should')
        r.nothing_to_do = true
        return r
    end
    if dry then return {ok = true, dry_run = true} end
    local f, err = try(GAME.fill, d.store, rows)
    if not f then return waiting(err or 'the loads could not be ordered') end
    if not save(d) then return rejected('the store record could not be saved') end
    if (f.made or 0) > 0 then return {ok = true, ordered = f.made} end
    return waiting(f.why or 'no load was ordered')
end

local function bad_gate(look, id)
    for _, b in ipairs(tab(look and look.alarm and look.alarm.bad)) do
        if type(b) == 'table' and b.what == 'gate' and b.id == id then return true end
    end
    return false
end

local function lever_failure(r, why)
    if r and r.waiting then return waiting(r.error or why) end
    return rejected(r and r.error or why)
end

function lever(id, dry)
    local d, why = load()
    if not d then return rejected(why) end
    if not d.switches.alarm then return rejected('the alarm test is switched off') end
    id = whole(id)
    if not id or not bad_gate(d.look, id) then return rejected('the last alarm found no fault for that gate bridge') end
    local now = whole(try(GAME.tick))
    if not now then return rejected('the game tick can\'t be read') end
    if not fresh(d, now) then return look_first() end
    local gate
    for _, b in ipairs(try(GAME.gates) or {}) do
        if b.id == id and b.kind == 'bridge' then gate = b; break end
    end
    if not gate then return rejected('no such gate bridge') end
    for _, l in ipairs(gate.levers or {}) do
        if lever_inside(CORE, l) then return rejected('an inside lever already works that bridge') end
    end

    local key = tostring(id)
    local old = d.levers[key]
    if old then
        local lv, err = try(GAME.lever_at, old, id)
        if err then return rejected(err) end
        if lv then
            if not CORE.has(old.x, old.y, old.z) then return rejected('the kept lever is outside the core') end
            if not lv.built then return waiting('its lever is being built') end
            if lv.linked then return rejected('its inside lever already works it') end
            if lv.linking or (old.linked and (lv.linked == nil or lv.linking == nil)) then
                return waiting('its lever is being linked')
            end
            local r, said = try(GAME.link, lv.id, id, dry == true)
            if not r or not r.ok then return lever_failure(r, said or 'its link could not be ordered') end
            if not dry then
                old.linked = true
                if not save(d) then return rejected('the link was ordered but the lever record could not be saved') end
            end
            return {ok = true, id = id, lever = lv.id, linked = true, dry_run = dry and true or nil}
        end
    end
    if (old and old.made >= 2) or #(gate.levers or {}) >= 2 then return rejected('two levers for that bridge already') end

    local starts, seen = {}, {}
    local folk = try(GAME.folk)
    if not folk then return rejected('the citizens can\'t be read') end
    for _, u in ipairs(folk) do
        local p = point(u)
        if p and CORE.has(p.x, p.y, p.z) then
            local k = tile_text(p)
            if not seen[k] then starts[#starts + 1], seen[k] = p, true end
            if #starts == 24 then break end
        end
    end
    if #starts == 0 then return rejected('no citizen stands inside the core') end
    local preview, err = try(GAME.place_lever, gate.entrance, true, starts)
    if not preview or not preview.ok then return lever_failure(preview, err or 'its lever could not be planned') end
    local at = point(preview.at)
    if not at or not CORE.has(at.x, at.y, at.z) then return rejected('its lever would stand outside the core') end
    if dry then return {ok = true, dry_run = true, id = id, at = at} end
    local r, said = try(GAME.place_lever, gate.entrance, false, starts)
    if not r or not r.ok then return lever_failure(r, said or 'its lever could not be placed') end
    at = point(r.at)
    if not at or not CORE.has(at.x, at.y, at.z) then return rejected('the game placed its lever outside the core') end
    d.levers[key] = {x = at.x, y = at.y, z = at.z, tick = now, linked = false, made = (old and old.made or 0) + 1}
    if not save(d) then return rejected('the lever was placed but its record could not be saved') end
    return {ok = true, id = id, at = at}
end

-- The AI's own second lever for a gate bridge, inside the last bridge: ai-gates' pick_levers takes it before one outside the core.
function prefers(l)
    local d = load()
    if not d or not d.switches.alarm then return false end
    for _, v in pairs(d.levers) do if v.linked and v.x == l.x and v.y == l.y and v.z == l.z then return true end end
    return false
end

function report()
    local d, why = load()
    if not d then return rejected(why) end
    local stores = {why = d.store.fill.why, no = d.no and d.no.why}
    for _, spec in ipairs(PILES) do
        local b = try(GAME.pile, spec.name)
        stores[spec.n] = {stands = b ~= nil, has = b and try(GAME.stock, b, spec.kind) or 0}
        if tab(d.store.fill['core ' .. spec.n]).linked then stores.linked = true end
    end
    stores.drink.want = d.store.want.drink
    local n = 0
    for _ in pairs(d.levers) do n = n + 1 end
    return {ok = true, now = whole(try(GAME.tick)), switches = d.switches, look = d.look, looking = S ~= nil, store = stores, levers = n}
end

function unload()
    S, CORE = nil, nil
    return {ok = true}
end
