"""(0.111, 4.2 and 4.3) The peoples whose caravans could come (brain/planner_peoples.py), on a real fort of 24 Dec.

    python tests/test_111_world_peoples.py
"""
from __future__ import annotations

import copy
import json
import gzip
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

from planner import PLANNER_CONFIG, Memory, note_cycle  # noqa: E402
from planner_core import TICKS_PER_DAY as DAY, TICKS_PER_YEAR as YEAR, abs_tick  # noqa: E402
import planner_contact as C  # noqa: E402
import planner_homeland as H  # noqa: E402
import planner_messenger as ME  # noqa: E402
import planner_peoples as P  # noqa: E402

CFG = dict(PLANNER_CONFIG)
OFF = dict(CFG, peoples_on=False)
B = json.loads((ROOT / "tests/fixtures/f110/health_run200.json").read_text(encoding="utf-8"))
B = B.get("state", B)
COTTON, DIGNITY, HUMANS, ELVES = 276, 296, 312, 278


def fort(days=0):
    s = copy.deepcopy(B)
    t = abs_tick(s) + days * DAY
    s["date"].update(year=t // YEAR, tick=t % YEAR)
    return s


def mem(done=True):
    m = Memory()
    m.world_seen = {"contacts": {"sites": {}, **({"initial_done": 1} if done else {})}}
    m.missions_seen = {"proven": 1, "raids": {"traders": {str(HUMANS): {"last": 1}, str(ELVES): {"last": 1}}}}
    return m


def switched(fn, **kw):
    old = {k: PLANNER_CONFIG.get(k) for k in kw}
    PLANNER_CONFIG.update(kw)
    try:
        return fn()
    finally:
        PLANNER_CONFIG.update(old)


@test("seven years of 'every nearby site is in contact or said no': the two human kingdoms 21 and 28 tiles away are met")
def _():
    s, m = fort(), mem()
    assert "every nearby site" in switched(lambda: C.contact_plan(s, m, OFF), peoples_on=False)["held"]
    x = C.contact_plan(s, m, CFG)
    assert x["site"]["owner_civ"] == COTTON and x["kind"] == "people" and x["gap_days"] == 28, x
    # sent there: the next people, not that one's next town; made or a year on with nothing come of it
    b = C.contact_book(m, True)["sites"]
    b[str(x["site"]["id"])] = {"st": "sent", "c": COTTON, "t": abs_tick(s), "k": "further"}
    assert C.contact_plan(s, m, CFG)["site"]["owner_civ"] == DIGNITY
    b["1"] = {"st": "made", "c": DIGNITY, "t": abs_tick(s), "k": "further"}
    b["2"] = {"st": "made", "c": 286, "t": abs_tick(s), "k": "further"}          # the mountain halls 36 away
    assert C.contact_plan(s, m, CFG)["site"] is None
    assert C.contact_plan(fort(400), m, CFG)["site"]["owner_civ"] == COTTON
    # DF says no at that town: another town of theirs
    b.clear()
    b[str(x["site"]["id"])] = {"st": "failed", "c": COTTON, "t": abs_tick(s), "k": "further"}
    y = C.contact_plan(s, m, CFG)["site"]
    assert y["owner_civ"] == COTTON and y["id"] != x["site"]["id"], y


@test("never bandits, forts, enemies or a people beyond 40 tiles; a hermit's fort meets nobody for trade")
def _():
    s = fort()
    assert {x["type"] for x in P.towns(s)} <= {"Town", "Hamlet", "ForestRetreat", "MountainHalls"} and P.towns(s)
    assert not {x["owner_civ"] for x in P.towns(s)} & {1317, 1242, 1358}
    for r in s["missions"]["raid_sites"]["rows"]:
        r["dist"] += 40
    assert P.contact(s, C.contact_candidates(s, mem(), CFG), mem(), CFG) is None
    s = fort()
    s["settings"]["traits"]["trade"] = -100
    assert P.contact(s, C.contact_candidates(s, mem(), CFG), mem(), CFG) is None


def errand(s, m, cfg=CFG):
    e = ME.envoy_plan(s, m, cfg)
    return e and (e["goal"], e["site"]["owner_civ"])


def sent(s, m, goal, civ):
    s = copy.deepcopy(s)
    sid = next(x["id"] for x in P.towns(s) if x["owner_civ"] == civ)
    s["missions"].setdefault("send", {})["last_by_goal"] = {goal: {"goal": goal, "site_id": sid, "result": "sent", "tick": abs_tick(s)}}
    P.note_errands(s, m, CFG)
    return s


def on(s, days, last):
    n = fort(days)
    n["missions"]["send"] = copy.deepcopy(last["missions"]["send"])
    for r, q in zip(n["missions"]["raid_sites"]["rows"], s["missions"]["raid_sites"]["rows"]):
        r["relation"] = q["relation"]
    return n


@test("the messenger's errands by turns: trade opened with the newly met first, then the worst feeling; once a year each")
def _():
    s, m = fort(), mem()
    s["missions"].setdefault("send", {})["last_by_goal"] = {}
    for r in s["missions"]["raid_sites"]["rows"]:
        if r.get("civ_id") == COTTON:
            r["relation"] = "Peace"
    assert switched(lambda: errand(s, m, OFF), peoples_on=False)[0] == "improve_trade", "open trade never came up"
    assert errand(s, m) == ("open_trade", COTTON)
    a = sent(s, m, "open_trade", COTTON)
    assert errand(on(s, 40, a), m) is None, "56 days between two"
    m.ext["tradewide"] = {"feel": {str(ELVES): ["terrible", 256], str(HUMANS): ["lukewarm", 256]}, "log": []}
    n = on(s, 60, a)
    assert errand(n, m) == ("improve_trade", ELVES), errand(n, m)
    b = sent(n, m, "improve_trade", ELVES)
    n = on(s, 120, b)
    assert errand(n, m) == ("improve_trade", HUMANS), errand(n, m)
    b = sent(n, m, "improve_trade", HUMANS)
    assert errand(on(s, 200, b), m) is None
    assert errand(on(s, 400, b), m) == ("open_trade", COTTON), "a year later, still no caravan of theirs"
    assert all(g != "request_peace" for g, _c in [errand(on(s, 400, b), m)])


@test("alone in the world: met and asked twice as often")
def _():
    s, m = fort(), mem()
    m.ext["homeland"] = {"state": "gone"}
    assert C.contact_plan(s, m, CFG)["gap_days"] == 14 and P.errand_gap(CFG, 168, m) == 28 and P.errand_gap(OFF, 168, m) == 168


@test("the effects files of the lane load, their switches are on")
def _():
    import effects
    from importlib import import_module
    for n in ("world_peoples", "world_agreements", "world_heirs", "world_homeland"):
        e = import_module(f"effects.{n}")
        assert CFG[e.SWITCH] is True and all(callable(x["read"]) for x in e.MEASURES)
        assert [x["read"](fort()) is not ... for x in e.MEASURES] and [x["read"]({}) for x in e.MEASURES] == [None] * len(e.MEASURES)
    assert effects


if __name__ == "__main__":
    finish()
