--@module = true
PART_VERSION = '0.110.0'
-- (0.110 2.1) The fort's water that stays: the sealed cistern beside a cavern lake (lua/ai-lake-cistern.lua).
-- The hatch by reach (lua/ai-shaft-reach.lua) goes with the well_shaft action and the wells' own rows.

-- Whatever the AI left open is watched from the map's load on, brain or no brain: the shafts' hatches that go by reach,
-- the reserve's gate. It also keeps every dig and site search off the reserve's rock.
local function watch()
    if reqscript('ai-shaft-reach').on() then reqscript('ai-builder').shaft_watch_start() end
    reqscript('ai-lake-cistern').ensure()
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
