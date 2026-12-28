--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-way_back (0.110, docs/overnight.md "Back to 0.109.3"): before an older version's files go back into a fort,
-- what this one holds in it and only this one would let go again.
--
--   action way_back {dry_run, keep_walls}   {ok, left, steps = {{what, n, left, state, said}}}
--       n: held when it looked; left: still held; state: nothing | would | done | waiting | failed
--
-- Each step is its own feature's undo, asked by its own name; nothing here changes the game itself. Walls and bridges
-- take a dwarf or some ticks: called again (brain/way_back.py does) until `left` is 0. The keeper is stopped first, or the
-- brain orders all of it anew. In the order below: people first, then what is shut.

local U = reqscript('ai-util')

local function site(key) local d = U.site_get(key, {}); return type(d) == 'table' and d or {} end
local function size(t) local n = 0 for _ in pairs(type(t) == 'table' and t or {}) do n = n + 1 end return n end
local function act(script, name) return reqscript(script).FEATURE.actions[name] end

-- the water works whose gate stands open while they fill: {{kind, shop}}
function filling(W)
    local out = {}
    for id, wk in pairs(W.load_state().works) do
        local p = type(wk) == 'table' and wk.stage == 'filling' and type(wk.plan) == 'table' and wk.plan or nil
        local g = p and p.gate and W.gate_state(W.building(p.gate.x, p.gate.y, p.gate.z, 'Floodgate'))
        if g and g ~= 'closed' then table.insert(out, {kind = wk.kind, shop = tostring(id):match('^magma:(.+)$')}) end
    end
    return out
end

