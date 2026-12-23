"""(R37 item4) A squad stands at a cursed dwarf's door-room cell over the change.

F, 5 Dec: the cursed were held in rooms with a door; each changed, broke out
and killed 1-3 within ~3-5 s, and every squad was sent only after the change.
Now, close to the change, one able squad is stationed at the cell of a cursed
dwarf whose cell is a fallback (not a drawbridge cell), kept there through the
change, and called back once the moon is clearly past. The beast form stays
squad_attack's. brain/planner_moon_guard.py.

    python tests/test_r37_moon_guard.py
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
import planner  # noqa: E402,F401  (the features first: they take their own config keys)
import planner_core as _PC  # noqa: E402
_PC.PLANNER_CONFIG["weres_on"] = False   # (0.106 weres) the behaviour with the switch off; the new one: test_106_weres.py
from planner import Memory, plan  # noqa: E402
import planner_switch  # noqa: E402

BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
CH = [{"phase": 27, "tick": 110290156}]
SPOT = {"x": 50, "y": 60, "z": 120}
T0 = 1_000_000.0


def sq(i, power=60, **kw):
    q = {"id": i, "name": f"Squad {i}", "members": 10, "size": 10, "orders": 0, "ai_orders": 0,
         "power": {"power": power, "melee_power": power, "armed": 10}, "routine": "Constant training"}
    q.update(kw)
    return q


def row(kind="door_fallback", pos=SPOT, **kw):
    r = {"id": 7, "name": "Besmar", "by_syndrome": True, "cell": True, "locked": True, "cell_kind": kind}
    if pos is not None:
        r["cell_pos"] = dict(pos)
    r.update(kw)
    return r


def fort(rows, phase, squads=None, wall=T0, berserk=None):
    s = copy.deepcopy(BASE)
    s["date"]["season"] = "spring"
    s["threats"] = {"were": {"list": rows, "changes": CH, "moon_phase": phase,
                             "cells": [{"unit_id": r["id"], "locked": True, "kind": r.get("cell_kind")} for r in rows]}}
    s["military"]["squads"] = squads if squads is not None else [sq(183), sq(201)]
    s["wall_time"] = wall
    if berserk is not None:
        s["hazards"] = {"berserk": berserk}
    return s


def guards(props):
    return [p for p in props if p.rule == "moon_guard"]


def stations(props):
    return [p for p in guards(props) if p.action.get("type") == "squad_station"]


def went(props, s, m):
    """What select() would book for these proposals: the Switch flips recorded."""
    for p in guards(props):
        planner_switch.note_switch(p, {"ok": True}, s, m)


@test("a fallback (door) cell near the moon: one squad stationed at its cell_pos, priority 1, no kill order")
def _():
    m = Memory()
    s = fort([row()], 26)
    props, _ = plan(s, m)
    st = stations(props)
    assert len(st) == 1, [(p.rule, p.action) for p in guards(props)]
    a = st[0].action
    assert a["squad_id"] in (183, 201) and {k: a[k] for k in ("x", "y", "z")} == SPOT, a
    assert st[0].priority == 1 and "only the beast is fought" in st[0].reason
    assert not [p for p in props if 7 in (p.action.get("kill") or [])]          # never at the dwarf
    assert m.moon_guard["7"]["squad_id"] == a["squad_id"]


@test("the cell record's own kind and position serve when the row has no cell_kind/cell_pos")
def _():
    r = {"id": 7, "name": "Besmar", "by_syndrome": True, "cell": True, "locked": True}
    s = fort([r], 27)
    s["threats"]["were"]["cells"] = [{"unit_id": 7, "locked": True, "kind": "bedroom", **SPOT}]
    st = stations(plan(s, Memory())[0])
    assert st and {k: st[0].action[k] for k in ("x", "y", "z")} == SPOT, st
    # no position anywhere: nothing
    s["threats"]["were"]["cells"] = [{"unit_id": 7, "locked": True, "kind": "bedroom"}]
    props, notes = plan(s, Memory())
    assert not stations(props) and any("its place is not known" in n for n in notes), notes


@test("a drawbridge cell (cell_kind were): never a station, near the moon or not")
def _():
    for ph in (26, 27, 0):
        assert not stations(plan(fort([row(kind="were")], ph), Memory())[0])
    s = fort([row(kind=None)], 27)
    s["threats"]["were"]["cells"] = [{"unit_id": 7, "locked": True, "kind": "were", "were": True}]
    assert not stations(plan(s, Memory())[0])


@test("far from the moon (the lead, or clearly past): no station")
def _():
    for ph in (10, 15, 21):
        assert not stations(plan(fort([row()], ph), Memory())[0]), ph


@test("held through the change, the recall leaves it; released once the moon is clearly past")
def _():
    m = Memory()
    planner_switch.note_switches({}, m)
    s = fort([row()], 26)
    props, _ = plan(s, m)
    went(props, s, m)
    qid = stations(props)[0].action["squad_id"]
    posted = sq(qid, ai_orders=1, sheltering=True, stationed=dict(SPOT))
    other = sq(201 if qid == 183 else 183)
    for i, ph in enumerate((27, 0, 1, 2)):        # in the change and just past: kept, nothing new sent
        planner_switch.note_switches({}, m)
        s = fort([row()], ph, squads=[posted, other], wall=T0 + 60 * (i + 1))
        props, notes = plan(s, m)
        assert not guards(props), (ph, [(p.rule, p.action) for p in guards(props)])
        assert not [p for p in props if p.action.get("squad_id") == qid and p.rule == "squad_recall"], ph
    for _ in range(3):
        planner_switch.note_switches({}, m)
    s = fort([row()], 8, squads=[posted, other], wall=T0 + 3600)
    props, _ = plan(s, m)
    rel = [p for p in guards(props) if p.action.get("clear")]
    assert rel and rel[0].action == {"type": "squad_orders", "squad_id": qid, "clear": True}, guards(props)
    went(props, s, m)
    assert "7" not in m.moon_guard


@test("moved into a drawbridge cell: the station is released")
def _():
    m = Memory()
    s = fort([row()], 26)
    props, _ = plan(s, m)
    went(props, s, m)
    qid = stations(props)[0].action["squad_id"]
    for _ in range(3):
        planner_switch.note_switches({}, m)
    posted = sq(qid, ai_orders=1, sheltering=True, stationed=dict(SPOT))
    props, _ = plan(fort([row(kind="were", pos={"x": 1, "y": 2, "z": 3})], 27, squads=[posted], wall=T0 + 3600), m)
    rel = [p for p in guards(props) if p.action.get("clear")]
    assert rel and rel[0].action["squad_id"] == qid and "drawbridge" in rel[0].reason, guards(props)
    assert not stations(props)


@test("the beast changes: squad_attack sends every free squad, the stationed guard too; no station that cycle")
def _():
    m = Memory()
    s = fort([row()], 26)
    props, _ = plan(s, m)
    went(props, s, m)
    qid = stations(props)[0].action["squad_id"]
    posted = sq(qid, ai_orders=1, sheltering=True, stationed=dict(SPOT))
    other = sq(201 if qid == 183 else 183)
    b = [{"id": 7, "name": "Besmar, Werellama", "changed": True}]
    s = fort([row(changed=True, by_syndrome=None)], 27, squads=[posted, other], wall=T0 + 3600, berserk=b)
    props, _ = plan(s, m)
    att = sorted(p.action["squad_id"] for p in props if p.rule == "squad_attack" and 7 in (p.action.get("kill") or []))
    assert att == sorted([183, 201]), att
    assert not stations(props) and not [p for p in guards(props) if p.action.get("clear")], guards(props)
    from planner_select import select
    allowed, _ = select(props, s, m)
    assert sorted(p.action["squad_id"] for p in allowed if p.rule == "squad_attack"
                  and 7 in (p.action.get("kill") or [])) == [183, 201]


@test("no squad from the player's orders, the beast hunt or one guarding a gate; none free: said")
def _():
    squads = [sq(183, orders=1), sq(201, guarding=True, ai_orders=1)]
    props, notes = plan(fort([row()], 26, squads=squads), Memory())
    assert not stations(props) and any("no free squad to stand at it" in n for n in notes), notes


@test("the rule is classed (defence), steer-protected, uncooled and many a cycle")
def _():
    import hold_classes as H
    from planner_core_base import MULTI_PER_CYCLE, NO_COOLDOWN, STEER_PROTECTED
    assert H.RULE_CLASS.get("moon_guard") == H.DEFENCE
    assert {"moon_guard"} <= STEER_PROTECTED & NO_COOLDOWN & MULTI_PER_CYCLE



@test("R37 merge: the guard tile outside the door wins over the room's middle")
def _guard_pos_first():
    from planner_moon_guard import guard_spot
    row = {"cell": True, "cell_kind": "door_fallback", "cell_pos": {"x": 5, "y": 5, "z": 9},
           "guard_pos": {"x": 7, "y": 5, "z": 9}}
    assert guard_spot(row, {}) == ("fallback", {"x": 7, "y": 5, "z": 9})
    row.pop("guard_pos")
    assert guard_spot(row, {}) == ("fallback", {"x": 5, "y": 5, "z": 9})
    assert guard_spot({"cell": True, "cell_kind": "were"}, {})[0] == "bridge"


if __name__ == "__main__":
    finish()
