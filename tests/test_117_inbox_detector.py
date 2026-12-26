"""(0.117, inbox) The free detector's 215 open entries of 24 Dec 2026, sorted by cause (docs/inbox-triage-0117.md):
where the detector was wrong it is quiet now, and what is alive is still found.

    python tests/test_117_inbox_detector.py
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import built_inbox as BI  # noqa: E402
import suggest_inbox as SI  # noqa: E402

T0 = datetime(2026, 12, 26, 5, 0, 0)


def rows(steps, rule, action, result=None, reason=""):
    """steps: [(real minutes, game day, changes...)]; a change is a dict over the row."""
    out = []
    for m, day, *more in steps:
        t = T0 + timedelta(minutes=m)
        d = {"time": t.isoformat(), "kind": "decision", "rule": rule, "action": dict(action), "reason": reason,
             "result": dict(result or {"ok": True}), "date": {"year": 250, "tick": int(day * 1200)}}
        for x in more:
            d["action"].update(x.get("action", {}))
            d["result"].update(x.get("result", {}))
            d["reason"] = x.get("reason", d["reason"])
        out.append((t, d))
    return out


def found(rs, detector):
    return [h for h in SI.detect_fort("A", rs) if h["detector"] == detector]


UP = {"action": {"on": True}, "reason": "3 threat(s) can reach the dwarves"}
GONE = {"action": {"on": False}, "reason": "every enemy it was up for is gone (Agitated Giant Wren dead) and no other danger is about"}


@test("the alarm up for one band, down when it is gone, up for the next weeks later: no flip")
def _():
    # F, 24 Dec, 10:20 to 10:27
    rs = rows([(0, 84, UP), (1, 88, GONE), (5, 108, UP), (7, 112, GONE)], "threat_alert", {"type": "civ_alert"})
    assert not found(rs, "flip"), found(rs, "flip")
    cloud = {"action": {"on": False}, "reason": "the evil weather (an evil cloud) has been gone 53 game hour(s)"}
    rs = rows([(0, 10, {"action": {"on": True}}), (1.5, 12.8, cloud)], "threat_alert", {"type": "weather_burrow"})
    assert not found(rs, "flip")


@test("the alarm down as 'gone' and up again within three days, or down for no such cause: a flip as before")
def _():
    rs = rows([(0, 84, UP), (1, 85, GONE), (2, 86, UP), (3, 87, GONE), (4, 88, UP)], "threat_alert", {"type": "civ_alert"})
    assert found(rs, "flip")
    # C, 29 Nov: one beast, "nothing in reach for 3+ days" and in reach again, every eight days
    off = {"action": {"on": False}, "reason": "no threat has been able to reach the dwarves for 8 cycles and 3+ days"}
    rs = rows([(0, 84, UP), (1, 88, off), (5, 96, UP), (7, 100, off)], "threat_alert", {"type": "civ_alert"})
    assert found(rs, "flip")


@test("a refusal asked again a week later is backed off, however fast the game runs; every day or two it is a streak")
def _():
    no = {"ok": False, "error": "no free floor in the noble's rooms"}
    act = {"type": "court_furnish"}
    assert not found(rows([(7 * i / 5, 7 * i) for i in range(12)], "court_furnish", act, no), "refusal_streak")
    assert found(rows([(2 * i / 5, 2 * i) for i in range(12)], "court_furnish", act, no), "refusal_streak")


@test("six orders spread over a year of a quick game are no repeat; six in a season are")
def _():
    rs = lambda step: rows([(i * 9, i * step, {"result": {"order_id": 100 + i}}) for i in range(6)], "arms",  # noqa: E731
                           {"type": "work_order", "recipe": "wooden_bolts", "amount": 6}, reason="wooden bolts")
    assert not found(rs(50), "repeat_no_effect") and found(rs(10), "repeat_no_effect")


@test("'kept for strange moods, which can't wait for it' is no warning; nor is one whose counts move as it works")
def _():
    # B, 24 Dec 05:40 on: 573 times
    why = "{} plant cloth, a reserve of 3 kept for strange moods, which can't wait for it to be grown or made: weave plant cloth"
    rs = rows([(i * 9, i * 20, {"reason": why.format(2)}) for i in range(12)], "mood_reserve", {"type": "work_order"})
    assert not found(rs, "same_warning")
    short = "{} plants lie out, still not in a pile: store them"
    move = rows([(i * 9, i * 20, {"reason": short.format(20 - i)}) for i in range(12)], "x", {"type": "store"})
    stay = rows([(i * 9, i * 20, {"reason": short.format(20)}) for i in range(12)], "x", {"type": "store"})
    assert not found(move, "same_warning") and found(stay, "same_warning")


@test("the looks asked each cycle by design never count as 'never settles'; the same of another action does")
def _():
    many = [(i, i) for i in range(170)]
    assert not found(rows(many, "water", {"type": "survey_water", "tunnel": 70}), "never_settles")
    assert found(rows(many, "fortify_post", {"type": "fortify_post", "entrance_id": 1}), "never_settles")


@test("never built: one entry a blocker over all kinds, from the 56th day on; taken away unbuilt from three pieces on")
def _():
    def line(m, **kw):
        return T0 + timedelta(minutes=m), {"kind": "built", "state": "overdue", "text": f"{kw.get('what')} {kw.get('days')}", **kw}
    why = "Waiting for carve/smooth/engrave"
    old = [line(1, what="Bed", by="idle", thing=why, days=1458), line(2, what="Door", by="idle", thing=why, days=900),
           line(3, what="Table", by="parts", thing="table", days=112), line(4, what="Chair", by="parts", thing="chair", days=80)]
    young = [line(5, what="Bed", by="idle", thing="nobody has come", days=28)]
    hs = BI.inbox_hits("A", old + young)
    assert len(hs) == 2 and "Bed 1" in hs[0]["title"] and "Door 1" in hs[0]["title"], hs
    gone = [line(6 + i, state="gone", what="Bed", days=2) for i in range(3)]
    assert not BI.inbox_hits("A", gone[:2]) and len(BI.inbox_hits("A", gone)) == 1


if __name__ == "__main__":
    finish()
