--@module = true
PART_VERSION = '0.110.0'

local court = reqscript('ai-cottage-court')
FEATURE = {
    name = 'cottage_court',
    sections = {cottage_court = function()
        local B = reqscript('ai-builder')
        if B.projects_held() then return {error = 'the project book could not be read'} end
        return {court = court.row(B.projects_read_only()) or false}
    end},
    on_load = court.forget,
    on_unload = court.forget,
}
