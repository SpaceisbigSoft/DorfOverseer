--@ module = true
PART_VERSION = '0.110.0'

FEATURE = {name = 'wards', sections = {wards = function() return reqscript('ai-wards').report() end}}
