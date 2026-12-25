"""(0.109.4) The fort's own written works are books, wherever they lie. Fort A's bench of 24 Dec (0.109.2, first_books): 6 written
works held, 2 by its citizens, yet the shelves were bare in 44 of 63 reports, and the quiet rule said "the library has no books"
(221 days).

    python tests/test_1094_books.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import make_test, finish, need_lua  # noqa: E402

import planner_quiet as PQ  # noqa: E402
from planner import Memory, plan, PLANNER_CONFIG as CFG  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

test = make_test()
A = {"copies": 0, "items": 6, "own": 2, "scholars": 3, "works": 6}


def fort(books=0, writing=None):
    s = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
    s["locations"] = {"list": [{"id": 3, "type": "LIBRARY", "books": books, "books_out": 0, "short": ["paper"],
                                "have": {"paper": 9}, "want": {"paper": 10}}]}
    if writing is not None:
        s["paper"] = {"reactions": {}, "writing": writing}
    return s


def said(s):
    return [n for n in plan(s, Memory())[1] if "the library has" in n and "books" in n]


@test("quiet: A's two own works in readers' hands are books; none of its own, or no count: still 'no books'")
def _():
    assert PQ._books(fort(writing=A), CFG) == ""
    assert PQ._books(fort(writing={**A, "own": 0, "copies": 1}), CFG) == ""
    assert PQ._books(fort(writing={**A, "own": 0}), CFG) == "the library has no books"      # (may be a visitor's, in his bag)
    assert PQ._books(fort(), CFG) == "the library has no books"


@test("the note says that the shelves are bare, not the fort; without works its words are as before")
def _():
    assert "0 books on its shelves (the fort holds 6 written works, 2 by its own dwarves) and 9 of 10" in said(fort(writing=A))[0]
    assert "the library has 0 books and 9 of 10 sheets" in said(fort())[0]


@test("lua: a quire written by a citizen counts as his work while it is carried (what the bench's first_books looks at); "
      "`quires_written` is only the free ones")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    text = (ROOT / "tests" / "test_paper.py").read_text(encoding="utf-8")        # (its fake game; the file can't be imported)
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, g = lua.execute(text.split('FAKE = r"""', 1)[1].split('"""', 1)[0], module_src("ai-paper.lua"))
    q = lua.execute("""
        local env, G = ...
        env.df.improvement_type = {WRITING = 5, PAGES = 6}
        env.df.occupation_type = {}
        env.df.written_content = {find = function(id) return {author = id} end}
        env.dfhack.units = {getCitizens = function() return {{hist_figure_id = 41, occupations = {}}} end}
        local function quire(author, flags)
            local w = {getType = function() return 5 end, contents = {author}}
            G.item('TOOL', 0, 1, {subtype = {id = 'ITEM_TOOL_QUIRE'}, improvements = author and {w} or {}, flags = flags})
        end
        quire(41, {in_job = true, artifact = true}); quire(99, {artifact = true}); quire(99, {}); quire(nil, {})
        return env.report()
    """, env, g)
    w = q["writing"]
    assert (w["items"], w["works"], w["own"], w["copies"]) == (3, 2, 1, 1), dict(w)
    assert (q["quires_written"], q["quires_blank"]) == (2, 1)


if __name__ == "__main__":
    finish()
