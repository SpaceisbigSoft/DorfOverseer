--@module = true
PART_VERSION = '0.110.0'
-- Exposes the hall link order and report.

local function forget()
    pcall(function() reqscript('ai-builder').hall_links_forget() end)
end

FEATURE = {
    name = 'links',
    actions = {
        hall_link = function(a)
            local answer = reqscript('ai-builder').hall_link({
                kinds = a.kinds, first = a.first, guard = a.guard, reason = a.reason,
                long = a.long, shoulders = a.shoulders, least = a.least,
            }, a.dry_run == true)
            if type(answer) ~= 'table' then
                return {ok = false, error = 'hall_link returned a non-table answer'}
            end
            return answer
        end,
    },
    dry_ok = {'hall_link'},
    sections = {
        links = function()
            return reqscript('ai-builder').hall_links_report() or {}
        end,
    },
    on_load = forget,
    on_unload = forget,
}
