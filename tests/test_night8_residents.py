"""Night 8, the Merchant city: a human swordsman, a resident, died of thirst shut in on the cavern way's stair. getCitizens(true)
leaves DF's residents out: no count of the fort's own saw him."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_111_cavern_losses as LO  # noqa: E402
from harness import finish, test  # noqa: E402

LUA = pathlib.Path(__file__).resolve().parent.parent / "lua"


def resident(f, x, y, z):
    """Unit 9 lives here without being a citizen: asked for only with the residents."""
    f.lua.execute("""
        local W, x, y, z = ...
        local e = getmetatable(W.env).__index
        local U = e.reqscript('ai-util')
        local all = {}
        for i, u in ipairs(W.cits) do all[i] = u end
        all[#all + 1] = {id = 9, pos = {x = x, y = y, z = z}}
        U.citizens = function(no_residents) return no_residents and W.cits or all end
        U.ours = function() return all end
        W.resident = all[#all]
    """, f.W, x, y, z)


@test("lua: a resident shut in on the way's stair is let out like any dwarf")
def _():
    f = LO.Fort()
    f.play(400, LO.READY)
    p = f.W.site[LO.SITE].plan
    resident(f, p.top.x, p.top.y, 12)
    r = f.report()
    assert r["open_for"] == "let_out" and not r["hatch_closed"], r


@test("lua: ours: the citizens and the residents, but for a guest who lives in the caverns")
def _():
    from lupa import lua53
    lua = lua53.LuaRuntime(unpack_returned_tuples=True)
    src = (LUA / "ai-util.lua").read_text(encoding="utf-8")
    fn = src[src.index("function ours()"):src.index("-- (0.110 r3) Does this work detail give")]
    got = lua.execute("""
        local src = ...
        local env = setmetatable({
            citizens = function(no) return no and {{id = 1}} or {{id = 1}, {id = 2}, {id = 3}} end,
            reqscript = function() return {lives_there = function(u) return u.id == 3 end} end}, {__index = _G})
        load(src, 'ours', 't', env)()
        local t = {}
        for _, u in ipairs(env.ours()) do t[#t + 1] = u.id end
        env.reqscript = function() error('no script') end
        return table.concat(t, ' '), #env.ours()
    """, fn)
    assert got == ("1 2", 1), got


@test("lua: lives_there: a week on the caverns' tiles, not for one parched there")
def _():
    from lupa import lua53
    lua = lua53.LuaRuntime(unpack_returned_tuples=True)
    src = (LUA / "ai-well-safety-rescue.lua").read_text(encoding="utf-8")
    fn = src[src.index("GUEST_PARCHED"):src.index("function keepers()")]
    f = lua.execute("""
        local src = ...
        local env = setmetatable({GUEST_DAYS = 7, DAY = 1200, now_tick = function() return 0 end,
            dfhack = {units = {getPosition = function(u) return 1, 1, 1 end}}, lived_below = function(c) return LIVED end}, {__index = _G})
        load(src, 'lives', 't', env)()
        return function(lived, thirst) LIVED = lived; return env.lives_there({id = 1, counters2 = {thirst_timer = thirst}}) end
    """, fn)
    assert f(8400, 100) is True and f(8399, 100) is False and f(8400, 25000) is False


finish()
