-- ai-scenario-beyond (0.116): is a citizen who stands off the map of the fort's inside really past its gates, below the ground? (the bench's own reading)
--
-- `beast_cavern` failed twice (the seventh game, 26 Dec: "1 civilian(s) still beyond with it", "2 civilian(s) ..."), though
-- the way into the cavern was shut from the staging on, nobody had been beyond on day 2.5, and nobody was hurt. "Not
-- outside, and not on the gates' map of the inside" is also true of
--   surface  who stands under a tree's crown or a roof in the open: DF marks that ground not outside
--   dug      who stands in a tunnel dug since the gates' last look (up to a week old), on the fort's own walk area
-- Neither is with a beast below. What counts:
--   cavern   on a cavern's own ground, whatever its walk area
--   cut_off  below the ground on another walk area than the fort's
--   unread   below, and the walk area or the fort's own can't be told: counted, never taken for safe
--@ module = true

COUNTS = {cavern = true, cut_off = true, unread = true}

-- the kind of this place; near_home(): does a tile beside it belong to the fort's own walk area?
function kind(des, group, home, near_home)
    if des.subterranean == false then return 'surface' end
    if des.feature_global then return 'cavern' end
    if not group or not home or home <= 0 then return 'unread' end
    if group == home then return 'dug' end
    -- (0.116, fourth round) in deep water or magma he stands on no ledge: a bank beside him may be out of his reach
    if group == 0 and (des.flow_size or 0) >= 4 then return 'unread' end
    if group == 0 then return near_home() and 'dug' or 'unread' end      -- (a tile being dug, a ledge: no walk area of its own)
    return 'cut_off'
end

-- pos, the fort's own walk area, TOOLS.group -> kind, or nil when the tile can't be read
function look(pos, home, group)
    local des = dfhack.maps.getTileFlags(pos.x, pos.y, pos.z)
    if not des then return nil end
    return kind(des, group(pos), home, function()
        for dx = -1, 1 do
            for dy = -1, 1 do
                if group({x = pos.x + dx, y = pos.y + dy, z = pos.z}) == home then return true end
            end
        end
        return false
    end)
end

-- (0.116) Is this tile, which DF marks neither outside nor underground, out in the open after all: under a tree, under a roof
-- past the gates? `outside` left such a one out, so "nobody is out with it" and "came in" were said of people under trees.
--   on the gates' map of the inside               no: a house or a yard within the walls
--   on another walk area than the fort's          yes
--   on the fort's own (or neither can be told)    yes while a surface gate stands open, or one can't be read: the open
--                                                 ground is the fort's walk area then. All shut: no, it is within them
-- No map of the inside yet: only another walk area says so.
function open_air(p, des, G, group, home, gates)
    if des.outside ~= false or des.subterranean ~= false then return des.outside == true end
    local GT = G and G.GATES
    local inside = type(GT) == 'table' and GT.scanned and GT.inside or nil
    if inside and inside[G.key(p.x, p.y, p.z)] then return false end
    local g, h = group(p), home()
    if g and g > 0 and h and h > 0 and g ~= h then return true end
    if not inside then return false end
    if not (g and g > 0 and h and h > 0) then return true end
    for _, e in ipairs(GT.entrances or {}) do if e.kind ~= 'cavern' and #(e.equipment or {}) == 0 then return true end end      -- (no gate on it at all)
    local rows = gates() or {}
    local gated = false                       -- (0.116e: a cavern's gate alone shuts nothing up here)
    for _, e in ipairs(rows) do
        if e.kind ~= 'cavern' then
            if e.shut ~= true then return true end
            gated = true
        end
    end
    return not gated
end

-- who it is, for the verdict and the log
function row(u, k)
    local function get(f) local ok, v = pcall(f) if ok then return v end end
    return {id = u.id, kind = k, x = u.pos.x, y = u.pos.y, z = u.pos.z,
            name = get(function() return dfhack.df2utf(dfhack.units.getReadableName(u)) end),
            job = get(function() return u.job.current_job and df.job_type[u.job.current_job.job_type] end)}
end
