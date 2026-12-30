--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-halls_forms: widen a hall shoulder or court ring and report the next piece due.

FEATURE = {
    name = 'halls_forms',
    actions = {widen_hall = function(a) return reqscript('ai-builder').widen_hall(a, a.dry_run == true) end},
    dry_ok = {'widen_hall'},
    sections = {halls_forms = function() return reqscript('ai-builder').halls_wide_row() end},
}
