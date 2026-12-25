--@module = true
PART_VERSION = '0.109.5'
-- (0.110 2.1) The fort's water that stays: the sealed cistern beside a cavern lake (lua/ai-lake-cistern.lua).
-- The hatch by reach (lua/ai-shaft-reach.lua) goes with the well_shaft action and the wells' own rows.

FEATURE = {
    name = 'water',
    actions = {
        lake_cistern = function(a)
            return reqscript('ai-lake-cistern').step({dry_run = a.dry_run == true, open_caverns = a.open_caverns == true})
        end,
    },
    dry_ok = {'lake_cistern'},
    sections = {lake_cistern = function() return reqscript('ai-lake-cistern').report() end},
    pulse = {'lake_cistern'},
}
