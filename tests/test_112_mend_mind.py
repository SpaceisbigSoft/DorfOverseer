"""(0.112 mend) What an outside reader found in the merged branches: a held shop broke select() (list_l), the look for
dwarves on ice ended at the twelfth temperature, too many artifacts dropped the fort's own loose ones first, an unproved
line started dfhack-run against a closed port, empty answers of the ruler counted as none refused, and the ruler's
gems-into-crafts took what Craft's furniture order leaves for the moods.

    python tests/test_112_mend_mind.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))


def _fakes(name: str, cut: str) -> dict:
    src = (ROOT / "tests" / name).read_text(encoding="utf-8")
    ns = {"__name__": name[:-3] + "_fake", "__file__": str(ROOT / "tests" / name)}
    exec(compile(src[:src.index(cut)], name, "exec"), ns)
    return ns


@test("select: a shop started twice is left out of its level, the rest goes")
def _():
    import test_planner as TPL
    from planner import Memory, Proposal, select
    s = TPL.fort()
    s["buildings"]["workshops"] = {k: v for k, v in s["buildings"]["workshops"].items() if k != "Still"}
    m = Memory(shops_started={"Still": 2}, shops_seen={"Still": 99})
    p = Proposal("industry", {"type": "start_project", "kind": "workshops", "shops": ["Still", "Masons"], "added_shops": ["Still"]}, "x", 4)
    a, h = select([p], s, m)
    assert a and a[0].action["shops"] == ["Masons"], (a, h)


@test("frost: the thirteenth dwarf outside stands on ice and is seen; still twelve temperatures at most")
def _():
    need_lua()
    ns = _fakes("test_hazards.py", '@test("')
    lua, env, w = ns["world"]()
    for i in range(1, 21):
        ns["cit"](lua, w, i, i, 30, 120)
        w.tiles[f"{i},30,120"] = ns["T"](lua, {"shape": "FLOOR", "material": "FROZEN_LIQUID" if i > 14 else "SOIL", "outside": True})
    w.temp = 9990
    f = ns["report"](env)["frost"]
    assert [r["id"] for r in f["on_ice"]] == list(range(15, 21)) and f["surface_temp"] == 9990, f


@test("artifacts: over the limit with nothing to spare, the fort's own loose ones (first in the list) stay")
def _():
    need_lua()
    ns = _fakes("test_artifacts.py", '@test("report: the first id')
    lua, env, _ = ns["world"]()
    t = ns["T"](lua, [{"id": i, "mine": i <= 5, "state": "loose"} for i in range(1, 311)])
    env.cut_list(t)
    assert [r["id"] for r in t.values()] == list(range(1, 301))


@test("the port closed: no program started, whether the line had proved itself or not")
def _():
    ns = _fakes("test_112_speed_line.py", '@test("')
    for proved in (True, False):
        with ns["world"](proved=proved) as w:
            w.srv.close()
            w.df.timeout_s = 6                            # (Windows tries a closed port for some 2 s)
            w.df._ok_at = ns["time"].monotonic()           # (it answered a moment ago: no probe)
            ns["raises"](ns["dfhack"].GameNotRunning, lambda: w.df.run_json("ai-bridge", "status"))
            assert w.ran == [] and w.df._ok_at is None


@test("the ruler's page: an empty answer, and one whose words are not kept, is a whole answer refused")
def _():
    import ruler_page as P
    out = P.refused([{"event": "answer", "used": False, "words": ""}, {"event": "answer", "used": False}])
    assert out == ["- 2 whole answer(s)"], out
    assert '2 whole answer(s) (it wrote: "no"' in P.refused([{"event": "answer", "used": False}, {"event": "answer", "used": False, "words": "no"}])[0]


@test("the ruler's crafts: no gems into wares while Craft's order sets them into furniture")
def _():
    ns = _fakes("test_110_ruler_stance.py", '@test("')
    S, m = ns["S"], ns["Memory"]
    from planner_core import Proposal
    s = {"date": {"year": 252, "tick": 0}, "_errors": {}, "dwarves": {"total": 60}, "orders": [], "supplies": {},
         "stocks": {"cut_gems": 9}, "buildings": {"workshops": {"Craftsdwarfs": 1, "Jewelers": 1}}}

    def asked(s, before=()):
        return [p.action["recipe"] for p in S.steps(copy.deepcopy(s), m(), "craft", ns["CFG"], list(before), 99999)]
    assert asked(s) == ["encrust_goods"], asked(s)
    assert asked(s, [Proposal("saga_gems", {"type": "work_order", "recipe": "encrust_furniture", "amount": 3}, "", 7, True)]) == []
    s["orders"] = [{"id": 4, "recipe": "encrust_furniture", "amount_left": 3}]
    assert asked(s) == []


finish()
