"""0.110 8.6: a landmark one level deep and missions on the ruler's menu, both seen finished in the night of 24 Dec.

    python tests/test_110_ruler_menu.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402

import planner_design as PD  # noqa: E402
import planner_missions as PM  # noqa: E402
import ruler_card as K  # noqa: E402
import ruler_catalog as C  # noqa: E402
import ruler_facts as F  # noqa: E402
import ruler_honest as H  # noqa: E402
import ruler_lease as lease  # noqa: E402
import ruler_offers as M  # noqa: E402
import ruler_turn as T  # noqa: E402
import ruler_works as W  # noqa: E402
import test_109_ruler_works as TW  # noqa: E402
from planner_core import Memory, abs_tick  # noqa: E402

CFG, D = TW.CFG, 1200
OFF = dict(CFG, ruler_menu_on=False)


def rows(s, m, cfg=CFG):
    return {r["kind"]: r for r in C.menu(s, m, lease.book(m.ext), cfg)}


def opened(s, m, kind, **params):
    r = rows(s, m)[kind]
    r["blockers"] = []
    lease.open_lease(lease.book(m.ext), r, {"name": "The Work", "params": {**{k: v[0] for k, v in r["params"].items()}, **params}},
                     abs_tick(s), "scripted", CFG)
    return m.ext["ruler"]["leases"][0]


def fort(home=3):
    s, m = TW.fort(), Memory()
    m.culture = None
    m.missions_seen = {"missions_back": home, "home_by": {"explore": home}}
    s["settings"].update(missions="explore", send_missions=True)
    s["missions"] = {"targets": [{"goal": "explore", "site_id": 5, "dist": 9}, {"goal": "recover_artifact", "site_id": 6, "dist": 30}]}
    return s, m


@test("the menu: both rows with the master on, also with no great works; neither with it off; every kind has its words")
def _():
    s, m = fort()
    got = rows(s, m, dict(CFG, ruler_works_rows=0, missions_errands_on=False))      # (else a people it knows nothing of counts as at peace)
    assert {"landmark", "missions"} <= set(got) and "mist" not in got, set(got)
    assert got["landmark"]["target"] == got["landmark"]["now_value"] + 1 == 1 and got["missions"]["target"] == 4
    assert got["missions"]["params"]["first"] == ["artifacts", "far places"], got["missions"]
    assert not {"landmark", "missions"} & set(rows(s, m, OFF)) and not {"landmark", "missions"} & set(C.offered_kinds(OFF))
    assert {"landmark", "missions"} <= set(C.offered_kinds(dict(CFG, ruler_works_rows=0)))
    from ruler_arms import WORDS
    for k in T.ROW_KINDS:
        assert k in K.WORK or k == "craft", k
        assert k in K.UNITS and k in WORDS and (k in T.FOUNDING_FRONT), k


@test("halls one level deep are offered, and the tombs of two that three forts finished (0.118)")
def _():
    s, m = fort()
    halls = rows(s, m)["landmark"]["params"]["hall"]
    assert halls[0] == "gate_hall" and set(halls) == {"gate_hall", "god_hall", "great_hall", "necropolis"}, halls
    PD.landmarks_of(m, create=True)["built_keys"] = [["gate_hall", None], ["chronicle_hall", "X"]]
    r = rows(s, m)["landmark"]
    assert "gate_hall" not in r["params"]["hall"] and (r["now_value"], r["target"]) == (2, 3), r


@test("no missions row in a fort that never had one home, that sends none, or that may only fight")
def _():
    s, m = fort(home=0)
    assert "missions" not in rows(s, m)
    s, m = fort()
    s["missions"] = {"targets": [{"goal": "raid", "site_id": 5}], "raid_sites": {"rows": [{"site_id": 5}]}}
    assert "missions" not in rows(s, m)              # (a raid would never be his)
    s, m = fort()
    s["settings"]["send_missions"] = False
    assert "missions" not in rows(s, m)
    s, m = fort()
    s["settings"]["missions"] = "off"
    assert "missions" not in rows(s, m)


@test("missions: the sort he chose goes first, a rescue still before it; only one of his sort counts as his step")
def _():
    s, m = fort()
    e = opened(s, m, "missions", first="far places")
    base = dict(CFG, missions_errands_on=False)       # (the errands ask more of a report than this fake has: test_110_errands_*)
    cfg = W.apply(s, m, base)
    assert cfg["ruler_mission_first"] == "explore"
    assert PM.mission_target(s, base, m)[0]["goal"] == "recover_artifact" and PM.mission_target(s, cfg, m)[0]["goal"] == "explore"
    s["missions"]["targets"].append({"goal": "rescue", "site_id": 7, "dist": 99})
    assert PM.mission_target(s, cfg, m)[0]["goal"] == "rescue"
    for goal, ok in (("rescue", True), ("explore", False), ("explore", True)):
        W.record({"type": "send_mission", "goal": goal, "site_id": 5}, {"ok": ok}, m)
    assert e["did"] == 1
    assert C.push(s, m, e, dict(CFG, ruler_stances_on=False), []) == []
    m.missions_seen["home_by"]["explore"] = 4
    b, now = lease.book(m.ext), abs_tick(s)
    ended = [x for t in (now, now + 2 * D) for x in lease.step(b, F.values(s, b, m), {}, t, CFG) if x["event"] == "closed"]
    assert ended[0]["row"]["result"] == "met" and "4 far trips brought home" in K.result_words(ended[0]["row"]), ended
    e = opened(*fort(), "missions")
    e["state"] = "suspended"
    assert W.apply(s, m, CFG) is CFG or "ruler_mission_first" not in W.apply(s, m, CFG)
    assert "ruler_mission_first" not in M.over(m, dict(CFG, ruler_mode="off"))


@test("a landmark: his own drawing in his own place and slot, one a lease; whole only when its pieces stand")
def _():
    s, m = fort()
    e = opened(s, m, "landmark", hall="gate_hall")
    p = next(p for p in TW.planned(s, m) if p.rule == "landmark_sites")
    x = PD.active_landmark(m)
    assert x["kind"] == "gate_hall" and x["ruler"] is True and "toward" not in p.action and W.mine(p, m), p
    PD.note_design(p, {"ok": True, "sites": [{"id": "S1", "ground": "rock", "near": []}]}, s, m, abs_tick(s))
    s["projects"].update(open=[{"id": 1, "kind": "jail"}, {"id": 2, "kind": "temple"}], max_open=2)
    p = next(p for p in TW.planned(s, m) if p.rule == "landmark")
    assert p.action["ruler"] is True and W.mine(p, m)
    W.record(p.action, {"ok": True}, m)
    assert e["did"] == 1 and "nature" not in W.entries(m)
    x.update(status="building", landmark_id=4, project_ids=[77])
    TW.planned(s, m)
    assert W.phase(s, m, "landmark") == "begun" and W.entries(m)["landmark"]["project"] == 77
    # built, by the builders' word, with a piece missing: he waits for it
    PD.mark_built(m, x, abs_tick(s))
    assert F.value(s, "landmarks", m) == 1 and W.phase(s, m, "landmark") == "done"
    s["projects"]["ruler_halls"] = [{"id": 77, "kind": "landmark", "phase": "done", "placed": 5, "done": 4, "promised": {"Statue": 5}}]
    assert H.judge(s, m, e, abs_tick(s), CFG) == "wait"
    s["projects"]["ruler_halls"][0]["done"] = 5
    assert H.judge(s, m, e, abs_tick(s), CFG) is None
    TW.planned(s, m)
    assert PD.active_landmark(m) is None and "ruler_landmark" not in W.apply(s, m, CFG)        # no second one in the same lease
    assert not W.lost(s, m, e, abs_tick(s))
    # the next one opened the same day begins with a count of its own; switched off, nothing more is drawn
    stale = dict(W.entries(m)["landmark"])
    m.ext["ruler"]["leases"].clear()
    W.apply(s, m, CFG)
    assert "landmark" not in W.entries(m) and rows(s, m)["landmark"]["repeat"] is True
    opened(s, m, "landmark")["id"] = 9
    F.side(m)["works"] = {"landmark": stale}
    assert W.apply(s, m, CFG)["ruler_landmark"] == "god_hall" and W.entries(m)["landmark"]["had"] == 1
    assert "ruler_landmark" not in W.apply(s, m, OFF)


@test("his landmark waits for a place of his own: no level of the fort's is held back for it, as for the fort's own overdue one")
def _():
    from types import SimpleNamespace
    from unittest.mock import patch
    from features import f_showpieces
    from planner_core import Proposal
    s, m = fort()
    opened(s, m, "landmark")
    TW.planned(s, m)
    ctx, left = SimpleNamespace(memory=m, traits={}, cfg=CFG), []
    for his in (True, False):
        PD.active_landmark(m)["ruler"] = his
        ps = [Proposal("bottleneck", {"type": "start_project", "kind": "workshops"}, "x", 5)]
        with patch.object(f_showpieces, "overdue", lambda *_a: True), patch.object(PD, "landmark_times", lambda *_a: None), \
                patch.object(PD, "open_slots", lambda _s: 1):
            f_showpieces.hold_filter(s, ctx, ps, [])
        left.append(len(ps))
    assert left == [1, 0], left


@test("a landmark no site was found for ends its lease; one given back before the first pick goes with the lease")
def _():
    s, m = fort()
    e = opened(s, m, "landmark")
    TW.planned(s, m), TW.planned(s, m)
    PD.active_landmark(m)["status"] = "dropped"
    assert W.lost(s, m, e, abs_tick(s))
    s, m = fort()
    opened(s, m, "landmark")
    TW.planned(s, m)
    assert PD.active_landmark(m)
    TW.end(m, s)
    TW.planned(s, m)
    assert PD.active_landmark(m) is None and "landmark" not in W.entries(m)


if __name__ == "__main__":
    sys.exit(finish())
