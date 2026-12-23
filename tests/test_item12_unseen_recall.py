"""(item12) A great beast DF announced but the fort hasn't seen gets the
cavern workers called up at once, and no new cavern work is begun while it
lives (brain/planner_unseen.py unseen_recall / recall_release, planner_threats
_cavern_beasts, planner_provisions cavern_target, planner_forestry cavern
logging, planner_core_threats great_present; lua/ai-threats-seal.lua
recall_only, lua/ai-bridge-actions-works.lua act_seal_cavern).

C (5 Dec): Knotechoes came hidden into Cavern2 (it could not walk to the
dwarves) while planters worked Cavern1; 14 game days went by with no recall,
then it could reach them, the seal was refused "Shorast ... is down in all
caverns: not sealed while a dwarf is on the far side" (the bridge never got
the recall: act_seal_cavern dropped it), and three civilians were killed.

    python tests/test_item12_unseen_recall.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, skip  # noqa: E402

import test_r138_g2 as g2  # noqa: E402
import test_fb_workers as fw  # noqa: E402
import planner_threats as pt  # noqa: E402
import planner_cavern_seal as pcs  # noqa: E402
import planner_provisions as PP  # noqa: E402
import planner_forestry as PF  # noqa: E402
import planner_switch as psw  # noqa: E402
from planner_core import Memory, abs_tick, great_present  # noqa: E402

CFG = g2.CFG
KNOT = {"id": 77, "name": "Knotechoes", "kind": "forgotten beast", "layer": "Cavern2"}   # hidden, can't reach
PLANTER = {"id": 5, "name": "Shorast, planter", "x": 120, "y": 150, "z": 135}             # in Cavern1


def recalls(props):
    return [p for p in props if p.action.get("type") == "seal_cavern" and p.action.get("recall_only")]


def real_seals(props):
    return [p for p in props if p.action.get("type") == "seal_cavern" and not p.action.get("open")
            and not p.action.get("recall_only")]


def alarm(props):
    return [p for p in props if p.action.get("type") == "civ_alert"]


def cycle(s, m, wall):
    s["wall_time"] = wall
    psw.note_switches(s, m)
    props, notes, m = g2.run(s, m)
    for p in props:
        psw.note_switch(p, {"ok": True}, s, m)
    return props, notes


# --- the recall -----------------------------------------------------------------------

@test("C 5 Dec: an unseen forgotten beast in Cavern2, a planter in Cavern1: the recall alone at once "
      "(nothing locked, no shut_out, no alarm)")
def _():
    s = g2.fort(dangers=[], unseen=[KNOT], down=[PLANTER])
    props, notes, m = g2.run(s)
    r = recalls(props)
    assert len(r) == 1, [(p.rule, p.action) for p in props]
    a = r[0].action
    assert a["recall"] is True and a["layer"] == pt.ALL_CAVERNS and not a.get("shut_out") and not a.get("open"), a
    assert a["recall_ticks"] == pcs.recall_ticks(False, CFG) and a["z1"] == 90 and a["z2"] == 138, a
    assert not real_seals(props) and not alarm(props), [(p.rule, p.action) for p in props]
    assert "Knotechoes" in r[0].reason and "Shorast" in r[0].reason, r[0].reason
    assert any("not yet seen" in n for n in notes), notes


@test("no beast, a planter below: no recall; an unseen beast and nobody below (no recall on): none either")
def _():
    props, _, _ = g2.run(g2.fort(dangers=[], down=[PLANTER]))
    assert not recalls(props) and not real_seals(props), props
    props, _, _ = g2.run(g2.fort(dangers=[], unseen=[KNOT]))
    assert not recalls(props), props
    # nobody below but the bridge's recall still holds dwarves: renewed (its plan would go stale)
    s = g2.fort(dangers=[], unseen=[KNOT])
    s["threats"]["cavern_recall"] = {"on": True, "members": 2}
    props, _, _ = g2.run(s)
    assert len(recalls(props)) == 1, props


@test("the caverns already sealed: no recall alone (the seal's own record stands)")
def _():
    s = g2.fort(dangers=[], unseen=[KNOT], down=[PLANTER], sealed={pt.ALL_CAVERNS: {"days": 0}})
    props, _, _ = g2.run(s)
    assert not recalls(props), props


@test("seen behaviour unchanged: a seen beast with a dwarf below gets the real seal with its recall")
def _():
    s = g2.fort(dangers=[g2.BEAST], down=[PLANTER])
    props, _, _ = g2.run(s)
    assert not recalls(props), props
    sl = real_seals(props)
    assert sl and sl[0].action.get("recall") and sl[0].action.get("openings"), [(p.rule, p.action) for p in props]
    # an unseen beast that CAN walk to the dwarves is sealed out as before (no recall alone)
    s = g2.fort(dangers=[], unseen=[dict(KNOT, can_reach_dwarves=True)], down=[PLANTER])
    props, _, _ = g2.run(s)
    assert real_seals(props) and not recalls(props), [(p.rule, p.action) for p in props]


@test("let go only once no great beast is left, after the quiet hold and the Switch's hold; never while "
      "one lives (no flapping)")
def _():
    m = Memory()
    s = g2.fort(dangers=[], unseen=[KNOT], down=[PLANTER])
    t0 = abs_tick(s)
    props, _ = cycle(s, m, 1000.0)
    assert recalls(props) and m.switches.get("cavern_recall", {}).get("on") is True, m.switches
    # the planter is up (burrowed), the beast still lives: renewed, never opened
    s = g2.fort(dangers=[], unseen=[KNOT])
    s["threats"]["cavern_recall"] = {"on": True, "members": 1}
    s["date"]["tick"] += 50
    props, _ = cycle(s, m, 1010.0)
    assert recalls(props) and not [p for p in props if p.action.get("open")], props
    # the beast gone: the quiet hold first
    s = g2.fort(dangers=[])
    s["threats"]["cavern_recall"] = {"on": True, "members": 1}
    s["date"]["tick"] += 100
    props, notes = cycle(s, m, 1020.0)
    assert not [p for p in props if p.action.get("type") == "seal_cavern"], props
    assert any("quiet hold" in n for n in notes), notes
    # quiet hold over, the Switch's hold not (10 real seconds later)
    q = int(CFG.get("seal_quiet_ticks", pcs.SEAL_QUIET_TICKS))
    s = g2.fort(dangers=[])
    s["threats"]["cavern_recall"] = {"on": True, "members": 1}
    s["date"]["tick"] = t0 + 50 + q + 10 - (abs_tick(s) - s["date"]["tick"])
    props, notes = cycle(s, m, 1030.0)
    assert not [p for p in props if p.action.get("type") == "seal_cavern"], props
    assert any("recall is let go soon" in n for n in notes), notes
    # an hour later: let go (seal_cavern open: nothing sealed, the recall released)
    props, notes = cycle(s, m, 1000.0 + 3600)
    op = [p for p in props if p.action == {"type": "seal_cavern", "layer": pt.ALL_CAVERNS, "open": True}]
    assert op, [(p.rule, p.action) for p in props]
    # nothing held any more: nothing to let go
    s["threats"]["cavern_recall"] = {"on": False}
    props, _ = cycle(s, m, 1000.0 + 7200)
    assert not [p for p in props if p.action.get("type") == "seal_cavern"], props


# --- no new cavern work ---------------------------------------------------------------

def cave_state(unseen=()):
    return {"deep": {"caverns": [{"name": "Cavern1", "discovered": True, "open": True, "z_top": 80, "z_bottom": 70,
                                  "junctions": [{"x": 20, "y": 20, "z": 81, "cave": {"x": 20, "y": 21, "z": 80}}]}],
                     "dangers": [], "unseen": [dict(x) for x in unseen]},
            "threats": {"sealed": {}}, "others_on_map": {"threats": []}}


@test("cavern farming: no cavern target while an unseen great beast lives (one before, as for a seen one)")
def _():
    assert PP.cavern_target(cave_state(), CFG) is not None
    assert PP.cavern_target(cave_state([KNOT]), CFG) is None
    s = cave_state()
    s["deep"]["dangers"] = [dict(KNOT)]
    assert PP.cavern_target(s, CFG) is None


def forest_state(marked=0, unseen=()):
    return {
        "civ_alert": False,          # (0.106) said by the report: unread counts as an alarm
         "stocks": {"wood": 3}, "settings": {}, "diplomacy": {}, "date": {"year": 5},
        "threats": {"openings": {"list": [{"x": 1, "y": 1, "z": 10, "building": "Door", "built": True}]},
                    "sealed": {}},
        "deep": {"caverns": [], "dangers": [], "unseen": [dict(x) for x in unseen]},
        "forestry": {"surface": {"trees": 4, "saplings": 0}, "cavern": {"trees": 30, "reachable": 12},
                     "inside": {"trees": 5, "reachable": 5}, "ai_marked": marked, "cavern_dangers": 0,
                     "layers": [{"z1": 10, "z2": 12, "trees": 30, "reachable": 12}]},
    }


def run_cave(s):
    p, n = [], []
    PF._cavern_logging_rule(s, None, CFG, 20, p, n)
    return p, n


@test("cavern logging: none while an unseen great beast lives (the AI's marks lifted once, then nothing); "
      "as before without one")
def _():
    p, _ = run_cave(forest_state())
    assert len(p) == 1 and p[0].rule == "cavern_logging", p
    s = forest_state()
    del s["civ_alert"]                                                   # (0.106 wood) the alarm not read: nobody sent down
    assert run_cave(s)[0] == []
    p, n = run_cave(forest_state(unseen=[KNOT]))
    assert p == [] and any("not yet seen" in x for x in n), (p, n)
    p, _ = run_cave(forest_state(marked=4, unseen=[KNOT]))
    assert len(p) == 1 and p[0].action == {"type": "cavern_logging", "stop": True}, p


@test("great_present: an unseen great beast counts as a seen one does (reaching, or on the surface); "
      "one in a cavern out of reach does not")
def _():
    s = {"others_on_map": {"threats": []}, "deep": {"unseen": [dict(KNOT)]}}
    assert not great_present(s)
    s["deep"]["unseen"] = [dict(KNOT, can_reach_dwarves=True)]
    assert great_present(s)
    s["deep"]["unseen"] = [dict(KNOT, layer="upper_levels")]
    assert great_present(s)
    assert not great_present({"others_on_map": {"threats": []}})


# --- the bridge -----------------------------------------------------------------------

@test("lua recall_only: those below called up (burrowed), nothing locked, no wait; the plan kept as "
      "recall_only, the watcher leaves it, the report keeps it; the open lets them go; sealed: nothing")
def _():
    if g2.LuaRuntime is None:
        skip("lupa not installed")
    L, E, R = fw.rig()
    door = E.G.tiles["5,5,21"]
    tiles = g2.T(L, [])
    fw.citizens(L, E, [g2.DWARF1, g2.DWARF2, dict(g2.FB, x=60, y=60, z=4), g2.HOME])
    E.df["global"].cur_year_tick = 100
    opts = g2.T(L, {"recall": True, "recall_only": True, "recall_ticks": 1200})
    r = E.seal_cavern("all caverns", tiles, False, True, 1, 20, True, opts)        # dry run: nobody burrowed
    assert r.ok and r.recall_only and r.below == 2 and not E.G.recall.assigned[1], dict(r)
    assert E.load_state().seal_plan is None
    r = E.seal_cavern("all caverns", tiles, False, False, 1, 20, True, opts)
    assert r.ok and r.recall_only and r.below == 2 and r.called_up == 2, dict(r)
    assert E.G.recall.assigned[1] and E.G.recall.assigned[2] and not E.G.recall.assigned[9], dict(E.G.recall.assigned)
    assert not door.door_flags.forbidden
    d = E.load_state()
    assert d.seal_plan.recall_only and d.seal_wait is None and not E.SEAL_WATCH.on, dict(d.seal_plan)
    assert d.sealed["all caverns"] is None
    # the watcher (if it ran) leaves it; the report neither restarts the watcher nor releases it
    r = E.seal_watch_beat()
    assert r.skipped == "recall only" and E.G.recall.assigned[2], dict(r)
    E.df["global"].cur_year_tick = 200
    out = E.recall_report(E.load_state())
    assert out.on and out.members == 2 and not E.SEAL_WATCH.on, dict(out)
    # a real seal later: its own wait from now (the recall alone began none)
    E.df["global"].cur_year_tick = 300
    o2 = g2.T(L, {"beast_zs": [[2, 8]], "beast_ids": [50], "recall": True, "recall_ticks": 300})
    r = E.seal_cavern("all caverns", g2.T(L, [{"x": 5, "y": 5, "z": 21}]), False, False, 1, 20, False, o2)
    assert r.waiting and r.recalling and r.wait_left == 300, dict(r)
    # the open with nothing sealed: plan dropped, the recall let go
    r = E.seal_cavern("all caverns", g2.T(L, []), True, False)
    assert r.nothing_to_do and not E.G.recall.assigned[1] and not R.status().on, dict(r)
    assert E.load_state().seal_plan is None
    # sealed already: the recall alone does nothing
    L, E, R = fw.rig()
    fw.citizens(L, E, [g2.DWARF2, g2.HOME])
    d = E.load_state()
    d.sealed["all caverns"] = L.table_from({"ids": L.table_from([]), "tick": 1})
    E.PART_LOCALS.save_state(d)
    opts = g2.T(L, {"recall": True, "recall_only": True, "recall_ticks": 1200})
    r = E.seal_cavern("all caverns", g2.T(L, []), False, False, 1, 20, True, opts)
    assert not r.ok and r.nothing_to_do and not E.G.recall.assigned[2], dict(r)


@test("source: the bridge action passes the recall to the seal (it was dropped: C 5 Dec)")
def _():
    src = (ROOT / "lua" / "ai-bridge-actions-works.lua").read_text(encoding="utf-8")
    for k in ("recall = a.recall == true", "recall_ticks = whole_number(a.recall_ticks)",
              "recall_near = whole_number(a.recall_near)", "recall_only = a.recall_only == true"):
        assert k in src, k


if __name__ == "__main__":
    finish()
