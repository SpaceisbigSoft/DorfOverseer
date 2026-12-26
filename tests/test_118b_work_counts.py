"""(0.118, the joined whole) Shrubs marked once, benches counted that hold our jobs, dyed clothes on a back.

    python tests/test_118b_work_counts.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test, test  # noqa: E402

import planner_labor as PL  # noqa: E402
import planner_order_hands as OH  # noqa: E402
import test_110_dig_crew as DC  # noqa: E402
import features  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import TICKS_PER_DAY as DAY  # noqa: E402

lua_test = make_test(before=DC.need)


@test("shrubs: jobs that stand a fortnight let others be marked once; those have a fortnight of their own before the next")
def _():
    m, at = Memory(), lambda d, n: PL.gather_stands(m, n, d * DAY + 1)
    assert [at(0, 20), at(13, 20), at(14, 20)] == [False, False, True]
    assert [at(15, 80), at(21, 80), at(28, 80), at(29, 80)] == [False, False, False, True]
    m2 = Memory()
    assert not any(PL.gather_stands(m2, n, d * DAY + 1) for d, n in ((0, 4), (1, 60), (8, 45), (16, 30))), "they are being gathered"


@test("measure: a bench busy with somebody else's job is none of the benches with our jobs")
def _():
    s = {"orders": [{"id": 4, "by_ai": True, "recipe": "r4", "jobs": {"n": 1, "working": 1}}, {"id": 3, "by_ai": True, "recipe": "r3", "jobs": {"n": 1, "at_id": 8}}],
         "order_desk": {"workshops": [{"id": 9, "job_list": [{"worker": 17}]}, {"id": 7, "job_list": [{"worker": 18, "order": 4}]}, {"id": 8}]}}
    m = Memory()
    m.order_watch = {"3": {"since": 1}}
    assert OH.left_alone(s, m, 6 * DAY) == {"benches": 2, "left": {8: "r3"}}


@test("potash: the words of the action that ends the asking, fed or not")
def _():
    features.load()
    assert "is fed" not in features.FEATURES["potash"]["words"]["potash_done"]


@lua_test("dyed clothes worn: those on a dwarf, not those in a bin")
def _():
    lua = DC.LuaRuntime(unpack_returned_tuples=True)
    n = lua.execute(r"""local src = ...
        local function piece(holder, off) return {holder = holder, flags = {in_inventory = not off}, improvements = {{dye = {mat_type = 3}}}} end
        local other = {STATUE = {}, TOOL = {}, TOY = {}, HELM = {}, PANTS = {}, GLOVES = {}, SHOES = {}, ARMOR = {piece({id = 1}), piece(nil), piece(nil, true)}}
        local env = setmetatable({}, {__index = _G})
        env.require = function() return {} end
        env.reqscript = function() return {} end
        env.df = setmetatable({global = {world = {items = {other = other}}}}, {__index = function() return {} end})
        env.dfhack = {items = {getHolderUnit = function(it) return it.holder end, getContainedItems = function() return {} end}}
        assert(load(src, 'crafts', 't', env))()
        return env.used({}).dyed_worn""", (ROOT / "lua" / "ai-feat-crafts.lua").read_text(encoding="utf-8"))
    assert n == 1, n


if __name__ == "__main__":
    finish()
