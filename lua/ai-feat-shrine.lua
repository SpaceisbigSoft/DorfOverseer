--@ module = true
PART_VERSION = '0.110.0'

FEATURE = {name = 'shrine', sections = {shrines = function() return reqscript('ai-shrine').report() end}}
