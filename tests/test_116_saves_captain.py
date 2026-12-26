"""(0.116 saves) The miserable captain of a guard of three or four: civilians join first, he goes home, the army stays as large.

    python tests/test_116_saves_captain.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

P = {"__file__": str(ROOT / "tests" / "test_113_mend_people.py"), "__name__": "o"}
exec((ROOT / "tests" / "test_113_mend_people.py").read_text(encoding="utf-8").split("\n@test(")[0], P)
FR = {"__file__": str(ROOT / "tests" / "test_113_friends_table.py"), "__name__": "o"}
_src = (ROOT / "tests" / "test_113_friends_table.py").read_text(encoding="utf-8")
exec(_src.split("\n@test(")[0], FR)
exec(_src[_src.index("def report("):_src.index("def rec(")], FR)

# the soldiers counted, not said; LEAST: the fewest there were at any moment; CIVIL: the civilians who may be drafted
ARMY = """
  CIVIL, LEAST, ASKED = {21, 22}, 99, 0
  for _, id in ipairs(CIVIL) do DWARF(id, 4) HF[100 + id].id = 100 + id HF[100 + id].entity_links = LINKS{} end
  ARMY = function() local n = 0 for _, u in pairs(UNITS) do if u.military.squad_id ~= -1 then n = n + 1 end end return n end
  local old = ENV.reqscript
  ENV.reqscript = function(name)
    local m = old(name)
    if name == 'ai-feat-homes' then return {soldiers = ARMY, MIN_SOLDIERS = 3, unquiet = m.unquiet} end
    if name == 'ai-military' then return {draft_bar = m.draft_bar, seat_leader = m.seat_leader,
      fill = function(sid, n, _txt, _avoid, _strict, _keen, probe)
        ASKED = n
        if #CIVIL == 0 then return {ok = false, error = 'no suitable dwarves could be added'} end
        if probe then return {ok = true, probe = true, unit_id = CIVIL[1]} end
        local added = {}
        for i = 1, math.min(n, #CIVIL) do
          ENV.dfhack.military.addToSquad(CIVIL[i], sid, 5 + i)
          table.insert(added, {unit_id = CIVIL[i], name = 'd' .. CIVIL[i]})
        end
        return {ok = true, added = added}
      end} end
    return m
  end
  local M = ENV.dfhack.military
  for i = 6, 9 do SQ.positions[i] = {occupant = -1} end
  local out = M.removeFromSquad
  M.removeFromSquad = function(i) local r = out(i) LEAST = math.min(LEAST, ARMY()) return r end
"""


def world(men):
    """The captain (1), his deputy (5) and others, so many soldiers in all; two civilians."""
    rt = P["captain"]()
    rt.execute(ARMY)
    rt.execute("for _, id in ipairs({4, 2}) do if ARMY() > %d then ENV.dfhack.military.removeFromSquad(id) UNITS[id] = nil end end LEAST = 99" % men)
    assert rt.eval("ARMY()") == men
    return rt


GO = " local r = ENV.captain_relief({unit_id = 1, skill = 5, stand_in = 5 - ARMY()}) return r.ok, UNITS[1].military.squad_id, SQ.positions[0].occupant, ARMY(), LEAST, ASKED"


@test("four soldiers: one civilian joins, the captain goes home, four stand after it and never under three; three soldiers: the same with two")
def _():
    assert world(4).execute(GO) == (True, -1, 105, 4, 3, 1)
    assert world(3).execute(GO) == (True, -1, 105, 3, 3, 2)


@test("no civilian to join, or the change refused half way: all as it was, nobody drafted for good")
def _():
    for how in ("CIVIL = {}", "REFUSES = 5", "KEEPS = 1"):
        got = world(4).execute(how + GO)
        assert got[:4] == (False, 7, 101, 4) and got[4] >= 3, (how, got)
    for men in (3, 4):
        dry = world(men).execute("local r = ENV.captain_relief({unit_id = 1, stand_in = 5 - ARMY(), dry_run = true}) return r.ok, r.stand_in, ARMY()")
        assert dry == (True, 5 - men, men), dry
    assert world(4).execute("CIVIL = {} local r = ENV.captain_relief({unit_id = 1, stand_in = 5 - ARMY(), dry_run = true}) return r.ok, r.waiting") == (False, True)


from planner_core import PLANNER_CONFIG  # noqa: E402

CFG = {**PLANNER_CONFIG, **FR["CFG"]}


@test("the planner asks for him in a guard of three or four too, with who joins; not under three, nor while others leave")
def _():
    from planner_core import Proposal
    for men, join in ((2, None), (3, 2), (4, 1), (5, 0), (40, 0)):
        s, m, p = FR["report"](), FR["Mem"](), []
        s["needs"]["stressed"] = [{"id": 5, "stress": "miserable", "squad": True, "leader": True, "stress_now": 6}]
        s["military"]["soldiers"], s["dwarves"]["adults"] = men, 100
        FR["F"].captain(s, m, CFG, p)
        assert [x.action.get("stand_in", 0) for x in p] == ([] if join is None else [join]), (men, p)
        if men == 4:
            p = [Proposal("stress_danger", {"type": "stress_release", "unit_id": 9}, "r", 2)]
            FR["F"].captain(s, FR["Mem"](), CFG, p)
            assert len(p) == 1, p


if __name__ == "__main__":
    finish()
