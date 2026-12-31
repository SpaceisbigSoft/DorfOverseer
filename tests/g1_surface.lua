-- A small map for the real surface actions. Quickfort jobs finish only when asked.
local WAY = 'ai-overseer/wagon_way'
local function key(x, y, z) return (z * 4096 + y) * 4096 + x end
local function copy(t)
    if type(t) ~= 'table' then return t end
    local out = {}
    for k, v in pairs(t) do out[k] = copy(v) end
    return out
end

function surface_fixture(sources)
    local f = {site = {}, map = {}, jobs = {}, marks = 0, zones = {}, now = 0}
    local mods, doors = {}, {}
    local B = {PARTS = {}}
    local G = {GATES = {entrances = {}, inside = {}}}
    local function point(x, y, z) return {x = x, y = y, z = z} end
    local function read(k, default) return copy(f.site[k] or default or {}) end
    local function save(k, v) f.site[k] = copy(v); return true end
    local function req(name) return assert(mods[name], name) end
    local df = {global = {cur_year = 250}, building_type = {Door = 1}, civzone_type = {Pen = 1},
                building = {find = function() return f.barracks end}}
    local dfhack = {buildings = {
        findAtTile = function(p) return doors[key(p.x, p.y, p.z)] end,
        findCivzonesAt = function() return f.zones end,
    }}
    local function load_module(name, env)
        env.reqscript, env.df, env.dfhack, env.xyz2pos = req, df, dfhack, point
        assert(load(sources[name], name, 't', setmetatable(env, {__index = _G})))()
        return env
    end
    function f.reload()
        f.site = copy(f.site)
        mods['ai-wagon-way'] = load_module('ai-wagon-way', {})
        mods['ai-wagon-way'].GAME.depots = function() return f.depot and {f.depot} or {} end
        for _, name in ipairs({'ai-fire-deck', 'ai-walled-yards', 'ai-flush-roof'}) do
            mods[name] = load_module(name, {})
        end
    end
    function f.tile(x, y, z, shape, material, outside)
        f.map[key(x, y, z)] = {shape = shape, material = material, outside = outside == true}
    end
    function B.tile_info(x, y, z) return f.map[key(x, y, z)] end
    f.inspect = B.tile_info
    function B.map_size() return 64, 64 end
    function B.level_areas() return f.level_boxes or {} end
    function f.level_claim(x, y, z) f.level_boxes = {{x1=x, x2=x, y1=y, y2=y, z=z}} end
    function f.line_claim(x, y, z) f.line_bridges = {{x=x, y=y, z=z}} end
    function f.roof_claim(x, y, z)
        req('ai-flush-roof').ground_blocker = function()
            return function(a, b, c) if a == x and b == y and c == z then return 'the flush roof' end end
        end
    end
    function B.pasture_anchors() return {} end
    function B.now_tick() return f.now end
    B.site_get, B.site_put = read, save
    function B.walk_group(x, y, z)
        local t = B.tile_info(x, y, z)
        return t and (t.shape == 'FLOOR' or t.shape == 'RAMP') and 1 or 0
    end
    function B.grass_at(x, y, z) return B.tile_info(x, y, z).material == 'GRASS_LIGHT' end
    function B.tile_taken(x, y, z)
        local t = B.tile_info(x, y, z)
        return (t and t.building) or req('ai-wagon-way').claimed(x, y, z)
    end
    function B.job_tiles() return {} end
    function B.court_data() return f.court end
    function B.court_door_state() return 'built' end
    function B.qf_try(mode, cells, z, x, y, dry)
        if dry then return true end
        if f.refuse_live then return false end
        for _, c in ipairs(cells) do
            f.jobs[#f.jobs + 1] = {mode = mode, text = c.text, x = x + c.x, y = y + c.y, z = z}
            f.marks = f.marks + 1
        end
        return true
    end
    function f.finish_jobs()
        for _, j in ipairs(f.jobs) do
            local x, y, z, text = j.x, j.y, j.z, j.text
            local t = assert(B.tile_info(x, y, z))
            if text == 'Cu' then t.shape, t.material = 'STAIR_UP', 'CONSTRUCTION'
            elseif text == 'j' then t.shape = 'STAIR_DOWN'
            elseif text == 'd' and j.mode == 'dig' then t.shape = 'FLOOR'
            elseif text == 's' then t.smoothed = true
            elseif text == 'F' then t.shape = 'FORTIFICATION'
            elseif text == 'Cf' then t.shape, t.material = 'FLOOR', 'CONSTRUCTION'
            elseif text == 'Cw' then t.shape, t.material = 'WALL', 'CONSTRUCTION'
            elseif text == 'd' then
                local door = {id = f.marks, door_flags = {forbidden = false}}
                function door:getType() return 1 end
                function door:getBuildStage() return 1 end
                function door:getMaxBuildStage() return 1 end
                t.building = true
                doors[key(x, y, z)] = door
            else
                local name, w, h = text:match('^n{name="(.-)"}%((%d+)x(%d+)%)$')
                assert(name, text)
                f.zones[#f.zones + 1] = {name = name, type = 1, x1 = x, x2 = x+w-1, y1 = y, y2 = y+h-1}
            end
        end
        f.jobs = {}
    end
    local function gate(id, x, y, z)
        local e = {id = id, kind = 'surface', sealed = true, x = x, y = y, z = z,
                   inside_list = {key(x, y, z)}, outs = {[key(x+1, y, z)] = true}}
        G.GATES.entrances[#G.GATES.entrances + 1] = e
        f.tile(x, y, z, 'FLOOR', 'STONE')
        f.tile(x+1, y, z, 'FLOOR', 'STONE', true)
    end
    function G.entrance(id)
        for _, e in ipairs(G.GATES.entrances) do if e.id == id then return e end end
    end
    function G.lid_hatch() end
    function G.deep_road_keys() return {} end
    mods['ai-util'] = {site_get = read, site_put = save, dig_forbidden = function() end}
    mods['ai-gates'] = G
    mods['ai-defence-works'] = {
        boxes = function() return {} end,
        line_bridges = function() return f.line_bridges or {} end,
        report = function()
            f.defence_reads = (f.defence_reads or 0) + 1
            local works = {}
            for _, b in ipairs(f.line_bridges or {}) do table.insert(works, {kind = 'line', bridge = b}) end
            return {works = works}
        end,
    }
    mods['ai-military'] = {barracks_report = function() return {{id = 1}} end}
    mods['ai-builder'] = load_module('ai-builder-deepdepot', setmetatable(B, {__index = _G}))
    function B.wagon_building() end
    f.reload()

    function f.lane()
        f.depot = point(30, 26, 10)
        for y = 0, 27 do for x = 29, 31 do f.tile(x, y, 10, 'FLOOR', 'STONE') end end
    end
    function f.deck_site()
        gate(1, 32, 12, 10)
        f.barracks = {centerx = 29, centery = 12, z = 10}
        for x = 29, 31 do
            f.tile(x, 12, 10, 'FLOOR', 'STONE')
            G.GATES.inside[key(x, 12, 10)] = true
        end
        for x = 29, 32 do for y = 11, 13 do f.tile(x, y, 11, 'WALL', 'STONE') end end
        for x = 30, 32 do f.tile(x, 12, 12, 'FLOOR', 'STONE', true) end
        f.tile(33, 12, 11, 'EMPTY', 'AIR', true)
    end
    function f.yard_site(y, z)
        local c = {x = 20, y = y, z = z, r = 4, secured = true, door = {x = 24, y = y}}
        f.court = c
        for xx = 25, 35 do for yy = y-5, y+5 do f.tile(xx, yy, z, 'FLOOR', 'GRASS_LIGHT', true) end end
    end
    function f.roof_site(x, y, z, sx, sy)
        gate(2, x, y+2, z-1)
        f.tile(x, y, z, 'EMPTY', 'AIR', true)
        f.tile(x, y, z-1, 'STAIR_DOWN', 'STONE')
        f.tile(sx, sy, z, 'FLOOR', 'STONE', true)
        f.tile(sx, sy, z-1, 'WALL', 'STONE')
        G.GATES.inside[key(x, y, z-1)] = true
    end
    function f.ramp_roof_site()
        f.roof_site(31, 12, 11, 32, 12)
        f.tile(31, 12, 10, 'RAMP_TOP', 'STONE')
        f.tile(31, 12, 9, 'RAMP', 'STONE')
        G.GATES.inside[key(31, 12, 9)] = true
    end
    function f.deck(dry) return req('ai-fire-deck').step({entrance_id = 1, dry_run = dry}) end
    function f.deck_on(on) return req('ai-fire-deck').step({enabled = on}) end
    function f.yard(dry) return req('ai-walled-yards').step({kind = 'pen', dry_run = dry}) end
    function f.roof(dry) return req('ai-flush-roof').step({entrance_id = 2, dry_run = dry}) end
    function f.wagon(dry) return req('ai-wagon-way').step({look = true}, dry) end
    function f.wagon_on(on) return req('ai-wagon-way').set_on(on, false) end
    function f.claimed(x, y, z) return req('ai-wagon-way').claimed(x, y, z) end
    function f.wagon_path() return read(WAY).path or {} end
    function f.seed_old_road()
        local path = {}
        for y = 26, 1, -1 do path[#path + 1] = point(30, y, 10) end
        save(WAY, {on = true, state = 'clear', path = path})
    end
    function f.report(name) return req(name).report() end
    function f.set_year(year) df.global.cur_year = year end
    function f.egress(id)
        local e = G.entrance(id)
        return e and e.sealed and e.outs[key(e.x+1, e.y, e.z)]
            and B.tile_info(e.x, e.y, e.z).shape == 'FLOOR' and B.tile_info(e.x+1, e.y, e.z).shape == 'FLOOR'
    end
    function f.pedestrian_lane()
        local seen, queue = {}, {}
        local function visit(x, y)
            local t, k = B.tile_info(x, y, 10), key(x, y, 10)
            if t and t.shape == 'FLOOR' and not t.building and not seen[k] then
                seen[k] = true
                queue[#queue + 1] = {x, y}
            end
        end
        visit(30, 26)
        local i = 1
        while i <= #queue do
            local x, y = queue[i][1], queue[i][2]
            if x == 30 and y == 0 then return true end
            visit(x+1, y)
            visit(x-1, y)
            visit(x, y+1)
            visit(x, y-1)
            i = i + 1
        end
        return false
    end
    return f
end
