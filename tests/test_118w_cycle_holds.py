"""(0.118w, cycle) The third reading's true findings on the overseer's holds.

    python tests/test_118w_cycle_holds.py

  * the alarm kept for a great danger past 60 days never looked at the fort's arms again;
  * a melee squad stayed on a fire breather because crossbows were on it too;
  * the squads of a dropped sortie counted as busy for the enemy inside;
  * one gatehouse asked for kept every other door-only way in without a drawbridge;
  * a fire beside the dwarves was no reason for the urgent pace.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import planner_holdfast as HF  # noqa: E402
import planner_war_hold as WH  # noqa: E402
import test_holdfast as TH  # noqa: E402
import test_x4_war_hold as TX  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import Proposal  # noqa: E402
from urgent_pace import reasons  # noqa: E402

CFG, DAY = TH.CFG, 1200


@test("61 days of alarm for a titan among the dwarves, the squads strong by now: the all-out attack goes, and is still on "
      "at the next look; weak, or the Rules say never: the alarm is kept as before")
def _():
    s, m = TX.long_alarm([TX.titan()], [TX.xbows(500.0)], days=61, inside=[20001])
    uf = WH.unfought(s, m, CFG, [20001])
    assert uf["mode"] == "fight", uf
    p, _n = TX.plan(s, m)
    assert [x for x in p if 20001 in (x.action.get("kill") or [])], "nobody sent"
    assert not TX.offs(p)
    assert WH.unfought(s, m, CFG, [20001])["mode"] == "fight", "ended before the order was seen"
    s["date"]["tick"] += 2 * DAY
    assert WH.unfought(s, m, CFG, [20001])["mode"] == "keep", "nobody went in two days"
    s, m = TX.long_alarm([TX.titan()], [TX.xbows(0.5)], days=61, inside=[20001])
    assert WH.unfought(s, m, CFG, [20001])["mode"] == "keep"
    s, m = TX.long_alarm([TX.titan()], [TX.xbows(500.0)], days=61, inside=[20001])
    s["settings"]["attack_policy"] = "never"
    assert WH.unfought(s, m, CFG, [20001])["mode"] == "keep"


@test("a melee squad on a fire breather is let back though crossbows are on it too; the crossbows are held")
def _():
    s, m, q, t = TX.c_fort()
    t["fire_breather"] = True
    xb = TX.xbows(80.0)
    xb.update(id=186, ai_orders=1, kill_ids=[t["id"]])
    s["military"]["squads"].append(xb)
    m.kill_sent_at["186"] = m.kill_sent_at["185"]
    back = [Proposal("squad_recall", {"type": "squad_orders", "squad_id": i, "clear": True}, "back", 0) for i in (185, 186)]
    out = WH._recall_filter(s, m, CFG, back, [])
    assert [p.action["squad_id"] for p in out] == [185], [p.action for p in out]


@test("a sortie dropped as too weak: its squad is free for the enemy inside")
def _():
    far = TH.goblin(i=7000, y=60, size=60_000_000)
    s = TH.fort([far, TH.goblin()], [TH.sq(11, 40), TH.sq(12, 3)], intruders_inside=[6000])
    ps = [Proposal("squad_attack", {"type": "squad_orders", "squad_id": 11, "kill": [7000]}, "out", 0),
          Proposal("squad_attack", {"type": "squad_orders", "squad_id": 12, "kill": [6000]}, "in", 0)]
    out = HF._squad_matchup_filter(s, Memory(), CFG, ps, [])
    assert [(p.action["squad_id"], p.action["kill"]) for p in out] == [(11, [6000])], [p.action for p in out]


@test("a gatehouse already asked for: the other door-only way in still gets its drawbridge, and no second gatehouse")
def _():
    stair = TH.gate(2, 131, 126, z=165, kinds=("hatch",), lid=True, gatehouse="possible")
    s = TH.fort([TH.titan()], [], ents=[stair, TH.gate(3, 31, 140)], citizens_outside=0, stranded=[])
    props = [Proposal("gatehouse", {"type": "build_gatehouse", "entrance_id": 2}, "a fortified fort", 6)]
    HF._destroyer_gate_rule(s, CFG, props, [], Memory())
    assert [(p.action["type"], p.action["entrance_id"]) for p in props] == [("build_gatehouse", 2), ("fortify_entrance", 3)], \
        [p.action for p in props]


@test("reasons: a fire near the dwarves, burning grass too; not one far off or unread")
def _():
    def at(*near):
        return {"threats": {"fire": {"fires": len(near), "spots": [{"x": 1, "y": 1, "z": 1, "near": n} for n in near]}}}
    assert reasons(at(33, 8)) == {"fire": 1}, reasons(at(33, 8))
    assert reasons(at(33)) == {} and reasons(at(None)) == {} and reasons({"threats": None}) == {}


if __name__ == "__main__":
    finish()
