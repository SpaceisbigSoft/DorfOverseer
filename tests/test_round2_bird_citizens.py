"""Replay the bird watch and count its eligible citizen reads."""

import json

from bridge_behaviour import to_py, lua
from harness import ROOT, finish, test


SOURCE = (ROOT / "lua/ai-birds-watch.lua").read_text(encoding="utf-8")


def bird_replay(on, mode, scenario):
    log, reads = lua().execute(r"""
local src, on, mode, scenario = ...
local units, birds, state, log, reads = {}, {}, {}, {}, 0
local dwarf = {id = 7, job = {}, military = {squad_id = -1}, pos = {x = 0, y = 0, z = 0}}
local first = {id = 7, job = {}, military = {squad_id = 5}, pos = dwarf.pos}
local citizens = scenario == 'empty' and {} or {dwarf}
if scenario == 'duplicates' then citizens = {first, dwarf} end
local function bird(i, x, target)
    local b = {id = i, flags1 = {}, pos = {x = x, y = 0, z = 0}, opponent = {unit_id = target}}
    units[i], birds[i] = b, b
end
bird(1, 2, scenario == 'negative' and -1 or 7)
bird(2, 3, 7)
bird(3, 4, 7)
if scenario == 'far' or scenario == 'flock' then
    for i, b in ipairs(birds) do b.pos.x = (scenario == 'far' and 90 or 40) + i end
end
local alerts = {civ_alert_idx = scenario == 'held' and 1 or 0}
local env = setmetatable({
    reqscript = function() return {birds = function() return birds end} end,
    df = {global = {plotinfo = {alerts = alerts}}, unit = {find = function(id) return units[id] end}},
    dfhack = {units = {
        getCitizens = function(include)
            assert(include == true)
            reads = reads + 1
            if scenario == 'failed fetch' and reads == 1 then error('reading citizens') end
            return citizens
        end,
        isDead = function(u) return u.dead == true end,
        getReadableName = function(u) return 'bird ' .. u.id end,
    }},
}, {__index = _G})
assert(load(src, 'ai-birds-watch', 't', env))()
env.BIRD_CITIZENS_ON = on
local tries, tick = 0, 1000
local context = {
    mode = mode, sig = 1,
    outs = function()
        log[#log + 1] = {'outs', tick}
        return scenario == 'flock' and {{u = dwarf}} or {}
    end,
    reach = function(pos, places) return math.abs(pos.x - places[1].x) end,
    sound = function(ep, now)
        tries = tries + 1
        log[#log + 1] = {'sound', ep.id, now}
        if (scenario == 'sound failed' or scenario == 'alarm retry') and tries == 1 then
            -- A failed alarm callback can return control with the game in a different state.
            if scenario == 'sound failed' then citizens = {} end
            ep.alarm_why = 'refused'
        else
            ep.alarm_tick = now
        end
    end,
    call_in = function(outs)
        log[#log + 1] = {'call in', #outs, tick}
        return #outs
    end,
}
for _ = 1, (scenario == 'flock' and 2 or 1) do
    env.look(state, tick, context)
    tick = tick + 100
end
return {env.report(state, mode), state, log}, reads
""", SOURCE, on, mode, scenario)
    return json.dumps(to_py(log), sort_keys=True).encode(), reads


@test("one bird look fetches the ordered citizen list once for several opponents")
def _():
    old, old_reads = bird_replay(False, "attack", "far")
    new, new_reads = bird_replay(True, "attack", "far")
    assert old == new
    assert old_reads == 3 and new_reads == 1, (old_reads, new_reads)


@test("bird reports and callbacks agree in all modes, including failed reads and alarms")
def _():
    for mode in ("off", "on", "wide", "attack"):
        for scenario in ("far", "flock", "held", "empty", "negative", "duplicates", "failed fetch", "sound failed", "alarm retry"):
            before, _ = bird_replay(False, mode, scenario)
            after, _ = bird_replay(True, mode, scenario)
            assert before == after, (mode, scenario)
    after, reads = bird_replay(True, "attack", "failed fetch")
    assert reads == 2 and ["sound", 2, 1000] in json.loads(after)[2]
    after, reads = bird_replay(True, "attack", "sound failed")
    assert reads >= 2 and [r for r in json.loads(after)[2] if r[0] == "sound"] == [["sound", 1, 1000]]
    after, reads = bird_replay(True, "attack", "alarm retry")
    assert reads == 2 and [r for r in json.loads(after)[2] if r[0] != "outs"] == [
        ["sound", 1, 1000], ["sound", 2, 1000], ["call in", 0, 1000],
    ]


if __name__ == "__main__":
    finish()
