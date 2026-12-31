--@ module = true
PART_VERSIONS = {['ai-trade-siege-lane'] = '0.110.0'}

local KEY = 'ai-overseer/trade-siege-lane'
local function U() return reqscript('ai-util') end

function on() return U().site_get(KEY, {}).on ~= false end
function switch(want) return U().site_put(KEY, {on = want}) end

function wagon_claim()
    local way = reqscript('ai-wagon-way')
    way.forget()
    return way.claimed
end

function trap_claim()
    if on() then return wagon_claim() end
end
