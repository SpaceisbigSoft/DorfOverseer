"""(0.113 mend) Lua's empty table comes as []: a list is a list ("nobody lost" is seen), and an empty map is a map, not
"no word". In 22 reports of real forts every empty table of the bridge's was [], never {}: justice.crimes.kinds,
do_now.classes, waterworks.works. And: gear put back by nobody, one taken back in, a worker DF would not let go.

    python tests/test_113_scenes_mend.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import effects  # noqa: E402

PACKS = effects.load()


def check(file, action):
    return next(e["check"] for q in PACKS if q["file"] == file for e in q["effects"] if e["action"] == action)


def measure(file, name):
    return next(m["read"] for q in PACKS if q["file"] == file for m in q["measures"] if m["name"] == name)


@test("an empty list is no 'no list': the lost squad found again, no beast inside, no foot of a stair")
def _():
    c = check("shorewell_repairs.py", "dfhack_repair")
    a = {"type": "dfhack_repair", "fix": "stuck-squad"}
    assert c({}, {"repairs": {"known": True, "lost": []}}, a, {}) is True
    assert c({}, {"repairs": {"known": True, "lost": [{"id": 3}]}}, a, {}) is False
    assert measure("beastin_inside.py", "beasts with a killing breath inside the fort")(
        {"shelter_plan": {"danger": False}, "others_on_map": {"threats": []}}) == 0
    assert measure("oldstairs_cut.py", "holes at a well's stairs waiting for their floor")({"caverns": {"feet": []}}) == 0


@test("an empty map, sent as [], is read as 'none', a missing one still as 'no word'")
def _():
    for file, name, full, none in (
            ("world_mandates.py", "mandate crimes on record", {"justice": {"crimes": {"kinds": []}}}, {"justice": {"crimes": {}}}),
            ("ruler_stances.py", "season's bench jobs marked first", {"do_now": {"classes": []}}, {"do_now": {"error": "x"}}),
            ("magma_works.py", "finished magma works with the gate left open", {"waterworks": {"works": []}}, {"waterworks": {"error": "x"}}),
            ("food_113.py", "querns and millstones", {"buildings": {"workshops": []}}, {"buildings": {}})):
        read = measure(file, name)
        assert read(full) == 0 and read(none) is None and read({}) is None, name


@test("checks on an empty map: the mandate met, the last bench freed, the last work dug, the first shop, the detail widened")
def _():
    m = {"kind": "Make", "by": "Urist", "item": "BED", "remaining": 2, "days_left": 90}
    import planner_mandates
    recipe, material = planner_mandates.recipes_for(m)[0]
    free = {"justice": {"crimes": {"kinds": []}}}
    made = check("world_mandates.py", "work_order")
    assert made({**free, "mandates": [m]}, {**free, "mandates": []}, {"recipe": recipe, "material": material}, {}) is True
    crime = {"justice": {"crimes": {"kinds": {"ProductionOrderViolation": 1}}}}
    assert made({**free, "mandates": [m]}, {**crime, "mandates": []}, {"recipe": recipe, "material": material}, {}) is None

    import effects.ruler_stances as RS
    assert RS._bench({}, {"do_now": {"classes": []}}, {"orders": [1]}, {}) is False

    dug = check("dig_works.py", "works_mode")
    was = {"waterworks": {"works": {"moat": {"dig_left": 5}}}}
    assert dug(was, {"waterworks": {"works": []}}, {"first": ["moat"]}, {}) is True
    assert dug(was, {"waterworks": {"error": "x"}}, {"first": ["moat"]}, {}) is None

    import effects.report_base as RB
    import effects.report_second as R2
    a = {"kind": "Masons"}
    none, one = {"buildings": {"workshops": []}}, {"buildings": {"workshops": {"Masons": 1}}}
    assert RB._shop(none, one, a, {}) is True and RB._shop(none, none, a, {}) is False and RB._shop({}, one, a, {}) is None
    assert R2._piece({"buildings": {"other": []}}, {"buildings": {"other": {"Door": 1}}}, {"what": "door"}, {}) is True
    empty = {"labor": {"narrowed": []}}
    assert R2._narrow({}, empty, {"job": "Haulers", "widen": True}, {}) is True
    assert R2._narrow({}, empty, {"job": "Haulers"}, {}) is False
    assert R2._narrow({}, {"labor": {}}, {"job": "Haulers"}, {}) is None

    import effects.caverns_open as CO
    way = {"type": "cavern_way", "step": "open", "why": "silk"}
    assert CO.silk_come({"supplies": {"cloth_kinds": [], "thread_kinds": []}}, {"supplies": {"cloth_kinds": {"silk": 4}}}, way, {}) is True


@test("stray gear: an answer that put nothing back is not 'done' while the heap lies there")
def _():
    from effects.report_second import _stray
    heap = lambda n: {"military": {"gear": {"stray": {"n": n, "orphan": {"WEAPON": n}, "unlisted": []}}}}  # noqa: E731
    for r in ({"freed": 0, "by_kind": []}, {"freed": 0}):
        assert _stray(heap(7), heap(7), {}, r) is False and _stray(heap(7), heap(3), {}, r) is True and _stray(heap(7), heap(0), {}, r) is True
    assert _stray(heap(7), heap(7), {}, {"freed": 7, "by_kind": {"WEAPON": 7}}) is False


@test("sent away and taken back in before the next look: not on his way, and said so")
def _():
    from effects.lurkers import _on_his_way
    a, k = {"type": "expel_dwarf", "unit_id": 9, "step": "walk"}, lambda **q: {"killers": {"list": [], "leaving": [], "sent": {"kept": 0}, **q}}
    before = k(leaving=[{"id": 9, "edge": 40}])
    assert _on_his_way(before, k(sent={"kept": 1}), a, {}) is False
    assert _on_his_way(before, k(list=[{"id": 9}]), a, {}) is False
    assert _on_his_way(before, k(), a, {}) is True and _on_his_way(before, {}, a, {}) is None


SPOT = r"""local people, group_of, src = ...
local looks = 0
local env = setmetatable({}, {__index = _G})
env.interior_group = function() return 1 end
env.group = function() return 1 end
env.outside = function() return false end
env.try = function(f, ...) local ok, r = pcall(f, ...) return ok and r or nil end
env.dfhack = {units = {getCitizens = function() return {{pos = {x = 100, y = 100, z = 5}}} end},
              maps = {getTileFlags = function() return {} end}}
env.reqscript = function() return {standable = function() looks = looks + 1 return true end} end
local spot = load(src .. '\nreturn inside_spot', 'spot', 't', env)()
local p = spot()
return p.x, p.y, looks"""


@test("the scene's beast is set down 30 tiles off, and the search ends there")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua" / "ai-feat-scenario.lua").read_text(encoding="utf-8")
    at = src.index("INSIDE_FAR = ")
    part = src[at:src.index("\nend\n", at) + 5]
    x, y, looks = LuaRuntime().execute(SPOT, None, None, part)
    assert max(abs(x - 100), abs(y - 100)) == 30 and looks == 1, (x, y, looks)      # (before: all 169 tiles)


if __name__ == "__main__":
    finish()
