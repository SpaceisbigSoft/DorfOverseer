"""(0.117, the joined reading) A replanned group told twice, a small promise "held" on a day of danger, a save loaded between two alarms.

    python tests/test_117c_mendA_core.py
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, test  # noqa: E402

import ruler_lease as lease  # noqa: E402

def names_of(name):
    """A test file's names, its tests not run."""
    spec = importlib.util.spec_from_file_location(name, ROOT / "tests" / f"{name}.py")
    mod, real = importlib.util.module_from_spec(spec), harness.test
    sys.modules[name] = mod
    harness.test = lambda *_a, **_k: (lambda fn: fn)
    try:
        spec.loader.exec_module(mod)
    finally:
        harness.test = real
    return mod


TB, IB, ID = map(names_of, ("test_106_built", "test_117_inbox_built", "test_117_inbox_detector"))
DAY = 1200


@test("a piece placed again, late again and then waiting for something else is told as built once, not by both groups")
def _():
    c = TB.ctx()
    _said, props = IB.look(c, 700, [{"id": 1, "kind": "Coffin", "days": 600}])
    again = next(p.action for p in props if p.action["type"] == "built_replan")
    IB.pb.record(again, {"ok": True, "placed": [2]}, c.memory, 700 * TB.DAY)
    assert IB.look(c, 702, [{"id": 2, "kind": "Coffin", "days": 2}])[0] == []
    IB.look(c, 740, [{"id": 2, "kind": "Coffin", "days": 40}])
    first = set(IB.pb._ext(c.memory)["g"])
    IB.look(c, 741, [{"id": 2, "kind": "Coffin", "days": 41, "reach": False}])
    now = set(IB.pb._ext(c.memory)["g"])
    assert len(now) == 1 and now != first, (first, now)
    assert IB.look(c, 742, [])[0] == [("over", "Coffin")]


@test("bolts seen once at their number on a day of too many dead are not \"held\"; held a day, or a hall: they are")
def _():
    for kind, days, want in (("bolts", 0, "danger"), ("bolts", 2, "met"), ("temple", 0, "met")):
        b = lease.book({})
        row = {"id": f"x:{kind}", "kind": kind, "measure": "n", "now_value": 10, "target": 20, "deadline_days": 100, "stop_if": ["deaths"], "levers": ["l"]}
        lease.open_lease(b, row, {"name": "N"}, 0, "live", {})["did"] = 1
        if days:
            lease.step(b, {"n": 20}, {}, 10 * DAY - days * DAY, {})
        lease.step(b, {"n": 20}, {"deaths": True}, 10 * DAY, {})
        assert b["ledger"][-1]["result"] == want, (kind, days, b["ledger"])


@test("the alarm down for a gone enemy, a save of a week before loaded, up again, twice over: no flip")
def _():
    rs = ID.rows([(0, 80, ID.UP), (1, 88, ID.GONE), (2, 80, ID.UP), (3, 88, ID.GONE), (4, 80, ID.UP), (5, 88, ID.GONE)], "threat_alert", {"type": "civ_alert"})
    assert not ID.found(rs, "flip"), ID.found(rs, "flip")


if __name__ == "__main__":
    finish()
