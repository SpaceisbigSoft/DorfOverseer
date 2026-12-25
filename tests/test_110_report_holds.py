"""(0.110, 3.9) The effect ledger's second half: nine in ten of a night's actions have a check; what never comes is rested.

    python tests/test_110_report_holds.py
"""

from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path
from types import SimpleNamespace as N

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import effect_ledger as L  # noqa: E402
import effects  # noqa: E402
import planner_attempts as att  # noqa: E402
from planner_core import Memory  # noqa: E402

F110 = ROOT / "tests" / "fixtures" / "f110"
ANSWERS = json.loads(gzip.decompress((F110 / "answers.json.gz").read_bytes()))
# the actions done in the four forts of 24 Dec 2026, six years each, what only looks left out
NIGHT = json.loads((F110 / "night-actions.json").read_text(encoding="utf-8"))


def report(name="a-y254-winter"):
    return json.loads(gzip.decompress((F110 / "states" / f"{name}.json.gz").read_bytes()))


def second():
    return next(q for q in effects.load() if q["package"] == "3.9")


@test("nine in ten of the actions of 24 Dec have a check that speaks for them")
def _():
    by = effects.by_action(effects.load(again=True))
    n = {k: v for k, v in NIGHT.items() if k not in effects.LOOKS}
    judged = sum(v for k, v in n.items() if k in by and effects.chosen(by[k], {"type": k}, ANSWERS.get(k, {}).get("ok") or {}, "r"))
    assert judged >= 0.9 * sum(n.values()), (judged, sum(n.values()), sorted((v, k) for k, v in n.items() if k not in by)[-8:])


@test("every check of the second half on real reports, with the bridge's real answers: a verdict or None, never an error")
def _():
    a, b = report("a-y252-autumn"), report()
    said = set()
    for e in second()["effects"]:
        for before, now in ((a, b), (b, a), ({}, b), (b, {}), ({"orders": None}, {"trade": [], "orders": 3})):
            r = ANSWERS.get(e["action"], {}).get("ok") or {}
            for action in ({"type": e["action"]}, {"type": e["action"], "project_id": 84, "orders": [1153], "id": 3, "location_id": 3, "post": "SCRIBE", "office": "MANAGER",
                                                   "name": "seedwatch", "enabled": True, "job": "farming", "kind": "moat", "what": "statue", "item_id": 21396}):
                v = e["check"](before, now, action, r)
                assert v is None or isinstance(v, bool), (e["action"], v)
                said |= {e["action"]} if v is not None else set()
    assert len(said) >= 32, sorted({e["action"] for e in second()["effects"]} - said)


@test("known truths of a real report: the manager is held, the farming list is narrow, the scribe's post filled, a level parked")
def _():
    check, s = {e["action"]: e["check"] for e in second()["effects"]}, report()
    for kind, a, want in (("appoint", {"office": "MANAGER"}, True), ("narrow_detail", {"job": "farming"}, True), ("narrow_detail", {"job": "farming", "widen": True}, False),
                          ("staff_location", {"location_id": 3, "post": "SCRIBE"}, True), ("park_project", {"project_id": 79}, True), ("park_project", {"project_id": 84}, False),
                          ("tool", {"name": "autochop", "enabled": True}, False), ("cancel_project", {"project_id": 84}, False), ("cancel_project", {"project_id": 1}, True),
                          ("set_standing_orders", {"orders": {"gather_refuse": 1}}, True), ("water_work", {"kind": "moat"}, False)):
        assert check[kind](s, s, a, {}) is want, (kind, a)


@test("no word from a report that lacks what was there before; an empty Lua list is a list; a long dig is no failure")
def _():
    check = {e["action"]: e["check"] for e in second()["effects"]}
    s = report()
    assert check["place_in_zone"]({}, s, {"what": "statue"}, {}) is None and check["furnish_project"]({}, s, {"project_id": 85}, {}) is None
    assert check["paint_traffic"](s, {"traffic": {"pending": {}}}, {}, {"key": "p1"}) is True
    w = {"waterworks": {"works": {"moat": {"stage": "digging"}}}}
    assert check["water_work"](w, w, {"kind": "moat"}, {}) is None and check["water_work"]({}, w, {"kind": "moat"}, {}) is None
    assert check["water_work"]({"waterworks": {"works": []}}, w, {"kind": "moat"}, {}) is True and check["water_work"](w, {"waterworks": {"works": {}}}, {"kind": "moat"}, {}) is False
    assert check["polish"](s, {"jobs": {"by_type": {"Dig": 2}}}, {}, {}) is None


def play(kind, cfg, asks=30, check=lambda b, n, a, r: False, cls="works", **more):
    """A rule that asks each game day for a season; how often it was let go."""
    q = {"file": "t.py", "package": "1", "title": "", "done": "", "switches": [], "base": False, "survival": None, "needs": [], "measures": [], "effects": [
        {"action": kind, "what": "it is so", "check": check, "when": None, "rule": None, "within_days": 2.0, "hold_days": 0.0, "class": cls}]}
    real, m, went, key = effects.load, Memory(), 0, f"H#{kind}{id(cfg)}"
    effects.load = lambda *a, **k: [q]
    p = N(action={"type": kind, "spot": "1,2,3", **more}, rule="r", priority=5, reason="")
    try:
        for d in range(asks):
            s = {"date": {"year": 250, "tick": d * 1200}, "tier": "daily", "dwarves": {"total": 7}}
            L.cycle(s, key, cfg, m)
            now = 250 * 336 * 1200 + d * 1200
            if att.ledger_wait(m, p, s, now, cfg):
                continue
            went += 1
            att.record_attempt(m, p, {"ok": True}, now, s, cfg)
            L.note_actions([(p, {"ok": True})], s, key, cfg)
        return went, att.ledger_notes(m)
    finally:
        effects.load = real
        L._FORTS.pop(key, None)


@test("ordered and never seen: rested after the ledger's word, and said; not what loses somebody by waiting; not with the switch off; not what did come")
def _():
    went, notes = play("fortify_post", {})
    assert went <= 5 and L.NOT_SEEN in notes[0], (went, notes)
    for kind in ("work_order", "thirst_patient", "civ_alert", "trade_deal", "arrivals_leash", "cavern_way", "assign_labor"):
        assert kind not in L.HOLD
    assert play("work_order", {})[0] == 30 and play("fortify_post", {"effect_holds_on": False})[0] == 30
    assert play("fortify_post", {}, check=lambda b, n, a, r: True)[0] == 30
    assert play("water_work", {}, shut=True)[0] == 30 and play("water_work", {})[0] <= 5         # a floodgate is shut as often as asked


@test("what may be rested is no survival effect, and has a check")
def _():
    by = effects.by_action(effects.load(again=True))
    assert not [k for k in L.HOLD if k not in by], [k for k in L.HOLD if k not in by]
    assert not [k for k in L.HOLD for _, e in by[k] if e["class"] == "survival"]
    import switches_off
    assert switches_off.ELSEWHERE["effect_holds_on"] == "effect_ledger"


if __name__ == "__main__":
    finish()
