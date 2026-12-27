"""(0.118h) A gathering outlives a new kill order at the same army (lua/ai-muster-march.lua let_go). 27 Dec, army 13: 32 of
five squads told to gather at tick 202326, ordered anew at 202662, the party closed at 202690 and never went as one.

    python tests/test_118h_armies_march.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
import test_113_armies_together as T  # noqa: E402

# what ai-military-duty orders() does to a squad: the old order off, the owners told, the new one on
ANEW = """function anew(A, sid, ids)
    SQ[sid].orders:erase(0)
    A.let_go(sid, ids)
    SQ[sid].orders:insert('#', {kill = true, ai = true, units = ids})
end"""


def fight(ids, times=6):
    """The first blow with both squads ordered anew at `ids` every 160 ticks."""
    L, A, g = T.world(T.MEN + T.GOBLINS + "send(1) send(2)\n" + ANEW)
    A.set(L.table(1, 2), L.table(x=6, y=4, z=5))
    for _n in range(times):
        hit = g.play(160, L.eval("{x = 0, y = 4}"), True)
        if isinstance(hit, tuple):
            return hit[1], A, L
        L.globals().anew(A, 1, L.table(*ids))
        L.globals().anew(A, 2, L.table(*ids))
    return g.play(4000, L.eval("{x = 0, y = 4}"), True)[1], A, L


@test("lua: ordered anew at the same army, report after report: they still go as one")
def _():
    n, A, _L = fight((900, 901, 902, 903, 904))
    print(f"      together at the first blow: {n}")
    assert n >= 8 and A.report().parties and A.report().errors == 0, (n, A.report().error)


@test("lua: an order at others, or at none of them alive, is another fight: the squad leaves the party, its orders to the gate go")
def _():
    for ids, dead in (((950,), ""), ((900,), "GOBS[900].dead = true")):
        L, A, _g = T.world(T.MEN + T.GOBLINS + "gob(950, -300, 4) send(1) send(2)\n" + ANEW)
        L.execute("for _, s in pairs(SQ) do local l = {} for _, id in ipairs(s.orders[0] and s.orders[0].units or {}) do "
                  "if id ~= 950 then l[#l + 1] = id end end if s.orders[0] then s.orders[0].units = l end end")
        A.set(L.table(1, 2), L.table(x=6, y=4, z=5))
        L.execute(dead)
        L.globals().anew(A, 1, L.table(*ids))
        assert L.eval("#SQ[1].positions[1].orders") == 0 and L.eval("#SQ[2].positions[1].orders") == 1, ids
        assert list(A.report().parties[1].squads.values()) == [2]


@test("lua: a recall or a berserk's party (no list) takes the squad out as before; the order hands its list on")
def _():
    L, A, _g = T.world(T.MEN + T.GOBLINS + "send(1) send(2)")
    A.set(L.table(1, 2), L.table(x=6, y=4, z=5))
    assert A.let_go(1) == 8
    duty = (ROOT / "lua/ai-military-duty.lua").read_text(encoding="utf-8")
    muster = (ROOT / "lua/ai-feat-muster.lua").read_text(encoding="utf-8")
    assert "others_let_go(squad_id, named)" in duty
    assert re.search(r"function others_let_go\(id, kill\)\s+for .*let_go\(id, kill\)", muster)


finish()
