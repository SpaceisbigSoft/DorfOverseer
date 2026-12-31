--@ module = true
PART_VERSION = '0.110.0'

local function front() return reqscript('ai-dry-front') end

FEATURE = {
    name = 'dry_front',
    actions = {dry_front = function(a) return front().step(a) end},
    dry_ok = {'dry_front'},
    sections = {dry_front = function() return front().report() end},
    on_load = function() front().GAME.watch() end,
    on_unload = function() front().unload() end,
}
