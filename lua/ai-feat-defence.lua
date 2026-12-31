--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-defence (0.110): the defence's own works, as the brain asks for them (brain/planner_defence.py).
-- The work: ai-defence-works (one engine, the bridges' watcher), ai-defence-plans (where they fit),
-- ai-defence-audit (what a dwarf can walk to, the switches), ai-defence-breach (a wall opened from outside).
--   defence_work {kind = refuge | line | room | bolts, spot = "x,y,z" of the way in, n = people,
--                 move = true: another place, while nothing of it is dug (0.114)}
--   defence_traps {days}: the traps that wait for a mechanic so long, first (ai-defence-audit); {move, n | forget}: ai-trap-moves
--   defence_switch {switches = {audit = bool, ...}};  defence_mend {fast = bool}

local function W() return reqscript('ai-defence-works') end
local function A() return reqscript('ai-defence-audit') end
local function BR() return reqscript('ai-defence-breach') end
local function ST() return reqscript('ai-store-watch') end      -- (0.114) what comes into the refuge's and the cells' piles, what goes

local function G_dangers() return reqscript('ai-gates').visible_dangers() end
local function TF() return reqscript('ai-thrower-fire') end
local function BS() return reqscript('ai-bolt-store') end

local function ensure()
    pcall(function() TF().ensure() end)
    pcall(function() if A().switch('loaded') == false then reqscript('ai-siege').engines_use(false, false) end end)
    pcall(function() BS().ensure() end)
    pcall(function() reqscript('ai-ready-bolts').ensure() end)
    W().watch_ensure()
    BR().ensure()
    pcall(function() ST().ensure() end)
    pcall(function() reqscript('ai-thrower-feed').settle(A().switch('loaded') and A().switch('feed')) end)      -- (0.118n2)
end

FEATURE = {
    name = 'defence',
    actions = {
        defence_work = function(a)
            local r = W().step(a.kind, type(a.spot) == 'string' and a.spot or nil, {n = a.n, move = a.move == true}, a.dry_run == true)
            if a.dry_run ~= true then ensure() end
            return r
        end,
        defence_switch = function(a)
            local r = A().set_switches(a.switches, a.dry_run == true)
            if a.dry_run ~= true and #r.changed > 0 then
                pcall(function() TF().ensure() end)
                pcall(function() reqscript('ai-ready-bolts').check() end)
                pcall(function() if A().switch('loaded') == false then reqscript('ai-siege').engines_use(false, false) end end)
                -- off: the refuge is nobody's shelter any more, and the watcher lets its bridges down once
                if not A().switch('refuge') then pcall(W().leave_refuge) end
                pcall(W().watch_start)
            end
            return r
        end,
        bolt_store = function(a) return BS().set(a) end,
        defence_mend = function(a) return BR().mend(a.dry_run == true, a.fast == true) end,
        defence_traps = function(a)
            if a.move == true then            -- (0.114) those the enemy has seen spring, to other floor
                local M = reqscript('ai-trap-moves')
                if a.forget == true then return a.dry_run == true and {ok = true, dry_run = true} or M.forget() end
                return M.move(math.tointeger(tonumber(a.n)), a.dry_run == true)
            end
            return A().traps_mend(a)
        end,      -- (0.112 5.6)
    },
    dry_ok = {'defence_work', 'defence_switch', 'defence_mend', 'defence_traps', 'bolt_store'},
    sections = {defence = function()
        local out = W().report()
        out.switches = A().all()
        out.breach = BR().report()
        local ok, army = pcall(function() return reqscript('ai-army-kinds').report() end)      -- (0.112)
        out.army = ok and army or {ok = false}
        local okt, t = pcall(function() return A().traps_report() end)
        local okm, mv = pcall(function()
            local M = reqscript('ai-trap-moves')
            for _, v in ipairs((G_dangers())) do if v.invader then M.note() break end end
            return M.report()
        end)
        out.trap_moves = okm and mv or {error = tostring(mv):sub(1, 120)}
        out.traps = okt and t or {error = tostring(t):sub(1, 120)}
        local oks, st = pcall(function() return ST().report() end)
        out.stores = oks and st or {error = tostring(st):sub(1, 120)}
        local okf, fire = pcall(function() return TF().report() end)
        out.thrower_fire = okf and fire or {error = tostring(fire):sub(1, 120)}
        local okb, bolts = pcall(function() return reqscript('ai-ready-bolts').report() end)
        out.ready_bolts = okb and bolts or nil
        return out
    end},
    on_load = function()
        pcall(function() TF().unload() end)
        pcall(function() BS().unload() end)
        W().unload()
        BR().unload()
        pcall(function() ST().unload(true) end)
        ensure()
    end,
    on_unload = function()
        pcall(function() reqscript('ai-ready-bolts').unload() end)
        pcall(function() TF().unload() end)
        pcall(function() BS().unload() end)
        W().unload()
        BR().unload()
        pcall(function() ST().unload() end)
    end,
    ensure = ensure,
}
