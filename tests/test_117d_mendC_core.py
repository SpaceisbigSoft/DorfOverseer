"""(0.117, Codex's reading) What a call cost and whether it went, a fort's own game not guessed, buildings told right, two
readings of the inbox, orders and rooms on the ruler's menu.

    python tests/test_117d_mendC_core.py
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
from test_117c_mendA_core import names_of  # noqa: E402

import backends  # noqa: E402
import check_ai  # noqa: E402
import ruler_ask as ask  # noqa: E402
import ruler_call  # noqa: E402
import ruler_purse  # noqa: E402
import tokens  # noqa: E402

TB, IB, ID, RC, SU = map(names_of, ("test_106_built", "test_117_inbox_built", "test_117_inbox_detector", "test_109_ruler_catalog", "test_111_setup_check"))


def answer_to(exc):
    class Backend:
        def __init__(self, *_a):
            pass

        def ask(self, *_a):
            raise exc
    with patch.object(backends, "SubscriptionBackend", Backend):
        return ruler_call._subscription({"model": "m", "front": "f", "message": "m", "look": False})


def settled(reply, stop=None):
    """What the purse was told of a call that ended with `reply`; "started" when it went."""
    told, job = [], ask.Job("council")
    call = SimpleNamespace(start=lambda *_a, **_k: told.append("started"), poll=lambda _t: reply, kill=lambda _t: None)
    with patch.multiple(ruler_purse, ask=lambda *_a: {"ok": True, "ticket": "t"}, today=lambda *_a: {},
                        release=lambda *_a: told.append("released"), done=lambda *_a: told.append("charged")), \
            patch.multiple(ask, CALL=call, folder=lambda _c: Path("."), purse_cfg=lambda _c: {}, _allowed=lambda *_a: True,
                           _sweep_once=lambda _c: job.stop() if stop else None), patch.object(tokens, "pc_add_today", lambda *_a: None):
        ask._call(job, "f", "m", "m", 100, {})
    return told


@test("a paid key seen with the answer is charged; any handshake that failed before the page went out gives its tokens back")
def _():
    for exc, before, want in ((backends.PaidSignIn("x"), False, "charged"), (backends.PaidSignIn("x"), True, "released"),
                              (RuntimeError("connection refused"), True, "released"), (RuntimeError("connection refused"), False, "charged")):
        if before:
            exc.unsent = True
        got = answer_to(exc)
        assert got["error"] in (ruler_call.PAID_KEY, "the connection failed")
        assert settled(ruler_call._reply(json.loads(ruler_call._pack(got)))) == ["started", want], (exc, before, got)


@test("a call stopped while the queue was swept never starts")
def _():
    assert settled(ruler_call._error("x"), stop=True) == ["released"]


@test("the connection test's tokens stand in the PC's day file like every other call's")
def _():
    rows = []
    with tempfile.TemporaryDirectory() as tmp, patch.object(tokens, "DAY_FILE", Path(tmp) / "day.json"), \
            patch.object(tokens, "pc_add_today", lambda _d, n, who: rows.append((n, who))):
        ok = {"text": "x", "used": 210, "error": None, "limit": False}
        assert check_ai._booked({}, lambda: ok) == ok and rows == [(210, ask.MARK + "check_ai")], rows


@test("config.json names a game that is gone: Steam's other game gets no line of this fort's")
def _():
    with SU.Pc() as pc:
        pc.install()
        pc.install_dfhack()
        (pc.root / "config.json").write_text(json.dumps({"dfhack_run": str(pc.hack / SU.C.RUN), "df_launch": str(pc.dir / "moved" / SU.C.EXE)}))
        todo = pc.look(write=True)[1]
        assert any("a stranger's" in t for t in todo) and not (pc.game / "dfhack-config").exists(), todo


@test("one piece placed again while another stays late: the group is built when both stand, not when the late one does")
def _():
    c = TB.ctx()
    _said, props = IB.look(c, 700, [{"id": 1, "kind": "Coffin", "days": 600}, {"id": 2, "kind": "Coffin", "days": 600, "own": False}])
    again = next(p.action for p in props if p.action["type"] == "built_replan")
    assert again["ids"] == [1]
    IB.pb.record(again, {"ok": True, "placed": [3]}, c.memory, 700 * TB.DAY)
    young = lambda d: {"id": 3, "kind": "Coffin", "days": d, "re": True}      # noqa: E731
    IB.look(c, 702, [young(2), {"id": 2, "kind": "Coffin", "days": 602, "own": False}])
    assert IB.look(c, 704, [young(4)])[0] == []
    assert IB.look(c, 706, [])[0] == [("over", "Coffin")]


@test("a piece late from day 28 on is told once more as it reaches the inbox's 56 days, then every 84")
def _():
    c, said = TB.ctx(), []
    for d in range(28, 150, 2):
        said += [d for _ in IB.look(c, 700 + d, [{"id": 1, "kind": "Coffin", "days": d, "own": False}])[0]]
    assert said == [28, 56, 140], said


@test("two pieces taken away and their group's own line are two, not three")
def _():
    line = lambda m, **kw: (ID.T0 + ID.timedelta(minutes=m), {"kind": "built", "state": "gone", "what": "Bed", "days": 30, "text": "gone", **kw})      # noqa: E731
    two = [line(1), line(2), line(3, key="Bed|idle|", n=2)]
    assert not ID.BI.inbox_hits("A", two) and ID.BI.inbox_hits("A", [*two, line(4)])


@test("a mood that can't be read puts no order back on the menu that no bench can make")
def _():
    import order_check
    import planner_moods
    import ruler_push

    def bad(*_a):
        raise ValueError
    steps = [SimpleNamespace(action={"type": "work_order", "recipe": r}) for r in ("metal_mail_shirt", "wooden_bolts")]
    with patch.object(planner_moods, "mood_blocked", bad), \
            patch.object(order_check, "order_feasible", lambda r, *_a, **_k: {"ok": r == "wooden_bolts"}):
        assert ruler_push._let_go({}, {}, steps) == steps[1:]


@test("a child in office gets no room of their own either")
def _():
    s = {"nobles": [{"unit_id": 5, "name": "Heir"}, {"unit_id": 6, "name": "Baron"}], "_errors": {},
         "needs": {"stressed": [{"id": 5, "name": "Heir", "child": True, "bedroom": False}]}}
    assert RC.C._notable(s) == [(6, "Baron")]


@test("down and at once up again is a flip still, though the journal ends with the alarm down for a gone enemy")
def _():
    off = {"action": {"on": False}, "reason": "no threat has been able to reach the dwarves"}
    rs = ID.rows([(0, 80, ID.UP), (1, 81, off), (2, 82, ID.UP), (3, 90, ID.GONE)], "threat_alert", {"type": "civ_alert"})
    assert ID.found(rs, "flip")


if __name__ == "__main__":
    finish()
