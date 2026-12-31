--@ module = true
PART_VERSION = '0.110.0'

FEATURE = {
    name = 'walled_yards',
    actions = {walled_yards = function(a) return reqscript('ai-walled-yards').step(a) end},
    dry_ok = {'walled_yards'},
    sections = {walled_yards = function() return reqscript('ai-walled-yards').report() end},
}
