"""(0.118) A link job that waits from before (asked for by an older bridge, or longer than its two weeks) goes first too:
the cistern's relink, the cistern's own link step and the pump's power, as the works and the reserve had it.

    python tests/test_118_reds_link_first.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tests")]
from harness import finish, make_test, need_lua  # noqa: E402

lua_test = make_test(before=need_lua)


def text(n):
    return (ROOT / "lua" / f"{n}.lua").read_text(encoding="utf-8")


@lua_test("a cistern's relink that waits at its lever is asked to go first; a dry run asks nothing")
def _():
    from lupa.lua53 import LuaRuntime
    body = re.search(r"^local function relink_built\(.*?^end$", text("ai-builder-cistern-status"), re.M | re.S).group(0)
    for dry, asked in ((False, [7]), (True, [])):
        lua = LuaRuntime(unpack_returned_tuples=True)
        got = []
        lua.globals().note = got.append
        r = lua.execute(r"""
            local body, dry = ...
            local E = setmetatable({}, {__index = _G})
            E.reqscript = function(n) assert(n == 'ai-feat-donow', n) return {lever_work = function(id) note(id) end} end
            E.building_info = function() return {id = 8, built = true} end
            E.cistern_lever_link = function() return {linked = false, pending = true} end
            E.game_tick = function() return 1000 end
            assert(load(body .. '\nreturn relink_built', 'x', 't', E))
            local f = load(body .. '\nreturn relink_built', 'x', 't', E)()
            return f({stage = 'filling', lever_id = 7, gate_id = 8, plan = {floodgate = {x = 1, y = 1}, lever = {x = 2, y = 2}, well = {x = 3, y = 3, z = 9}, cistern = {z = 5}}}, dry)
        """, body, dry)
        assert "being linked" in str(r.error or r.waiting or dict(r)), dict(r)
        assert got == asked, (dry, got)


@lua_test("every step that waits for a link of a big work's lever asks for it to go first before it answers that it waits")
def _():
    for n, words in (("ai-waterworks-steps", "being linked to the floodgate"), ("ai-waterworks-power", "being linked to the power"),
                     ("ai-builder-cistern-step", "being linked to the floodgate"), ("ai-lake-cistern-step", "the lever is being linked'")):
        lines = text(n).split("\n")
        at = [i for i, ln in enumerate(lines) if words in ln and "return wait(" in ln]
        assert at and any("lever_work(" in ln and "not dry" in ln for ln in lines[at[0] - 3:at[0] + 1]), n


finish()
