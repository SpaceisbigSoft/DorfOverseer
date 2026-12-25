"""(0.109.4) Why the library's scribe copies nothing: DF's copy orders in the report (lua/ai-paper.lua copying), and one
note when they have stood open a season (brain/planner_scribe.py). Fort A: no copy in 4 years with paper and a scribe.

    python tests/test_1094_scribe.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import make_test, finish, need_lua  # noqa: E402

import digest  # noqa: E402
from planner import Memory, plan, PLANNER_CONFIG as CFG  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

test = make_test()
COPYING = {"info": True, "made": 5, "open": 2, "claimed": 0, "busy": 1, "forbidden": 0, "originals": 1,
           "at": {"shelf": 1, "elsewhere": 1}, "staff": [{"post": "SCRIBE", "unit_id": 8, "doing": "StoreItemInStockpile", "hauls": True}]}


def fort(day, copies=0, copying=COPYING, paper=8, filled=1):
    s = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
    s["date"] = {**s["date"], "year": 260 + day // 336, "tick": day % 336 * 1200}
    e = {"id": 3, "type": "LIBRARY", "books": 1, "have": {"paper": paper}, "want": {"paper": 10, "copies": 2},
         "jobs": {"SCRIBE": {"posts": 1, "filled": filled}}}
    if copying:
        e["copying"] = copying
    s["locations"] = {"list": [e]}
    s["paper"] = {"reactions": {}, "writing": {"items": 6, "works": 6, "copies": copies, "own": 2}}
    return s


def said(s, m, cfg=None):
    return [n for n in plan(s, m, cfg or CFG)[1] if "copy order(s)" in n]


@test("a season of open orders: one line with what is missing, the same words while it stands")
def _():
    m = Memory()
    assert not said(fort(0), m) and not said(fort(83), m)
    line, = said(fort(84), m)
    for x in ("2 copy order(s)", "84 days", "1 original(s) outside the library", "1 original(s) held by a job",
              "no scribe has taken one", "StoreItemInStockpile (also hauls)"):
        assert x in line, line
    m = Memory.from_dict(json.loads(json.dumps(m.to_dict())))      # kept over a restart
    busy = {**COPYING, "staff": [{"post": "SCRIBE", "doing": "Drink"}]}
    assert said(fort(90, copying=busy), m) == [line]               # no new line for each new job
    assert "Drink" in said(fort(168, copying=busy), m)[0]


@test("a copy made, no order, no paper or no scribe starts the season again; an unread report doesn't; the switch")
def _():
    for kw in ({"copies": 1}, {"copying": {**COPYING, "open": 0}}, {"paper": 0}, {"filled": 0}):
        m = Memory()
        said(fort(0), m)
        said(fort(50, **kw), m)
        assert not said(fort(90, copies=kw.get("copies", 0)), m), kw
    m = Memory()
    said(fort(0), m)
    said(fort(50, copying=None), m)
    assert said(fort(90), m)
    assert not said(fort(90), m, {**CFG, "copy_orders_note_on": False})


@test("digest: the copy orders in the BOOKS line")
def _():
    assert "copy orders:2 claimed:0 ever:5 originals shelved:1" in digest.library_line(fort(0))


@test("lua: DF's copy orders, where the originals are, what the scribe does; no order list; nothing written")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    text = (ROOT / "tests" / "test_paper.py").read_text(encoding="utf-8")        # (its fake game; the file can't be imported)
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, g = lua.execute(text.split('FAKE = r"""', 1)[1].split('"""', 1)[0], module_src("ai-paper.lua"))
    a, none = lua.execute("""
        local env, G = ...
        local df, dfhack = env.df, env.dfhack
        df.improvement_type = {WRITING = 5, PAGES = 6}
        df.occupation_type = {[2] = 'SCHOLAR', [5] = 'SCRIBE'}
        df.building_type = {[1] = 'Bookcase', [2] = 'Box'}
        df.building_item_role_type = {TEMP = 0, PERM = 2}
        df.abstract_building_order_type = {[0] = 'COPY_ITEM'}
        df.job_type = {[4] = 'StoreItemInStockpile'}
        df.activity_event_type = {[7] = 'Research'}
        df.unit_labor = {HAUL_ITEM = 3}
        dfhack.df2utf = function(s) return s end
        local writ = {getType = function() return 5 end, contents = {21}}
        local function book(f, pos) return {flags = f or {}, improvements = {writ}, pos = pos} end
        local case = {id = 60, getType = function() return 1 end}
        local items = {[31] = book({artifact = true}, {1, 1, 5}), [32] = book({in_job = true}, {2, 2, 5}),
                       [33] = book({forbid = true}, {40, 40, 9}), [34] = book({}, {1, 1, 5})}
        case.contained_items = {{use_mode = 0, item = items[31]}, {use_mode = 2, item = {flags = {}, improvements = {}}}}
        items[31].holder, items[34].unit = case, {}
        df.item = {find = function(id) return items[id] end}
        df.written_content = {find = function(id) return {title = 'Work ' .. id} end}
        local units = {[8] = {id = 8, job = {current_job = {job_type = 4}}, status = {labors = {[3] = true}}},
                       [9] = {id = 9, job = {}, status = {labors = {}}}}
        df.unit = {find = function(id) return units[id] end}
        dfhack.units = {getMainSocialEvent = function() return {getType = function() return 7 end} end}
        dfhack.items.getHolderUnit = function(it) return it.unit end
        dfhack.items.getHolderBuilding = function(it) return it.holder end
        dfhack.items.getPosition = function(it) return it.pos[1], it.pos[2], it.pos[3] end
        df.building = {find = function() return {id = 50, z = 5, x1 = 0, x2 = 4, y1 = 0, y2 = 4, contained_buildings = {case}} end}
        local function ord(item, unit) return {type = 0, target_id = item, relevant_id = item, unit_id = unit or -1} end
        local b = {occupations = {{type = 5, unit_id = 8}, {type = 2, unit_id = 9}, {type = 5, unit_id = -1}},
                   scribeinfo = {next_id = 9, scribejobs = {ord(31, 8), ord(32), ord(33), ord(34), ord(99)}}}
        return env.copying(b, {building_ids = {50}}), env.copying({occupations = {}}, {building_ids = {50}})
    """, env, g)
    assert (a["info"], a["made"], a["open"], a["claimed"], a["busy"], a["forbidden"], a["originals"]) == (True, 9, 5, 1, 1, 1, 1), dict(a)
    assert dict(a["at"]) == {"shelf": 1, "inside": 1, "elsewhere": 1, "carried": 1, "gone": 1}
    assert a["list"][1]["title"] == "Work 31" and a["list"][1]["unit_id"] == 8 and a["list"][2]["busy"]
    assert [(x["post"], x["doing"], x["hauls"]) for x in a["staff"].values()] == [
        ("SCRIBE", "StoreItemInStockpile", True), ("SCHOLAR", "Research", False)]
    assert (none["info"], none["open"], none["list"], none["at"]) == (False, 0, None, None)


if __name__ == "__main__":
    finish()
