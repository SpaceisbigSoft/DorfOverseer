"""(0.118, the joined whole) The harvest left to the farmers alone, and who is let go for one who mends in the digging crew.

    python tests/test_118b_work_crew.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test, test  # noqa: E402

import test_110_dig_crew as DC  # noqa: E402
import test_118_hands_work as HW  # noqa: E402
import test_118_minds_sums as MS  # noqa: E402
from features import f_dig_crew as F  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG, abs_tick  # noqa: E402

CFG = dict(PLANNER_CONFIG)
lua_test = make_test(before=DC.need)


@lua_test("harvest: the crew sent back because food is short, or nobody left in it: everybody harvests again")
def _():
    for end in ("E.let_all_go(G.tick + 3 * 1200)",                       # (ai-werecells miners_free)
                "for i = 1, 6 do G.u[i].military.squad_id = 3 end"):
        lua, G = HW.field()
        lua.execute(HW.AT)
        assert G.order == 0
        lua.execute(end + " E.ensure()")
        assert len(lua.eval("E.record().ids")) == 0 and G.order == 1, end
        assert lua.eval("E.section().harvest.set") is False
        rest = lua.eval("E.record().harvest.rest")
        assert rest and rest > G.tick, "not taken again at the next look"


@test("harvest: with drink or meals short everybody harvests, the crew of one too; farmers alone only with half as much again; unread stocks change nothing")
def _():
    def ask(told, drink=1400, meals=1200, size=4, **kw):
        s = DC.state(crew=size, stocks={"drink": drink, "prepared_meals": meals}, **kw)
        s["dig_crew"]["harvest"] = {"on": told}
        m, ps = Memory(), []
        m.ext["dig_crew"] = {}
        F.crew_rule(s, SimpleNamespace(memory=m, cfg=CFG, now=abs_tick(s)), ps, [])
        return [p.action.get("harvest") for p in ps if p.rule == F.RULE and p.action["size"]]
    line = 105 * CFG["urgent_meals_per_dwarf"]
    assert ask(False) == [True] and ask(True) == []
    assert ask(True, meals=line * 1.2) == [] and ask(False, meals=line * 1.2) == []
    # (meals short, food of every kind in store: one digs on, 0.117)
    rich = {"drink": 1400, "prepared_meals": line * 0.8, "food": 4000, "plants": 2000, "meat": 2000, "fish": 0}
    s = DC.state(crew=4, stocks=rich)
    s["dig_crew"]["harvest"] = {"on": True}
    m, ps = Memory(), []
    m.ext["dig_crew"] = {}
    F.crew_rule(s, SimpleNamespace(memory=m, cfg=CFG, now=abs_tick(s)), ps, [])
    assert [p.action for p in ps if p.rule == F.RULE] == [{"type": "dig_crew", "size": 1, "harvest": False}], [p.action for p in ps]
    s = DC.state(crew=4, stocks={"drink": 1400})
    for told in (True, False):
        s["dig_crew"]["harvest"] = {"on": told}
        ps = []
        F.crew_rule(s, SimpleNamespace(memory=m, cfg=CFG, now=abs_tick(s)), ps, [])
        assert [p.action for p in ps if p.rule == F.RULE] == [], ps


@lua_test("mend: the fort's last planter is refused before anybody of the crew is let go or their lighter days end")
def _():
    lua, G, act, ids = MS.world()
    lua.execute("for _ = 1, 2 do G.details[2].assigned_units:erase(0) end for _, u in ipairs(G.list()) do G.recompute(u) end")
    act(2)
    assert G.labs(5).find("PLANT") >= 0 and not any("PLANT" in G.labs(i) for i in (3, 4, 6))
    G.sad(5, 40000, 1)
    lua.execute("G.quiet[5] = true")
    was = lua.eval("G.site[E.KEY].at['2']")
    r = lua.eval("E.act({mend = 5})")
    assert r.rejected and ids() == [1, 2] and G.quiet[5] is True, (dict(r), ids())
    assert lua.eval("G.site[E.KEY].at['2']") == was
    assert lua.eval("E.act({mend = 5, dry_run = true})").rejected


if __name__ == "__main__":
    finish()
