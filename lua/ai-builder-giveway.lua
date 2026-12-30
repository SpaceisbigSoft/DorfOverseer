-- ai-builder-giveway: (0.120, mends) a level that found no place: what gives way, and in which order (the list: ai-giveway.lua).
--
-- A part of ai-builder, not a script of its own: ai-builder.lua loads it into its own environment.
-- goblins1, Deep mine, seed 3: water-bearing rock at 170, the homes' levels offered 172, 171 and four under it. 23 bedrooms at
-- once found no place on 172 within the time; every ask for a year and a half was the same 23 to 32 rooms, and 21 beds stayed
-- 21 for a hundred dwarves, with whole levels of rock free at 173 and 174.

if not PART_VERSIONS then qerror('ai-builder-giveway is a part of ai-builder; run ai-builder') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-giveway'] = '0.110.0'   -- bumped with BRIDGE_VERSION

GIVE_FLOOR_SECONDS = 0.8      -- a rung's share of the floors' search and of the classic one (the whole walk: ai-giveway SECONDS)
GIVE_CLASSIC_SECONDS = 0.6
GAVE = nil                    -- what the place just found cost: {words, shafts = {id}, plans = {id}}; done when the level stands (give_way_done)

local function without(list, rung)
    local out = {}
    for _, r in ipairs(list) do
        if not (r.shaft_kept and not rung.kept) and not (r.plan_of and not rung.steps) then table.insert(out, r) end
    end
    return out
end

-- the map tiles a level digs
local function dug_cells(L, site)
    local out = {}
    for _, set in ipairs({L.tiles, site.extra or {}}) do
        for x, col in pairs(set) do for y in pairs(col) do out[#out + 1] = {x = site.anchor.x + x, y = site.anchor.y + y} end end
    end
    return out
end

-- c = {stairs, reserved = the classic search's boxes, open = the floors', data, plan, ceil_z, floors_on}; site, L and the
-- params of what was found (its rooms, its style: the project and its record are written from them), or nil.
function give_way_site(params, c)
    if params.kind == 'farms' then      -- (wave 3) a field: smaller, down a hall to the soil (ai-builder-farmlast)
        if params.last == false then return nil end
        return farm_last_site(params, c)
    end
    local W = reqscript('ai-giveway')
    local own, main = {}, c.stairs[1]
    for z = main.z_bottom, main.z_top - 1 do own[#own + 1] = z + OFFSET end
    local ask = {}
    for k, v in pairs(params) do ask[k] = v end
    if not c.floors_on then ask.floor = nil end
    local list = W.rungs(ask, own, c.ceil_z and (c.ceil_z + OFFSET) or nil)
    local tick = now_tick()
    local floor_s, last_s, search_s = FLOOR_SECONDS, FLOOR_LAST_SECONDS, SEARCH_SECONDS
    local function try(rung)
        local p, site, L = rung.params, nil, nil
        if c.floors_on then
            local s, l = floor_site(p, c.stairs, without(c.open, rung), c.data, c.ceil_z)
            if s then site, L = s, l end
        end
        if not site and (not c.floors_on or rung.gave[#rung.gave] ~= 'size' and rung.gave[#rung.gave] ~= 'level') then
            L = layouts.make(p.kind, p)
            if not L then return nil end
            if p.kind == 'hospital' then L.stair_gap, L.main_stair = HOSPITAL_STAIR_GAP, main end
            site = choose_site(L, c.stairs, without(c.reserved, rung), c.plan, c.ceil_z)
            -- (centred on a stair three wide its hall has no way round the steps: wall the stair up and the level falls in two)
            if site and site.anchor.x == site.stair.x and site.anchor.y == site.stair.y and steps_here(site.anchor.x, site.anchor.y, site.z) then
                site = nil
            end
        end
        return site and {site = site, L = L, rung = rung}
    end
    FLOOR_SECONDS, FLOOR_LAST_SECONDS, SEARCH_SECONDS = GIVE_FLOOR_SECONDS, GIVE_FLOOR_SECONDS, GIVE_CLASSIC_SECONDS
    local ok, got, i = pcall(W.walk, list, try, os.clock, W.recall(params.kind, tick), c.seconds)
    FLOOR_SECONDS, FLOOR_LAST_SECONDS, SEARCH_SECONDS = floor_s, last_s, search_s
    if not ok then return nil end
    if not c.dry_run then W.remember(params.kind, not got and i or nil, tick) end
    if not got then return nil end
    -- only what the place really takes gives way
    local cells, words, gave = dug_cells(got.L, got.site), {}, {shafts = {}, plans = {}}
    for _, r in ipairs(W.touches(cells, c.open, got.site.z)) do
        if r.shaft_kept and not got.rung.kept then gave.shafts[r.shaft_kept] = true elseif r.plan_of and not got.rung.steps then gave.plans[r.plan_of] = true end
    end
    for _, w in ipairs(got.rung.gave) do
        if not (w == 'second stair' and not next(gave.shafts)) and not (w == 'side steps' and not next(gave.plans)) then words[#words + 1] = w end
    end
    gave.words = W.words(words)
    GAVE = gave
    got.rung.params.floor = params.floor
    return got.site, got.L, got.rung.params
end

-- The level stands: the answer says what gave way, the shafts' record too.
function give_way_done(r, dry_run)
    local gave = GAVE
    GAVE = nil
    if gave.words ~= '' then r.gave_way = gave.words end
    if dry_run then return end
    pcall(function()
        local S = shafts()
        local rec = S.load()
        local why = 'no other place for ' .. tostring(r.kind or 'a level')
        for id in pairs(gave.shafts) do S.give_way(rec, id, why) end
        for id in pairs(gave.plans) do S.plan_gives_way(rec, id, why) end
        if next(gave.shafts) or next(gave.plans) then S.save(rec) end
    end)
    if r.gave_way then pcall(stage_note, 'giveway', {need = r.gave_way}) end
end
