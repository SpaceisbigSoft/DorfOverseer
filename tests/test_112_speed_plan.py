"""0.112 speed, the brain's side: proposals copied once before the features' rules, what is learned sent once a day."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

import features  # noqa: E402
import overseer  # noqa: E402,F401
import overseer_world as W  # noqa: E402
from planner_core import Memory, Proposal  # noqa: E402


@test("a failing rule leaves each proposal as the rule before it left it, a second time too; a copy is made once")
def _():
    copies = []
    real = features.deepcopy
    features.deepcopy = lambda v: copies.append(1) or real(v)
    try:
        ctx = SimpleNamespace(memory=Memory(), now=1200)
        ps = [Proposal("food", {"type": "work_order", "items": [1, {"n": 2}]}, "hungry", 5),
              Proposal("drink", {"type": "work_order", "n": 3}, "thirsty", 5)]
        notes: list = []

        def rule(fn, stage="late"):
            return features._rule("x", stage, fn)

        def change(s, c, props, n):
            props[1].action["n"] = 4

        def fail(s, c, props, n):
            props[0].action["items"][1]["n"] = 9
            props.pop(1)
            raise ValueError("no")
        rule(lambda *a: None)({}, ctx, ps, notes)
        assert len(copies) == 2
        rule(change)({}, ctx, ps, notes)
        rule(lambda *a: None)({}, ctx, ps, notes)
        assert len(copies) == 3                     # the changed one alone
        for _i in range(2):
            try:
                rule(fail)({}, ctx, ps, notes)
                raise AssertionError("it did not fail")
            except ValueError:
                pass
            assert [p.action for p in ps] == [{"type": "work_order", "items": [1, {"n": 2}]}, {"type": "work_order", "n": 4}]
    finally:
        features.deepcopy = real


@test("what is learned goes at once when it changed, once a game day when only the averages moved")
def _():
    sent, pay = [], {"tuned": [{"name": "drink", "value": 1, "default": 1, "why": "x"}], "trends": ["drink 10.1"]}
    old = W.learned_payload, W.defer_act
    W.learned_payload = lambda s, m: dict(pay)
    W.defer_act = lambda b, a, done: (sent.append(a["learned"]), done({"ok": True}, None))
    try:
        m = Memory()

        def at(tick):
            W.push_learned(None, {"date": {"year": 250, "tick": tick}}, m)
            return len(sent)
        assert at(100) == 1 and at(200) == 1
        pay["trends"] = ["drink 10.2"]
        assert at(300) == 1 and at(1299) == 1 and at(1300) == 2
        pay["trends"], pay["tuned"] = ["drink 10.3"], [{"name": "drink", "value": 2, "default": 1, "why": "x"}]
        assert at(1400) == 3
        W.PUSHED_REST.clear()                       # the overseer started again
        assert at(1500) == 3
        pay["trends"] = ["drink 10.4"]
        assert at(1600) == 4
    finally:
        W.learned_payload, W.defer_act = old
        W.PUSHED_REST.clear()


finish()
