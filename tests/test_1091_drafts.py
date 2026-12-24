"""(0.109.1 drafts) Nobody drafted into a fight, the raid's soldiers counted, a
changed were no berserk citizen (brain/planner_draft_fight.py; the night of 24 Dec).

    python tests/test_1091_drafts.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import planner_draft_fight as DF  # noqa: E402
import planner_tantrums as PT  # noqa: E402
from digest import normalize  # noqa: E402
from planner import Memory, PLANNER_CONFIG, plan  # noqa: E402
from planner_core import Proposal, abs_tick  # noqa: E402
from planner_military import soldiers_wanted  # noqa: E402

CFG = dict(PLANNER_CONFIG)
DAY = 1200
BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))


def squad(sid, n, held=None, **kw):
    return dict({"id": sid, "name": f"Squad {sid}", "members": n, "size": 10, "leader": True, "uniform": True,
                 "routine": "Staggered training", "orders": 0, "ai_orders": 0,
                 "power": {"power": 20.0 * n, "armed": n, "in_hand": n if held is None else held,
                           "weapons": {"axe": n if held is None else held}}}, **kw)


def fort(squads, total=105, adults=101, away=0, threats=()):
    """The War-hold: Militarism 150 (Extreme) asks 65% of the citizens."""
    s = copy.deepcopy(BASE)
    s["settings"]["traits"] = {"militarism": 150}
    s["dwarves"].update(total=total, adults=adults, idle_adults=0)
    s["needs"] = {"needs": {}, "stressed": []}
    s["others_on_map"]["threats"] = list(threats)
    s["others_on_map"]["threats_that_can_reach_dwarves"] = sum(1 for t in threats if t.get("can_reach_dwarves"))
    s["military"]["squads"] = copy.deepcopy(squads)
    s["military"]["soldiers"] = sum(q["members"] for q in squads)
    s["military"]["gear"] = {}
    s["missions"] = {"squads": [{"id": q["id"], "members": q["members"], "away": q["members"] if i < away else 0}
                                for i, q in enumerate(squads)]}
    return normalize(s)


GOBLIN = {"id": 77, "name": "Ngokang, Goblin", "invader": True, "can_reach_dwarves": True, "size": 60000,
          "distance_to_nearest_dwarf": 12, "layer": "surface"}
SPARROW = {"id": 78, "name": "Agitated Giant Sparrow", "animal": True, "agitated": True, "flier": True,
           "can_reach_dwarves": None, "distance_to_nearest_dwarf": 9, "size": 9000, "layer": "surface"}


def by(p, rule):
    return [x for x in p if x.rule == rule]


def seven(last=5):
    return [squad(200 + i, 10) for i in range(6)] + [squad(206, last)]


@test("A: 20 of 66 away on a raid: no trim (it was '66 soldiers, the fort wants 52'); the same number wanted home or away")
def _():
    sq = seven(6)
    home, out = fort(sq), fort(sq, total=85, adults=81, away=2)
    assert soldiers_wanted(out, 85, CFG) == soldiers_wanted(home, 105, CFG) >= 66, soldiers_wanted(out, 85, CFG)
    assert not by(plan(out, Memory())[0], "squad_trim")
    # 105 citizens, none away, truly over the wanted number: still trimmed
    many = [squad(200 + i, 10) for i in range(9)]
    assert by(plan(fort(many), Memory())[0], "squad_trim")
    # the missions unread: who is away isn't known: no trim
    s = fort(many)
    s.setdefault("_errors", {})["missions"] = "x"
    assert not by(plan(s, Memory())[0], "squad_trim")


@test("F 05:40: enemy in reach: no fill, no new squad, said; quiet: the fill as before")
def _():
    s = fort(seven())
    assert by(plan(s, Memory())[0], "squad_fill")
    p, notes = plan(fort(seven(), threats=[GOBLIN]), Memory())[:2]
    assert not by(p, "squad_fill") and not by(p, "squad_make"), [x.reason for x in p]
    assert any("nobody is drafted while 1 enemy(s) can reach" in n for n in notes), notes
    full = [squad(200 + i, 10) for i in range(6)]
    assert by(plan(fort(full), Memory())[0], "squad_make")
    assert not by(plan(fort(full, threats=[GOBLIN]), Memory())[0], "squad_make")


@test("off by its switch; an agitated flier near holds it, one far off does not")
def _():
    off = dict(CFG, gear_draft_hold_on=False)
    assert DF.draft_hold(fort(seven(), threats=[GOBLIN]), None, off, 65) == ""
    assert DF.draft_hold(fort(seven(), threats=[SPARROW]), None, CFG, 65)
    assert not DF.draft_hold(fort(seven(), threats=[dict(SPARROW, distance_to_nearest_dwarf=80)]), None, CFG, 65)


@test("below the guard of 3 the draft goes on, but never into the squad sent to kill")
def _():
    s = fort([squad(200, 2)], threats=[GOBLIN])
    assert DF.draft_hold(s, None, CFG, 2) == ""
    assert by(plan(fort([squad(200, 2)], threats=[SPARROW]), Memory())[0], "squad_fill")
    out = squad(200, 2, ai_orders=1, orders=1, kill_ids=[77])
    p, notes = plan(fort([out], threats=[GOBLIN]), Memory())[:2]
    assert not by(p, "squad_fill") and not by(p, "squad_make"), [x.reason for x in p]
    assert any("out to kill" in n for n in notes), notes


@test("out_ids: a kill order standing or given this cycle, a hunt; not a station")
def _():
    sq = [squad(1, 5, kill_ids=[9], ai_orders=1), squad(2, 5), squad(3, 5), squad(4, 5), squad(5, 5)]
    ps = [Proposal("squad_attack", {"type": "squad_orders", "squad_id": 2, "kill": [9]}, "", 0),
          Proposal("hunt", {"type": "hunt_send", "squad_ids": [3], "target_id": 9}, "", 3),
          Proposal("squad_attack", {"type": "squad_station", "squad_id": 4}, "", 0),
          Proposal("squad_recall", {"type": "squad_orders", "squad_id": 5, "clear": True}, "", 0)]
    assert DF.out_ids(CFG, sq, ps) == {1, 2, 3}
    assert DF.out_ids(dict(CFG, gear_draft_hold_on=False), sq, ps) == set()


@test("the hold lasts a day after the danger, and a danger camped for a month no longer holds it")
def _():
    m = Memory()
    s, quiet = fort(seven(), threats=[GOBLIN]), fort(seven())
    DF.note_hold(s, m, CFG)
    quiet["date"]["tick"] = s["date"]["tick"] + 600
    DF.note_hold(quiet, m, CFG)
    assert "a moment ago" in DF.draft_hold(quiet, m, CFG, 65)
    quiet["date"]["tick"] += DAY
    DF.note_hold(quiet, m, CFG)
    assert DF.draft_hold(quiet, m, CFG, 65) == ""
    m = Memory()
    t0 = s["date"]["tick"]
    for d in range(29):
        s["date"]["tick"] = t0 + d * DAY
        DF.note_hold(s, m, CFG)
        held = DF.draft_hold(s, m, CFG, 65)
        assert bool(held) == (d < 28), (d, held)


@test("the drafted without a weapon stay inside when their squad is sent; no draft lately: the order as it was")
def _():
    import planner_muster
    real, planner_muster._spot = planner_muster._spot, lambda *a: {"x": 1, "y": 2, "z": 3}
    try:
        s, m = fort([squad(205, 9, held=6)]), Memory()

        def run(mem, cfg=CFG):
            p = [Proposal("squad_attack", {"type": "squad_orders", "squad_id": 205, "kill": [77]}, "", 0)]
            DF.fresh_stay(s, mem, cfg, s["military"]["squads"], p)
            return p[0].action.get("stay_at")
        assert run(m) is None
        m.drafted = {"17306": abs_tick(s) - 100}
        assert run(m) == {"x": 1, "y": 2, "z": 3}
        assert run(m, dict(CFG, gear_draft_unarmed_stay_on=False)) is None
        m.drafted = {"17306": abs_tick(s) - 40 * DAY}
        assert run(m) is None
    finally:
        planner_muster._spot = real


@test("a changed were of the fort's own is no berserk citizen: one run once it is over, not one a cycle; a berserk one counts")
def _():
    s, m = fort(seven()), Memory()
    s["hazards"] = {"berserk": [{"id": 5, "name": "Led, Weregiraffe Planter", "changed": True}]}
    t0 = s["date"]["tick"]
    for i in range(4):
        s["date"]["tick"] = t0 + i * DAY
        PT.note_tantrum_book(s, m, [])
        assert PT.mind_break_why(s, m, CFG) is None
    s["hazards"] = {"berserk": []}
    s["date"]["tick"] += DAY
    PT.note_tantrum_book(s, m, [])
    assert "own form" in PT.mind_break_why(s, m, CFG)
    s["date"]["tick"] += DAY
    PT.note_tantrum_book(s, m, [])
    assert PT.mind_break_why(s, m, CFG) is None
    s["hazards"] = {"berserk": [{"id": 5, "changed": True}, {"id": 6, "name": "Sakzul"}]}
    assert PT.mind_break_why(s, m, CFG) == "a citizen gone berserk"


if __name__ == "__main__":
    raise SystemExit(finish())
