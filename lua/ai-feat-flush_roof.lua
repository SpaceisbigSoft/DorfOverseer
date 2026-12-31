--@ module = true
PART_VERSION = '0.110.0'

FEATURE = {
    name = 'flush_roof',
    actions = {flush_roof = function(a) return reqscript('ai-flush-roof').step(a) end},
    dry_ok = {'flush_roof'},
    sections = {flush_roof = function() return reqscript('ai-flush-roof').report() end},
}
