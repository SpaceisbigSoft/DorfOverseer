"""(0.118) What the game has freed is never followed: the meeting a closed screen still points at, a building taken down at
once (DFHack's deconstruct frees one that is not built yet, and says false for one a dwarf has to take down).

    python tests/test_118i_choose_freed.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402


FREED = """
    TOUCHED = 0
    function freed() return setmetatable({}, {__index = function() TOUCHED = TOUCHED + 1 return 7 end,
                                             __pairs = function() TOUCHED = TOUCHED + 1 return next, {} end}) end
"""


def diplomacy(body):
    import test_world as TW
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = (ROOT / "lua" / "ai-diplomacy.lua").read_text(encoding="utf-8")
    a = src.index("local function live_dipev")
    b = src.index("local function topics_of", a)
    assert "live_dipev" in src[src.index("function probe(txt)"):]
    assert TW                                                       # (its own file runs the whole meeting)
    lua.execute(FREED)
    return lua, lua.execute("df, R = {global = {plotinfo = {dip_meeting_info = {}}}}, {rd = function(_, f) local ok, v = pcall(f) if ok then return v end end}\n"
                            + src[a:b] + "\nmeeting_of_ = meeting_of; " + body)


@test("the meeting a closed screen still points at is not followed; an open one's is, and one still under way")
def _():
    need_lua()
    lua, r = diplomacy("""local gone, here = freed(), {id = 1}
        local a = meeting_of_(R, {open = false, dipev = gone})
        local b = meeting_of_(R, {open = true, dipev = here})
        df.global.plotinfo.dip_meeting_info = {here}
        return {a = a, b = b == here, c = meeting_of_(R, {open = false, dipev = here}) == here, d = live_dipev({open = false, dipev = gone})}""")
    assert r.a is None and r.b and r.c and r.d is False, dict(r)
    assert lua.eval("TOUCHED") == 0


@test("the screen's fingerprint after a click that ended the meeting: nothing of the meeting read")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua" / "ai-diplomacy.lua").read_text(encoding="utf-8")
    a = src.index("local function fingerprint()")
    b = src.index("\nend\n", a) + 5
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(FREED + "D = {open = true, environment = {dipev = {cur_step = 3}}, text = {word = {}}}\n"
                "local function ui() return D end local function new_reader() end local function meeting_state() end\n"
                + src[a:b] + "print_ = fingerprint")
    was = lua.eval("print_()")
    lua.execute("D.open, D.environment.dipev = false, freed()")
    assert lua.eval("print_()") != was and lua.eval("TOUCHED") == 0


@test("a trap on the way's bridge tile: its number read before it goes")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua" / "ai-way-guard.lua").read_text(encoding="utf-8")
    a = src.index("function clear_trap(")
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute("""
        local gone = false
        local real = {id = 44, trap_type = 1, getType = function() return 9 end}
        TRAP = setmetatable({}, {__index = function(_, k) if gone then error('freed') end return real[k] end})
        xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
        df = {building_type = {[9] = 'Trap'}, trap_type = {Lever = 0}}
        dfhack = {buildings = {findAtTile = function() return TRAP end, markedForRemoval = function() return false end,
                               deconstruct = function() gone = true return true end}}
    """ + src[a:src.index("\nend\n", a) + 5])
    r = lua.eval("clear_trap({x = 1, y = 1, z = 1}, false)")
    assert r.ok and r.trap_id == 44, dict(r)


@test("the court's poorest statue: a standing one is ordered down (false), which is no refusal; one gone at once is not read again")
def _():
    need_lua()
    import test_110_world_court as TC
    for ret in ("false", "true"):
        env, g, place = TC.game(3, 1)
        assert place().ok
        g.statue(50, 3, 1, 25)
        real = env.dfhack.buildings.deconstruct
        env.dfhack.buildings.deconstruct = env.load(
            f"local f = ... return function(b) f(b) for k in pairs(b) do b[k] = nil end return {ret} end")(real)
        r = place(most=1)
        assert r.ok and r.swap == 25, (ret, dict(r))
        r = place(most=1)
        assert r.ok and r.swap is None and (r.x, r.y) == (3, 1), (ret, dict(r))


if __name__ == "__main__":
    finish()
