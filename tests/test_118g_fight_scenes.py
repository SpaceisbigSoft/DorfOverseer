"""(0.118g) The ninth game's cavern scenes: what kept each from its question.

  cavern_open  void: no door in store for the way's last tile, and every stone claimed by other orders for 25 days; once the beast was
               set down 9 tiles from the open door: past it before any drawbridge could rise
  beast_choke  the lure's pocket opened the way on day 8, its drawbridge down for four days

    python tests/test_118g_fight_scenes.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402
import scenario_defs as SD  # noqa: E402

SIM = r"""
local src, W = ...
local env = setmetatable({}, {__index = _G})
env.dfhack = {}
env.reqscript = function(n)
    if n == 'ai-util' then return {site_get = function(_, d) return d end} end
    if n == 'ai-cavern-way' then return {SITE_KEY = 'w', status = function() return {state = W.state} end} end
    if n == 'ai-drop' then return {report = function() return {} end} end
    error('no ' .. n)
end
assert(load(src, 'ai-scenario-hurry', 't', env))()
env.GAME.free_of = function(kind) return W.free[kind] or 0 end
env.GAME.lay = function(kind) W.free[kind] = (W.free[kind] or 0) + 1 W.laid = W.laid .. kind .. ' ' return 1 end
return env
"""


@test("hurry: the door the way's last tile waits for is laid down once, for the way and for the gallery and the Drop that wait for it; not before that step, "
      "nor with one in store, nor for another work")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    src = (ROOT / "lua" / "ai-scenario-hurry.lua").read_text(encoding="utf-8")
    for what, state, have, want in (("way", "breach", 0, "DOOR "), ("choke", "breach", 0, "DOOR "), ("drop", "door", 0, "DOOR "), ("way", "bridge_link", 0, ""),
                                    ("way", "ready", 0, ""), ("way", "breach", 1, ""), ("bait", "breach", 0, "")):
        W = L.table_from({"state": state, "laid": "", "free": L.table_from({"DOOR": have})})
        E = L.execute(SIM, src, W)
        E.supply(what, None)
        E.supply(what, None)
        assert W.laid == want, (what, state, have, W.laid)


@test("the beast of cavern_open is set down past the 20 tiles the way's watcher shuts at; elsewhere where it was")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    env = L.execute(r"""
local src = ...
local env = setmetatable({}, {__index = _G})
env.reqscript = function() return {site_get = function() return {plan = {out = {x = 100, y = 100, z = 5}}} end} end
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.dfhack = {maps = {getWalkableGroup = function() return 3 end}}
assert(load(src, 'ai-beast-invite', 't', env))()
return env""", (ROOT / "lua" / "ai-beast-invite.lua").read_text(encoding="utf-8"))
    stand = L.eval("function() return true end")

    def d(*a):
        p = env.spot(stand, *a)
        p = p[0] if isinstance(p, tuple) else p
        return max(abs(p.x - 100), abs(p.y - 100))
    assert d() == 8 and d(26, 60) == 26
    src = (ROOT / "lua" / "ai-feat-scenario.lua").read_text(encoding="utf-8")
    way = (ROOT / "lua" / "ai-cavern-way.lua").read_text(encoding="utf-8")
    assert "FAR_MIN, FAR_MAX = 26, 60" in src and "a.far and FAR_MIN" in src and "WATCH_NEAR = 20" in way
    assert SD.SCENARIOS["cavern_open"]["stage"][1] == {"far": True} and SD.SCENARIOS["beast_choke"]["stage"][1] == {"quiet": True}


@test("beast_choke plays without the lure, by the Rules tab's own name")
def _():
    from planner_core import player_rules
    from planner_lure import _lure_rule  # noqa: F401
    assert SD.SCENARIOS["beast_choke"]["config"]["rules.lure_beasts"] is False and "lure_beasts" in player_rules({})


if __name__ == "__main__":
    finish()
