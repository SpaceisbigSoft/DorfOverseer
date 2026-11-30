"""(fix149) A dwarf chained with no sentence running (C, 30 Nov): the thirst
rule proposed release_prisoners about 21 times an hour for Ilral, a Tavern
Keeper in chains, and the bridge refused each one ("no citizen is serving time
in the jail": its release cuts only a sentence). Now:
  * the brain proposes no release for a chained dwarf the report shows off the
    jail list (thirst's own `jailed` and justice.prisoners, read from DF's
    punishments like the bridge's release); the carried water instead (buckets
    when none), the player's once dehydrated;
  * a release the bridge refuses is booked for its dwarf (note_thirst) and not
    asked again for 30 real minutes and a game day, the longer;
  * a dwarf chained in an AI cell (a killer's, a werebeast's) is never let go:
    the brain says the cell's words, the bridge keeps a held unit's sentence;
  * a dwarf on the jail list is let go as before.

    python tests/test_fix149_chained.py
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import test, finish, need_lua  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal  # noqa: E402
import planner_thirst as PT  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

ILRAL = 7051


def state(timer, tick, wall, prisoners=None, jailed=None, cell=None, buckets=4):
    row = {"id": ILRAL, "name": 'Ilral órmûthkat "Drunkenmansion", Tavern Keeper', "reason": "chained",
           "timer": timer, "x": 1, "y": 2, "z": 3, "chained": True}
    if jailed is not None:
        row["jailed"] = jailed
    if cell is not None:
        row["cell"] = cell
    s = {"date": {"year": 300, "tick": tick}, "wall_time": wall, "thirst": {"list": [row], "deaths": []},
         "supplies": {"buckets": buckets}}
    if prisoners is not None:
        s["justice"] = {"prisoners": prisoners}
    return s


def run(s, memory):
    props, notes = [], []
    PT._thirst_rule(s, dict(PLANNER_CONFIG), props, notes, memory)
    return props, notes


def releases(props):
    return [p for p in props if p.action.get("type") == "release_prisoners"]


def refuse(props, memory, now):
    for p in releases(props):
        PT.note_thirst(p, {"ok": False, "error": "no citizen is serving time in the jail"}, memory, now)


# The live sequence: 09:24:45, 09:25:00, 09:25:14 and on (thirst rising), a cycle
# every ~15 s and ~700 game ticks; justice.prisoners empty (an empty Lua table: {}).
LIVE = [(35617, 1200), (36935, 1900), (38292, 2600), (39500, 3300), (40800, 4000), (42000, 4700)]


@test("live C: chained, off the jail list (empty prisoners) -> no release proposed, the carried water said")
def _():
    mem = Memory()
    n = 0
    for i, (timer, tick) in enumerate(LIVE):
        props, notes = run(state(timer, tick, 1000.0 + 15 * i, prisoners={}), mem)
        n += len(releases(props))
        refuse(props, mem, tick)
    assert n == 0, n
    _, notes = run(state(36000, 5000, 2000.0, prisoners=[]), mem)
    assert any("no sentence running" in x for x in notes), notes


@test("live C, the jail list unknown (old report): at most one release, then held in real time; again after the hold")
def _():
    mem = Memory()
    n = 0
    for i, (timer, tick) in enumerate(LIVE):
        props, notes = run(state(timer, tick, 1000.0 + 15 * i), mem)
        n += len(releases(props))
        refuse(props, mem, tick)
    assert n == 1, n
    assert any("refused to let them go lately" in x for x in notes), notes
    # a game day passed but not 30 real minutes: still held
    props, _ = run(state(43000, 1200 + 2000, 1000.0 + 600), mem)
    assert not releases(props)
    # both passed: asked again
    props, _ = run(state(43000, 1200 + 3000, 1000.0 + 3600), mem)
    assert len(releases(props)) == 1


@test("a release the bridge carried out is not held")
def _():
    mem = Memory()
    props, _ = run(state(40000, 1200, 1000.0), mem)
    assert len(releases(props)) == 1
    PT.note_thirst(releases(props)[0], {"ok": True, "released": 1}, mem, 1200)
    props, _ = run(state(40000, 1900, 1015.0), mem)          # the 600-tick retry passed
    assert len(releases(props)) == 1


@test("chained off the list with no bucket: buckets made; dehydrated: Needs you, still no release")
def _():
    mem = Memory()
    props, _ = run(state(40000, 1200, 1000.0, prisoners=[], buckets=0), mem)
    assert [p.action for p in props] == [{"type": "work_order", "recipe": "wooden_bucket",
                                          "amount": int(PLANNER_CONFIG.get("g2_thirst_buckets", 3))}], props
    props, notes = run(state(52000, 1300, 1010.0, prisoners=[]), mem)
    assert not releases(props)
    assert any("dehydrated in chains with no sentence" in x for x in notes), notes


@test("a killer chained in an AI cell is never released, on the jail list or not")
def _():
    for pr, jailed in (([{"id": ILRAL, "days": 30}], 30), (None, None), ([], None)):
        mem = Memory()
        props, notes = run(state(52000, 1200, 1000.0, prisoners=pr, jailed=jailed, cell="killer"), mem)
        assert not releases(props), (pr, props)
        assert any("cell" in x for x in notes), notes
    act, words = PT._remedy_old({"reason": "chained", "id": 9, "timer": 60000, "cell": "moon"}, {},
                                dict(PLANNER_CONFIG), PT._existing([]))
    assert act is None and "moon cell" in words, (act, words)


@test("a dwarf on the jail list is let go as before (thirst's jailed, or justice.prisoners)")
def _():
    for pr, jailed in (([{"id": ILRAL, "days": 30}], None), ([], 30), (None, None)):
        props, _ = run(state(40000, 1200, 1000.0, prisoners=pr, jailed=jailed), Memory())
        assert [p.action for p in releases(props)] == [{"type": "release_prisoners", "ids": [ILRAL]}], (pr, props)
    # the list cut at 20: unknown, asked as before
    full = [{"id": 100 + i, "days": 9} for i in range(PT.PRISONERS_LISTED)]
    props, _ = run(state(40000, 1200, 1000.0, prisoners=full), Memory())
    assert len(releases(props)) == 1
    assert PT.off_jail_list({"justice": {"prisoners": {}}}, {"id": 1}) is True
    assert PT.off_jail_list({}, {"id": 1}) is False


@test("another rule's release refused does not hold the thirst rule's")
def _():
    mem = Memory()
    other = Proposal("prisoners_water", {"type": "release_prisoners", "ids": [ILRAL]}, "x", 1)
    PT.note_thirst(other, {"ok": False, "error": "no citizen"}, mem, 1200)
    props, _ = run(state(40000, 1200, 1000.0), mem)
    assert len(releases(props)) == 1


# ---- the bridge -----------------------------------------------------------------------------

def _harness() -> str:
    tree = ast.parse((ROOT / "tests" / "test_bridge_memory.py").read_text(encoding="utf-8"))
    return next(n.value.value for n in tree.body
                if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "HARNESS")


def _bridge(scripts: bool):
    lua = LuaRuntime(unpack_returned_tuples=True)
    H = lua.execute(_harness(), (ROOT / "lua" / "ai-bridge.lua").read_text(encoding="utf-8"), str(ROOT / "lua"))
    M = H.module()
    return lua.execute(r"""
    local M, H, scripts = ...
    local df, dfhack = H.df, H.dfhack
    local units = {[1] = {id = 1}, [2] = {id = 2}, [3] = {id = 3}}
    df.unit = {find = function(id) return units[id] end}
    dfhack.units = {isCitizen = function(u) return true end, isDead = function(u) return false end,
                    getReadableName = function(u) return 'dwarf ' .. u.id end}
    dfhack.df2utf = function(s) return s end
    if scripts then
        H.scripts = H.scripts or {}
        H.scripts['ai-killers'] = {state = function() return {cells = {['1'] = {zone = 5}}} end}
        H.scripts['ai-threats'] = {load_state = function() return {cells = {['2'] = {zone = 6}}} end}
    end
    local pun = {{criminal = units[1], prison_counter = 3000}, {criminal = units[2], prison_counter = 3000},
                 {criminal = units[3], prison_counter = 3000}}
    df.global.plotinfo.punishments = pun
    local act = M.ACTIONS.release_prisoners
    local killer = act({ids = {1}})
    local r = act({})
    df.global.plotinfo.punishments = {}
    local none = act({ids = {9}})
    return killer.ok, tostring(killer.error), r.ok, r.released, pun[1].prison_counter, pun[2].prison_counter,
           pun[3].prison_counter, tostring(none.error)
    """, M, H, scripts)


@test("bridge: a killer's or a were's sentence is kept; the others let go; chained with no sentence: said plainly")
def _():
    need_lua()
    k_ok, k_err, ok, n, c1, c2, c3, none = _bridge(True)
    assert k_ok is False and "AI cell" in k_err, k_err
    assert ok and n == 1 and (c1, c2, c3) == (3000, 3000, 1), (ok, n, c1, c2, c3)
    assert "chained with no sentence" in none, none
    # no cell scripts readable: as before (all let go)
    k_ok, _, ok, n, c1, c2, c3, _ = _bridge(False)
    assert k_ok is True and (c1, c2, c3) == (1, 1, 1), (k_ok, c1, c2, c3)


if __name__ == "__main__":
    finish()
