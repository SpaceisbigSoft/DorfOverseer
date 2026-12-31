--@ module = true
PART_VERSION = '0.110.0'

FEATURE = {
    name = 'fire_deck',
    actions = {fire_deck = function(a) return reqscript('ai-fire-deck').step(a) end},
    dry_ok = {'fire_deck'},
    sections = {fire_deck = function() return reqscript('ai-fire-deck').report() end},
}
