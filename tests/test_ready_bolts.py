"""The defence works' separate bolt pile, loader and refill guards."""
from pathlib import Path

from harness import finish, test
from lupa.lua53 import LuaRuntime


@test("ready bolts use a clear loader and keep unsafe refills stopped")
def _():
    path = Path(__file__).resolve().parents[1] / "lua/ai-ready-bolts.lua"
    source = path.read_text(encoding="utf-8") if path.exists() else ""
    lua = LuaRuntime()
    lua.execute(r"""
        local env = setmetatable({}, {__index = _G})
        assert(load(..., 'ready-bolts', 't', env))()
        assert(env.flank, 'missing ready-bolts placement')
        local engine = {x = 10, y = 10, z = 3}
        local loader_open = false
        local function clear(p) return p.x ~= 9 or p.y ~= 10 or loader_open end
        assert(not env.flank(engine, 1, 0, clear))
        loader_open = true
        local p = env.flank(engine, 1, 0, clear)
        assert(p.x == 8 and p.y ~= 10)
        local pile = {settings = {flags = {ammo = true, food = false}}, storage = {max_bins = 4},
                      stockpile_flag = {use_links_only = false}}
        assert(not env.pile_right(pile))
        env.pile_set(pile)
        assert(env.pile_right(pile) and pile.stockpile_flag.use_links_only)
        pile.settings.flags.food = true
        assert(not env.pile_right(pile))
        pile.settings.flags.food = false
        local alarm, linked, canceled, source_ok, enabled = true, false, false, true, true
        env.GAME = {
            calm = function() return not alarm end,
            on = function() return enabled end,
            site = function() return true end,
            source = function() return source_ok end,
            link = function() linked = true end,
            stop = function() linked = false; canceled = true end,
        }
        assert(not env.refill(pile, {}) and not linked and canceled)
        alarm = false
        assert(env.refill(pile, {}) and linked)
        source_ok = false
        assert(not env.refill(pile, {}) and not linked)
        source_ok, enabled = true, false
        assert(not env.refill(pile, {}) and not linked, 'off')
    """, source)


if __name__ == "__main__":
    finish()
