"""(0.111) What the outside reader found between the merged branches: caverns, stone, ore, carrying, the lent drill rooms.

    python tests/test_111_mend_cavern.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import test_110_orders_crew as OC  # noqa: E402
import test_1092_carry as RC  # noqa: E402
import test_111_hands_work as HW  # noqa: E402
import planner_bench_crew as C  # noqa: E402
import planner_carry as PC  # noqa: E402
from planner import note_cycle  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG as CFG, abs_tick  # noqa: E402
from test_110_caverns_open import Fort  # noqa: E402
from test_111_stone_reach import fort  # noqa: E402


@test("a save the brain has told nothing yet: `apart` is off, the other switches on; told on it stays on, told off it is off")
def _():
    f = Fort()
    W, told = f.W.mods["ai-cavern-ways"], lambda **k: f.lua.table_from(k)
    assert W.switch("apart") is False and W.switch("open") is True
    W.set_switches(told(open=False), False)
    assert W.switch("apart") is False and W.switch("open") is False
    W.set_switches(told(open=True, apart=True), False)
    assert W.switch("apart") is True and W.switch("open") is True
    W.set_switches(told(apart=False), False)
    assert W.switch("apart") is False


def carry(c):
    p, n = [], []
    PC.carry_rule({"carry": c, "civ_alert": False}, NS(cfg=CFG), p, n)
    return [x.action for x in p], n


@test("brain: six places held by promised goods and shops together: no more asked; promised goods that never move leave them to the shops")
def _():
    c = {"waiting": 6, "by": {"powder": 6}, "show": 0, "held": 4, "shop": {"waiting": 25, "held": 2}}
    assert carry(c) == ([], [])
    assert carry({**c, "held": 3, "shop": {"waiting": 25, "held": 0}})[0] == [{"type": "carry_first", "shops": True}]
    acts, notes = carry({**c, "held": 6, "gone": 9, "came": 0, "shop": {"waiting": 25, "held": 0}})
    assert acts == [{"type": "carry_first", "shops": True, "goods": False}] and "left to the haulers" in notes[0], (acts, notes)


@test("lua: carry_first with goods = false takes the workshops' jobs alone")
def _():
    env, W, first = RC.game()
    env.dfhack["items"].getHolderBuilding = lambda it: NS(getType=lambda *a: 2) if it.shop else None
    env.df.building_type = NS(Workshop=2)
    W.add(1, "BAG", 5)
    W.add(2, "TOY", 5, "StoreItemInStockpile")
    W["items"][102].shop = True
    assert list(first(shops=True, goods=False)["what"].values()) == ["shop"]
    assert first(shops=True).asked == 2


@test("brain: a squad that drills in no room is asked once, then the next one's turn comes; another refusal changes nothing")
def _():
    m, on = OC.army(), {**CFG, "orders_turns_work_on": True}
    s = OC.war(201)
    s["bench_crew"].update(ready={"n": 0}, freed=[])
    ids = [q["id"] for q in s["military"]["squads"][:2]]
    for q in s["military"]["squads"][:2]:
        q["routine"] = "Ready"
        C.record({"type": "squad_routine", "squad_id": q["id"], "work": True}, {"ok": True}, m, abs_tick(s) - 1200)
    ask = lambda: [q.action["squad_id"] for q in OC.turn(s, m, cfg=on) if q.rule == "bench_free"]        # noqa: E731
    a = {"type": "bench_free", "squad_id": ids[0]}
    assert ask() == [ids[0]]
    C.record(a, {"ok": False, "rejected": True, "error": "the fort is halted"}, m, abs_tick(s))
    assert ask() == [ids[0]]
    C.record(a, {"ok": False, "rejected": True, "error": "bench_free: it trains in no room"}, m, abs_tick(s))
    assert ask() == [ids[1]]


@test("lua: the game takes no room away: the squad is not on record as having lent it")
def _():
    _G, E, _act, lua = OC.world()
    lua.execute(HW.ROOMS)
    use = E.GAME.use
    lua.execute("E.GAME.use = function() error('no') end")
    r = E.act_free(lua.table_from({"squad_id": 1}))
    assert r.ok is False and not E.freed(1, 50)
    E.GAME.use = use
    assert E.act_free(lua.table_from({"squad_id": 1})).ok and E.freed(1, 50)


@test("2 boulders in reach, 20 more later, refused though they had lain there: all 22 are left out, not 2; refused the day they came: 2")
def _():
    def stone(m, day, reach, refused=None):
        s = fort(day=day, usable=30, reach=reach, refused=refused)
        note_cycle(s, m)
        return s["stone_use"]["usable"]
    m = Memory()
    stone(m, 100, 2)
    assert stone(m, 110, 22) == 22
    assert stone(m, 111, 22, 110) == 20, "fresh stone was not what they turned down"
    assert stone(m, 113, 22, 112) == 0
    m = Memory()
    stone(m, 100, 2)
    for d in range(110, 120):
        stone(m, d, 12 + d - 110)
    assert stone(m, 120, 22, 120) <= 10, "stone that comes a little each day is followed too"


@test("all ore lies in forbidden bins (the bridge's list empty): none is in stock; a bridge that didn't count: as it was")
def _():
    ind = {"ore_stock": 24, "ore_stock_by": {"MAGNETITE": {"n": 24, "metals": ["IRON"]}}}
    for word, left in (({"ore": []}, []), ({"ore": {}}, []), ({"rough": {}}, ["MAGNETITE"])):
        s = fort(industry=dict(ind), stock_word=word)
        note_cycle(s, Memory())
        assert list(s["industry"]["ore_stock_by"]) == left and s["industry"]["ore_stock"] == (24 if left else 0), (word, s["industry"])


@test("checked and right as it was: coal turned down stays out, however often the same report is read")
def _():
    m = Memory()
    econ = {"COAL_BITUMINOUS": {"n": 10, "reach": 6, "fuel": "coke_bituminous"}}
    s = fort(econ=econ)
    now = abs_tick(s)
    m.ext["stock_word"] = {"heaps": {"coal:COAL_BITUMINOUS": {"dead": 4, "at": now - 10, "until": now + 9999, "times": 1, "why": ""}}}
    for _i in range(3):
        note_cycle(s, m)
        assert s["stone_use"]["economic"]["COAL_BITUMINOUS"]["n"] == 2, s["stone_use"]


if __name__ == "__main__":
    finish()
