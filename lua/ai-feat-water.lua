--@module = true
PART_VERSION = '0.110.0'
-- (0.110 2.1) The fort's water that stays: the sealed cistern beside a cavern lake (lua/ai-lake-cistern.lua).
-- The hatch by reach (lua/ai-shaft-reach.lua) goes with the well_shaft action and the wells' own rows.

-- (0.115) The buckets that fill a winter cistern go before other work, one job after the other. The first new fort
-- (25 Dec, `found`) dug two in good time: 0/7 after 98 warm days and after 83, for its one Fill pond job stood waiting
-- behind 159 fruits to pick, and its first winter was dry. Not in an alarm: the water lies outside.
PONDS_EVERY = 100
S = S or {}
GAME = GAME or {}
GAME.tick = function() return reqscript('ai-util').abs_tick() end
GAME.alarm = function() return df.global.plotinfo.alerts.civ_alert_idx ~= 0 end
-- the open winter cisterns: {x1, y1, x2, y2, z, depth}
GAME.ponds = function()
    local B, out = reqscript('ai-builder'), {}
    for _, b in ipairs(df.global.world.buildings.other.ANY_ZONE) do
        if b.type == df.civzone_type.Pond and b.name == B.FILLED_WELL_ZONE and b.zone_settings.pond.flag.keep_filled then
            local t = B.tile_info(b.centerx, b.centery, b.z - 1)
            table.insert(out, {x1 = b.x1, y1 = b.y1, x2 = b.x2, y2 = b.y2, z = b.z, depth = t and t.liquid and tonumber(t.depth) or 0})
        end
    end
    return out
end
GAME.jobs = function()
    local out, link = {}, df.global.world.jobs.list.next
    while link do
        local j = link.item
        if j and j.job_type == df.job_type.FillPond then table.insert(out, j) end
        link = link.next
    end
    return out
end
FULL = 6                           -- (ai-builder-wells-place FILL_FULL: the well goes over it then)

function ponds_first()
    local t = GAME.tick()
    if S.at and t >= S.at and t - S.at < PONDS_EVERY then return 0 end
    S.at = t
    if GAME.alarm() then return 0 end
    local low = {}
    for _, p in ipairs(GAME.ponds()) do if p.depth < FULL then table.insert(low, p) end end
    if #low == 0 then return 0 end
    local jobs = {}
    for _, j in ipairs(GAME.jobs()) do
        for _, p in ipairs(low) do
            if j.pos.x >= p.x1 - 1 and j.pos.x <= p.x2 + 1 and j.pos.y >= p.y1 - 1 and j.pos.y <= p.y2 + 1 and math.abs(j.pos.z - p.z) <= 1 then
                table.insert(jobs, j)
                break
            end
        end
    end
    if #jobs == 0 then return 0 end
    return reqscript('ai-feat-donow').want('ponds', jobs).first
end

-- Whatever the AI left open is watched from the map's load on, brain or no brain: the shafts' hatches that go by reach,
-- the reserve's gate. It also keeps every dig and site search off the reserve's rock.
local function watch()
    if reqscript('ai-shaft-reach').on() then reqscript('ai-builder').shaft_watch_start() end
    reqscript('ai-lake-cistern').ensure()
    pcall(ponds_first)
end

FEATURE = {
    name = 'water',
    actions = {
        lake_cistern = function(a)
            return reqscript('ai-lake-cistern').step({dry_run = a.dry_run == true, open_caverns = a.open_caverns == true, close = a.close == true, tanks = a.tanks, seal = a.seal == true, caverns = a.caverns})
        end,
    },
    dry_ok = {'lake_cistern'},
    sections = {lake_cistern = function() return reqscript('ai-lake-cistern').report() end},
    pulse = {'lake_cistern'},
    on_load = watch,
    ensure = watch,
    on_unload = function() pcall(function() reqscript('ai-util').dig_keep_off('lake_cistern', nil) end) end,
}
