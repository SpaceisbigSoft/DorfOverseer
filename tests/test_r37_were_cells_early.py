"""(R37 item1) Drawbridge were cells before anyone is cursed.

F, 5 Dec: six citizens cursed over four moons; the were_cells level was
only begun after the first curse and dug 47+ game days later, all six dead
by then. Now:
  - planner_threats._were_cells_early: no cursed citizen, the AI's levels
    read and no were cell on paper, a settled fort (were_cells_min_pop
    dwarves, not young) and a free ordinary slot: a 2-cell were_cells
    level, not urgent;
  - were_cells_rule's "enough" counts built + coming cells (ai-werecells
    report's coming: unbuilt cells of a level still dug or furnished), not
    the layout's n; a level finished with its bridges unbuilt no longer
    stands for cells (the urgent level once anyone is cursed);
  - the "being built" note shows while no cell is ready.

    python tests/test_r37_were_cells_early.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, need_lua  # noqa: E402

import planner  # noqa: E402,F401  (the features first: they take their own config keys)
import planner_core as _PC  # noqa: E402
_PC.PLANNER_CONFIG["weres_on"] = False   # (0.106 weres) the behaviour with the switch off; the new one: test_106_weres.py

import planner_threats as PT  # noqa: E402
from planner import PLANNER_CONFIG  # noqa: E402

ROWS = [{"id": 1, "name": "Dodok", "by_syndrome": True}]
RULES = {"moon_cells": True}
EMPTY = {"n": 0, "built": 0, "linked": 0, "ready": 0, "free": 0, "raised": 0, "unlinked": 0, "coming": 0}


def state(pop=30, open_=None, max_open=2, young=False):
    s = {"projects": {"open": list(open_ or []), "max_open": max_open}, "dwarves": {"total": pop}}
    if young:      # not established: no farms, no food
        s["stocks"] = {"food": 0, "drink": 0}
    else:
        s["stocks"] = {"food": 9999, "drink": 9999}
        s["farms"] = {"plots": 10}
    return s


def rule(w, s=None, rules=RULES):
    s = s if s is not None else state()
    props, notes = [], []
    PT.were_cells_rule(s, PLANNER_CONFIG, w, [x for x in w.get("list", [])], rules, props, notes)
    return props, notes


def levels(props):
    return [p for p in props if p.action.get("type") == "start_project" and p.action.get("kind") == "were_cells"]


@test("no cursed citizen, a settled fort and no were cell: one 2-cell level, not urgent")
def _():
    props, _ = rule({"list": [], "were_cells": dict(EMPTY)})
    lv = levels(props)
    assert len(lv) == 1, props
    assert lv[0].action == {"type": "start_project", "kind": "were_cells", "cells": 2}, lv[0].action
    assert not lv[0].action.get("urgent") and lv[0].priority > 2, lv[0]
    assert "before anyone is cursed" in lv[0].reason and "30 dwarves" in lv[0].reason


@test("no early level: a level on paper or being built, a small fort, no slot, moon cells off, report unread")
def _():
    assert not levels(rule({"list": [], "were_cells": dict(EMPTY, n=2, coming=2)})[0])        # exists
    assert not levels(rule({"list": [], "were_cells": dict(EMPTY, n=2)})[0])                  # done, unbuilt: waits for a curse
    s = state(open_=[{"kind": "were_cells", "phase": "dig"}], max_open=3)
    assert not levels(rule({"list": [], "were_cells": dict(EMPTY)}, s)[0])                   # in progress
    assert not levels(rule({"list": [], "were_cells": dict(EMPTY)}, state(pop=12))[0])        # too few dwarves
    assert not levels(rule({"list": [], "were_cells": dict(EMPTY)},
                           state(open_=[{"kind": "bedrooms"}, {"kind": "dining"}]))[0])       # no free slot
    assert not levels(rule({"list": [], "were_cells": dict(EMPTY)}, rules={"moon_cells": False})[0])
    assert not levels(rule({"list": []})[0])                                                  # no report: nothing
    assert not levels(rule({"list": [], "were_cells": dict(EMPTY)}, {"projects": {"open": []}})[0])   # no census


@test("cursed: urgent when no cell is ready (the early level done with its bridges unbuilt, or none)")
def _():
    lv = levels(rule({"list": ROWS, "were_cells": dict(EMPTY)})[0])
    assert len(lv) == 1 and lv[0].action == {"type": "start_project", "kind": "were_cells", "cells": 2,
                                             "urgent": True}, lv
    lv = levels(rule({"list": ROWS, "were_cells": dict(EMPTY, n=2)})[0])          # paper cells only
    assert len(lv) == 1 and lv[0].action.get("urgent") and "the 2 dug have no drawbridge" in lv[0].reason, lv
    # the early level built: enough for one cursed; three cursed: one more
    assert not levels(rule({"list": ROWS, "were_cells": dict(EMPTY, n=2, built=2, ready=2)})[0])
    many = ROWS + [{"id": 2, "name": "Uzol"}, {"id": 3, "name": "Ast"}]
    lv = levels(rule({"list": many, "were_cells": dict(EMPTY, n=2, built=2, ready=2)})[0])
    assert len(lv) == 1 and lv[0].action["cells"] == 1 and lv[0].action.get("urgent"), lv
    # coming cells of a level still furnished count: no second level
    assert not levels(rule({"list": ROWS, "were_cells": dict(EMPTY, n=2, coming=2)})[0])


@test("cursed and a level being built: none twice, and the note shows (paper cells or not)")
def _():
    s = state(open_=[{"kind": "were_cells", "phase": "dig"}])
    props, notes = rule({"list": ROWS, "were_cells": dict(EMPTY, n=2, coming=2)}, s)
    assert not levels(props) and any("being built" in n for n in notes), (props, notes)
    props, notes = rule({"list": ROWS, "were_cells": dict(EMPTY, n=4, built=2, ready=2, coming=2)}, s)
    assert not levels(props) and not any("being built" in n for n in notes), notes   # one ready: no note


# ---- Lua (lupa) ---------------------------------------------------------------------------

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None


@test("lua: report counts coming cells (unbuilt, level dug or furnished); none at all: n = 0; unread: nil")
def _():
    need_lua()
    from test_w8_werecells import WERE_GAME      # (read from test_item24's source; importing it runs it)
    from lua_modules_util import module_src
    lua = LuaRuntime(unpack_returned_tuples=True)
    E = lua.execute(WERE_GAME, module_src("ai-werecells.lua"))
    rep = E.report(None)
    assert rep.n == 1 and rep.built == 1 and rep.coming == 0, dict(rep)          # built: not coming
    # the bridge not built, its level still furnished: coming
    lua.execute("local E = ...; E.G.tiles['11,13,10'] = nil; local P = E.projects; "
                "E.projects = function() local d = P(); d.list[1].phase = 'furnish'; return d end", E)
    rep = E.report(None)
    assert rep.n == 1 and rep.built == 0 and rep.coming == 1, dict(rep)
    # the level finished with its bridge unbuilt: neither built nor coming
    lua.execute("local E = ...; E.projects = function() return {list = {{id = 7, kind = 'were_cells', "
                "phase = 'done', z = 10, anchor = {x = 10, y = 10}, cells = {were = {"
                "{x = 0, y = 1, text = 'were1(2x2)'}, {x = 1, y = 3, text = 'werebridge1'}, "
                "{x = 1, y = 4, text = 'werelever1'}}}}}} end", E)
    rep = E.report(None)
    assert rep.n == 1 and rep.built == 0 and rep.coming == 0, dict(rep)
    lua.execute("local E = ...; E.projects = function() return {list = {}} end", E)
    rep = E.report(None)
    assert rep is not None and rep.n == 0 and rep.coming == 0 and rep.ready == 0, rep
    lua.execute("local E = ...; E.projects = function() error('no builder') end", E)
    assert E.report(None) is None



@test("R37 merge: an early were-cell level is dug first once anyone is cursed")
def _early_level_dug_first():
    import copy, json
    from planner import Memory
    from planner_building import _dig_stall_rule
    base = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
    def run(cursed):
        s = copy.deepcopy(base)
        s["projects"] = dict(s.get("projects") or {}, open=[{"id": 43, "kind": "were_cells", "phase": "dig",
                                                             "urgent": False,
                                                             "dig": {"total": 32, "dug": 0, "digging": 0}}])
        s.setdefault("threats", {})["were"] = {"list": [{"id": 1, "name": "X"}] if cursed else []}
        m = Memory()
        from planner import abs_tick
        m.dig_seen = {"43": {"dug": 0, "tick": abs_tick(s)}}
        props = []
        _dig_stall_rule(s, m, PLANNER_CONFIG, s["projects"]["open"], props, [])
        return [p for p in props if p.rule == "dig_first"]
    assert run(True), "cursed: dug first"
    assert not run(False), "no curse: an ordinary level"

if __name__ == "__main__":
    finish()
