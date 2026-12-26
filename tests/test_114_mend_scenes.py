"""(0.114 mend) The scene of the way left open, the siege's measure of cut tiles.

    python tests/test_114_mend_scenes.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for d in ("tests", "brain"):
    sys.path.insert(0, str(ROOT / d))
from harness import finish, need_lua, test  # noqa: E402

SIM = r"""
local src = ...
local S = {t = 0, units = {}, front = {['5,0,0'] = true}, inside = {['5,0,0'] = true, ['9,0,0'] = true}, killed = 0, open = false}
local function k(x, y, z) return ('%d,%d,%d'):format(x, y, z) end
local mods = {
    ['ai-siege-way'] = {between = function(x, y, z) return S.open and S.front[k(x, y, z)] == true end,
                        fronts = function() if S.broken then error('no works') end return S.front end},
    ['ai-gates'] = {inside_fort = function(p) return S.inside[k(p.x, p.y, p.z)] == true end},
    exterminate = {killMethod = {DISINTEGRATE = 1}, killUnit = function(u) u.dead = true; S.killed = S.killed + 1 end}}
local e = setmetatable({reqscript = function(n) return mods[n] or error('no ' .. n) end, DAY = 1200, UP_MAX = 9999, HOLD = 9999, BEAT = 100,
    now = function() return S.t end, at = function(u) return u.pos end, count_of = function(n) return n end, clear_map = function() end,
    works_of = function() return {1} end, surface = function() return 'shut' end,
    note_bridges = function() return nil, {up = true, way = {open = S.open, n = 1}} end,
    living = function() local o = {} for _, u in ipairs(S.units) do if not u.dead then o[#o + 1] = u end end return o end,
    df = {unit = {find = function() end}},
    begin = function(_, scene, _, fn) S.scene, S.fn = scene, fn end}, {__index = _G})
assert(load(src .. '\nLINE = line', 'scene', 't', e))()
function S.unit(x) local u = {pos = {x = x, y = 0, z = 0}, flags1 = {}}; table.insert(S.units, u); return u end
function S.start() e.LINE({count = 1, way = true}, false, {goblins = function() return {ok = true, units = {1}} end}) end
function S.beat(t) S.t = t; S.fn({}, S.scene) end
return S
"""


def scene():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua/ai-scenario-scenes.lua").read_text(encoding="utf-8")
    part = src[src.index("WAY_HOLD, WAY_MAX ="):src.index("-- --- the water reserve")]
    S = LuaRuntime(unpack_returned_tuples=True).execute(SIM, part)
    S.start()
    return S


@test("the way left open: when the danger was gone is written down once, taken off or dead before")
def _():
    S = scene()
    S.unit(5)
    S.open = True
    S.beat(100)
    S.beat(2500)
    assert (S.killed, S.scene.gone_at, S.scene.taken_off) == (1, 2500, True)
    S.open = False
    S.beat(2600)
    S.beat(9000)
    assert S.scene.gone_at == 2500, S.scene.gone_at
    S = scene()
    u = S.unit(5)
    S.open = True
    S.beat(100)
    u.dead = True
    S.beat(300)
    S.beat(5000)
    assert S.scene.gone_at == 300 and not S.scene.taken_off


@test("one past the bridge is seen though the gate shut at once; one before the bridge is not past it, shut or open")
def _():
    S = scene()
    u = S.unit(5)
    S.open = True
    S.beat(100)
    S.open = False
    S.beat(200)
    assert S.scene.past_at is None and S.scene.before_most == 1
    S.broken = True
    u.pos.x = 9
    S.beat(250)
    assert S.scene.past_at is None, "where the bridge's ground is could not be read: nothing claimed"
    S.broken = None
    S.beat(300)
    assert (S.scene.past_at, S.scene.past_most) == (300, 1)
    S = scene()
    S.unit(9)
    S.beat(100)
    assert S.scene.past_at is None, "no way was open yet"


@test("a tile open at the first look has no time: it is told apart, not a cut of 0 ticks")
def _():
    from scenario_siegerun import what_came
    w = what_came({"total": 5, "most": 5, "cuts": [{"at": 100, "open_at": 100}, {"at": 200, "open_at": 200}, {"at": 100, "open_at": 400}]})
    assert "a tile of rock in 300 ticks (1 seen)" in w and "2 more tile(s) open at the first look" in w, w
    w = what_came({"total": 5, "most": 5, "cuts": [{"at": 100, "open_at": 100}]})
    assert "a tile of rock" not in w and "1 more" in w, w


if __name__ == "__main__":
    finish()
