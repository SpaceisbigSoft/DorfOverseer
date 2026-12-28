"""(0.118q) The readers' findings of the evening of 27 Dec, the gallery and the bait room.

    python tests/test_118q_a_defence.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
import planner_bait_leave as BL  # noqa: E402
import test_118d_bait_alone as T  # noqa: E402
import test_118d_choke_hold as H  # noqa: E402

DAY = 1200


@test("gallery: one that breathes comes while the squad is below: never written down as its beast, nor held once it is out of sight")
def _():
    f = H.fought()
    f.beast(d=8, id=11)
    f.W.breath = True
    f.W.folk = f.lua.table_from(["12,12,5"])
    f.env.beat()
    assert f.W.store.fight.id == 9, f.W.store.fight.id
    f.env.GAME.below = f.lua.eval("function(id) return {id = id, name = 'x', d = 60, x = 80, y = 10, z = 5} end")
    f.W.dangers = f.lua.table_from([])
    assert f.env.report()["target"] is None                 # (all breathe here: whoever is written down is looked at again)
    f.W.breath = False
    assert f.env.report()["target"]["id"] == 9


@test("bait: a gap in the report, or one not read, begins no new three days")
def _():
    m, t = T.memory(), 100 * DAY
    assert T.run(T.state([T.ROW]), m, now=t)[0] == []
    assert len(T.run(T.state([T.ROW]), m, now=t + 3 * DAY)[0]) == 1
    T.run(T.state([]), m, now=t + 3 * DAY + 50)
    assert len(T.run(T.state([T.ROW]), m, now=t + 3 * DAY + 100)[0]) == 1
    T.run(T.state([T.ROW], _errors={"bait": "x"}), m, now=t + 3 * DAY + 150)
    assert len(T.run(T.state([T.ROW]), m, now=t + 3 * DAY + 200)[0]) == 1


@test("bait and Drop: a squad on both beasts and a third goes on against the third alone; on none but those and the dead: called back")
def _():
    drop = {"state": "armed", "beast": {"id": 800, "name": "Alu"}}
    for kill, dead, want in (([900, 800, 7], [], {"kill": [7]}), ([900, 800], [], {"clear": True}), ([900, 7], [7], {"clear": True})):
        s = T.state([T.ROW], [{"id": 6, "ai_orders": 1, "orders": 1, "kill_ids": kill, "kill_dead": dead}], drop=drop)
        ctx = SimpleNamespace(memory=T.memory(), cfg={**BL.CONFIG, "bait_on": True, "drop_on": True}, now=100 * DAY)
        ps = []
        for fn in (BL.keep_off, BL.keep_off_drop, BL.keep_off, BL.keep_off_drop):
            fn(s, ctx, ps, [])
        assert [p.action for p in ps] == [{"type": "squad_orders", "squad_id": 6, **want}], (kill, [p.action for p in ps])


if __name__ == "__main__":
    finish()
