--@module = true
PART_VERSION = '0.110.0'

MAX_SIDE = 32  -- a guess to bound each inspected room, pasture and yard

function pos(x, y, z) return xyz2pos(x, y, z) end
function unit_pos(u) return pos(u.pos.x, u.pos.y, u.pos.z) end
function key(x, y) return x .. ',' .. y end
function now() return df.global.cur_year * 403200 + df.global.cur_year_tick end
function built(b) return b and b:getBuildStage() == b:getMaxBuildStage() end
function contains(b, p)
    return b and p.z == b.z and dfhack.buildings.containsTile(b, p.x, p.y) == true
end

function box(b, max)
    if not b or b.x2 < b.x1 or b.y2 < b.y1 then return false end
    max = max or MAX_SIDE
    return b.x2 - b.x1 < max and b.y2 - b.y1 < max
end

function zones(group)
    return df.global.world.buildings.other[group]
end

function mask(b, max)
    if not box(b, max) then return nil end
    local out = {}
    for x = b.x1, b.x2 do for y = b.y1, b.y2 do
        if dfhack.buildings.containsTile(b, x, y) then out[#out + 1] = pos(x, y, b.z) end
    end end
    return out
end

function fingerprint(b)
    local cells = mask(b)
    if not cells or #cells == 0 then return nil end
    local rows = {tostring(b.z)}
    for _, p in ipairs(cells) do rows[#rows + 1] = key(p.x, p.y) end
    return table.concat(rows, ';'), #cells
end

function floor(p)
    local t = reqscript('ai-builder').tile_info(p.x, p.y, p.z)
    return t and t.shape == 'FLOOR' and not (t.hidden or t.liquid or t.warm or t.aquifer) and t
end

function thing(p) return dfhack.buildings.findAtTile(p) end
function count(set) local n = 0; for _ in pairs(set) do n = n + 1 end; return n end

function fixed(a)
    local b = df.building.find(a.zone)
    if b and fingerprint(b) == a.mask then return b end
end
