"""(0.118u, the outside readers of the joined evening) Two extensions of a workshops level given up in the order they were asked for
both come off its record; no loose statue into a hall while a fine one lies free for the court.

    python tests/test_118u_building.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, make_test  # noqa: E402
from planner import PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal  # noqa: E402
from features import f_court as F  # noqa: E402
from test_110_world_court import mem, queen  # noqa: E402
from test_118t_dig import B, K, W, _reset, grown, need, stands  # noqa: E402


test = make_test(before=_reset)


def grow(shop="Quern"):
    r = K.start(kind="workshops", shops=[shop], spare=0, style=K.STYLE_CORRIDOR)
    assert r.ok and r.how == "extension", dict(r)
    return r.project_id


@test("three extensions, the older ones given up first: with the last all are off the record, the next begins at the dug rooms")
def _():
    need()
    was = grown()
    a = grow()
    first = sorted(k for k, t in W.tiles.items() if t.designated)
    b = grow("Still")
    assert B.cancel_project(a).ok
    c = grow("Kitchen")
    assert B.cancel_project(b).ok and stands() != was
    assert B.cancel_project(c).ok and stands() == was, (was, stands())
    grow()
    assert sorted(k for k, t in W.tiles.items() if t.designated) == first


@test("a fine statue lies free for the court: none into a hall by the way; statues are still made for it, and a promised hall gets its own")
def _():
    def left(best, fine):
        m = mem()
        m.ext["court"]["zone"] = 10
        put = {"type": "place_in_zone", "zone_id": 203, "what": "statue"}
        ps = [Proposal("showhalls_statue", dict(put), "", 5), Proposal("grandeur", dict(put), "", 6), Proposal("location_value", dict(put), "", 5),
              Proposal("showhalls_statue", {"type": "work_order", "recipe": "stone_statue", "amount": 3}, "", 6)]
        F.court_filter(queen(best=best, fine=fine), NS(memory=m, cfg=PLANNER_CONFIG, traits={}), ps, [])
        return [(p.rule, p.action["type"]) for p in ps]
    assert left(343, 2) == [("location_value", "place_in_zone"), ("showhalls_statue", "work_order")], left(343, 2)
    assert len(left(25, 0)) == 4


if __name__ == "__main__":
    finish()
