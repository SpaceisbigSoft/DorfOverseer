--@module = true
PART_VERSION = '0.110.0'
-- Expose measured workshop walks to the overseer.
FEATURE = {name = 'work_places', actions = {work_steps = function(a) return reqscript('ai-builder').work_steps(a, a.dry_run == true) end}, dry_ok = {'work_steps'}, sections = {work_places = function() return reqscript('ai-builder').work_places_report() end}}
