"""(0.116c) What a refusal has told is kept: the seventh game's 387 refusals (26 Dec), brain/refused_known.py.

    python tests/test_116c_refusals_known.py
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import planner_wells as W  # noqa: E402
from planner import Memory, PLANNER_CONFIG as CFG  # noqa: E402
from planner_core import Proposal, abs_tick  # noqa: E402
from planner_core_outcomes import _record_any_outcome as outcome  # noqa: E402
import planner_military_squads as Q  # noqa: E402

DAY = 1200
INSIDE = ("no open drop from a free floor inside the fort to clean water (the water below is stagnant or salt); and the water near the "
          "surface freezes in winter (a well over it would be taken down), so the AI looks only inside the fort")


@test("bridge: every floor 43 levels over the only cavern water: a longer shaft at the end of a gallery (four of five forts had none)")
def _():
    need_lua()
    import test_builder as TB
    B, G, LUA = TB.B, TB.W, TB.LUA

    def lake(z):
        TB._reset(True)
        B.CAVERN_NO_SPOT = None
        for x in range(93, 101):
            for y in range(56, 65):
                G.set(x, y, z + 1, LUA.table_from({"shape": "EMPTY", "feature": True}))
                G.set(x, y, z, LUA.table_from({"shape": "EMPTY", "feature": True, "liquid": True, "depth": 5}))
        a = LUA.eval("function(z) return {cavern = true, gallery = 40, toward = {{x = 96, y = 60, z = z}}} end")(z)
        return B.place_well(a, LUA.table_from({"year": 148, "tick": 100}), True)
    near = lake(61)
    assert near.ok and near.elevation == 70 and near.shaft == 7, near.error
    r = lake(27)
    assert r.ok and r.cavern and r.gallery > 0 and r.elevation == 70 and r.shaft == 41 and r.stairs == 42, (r.ok, r.error, r.shaft)
    r = lake(5)
    assert not r.ok and "not 2-60 levels above it" in r.error, r.error


def dry_fort():
    return {"date": {"year": 250, "tick": 226 * DAY, "season": "autumn"}, "dwarves": {"total": 15, "needs_medical_care": 0},
            "society": {"parched": 0}, "projects": {"open": [], "max_open": 2, "well_lids": []}, "buildings": {"other": {}},
            "stocks": {"drink": 400}, "env_hazards": {"frost": {"surface_temp": 10020, "freezing": False, "wells": [], "zones": []}}}


def well(s, m):
    props, notes = [], []
    W._well_rule(copy.deepcopy(s), m, {}, dict(CFG), props, notes)
    return [p.action for p in props if p.action["type"] == "place_well" and not p.action.get("cavern")], notes


@test("a well under the fort's own floors: asked once in 28 days, not at every new level; a search cut short or a warm land soon")
def _():
    s, m = dry_fort(), Memory()
    act = well(s, m)[0][0]
    assert act.get("inside_only") is True
    now = abs_tick(s)
    outcome(act, {"ok": False, "error": INSIDE}, s, m, now)
    s["date"]["tick"] += 8 * DAY
    a, notes = well(s, m)
    assert not a and any("looked at again in 20 day(s)" in n for n in notes), (a, notes)
    m2 = copy.deepcopy(m)
    m2.well_failure = INSIDE.replace("salt)", "salt; the search ran out of time)")
    assert well(s, m2)[0]
    warm = copy.deepcopy(s)
    warm["env_hazards"]["frost"]["surface_temp"] = 10070
    m3 = Memory(well_failure=INSIDE, last_fired=dict(m.last_fired))      # (one that never read the cold)
    assert "inside_only" not in well(warm, m3)[0][0]
    s["date"]["tick"] += 20 * DAY
    assert well(s, m)[0]


@test("no floor inside yet: the shelter is asked for again in three days, not on day 44; another refusal waits its four weeks")
def _():
    s = {"civ_alert_ready": False, "settings": {"alert_shelter": True}, "date": {"year": 250, "tick": 15 * DAY}}
    for why, days in (("found no inside tiles to shelter in", 3), ("the game would not make the burrow", 28)):
        m = Memory()
        for _i in range(2):
            outcome({"type": "setup_shelter"}, {"ok": False, "error": why}, s, m, abs_tick(s))
        for d in (days - 1, days):
            later = dict(s, date={"year": 250, "tick": (15 + d) * DAY})
            assert Q._shelter_due(later, m) is (d == days), (why, d)
    m = Memory()
    for _i in range(12):
        outcome({"type": "setup_shelter"}, {"ok": False, "error": "found no inside tiles to shelter in"}, s, m, abs_tick(s))
    assert not Q._shelter_due(dict(s, date={"year": 250, "tick": 19 * DAY}), m), "a fort that never digs: four weeks again"


@test("War-hold: a leatherworks with no floor for it, three times: its room is dug; a full slot list leaves it as it was")
def _():
    import test_109_clothes as TC
    from planner_attempts import record_attempt
    s = dict(copy.deepcopy(TC.A), civ_alert=False)
    s["projects"] = {"open": [], "max_open": 2}
    m, act = Memory(), {"type": "place_mood_shop", "kind": "Leatherworks"}
    now = abs_tick(s)

    def asked(s=s):
        ps = []
        TC.C.leather_shop(s, NS(cfg=CFG, memory=m), ps, [])
        return [p.action for p in ps]
    no = {"ok": False, "error": "no free 3x3 of roofed floor in the fort for a Leatherworks (none by the gate, no empty room or hall elsewhere)"}
    for i in range(3):
        assert asked() == [act], i
        record_attempt(m, Proposal("gear_leather_shop", act, "", 4), no, now + i * 5 * DAY, s, CFG)
    assert asked() == [{"type": "start_project", "kind": "workshops", "shops": ["Leatherworks"]}]
    assert asked(dict(s, projects={"open": [{"kind": "bedrooms"}] * 2, "max_open": 2})) == [act]


@test("a hold for want of floor does not end with every newcomer; one for want of people does")
def _():
    from planner_attempts import fingerprint
    p = Proposal("gear_leather_shop", {"type": "place_mood_shop", "kind": "Leatherworks"}, "", 4)
    s = {"dwarves": {"adults": 20}, "projects": {}}
    assert "dwarves" not in fingerprint(p, s, "no free #x# of roofed floor in the fort for a Leatherworks")
    for why in ("nobody free to take the post", "no free worker", "no suitable dwarves could be added"):
        assert fingerprint(p, s, why).get("dwarves") == 20, why


@test("marked digging: one a miner has just taken is not asked for, nor for 28 days one that lies by water")
def _():
    import test_114_refdig_stale as TS
    assert TS.ask(TS.state(TS.patch(cause="taken", held=1, fresh=True)))[0] == []
    assert TS.ask(TS.state(TS.patch(cause="taken", held=1)))[0]
    m = Memory()
    m.ext["works_finish"] = {}

    def once(d, said):
        ps = []
        TS.F.finish_rule(TS.state(TS.patch(pri=2, days=5 + d, of=None)), NS(cfg=TS.CFG, memory=m, now=TS.NOW + d * DAY), ps, [])
        for p in ps:
            TS.F.FEATURE["record"](p.action, dict({"_rule": p.rule}, **said), m, TS.NOW + d * DAY)
        return len(ps)
    water = {"ok": False, "error": "a tile of it lies by water or magma, or could not be read: left to its own rules"}
    assert [once(d, water) for d in (0, 5, 10, 27, 28)] == [1, 0, 0, 0, 1]
    m.ext["works_finish"] = {}
    assert [once(d, {"ok": False, "error": "it is being dug again"}) for d in (0, 4, 5)] == [1, 0, 1]


if __name__ == "__main__":
    finish()