-- {what, held() -> n, undo(dry) -> the answer, slow = true: more calls are to be expected}
STEPS = {
    {what = 'digging crew', slow = true, held = function()
        local r = site('ai-overseer/vault-miners')
        return (type(r.crew) == 'table' and #(r.ids or {}) or 0) + size(r.back)      -- (two of the old rule: 0.109.3's own)
    end, undo = function(dry) return act('ai-feat-dig_crew', 'dig_crew')({size = 0, dry_run = dry or nil}) end},
    {what = 'bench crew', held = function() return size(site('ai-overseer/bench-crew').members) end,
     undo = function(dry) return act('ai-feat-bench_crew', 'bench_crew')({dry_run = dry or nil}) end},
    {what = 'halls crew', held = function() return #((site('ai-overseer/show-halls').crew or {}).ids or {}) end,
     undo = function(dry) return act('ai-feat-showhalls', 'hall_crew')({want = 0, done = true, dry_run = dry or nil}) end},
    -- (0.117) what came after 0.110 and an older version never ends: soldiers off all work, each soldier's own order to a place, a
    -- squad of which a few train, one without its barracks, children off their chores
    {what = 'soldiers on free days', held = function() return size(site('ai-overseer/freetime').list) end,
     undo = function(dry) return act('ai-feat-freetime', 'free_days')({release = true, dry_run = dry or nil}) end},
    {what = 'soldiers called to a gate, one by one', held = function() return size(site('ai-overseer/muster-call')) + size(site('ai-overseer/muster-march')) + size(site('ai-overseer/gate-soldier')) end,
     undo = function(dry)
        if not dry then reqscript('ai-muster-call').set(false); reqscript('ai-muster-march').stop(true); pcall(function() reqscript('ai-gate-soldier').stop(true) end) end
        return {ok = true}
    end},
    {what = 'squads of which only some train', held = function() return size(site('ai-overseer/squad-share')) end,
     undo = function(dry) return reqscript('ai-soldiers').share_over(dry) end},
    {what = 'squads whose barracks is lent', held = function() return size(site('ai-overseer/bench-free')) end,
     undo = function(dry) if not dry then reqscript('ai-feat-bench_crew').rooms_back(true) end return {ok = true} end},
    {what = 'children let off chores', held = function() local d = site('ai-overseer/children'); return size(d.kids) + size(d.taken) end,
     undo = function(dry) return reqscript('ai-children').chores({release = true, dry_run = dry or nil}) end},
    {what = 'dwarf called to a building', held = function() return site('ai-overseer/lone-builder').now and 1 or 0 end,
     undo = function(dry) return act('ai-feat-lone_builder', 'lone_builder')({stop = true, dry_run = dry or nil}) end},
    {what = 'work leash', held = function()
        local l = site('ai-overseer/arrivals').leash
        return type(l) == 'table' and l.on == true and 1 or 0
    end, undo = function(dry) return act('ai-feat-arrivals', 'arrivals_leash')({on = false, dry_run = dry or nil}) end},
    {what = 'goods put by for moods', held = function() return size(reqscript('ai-mood-keep').ids()) end,
     undo = function(dry) return reqscript('ai-mood-keep').keep({release = true, dry_run = dry or nil}) end},
    {what = 'zones asleep under an opening', held = function() return size(site('ai-overseer/opening-care')) end,
     undo = function(dry)
        if not dry then reqscript('ai-feat-showpieces').care_over(true) end
        return {ok = true}
    end},
    {what = 'shop shut for its renewal', held = function()
        local w = reqscript('ai-feat-renewal').load_state().now
        return type(w) == 'table' and (w.push or w.blocked == false) and 1 or 0
    end, undo = function(dry) return act('ai-feat-showpieces', 'renewal_calm')({dry_run = dry or nil}) end},
    {what = 'walls at the seal\'s doors', walls = true, slow = true, always = function() return not reqscript('ai-feat-seal').off() end,
     held = function() return size(reqscript('ai-feat-seal').load_state().walls) end,
     undo = function(dry) return act('ai-feat-seal', 'seal_keep')({on = false, dry_run = dry or nil}) end},
    {what = 'water reserve\'s gate open', slow = true, held = function()
        local L = reqscript('ai-lake-cistern')
        local p = L.load_state().plan
        if type(p) ~= 'table' then return 0 end
        local g = L.bld(p.gate.x, p.gate.y, p.zr)
        return g and g.type == 'Floodgate' and g.built and not (g.closed and not g.opening) and 1 or 0
    end, undo = function(dry) return act('ai-feat-water', 'lake_cistern')({close = true, dry_run = dry}) end},
    {what = 'water reserve\'s stair open', slow = true, held = function()      -- (0.112) only this version closes it again
        return reqscript('ai-lake-cistern-seal').ends(reqscript('ai-lake-cistern').load_state()) and 1 or 0
    end, undo = function(dry) return act('ai-feat-water', 'lake_cistern')({close = true, dry_run = dry}) end},
    {what = 'a water work filling, its gate open', slow = true, held = function()       -- (0.112) and only this one watches it
        local W, n = reqscript('ai-waterworks'), 0
        for _, k in ipairs(filling(W)) do n = n + 1 end
        return n
    end, undo = function(dry)
        local W, last = reqscript('ai-waterworks'), {ok = true}
        for _, k in ipairs(filling(W)) do last = W.step(k.kind, {shop = k.shop, shut = true, why = 'the way back', dry_run = dry or nil}) end
        return last
    end},
    {what = 'bucket tanks left empty for the reserve', held = function() return reqscript('ai-lake-cistern').load_state().tanks_off and 1 or 0 end,
     undo = function(dry) return act('ai-feat-water', 'lake_cistern')({tanks = 'on', dry_run = dry}) end},
    {what = 'refuge or second line raised', slow = true, always = function()
        local s = reqscript('ai-defence-audit').all()
        return s.refuge or s.line
    end, held = function()
        local n = 0
        for _, r in ipairs(reqscript('ai-defence-works').report().works) do if r.up then n = n + 1 end end
        return n
    end, undo = function(dry)
        return act('ai-feat-defence', 'defence_switch')({switches = {refuge = false, line = false}, dry_run = dry or nil})
    end},
    {what = 'archers\' gallery hatch open', slow = true, held = function() return site('ai-overseer/choke').hatch and 1 or 0 end,
     undo = function(dry) return act('ai-feat-caverns', 'cavern_choke')({step = 'shut', why = 'the way back', dry_run = dry or nil}) end},
}

function way_back(a)
    local dry = a.dry_run == true
    local out = {ok = true, dry_run = dry or nil, left = 0, steps = {}}
    for _, s in ipairs(STEPS) do
        -- keep_walls: a great beast stands behind the seal: they stay (they harm nobody; the caverns stay shut)
        if s.walls and a.keep_walls == true then goto next_step end
        local row = {what = s.what, n = 0, left = 0, state = 'nothing'}
        local ok, err = pcall(function()
            row.n = s.held()
            local set = s.always and s.always()              -- (nothing held yet, but its watcher may still begin)
            if row.n == 0 and not set then return end
            local r = s.undo(dry)
            if type(r) == 'table' and r.ok ~= true then row.said = tostring(r.error or 'refused'):sub(1, 160) end
            row.left = s.held()
            if dry then row.state = row.n > 0 and 'would' or 'nothing'
            else row.state = row.left == 0 and 'done' or (s.slow or type(r) == 'table' and r.waiting) and 'waiting' or 'failed' end
        end)
        if not ok then row.state, row.left, row.said = 'failed', math.max(1, row.n), tostring(err):sub(1, 160) end
        out.left = out.left + row.left
        table.insert(out.steps, row)
        ::next_step::
    end
    return out
end

FEATURE = {
    name = 'way_back',
    actions = {way_back = way_back},
    dry_ok = {'way_back'},
    halted_ok = {'way_back'},        -- (it only lets go)
}
