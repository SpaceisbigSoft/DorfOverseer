--@ module = true
PART_VERSION = '0.110.0'

FEATURE = {name = 'shrine', sections = {shrines = function(ctx)
    return reqscript('ai-shrine').report(not ctx or ctx.prayer_access ~= false)
end}}
