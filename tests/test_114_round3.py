"""(0.114, the check of the second round's mends) Friends stay for recruits who wait; a chase outside is left for a thief within;
a tree that can't be marked gets its stair; what is only told takes no place of digging that can be helped.

    python3 tests/test_114_round3.py
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

need_lua()
import test_114_armycap_workforce as AW  # noqa: E402
import test_114_round2_storesA as SA  # noqa: E402
from defence_world import back  # noqa: E402
from features import f_gates  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402

DAY = 1200


@test("recruits held back for the friends who are in send none of those friends home; those who go now still count")
def _():
    rec = {"type": "recreation", "max": 8, "days": 28, "friends": 4, "friend_days": 7}
    s = AW.fort(95, 48, {"burrow": 4}, friends=4)          # a floor of 43: four over it, all four with friends
    s["society"]["recreation"]["members"] = 4
    a, notes = AW.settle(s, {"type": "squad_fill", "squad_id": 1, "count": 4}, rec)
    assert "squad_fill" not in a and any("the draft waits" in n for n in notes), (a, notes)
    assert "friends_most" not in a.get("recreation", {}) and not any("go back" in n for n in notes), (a, notes)


@test("the only squad out after a thief outside, another within the walls: it is sent at the one within")
def _():
    import planner_lurkers as L
    q = {"id": 206, "name": "q", "members": 10, "ai_orders": 1, "orders": 1, "kill_ids": [77]}
    s = {"date": {"year": 257, "tick": 5000}, "military": {"squads": [q], "soldiers": 10}}
    rows = [{"id": 77, "name": "a", "kind": "kobold", "inside": False}, {"id": 78, "name": "b", "kind": "kobold", "inside": True}]

    def acts(stay, rows=rows):
        old, L._staying = L._staying, lambda s_, gone: stay
        try:
            ps = []
            assert L.answer(copy.deepcopy(s), dict(PLANNER_CONFIG), Memory(), copy.deepcopy(rows), [], ps, [])
            return [p.action for p in ps if p.action.get("kill")]
        finally:
            L._staying = old
    assert [(a["squad_id"], a["kill"]) for a in acts(0)] == [(206, [78])]
    assert acts(5) == [], "a guard is at home: he is chased on"
    assert acts(0, [rows[0], dict(rows[1], inside=None)]) == [], "not known to be within: no new order on a guess"
    crowd = [dict(rows[1], id=i) for i in range(70, 81)]
    assert acts(0, crowd) == [], "eleven within, nobody outside: nothing to leave"


@test("a tree refused day after day: the stair is asked for after the first day, not never")
def _():
    m, now = Memory(), 100000
    row = {"id": 1, "name": "n", "cause": "no_path", "out_ticks": 9000, "out_days": 7, "x": 1, "y": 1, "z": 170, "perch": {"kind": "tree", "up": 1}}
    s = {"others_on_map": {"threats_that_can_reach_dwarves": 0}, "entrances": {"stranded": [row]}}
    got = []
    for _i in range(3):
        ps = []
        f_gates.tree_rule(s, SimpleNamespace(memory=m, cfg=dict(f_gates.CONFIG, gates_tree_stair_on=True), now=now), ps, [])
        got.append(ps[0].action["type"] if ps else None)
        if ps:
            f_gates.record(ps[0].action, {"ok": ps[0].action["type"] == "gates_tree_stair", "rejected": True, "error": "no"}, m, now)
        now += DAY
    assert got == ["gates_fell_tree", "gates_tree_stair", None], got


@test("digging of others' takes only the places kept for it, however old it is")
def _():
    lua, G, E, _act = SA.aged("""G.owners, G.near = {}, {}
        for i = 0, 5 do mark(10 + 4 * i, 5, 3) G.near[(10 + 4 * i) .. ',5,3'] = true G.owners[(10 + 4 * i) .. ',5,3'] = 'project:' .. i end
        for i = 0, 13 do mark(10 + 4 * i, 15, 3) G.near[(10 + 4 * i) .. ',15,3'] = true end""")
    rows = back(E.rows())
    told = sum((r.get("of") or "").startswith("project") for r in rows)
    assert len(rows) == 12 and told <= 4, [(r.get("of"), r.get("cause")) for r in rows]


if __name__ == "__main__":
    finish()
