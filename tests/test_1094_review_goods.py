"""(0.109.4, the review of the merged whole) The hold for a great beast below stopped every shaft, not only
those into its layer; a given-up shaft, or one with the beast at its mouth, counted as the water a dying dwarf could
get; and a small fort whose haulers were drafted or dead left its relieved key workers off hauling for good.

    python tests/test_1094_review_goods.py
"""

from __future__ import annotations

import copy
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, need_lua  # noqa: E402

import planner_shaft_guard as SG  # noqa: E402
from test_1094_honest import ask, wells  # noqa: E402
from test_r41_hauling import mine, section  # noqa: E402

THIRST = {"list": [{"id": 5, "name": "Kib", "reason": "injured", "level": "dehydrated", "timer": 57044}]}


@test("two shafts wait for their last level, the beast in Cavern1 only: the one into Cavern2 is dug, the other named")
def _():
    s = wells(32)
    s["map"]["layers"].append({"name": "Cavern2", "z_bottom": 90, "z_top": 110})
    deep = dict(copy.deepcopy(s["projects"]["well_lids"][-1]), project_id=90, x=60, shaft_hatch={"x": 61, "y": 120, "z": 105})
    s["projects"]["well_lids"].append(deep)
    acts, _n = ask(s)
    assert any("last level into the cavern" in p.reason for p in acts), acts
    assert all(p.action["hold_break"] == [89] for p in acts), [p.action for p in acts]


@test("the bridge takes the list as those shafts alone, true as all, nothing as none")
def _():
    lua = need_lua() or __import__("lupa").LuaRuntime()
    src = re.search(r"function act_well_shaft\(a\).*?\nend\n", (ROOT / "lua" / "ai-bridge-actions.lua")
                    .read_text(encoding="utf-8"), re.S).group()
    run = lua.eval("""function(src)
        local got
        local e = setmetatable({reqscript = function() return {well_shaft_step = function(_, _, _, _, h) got = h end} end},
                               {__index = _G})
        assert(load(src, 'act', 't', e))()
        return function(a) got = nil; e.act_well_shaft(a); return got end
    end""")(src)
    assert run(lua.table_from({"hold_break": True})) is True and run(lua.table_from({})) is False
    assert dict(run(lua.table_from({"hold_break": lua.table_from([89, 90])}))) == {89: True, 90: True}


@test("a dwarf dying of thirst: the new shaft is not dug into the beast's layer, whatever the others are (0.119 n4: it was)")
def _():
    for extra in ({"cancelled": True}, {"watch_near": {"name": "Paddlecrevice", "flier": True, "great": True}}):
        s = wells(32)
        s["thirst"] = THIRST
        lids = s["projects"]["well_lids"]
        assert 89 in SG.held_shaft_beast(s, lids)
        lids[0].update(extra)
        assert 89 in SG.held_shaft_beast(s, lids), extra


@test("nine civilians, one hauling, three relieved, 8 jobs waiting (no stall): hauling given back; no flapping after")
def _():
    props, _n = mine(section(waiting=8, oldest=3, any_=1, civilians=9, relieved=3))
    assert [p.rule for p in props] == ["hauling_back"] and props[0].action == {
        "type": "relieve_haulers", "count": 2, "back": True}, props
    assert mine(section(waiting=8, any_=3, civilians=9, relieved=1, relievable=2))[0] == []
    assert mine(section(waiting=8, any_=1, civilians=9, relieved=3, mode="NobodyDoesThis"))[0] == []
    assert mine(section(waiting=8, any_=1, civilians=9))[0] == []


if __name__ == "__main__":
    finish()
