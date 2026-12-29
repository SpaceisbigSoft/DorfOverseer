"""(0.119) A gate broken unsets GATES.scanned: till the next scan nobody was "inside the fort", just as they came in by it.

The old map of the inside holds till the new one; with no map at all the answer is "not known", never "clear".

    python3 tests/test_119_gate_gone_map.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

need_lua()
_src = (ROOT / "tests" / "test_item2_gate_near_bridge.py").read_text(encoding="utf-8")
R = {"__file__": str(ROOT / "tests" / "test_item2_gate_near_bridge.py"), "__name__": "rig"}
exec(compile(_src[:_src.index("\ndef close(E)")], "rig", "exec"), R)
LUA, t, unit, rig = R["LUA"], R["t"], R["unit"], R["bridge_rig"]
import planner_siege_watch as SW  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402

FACTS = (ROOT / "lua" / "ai-threat-facts.lua").read_text(encoding="utf-8")
FACTS = FACTS[FACTS.index("function add_facts"):FACTS.index("-- (r34b) A were by its curse")]


def world():
    """a goblin and a dwarf 40 tiles within the walls, a dwarf outside"""
    E, G = rig()
    G.units = t({})
    E.df["global"].world.units.active = G.units
    E.dfhack.units.isAlive = LUA.eval("function(u) return not u.dead end")
    E.GATES.inside = t({E.key(150, 149, 171): True, E.key(151, 149, 171): True})
    E.GATES.scanned = True
    E.dfhack.units.isVisitor = LUA.eval("function() return false end")
    gob = unit(G, 150, 149, 171, own=False, danger=True)
    unit(G, 151, 149, 171)
    unit(G, 60, 149, 171)
    E.dfhack.units.getCitizens = LUA.eval("""function(G) return function() local o = {}
        for i = 1, #G.units do if G.units[i].citizen then o[#o + 1] = G.units[i] end end return o end end""")(G)
    return E, gob


def row(E, u):
    return LUA.eval("""function(body, G, u)
        local env = setmetatable({raw_facts = function() return {} end, body_facts = function() return {} end,
            reqscript = function(n) if n == 'ai-gates' then return G end error(n) end}, {__index = _G})
        assert(load(body, 'facts', 't', env))()
        return env.add_facts({invader = true}, u) end""")(FACTS, E, u)


@test("a gate breaks, the entrances not mapped yet: the goblin inside is still inside, for the gates and for the report")
def _():
    E, gob = world()
    for scanned in (True, False):
        E.GATES.scanned = scanned
        E.GATES.gone_ids = t({} if scanned else {9: True})
        assert E.inside_fort(gob.pos) is True, scanned
        assert list(E.intruders_inside().values()) == [gob.id]
        r = row(E, gob)
        assert r.in_fort is True and r.in_fort_unread is None
        assert E.visitors_outside() == 0 and E.citizens_outside() == 1


@test("the report's row says who is out by the old map too")
def _():
    src = (ROOT / "lua" / "ai-gates-wings.lua").read_text(encoding="utf-8")
    line = next(x for x in src.splitlines() if x.strip().startswith("citizens_outside ="))
    f = LUA.eval("function(l) return assert(load('GATES, citizens_outside = ... return {' .. l .. '\\n}')) end")(line)
    out = LUA.eval("function() return 3 end")
    assert f(t({"scanned": False, "inside": t({1: True})}), out).citizens_outside == 3
    assert f(t({"scanned": False}), out).citizens_outside is None


@test("no map at all (just loaded): not known, and said so")
def _():
    E, gob = world()
    E.GATES.scanned, E.GATES.inside = False, None
    assert E.inside_fort(gob.pos) is None and E.intruders_inside() is None
    r = row(E, gob)
    assert r.in_fort is None and r.in_fort_unread is True


@test("the brain: a breach is not over because the map is not read; it is once they are seen outside")
def _():
    def state(tick, **k):
        rows = [{"id": i, "invader": True, "name": f"Goblin {i}", **k} for i in range(1, 6)]
        return {"date": {"year": 250, "tick": tick}, "dwarves": {"total": 90}, "entrances": {"entrances": []},
                "military": {"squads": []}, "others_on_map": {"threats": rows}}
    m = Memory()

    def breach(tick, **k):
        SW.note_siege_watch(state(tick, **k), m, PLANNER_CONFIG)
        said = [e for e in SW.siege_journal(m) if e["what"] == "siege_breach"]
        return len(said)
    assert breach(1000, in_fort=True) == 1
    assert breach(1500, in_fort_unread=True) == 0
    assert breach(3000, in_fort=True) == 0, "the same breach, not a new one a day after it was 'clear'"
    assert breach(3500) == 0
    assert breach(5000, in_fort=True) == 1, "seen out a whole day: a new one"


finish()
