--@ module = true
PART_VERSION = '0.110.0'

FEATURE = {
    name = 'cells',
    sections = {cells = function() return reqscript('ai-cells').report() end},
}
