-- ai-builder-farmlast: (0.120, wave 3) find soil down a hall when the usual farm level finds none.
--
-- A part of ai-builder loaded by ai-builder.lua into its own environment.

if not PART_VERSIONS then qerror('ai-builder-farmlast is a part of ai-builder; run ai-builder') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-farmlast'] = '0.110.0'   -- bumped with BRIDGE_VERSION

FARM_LAST_STAIRS = 2
FARM_LAST_GOAL = 30
FARM_LAST_SECONDS = 1.2

local function copy_fields(source)
    local copy = {}
    for k, v in pairs(source) do copy[k] = v end
    return copy
end

local function holds(box, x, y)
    return x >= box.x1 and x <= box.x2 and y >= box.y1 and y <= box.y2
end

function fort_has_field(data)
    local ok, has_plots = pcall(function()
        return #df.global.world.buildings.other.FARM_PLOT > 0
    end)
    if ok and has_plots then return true end
    for _, project in ipairs(data.list or {}) do
        if project.kind == 'farms' and not project.cancelled_year and project.phase ~= 'cancelled' then
            return true
        end
    end
    return false
end

function farm_layout(got, stair)
    local F = reqscript('ai-farmfield')
    local L = layouts.make('farms', {plots = 1, plot_w = 5})
    L.dig, L.tiles, L.soil, L.build = {}, {}, {}, {}
    L.place, L.zone, L.furniture, L.halls, L.courts, L.rooms_at = {}, {}, {}, {}, {}, {}
    L.bounds = {x1 = 0, y1 = 0, x2 = 0, y2 = 0}
    L.engrave_all = false

    local bounds = L.bounds
    local function mark_dug(x, y)
        L.tiles[x] = L.tiles[x] or {}
        L.tiles[x][y] = true
        bounds.x1, bounds.x2 = math.min(bounds.x1, x), math.max(bounds.x2, x)
        bounds.y1, bounds.y2 = math.min(bounds.y1, y), math.max(bounds.y2, y)
    end

    for _, tile in ipairs(got.hall) do
        local x, y = tile.x - stair.x, tile.y - stair.y
        L.dig[#L.dig + 1] = {x = x, y = y, text = 'd'}
        mark_dug(x, y)
    end

    local fx, fy = got.x - stair.x, got.y - stair.y
    local w, h = got.w, got.h
    L.dig[#L.dig + 1] = {x = fx, y = fy, text = ('d(%dx%d)'):format(w, h)}
    for x = fx, fx + w - 1 do
        L.soil[x] = {}
        for y = fy, fy + h - 1 do
            mark_dug(x, y)
            L.soil[x][y] = true
        end
    end

    local pieces = F.plots(w, h)
    for _, piece in ipairs(pieces) do
        L.build[#L.build + 1] = {
            x = fx + piece.x, y = fy + piece.y,
            text = ('p(%dx%d)'):format(piece.w, piece.h),
        }
    end
    L.summary = {farm_plots = #pieces, farm_tiles = w * h}
    return L
end

local function search_level(F, stair, lv, want, boxes, till)
    local z = lv.z
    if lv.extend and not check_extension(stair.x, stair.y, stair.z_bottom, z, nil, foot_steps(stair)) then
        return nil
    end

    local on_level = {}
    for _, box in ipairs(boxes) do
        if box.z == z and not (box.stair_x == stair.x and box.stair_y == stair.y) then
            on_level[#on_level + 1] = box
        end
    end

    local steps = steps_here(stair.x, stair.y, z) or {}      -- (a wide stair's side steps are no floor of the hall's: one not dug yet cuts it off)
    local function rim(x, y)
        return natural_wall(info(x, y, z)) and not dig_forbidden(x, y, z)
    end
    local function dig(x, y)
        if has(steps, x - stair.x, y - stair.y) or not rim(x, y) then return false end
        for _, box in ipairs(on_level) do
            if holds(box, x, y) then return false end
        end
        local above = info(x, y, z + 1)
        return not above or not (above.aquifer or above.liquid)
    end
    local function soil(x, y)
        local tile = info(x, y, z)
        return tile ~= nil and tile.material == 'SOIL'
    end

    local got = F.search{
        sx = stair.x, sy = stair.y, want = want,
        dig = dig, rim = rim, soil = soil,
        late = function() return os.clock() >= till end,
    }
    if not got then return nil end

    local L = farm_layout(got, stair)
    local extra = {}
    local ok, _, area = check_site(L, extra, stair.x, stair.y, z, boxes, {x = 0, y = 0})
    if not ok then return nil end
    return {
        site = {
            z = z, extend = lv.extend, anchor = {x = stair.x, y = stair.y},
            extra = extra, area = area, stair = stair,
            corridor = got.len, new_corridor = got.len,
        },
        L = L, tiles = got.tiles, len = got.len,
    }
end

function farm_reach(params, c, boxes, till)
    CACHE = nil
    local F = reqscript('ai-farmfield')
    local copies = {}
    for _, box in ipairs(boxes) do
        local copy = copy_fields(box)
        if not copy.by_tile and not copy.shaft_kept then      -- (as the box form keeps: a tile's rim clear of it too)
            copy.x1, copy.y1, copy.x2, copy.y2 = copy.x1 - 1, copy.y1 - 1, copy.x2 + 1, copy.y2 + 1
        end
        copy.by_tile = true
        copies[#copies + 1] = copy
    end

    local want = (params.plots or 2) * 15
    local goal = math.min(FARM_LAST_GOAL, want)
    local best
    for i = 1, math.min(FARM_LAST_STAIRS, #c.stairs) do
        if os.clock() >= till then return best end
        local stair = c.stairs[i]
        for _, lv in ipairs(stair_levels(stair, nil, false)) do
            if os.clock() >= till then return best end
            if not c.ceil_z or lv.z <= c.ceil_z then
                CACHE = {}
                local ok, candidate = pcall(search_level, F, stair, lv, want, copies, till)
                CACHE = nil
                if not ok then error(candidate, 0) end
                if candidate then
                    if candidate.tiles >= goal then return candidate end
                    if not best or candidate.tiles > best.tiles
                        or (candidate.tiles == best.tiles and candidate.len < best.len)
                    then
                        best = candidate
                    end
                end
            end
        end
    end
    return best
end

local function touches(box, tiles, anchor)
    for x, col in pairs(tiles) do
        for y in pairs(col) do
            if holds(box, anchor.x + x, anchor.y + y) then return true end
        end
    end
    return false
end

function farm_last_site(params, c)
    CACHE = nil
    local goal = math.min(FARM_LAST_GOAL, (params.plots or 2) * 15)
    local got = farm_reach(params, c, c.reserved, os.clock() + FARM_LAST_SECONDS)
    local site, L

    if (not got or got.tiles < goal) and not fort_has_field(c.data) then
        local function retry(open)
            L = layouts.make('farms', {
                plots = params.plots, plot_w = params.plot_w or 5, style = params.style,
            })
            local search_seconds = SEARCH_SECONDS
            SEARCH_SECONDS = GIVE_CLASSIC_SECONDS
            local ok, found = pcall(choose_site, L, c.stairs, open, c.plan, c.ceil_z)
            SEARCH_SECONDS = search_seconds
            CACHE = nil

            if ok and found then
                site = found
            else
                local b = farm_reach(params, c, open, os.clock() + FARM_LAST_SECONDS)
                if b and (not got or b.tiles > got.tiles) then got = b end
            end
        end

        local kept = c.reserved
        for _, claim in ipairs({'shaft_kept', 'wagon'}) do
            local open = {}
            for _, box in ipairs(kept) do
                if not box[claim] then open[#open + 1] = box end
            end
            if #open < #kept then retry(open) end
            if site or got then break end
            kept = open
        end
    end

    local words = {}
    if not site then
        if not got then return nil end
        site, L = got.site, got.L
        words[#words + 1] = ('the usual field, for one of %d tiles down a hall of %d'):format(got.tiles, got.len)
    end

    local gave = {shafts = {}, plans = {}}
    for _, box in ipairs(c.reserved) do
        if (box.shaft_kept or box.wagon) and box.z == site.z
            and (touches(box, L.tiles, site.anchor) or (site.extra and touches(box, site.extra, site.anchor)))
        then
            if box.shaft_kept then gave.shafts[box.shaft_kept] = true end
            if box.wagon then gave.wagon = true end
        end
    end
    if next(gave.shafts) then words[#words + 1] = 'second stair' end
    if gave.wagon then words[#words + 1] = 'the wagons\' way' end
    gave.words = #words > 0 and ('gave way: ' .. table.concat(words, ', ')) or ''

    local taken = copy_fields(params)
    taken.plots = L.summary.farm_plots
    GAVE = gave
    return site, L, taken
end
