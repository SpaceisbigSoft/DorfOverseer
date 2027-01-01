--@ module = true
PART_VERSION = '0.110.0'

local survey
local function report(ctx)
    local ward = reqscript('ai-wards').report()
    if not ward or ctx and ctx.ward_zone_reads == false then
        if survey then survey.reset(); survey = nil end
        return ward
    end
    local ok, service = pcall(function()
        survey = reqscript('ai-ward-service')
        return survey.report()
    end)
    ward.service = ok and service or {state = 'unread'}
    return ward
end

FEATURE = {name = 'wards', sections = {wards = report}}
