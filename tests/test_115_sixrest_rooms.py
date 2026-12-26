"""(0.115, game 6) DFHack takes a squad's uses of a room as a table: `updateRoomAssignments(squad, zone, df::squad_use_flags)`
raises "complex object" for a number (LuaTypes.cpp constructed_identity::lua_write). gear_bow_barracks failed 14 of 14, and
ai-army's leave_rooms failed without a word.

    python tests/test_115_sixrest_rooms.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
import test_106_gear as G  # noqa: E402
import test_113_forums_bow_range as R  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

# DFHack 53.17-r1: a table (its `whole`, or the flags by name), nothing else
STRICT = r"""
do
    local plain = base.dfhack.military.updateRoomAssignments
    local BITS = {sleep = 1, train = 2, indiv_eq = 4, squad_eq = 8}
    base.dfhack.military.updateRoomAssignments = function(sid, zid, f)
        if type(f) ~= 'table' then error('Cannot write field (global).updateRoomAssignments(): complex object.') end
        local w = f.whole or 0
        for k, b in pairs(BITS) do if f[k] then w = w | b end end
        return plain(sid, zid, w)
    end
end
"""


@test("lua: a crossbow squad leaves the melee barracks with DFHack as it is; the rest of its uses there stay")
def _():
    src = R.LUA.replace("local bow = F.FEATURE", STRICT + "local bow = F.FEATURE", 1)
    assert src != R.LUA
    feat = (ROOT / "lua" / "ai-feat-gear.lua").read_text(encoding="utf-8")
    assert G.lua(src, module_src("ai-military.lua"), feat) == "ok"


@test("lua: a squad sent home gives its rooms up; a room the game would not take back is said")
def _():
    import test_110_army_size as A
    src = Path(A.__file__).read_text(encoding="utf-8")
    text = (ROOT / "lua" / "ai-army.lua").read_text(encoding="utf-8")
    body = text[text.index("local function leave_rooms"):text.index("-- {disband = squad id")]
    from lupa.lua53 import LuaRuntime
    out = LuaRuntime(unpack_returned_tuples=True).execute(r"""
local body = ...
local left, bad = {}, false
local env = setmetatable({}, {__index = _G})
env.mil = function() return {barracks_report = function() return {{id = 7, squads = {100}}, {id = 8, squads = {101}}} end,
                             ranges_report = function() return {{id = 9, squads = {100}}} end} end
env.dfhack = {military = {updateRoomAssignments = function(s, z, f)
    if bad or type(f) ~= 'table' or f.whole ~= 0 then error('complex object') end
    left[#left + 1] = s .. ':' .. z end}}
local leave = assert(load(body .. '\nreturn leave_rooms', 'x', 't', env))()
local a = leave(100)
bad = true
return table.concat(left, ' '), a or 'nil', leave(100)
""", body)
    assert out[0] == "100:7 100:9" and out[1] == "nil", out
    assert out[2].startswith("2 room(s)") and "complex object" in out[2], out
    assert "rooms_kept" in text and src


@test("no call left in lua/ that hands updateRoomAssignments a bare number alone")
def _():
    bad = []
    for f in sorted((ROOT / "lua").glob("*.lua")):
        lines = f.read_text(encoding="utf-8").splitlines()
        for n, line in enumerate(lines):
            if re.search(r"updateRoomAssignments[,(]", line) and not line.lstrip().startswith("--") and "{" not in line:
                if not any("updateRoomAssignments" in x and "{" in x for x in lines[n + 1:n + 4]):      # (a second try with a table)
                    bad.append(f"{f.name}:{n + 1}")
    assert not bad, bad


if __name__ == "__main__":
    raise SystemExit(finish())
