"""(0.118) "Too heavy" (Weight1): the carts' real room read and offered, else small steps down to the first yes; game 8's
Merchant city (26 Dec: 54 mugs of 156.0 for goods of 31.4 refused, then 60% of it a guess).

    python tests/test_118c_weight_limit.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402

need_lua()
from lupa.lua53 import LuaRuntime  # noqa: E402
from test_trade import SCREEN, SRC  # noqa: E402

# 58 mugs (29 each, 2.8) and the merchants' 25 cloths (34 each, `cloth_w`); they bear LIMIT over what they get
GAME8 = r"""
local env, limit, says, weighed, fails, cloth_w = ...
local t = env.df.global.game.main_interface.trade
env.df.talk_line_type[40] = 'Weight1'
local T = env.df.item_type
local function vec(l) local v = {}; for i, x in ipairs(l) do v[i - 1] = x end
    return setmetatable(v, {__len = function() return #l end}) end
local function good(ty, value, w, mat)
    return {t = T[ty], value = value, getType = function(s) return s.t end, getMaterial = function() return mat end,
            getStackSize = function() return 1 end, inside = {}, token = 'X', flags = {weight_computed = weighed},
            weight = {whole = math.floor(w), fraction = math.floor((w % 1) * 1000000 + 0.5)},
            getVolume = function() return w * 100 end, getSolidDensity = function() return 1000 end}
end
local m, f, mf, ff = {}, {}, {}, {}
for i = 1, 25 do m[i], mf[i] = good('CLOTH', 34, cloth_w, 420), {selected = false, contained = false} end
for i = 1, 58 do f[i], ff[i] = good('FIGURINE', 29, 2.8, 0), {selected = false, contained = false} end
t.good, t.goodflag = {[0] = vec(m), [1] = vec(f)}, {[0] = vec(mf), [1] = vec(ff)}
local theirs = 25 * cloth_w
local cap = says == 'all' and theirs + limit or says == 'room' and limit or 0
t.mer = {entity = 300, import_value = 18992, haggle_fail_count = 0,
         total_capacity = {whole = math.floor(cap), fraction = math.floor((cap % 1) * 1000000 + 0.5)}}
env.df.global.plotinfo.caravans = {t.mer}
local nets = {}
env.require = function(name)
    if name ~= 'gui' then return require(name) end
    return {simulateInput = function(_, key)
        if key == 'LEAVESCREEN' then t.open = false; return end
        local net = 0
        for i = 1, 58 do if ff[i].selected then net = net + 2.8 end end
        for i = 1, 25 do if mf[i].selected then net = net - cloth_w end end
        table.insert(nets, net)
        if net > limit + 1e-6 then t.talkline = 40; t.mer.haggle_fail_count = t.mer.haggle_fail_count + fails
        else t.talkline = 8 end
    end}
end
return function() return table.concat(nets, ' ') end
"""


def trade(limit, says="all", weighed=True, fails=0, cloth_w=0.8):
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, *_ = lua.execute(SCREEN, SRC)
    nets = lua.execute(GAME8, env, limit, says, weighed, fails, cloth_w)
    t = lua.table_from
    wants = t([t({"key": "CLOTH", "count": 25})])
    env.calibrate("Trade")
    r = env.deal(wants, 1.5, False, None)
    p = env.press("Trade", None)
    if p.too_heavy:
        r, p = env.press_lighter(r, p, wants, 1.5, None, None)
    return r, p, [round(float(x), 1) for x in nets().split()]


@test("the carts' room is read after a refusal and the next offer ends at it, whichever of the two DF's field means")
def _():
    for says in ("all", "room"):
        r, p, nets = trade(100.0, says)
        assert p.traded and p.closed and len(nets) == 2, (says, nets)
        assert 100 - 2 * 2.8 <= nets[-1] <= 100, (says, nets)
        assert r.buy_value >= 21 * 34, (says, r.buy_value)           # 60% of the excess: 15 cloths, 510


@test("goods DF never weighed, or a figure the refusal contradicts: small steps, the first yes within a seventh of the limit")
def _():
    for says, weighed in (("all", False), ("none", True)):
        r, p, nets = trade(100.0, says, weighed)
        assert p.traded and len(nets) <= 4 and nets[-1] >= 82, (says, nets)
        assert nets == sorted(nets, reverse=True), nets


@test("a figure far under the refusal is not trusted at once; both readings of the field in turn")
def _():
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, *_ = lua.execute(SCREEN, SRC)
    c = lua.table_from({"capacity": 110, "theirs": 40, "weighed": True})
    assert [env.room_in(c, x) for x in (124.6, 110, 60)] == [110, 70, None]
    assert env.room_in(lua.table_from({"capacity": 110, "theirs": 40, "weighed": False}), 124.6) is None
    assert env.room_in(lua.table_from({"capacity": 110, "theirs": 400, "weighed": True}), 100) is None


@test("nearly full carts are still met; patience running out ends it, screen closed, nothing traded")
def _():
    r, p, nets = trade(28.0, "none")
    assert p.traded and nets[-1] <= 28, nets
    r, p, nets = trade(28.0, "none", True, 1)
    assert not p.traded and p.closed and len(nets) == 2, nets


@test("what is bought makes room: heavy cloth lets more mugs go than the bare limit holds")
def _():
    r, p, nets = trade(40.0, "all", True, 0, 2.0)
    assert p.traded and r.give_weight > 60 and nets[-1] <= 40, (r.give_weight, nets)


@test("the first offer is as before, and every deal says what the carts bear and hold")
def _():
    r, p, nets = trade(1000.0)
    assert p.traded and len(nets) == 1 and r.max_weight is None, nets
    assert r.carts.capacity == 1020 and r.carts.theirs == 20 and r.carts.weighed is True, dict(r.carts)


if __name__ == "__main__":
    finish()
