"""(0.118v) Missions home and away as they are: who isn't on the map yet is no loss, a mission that has been and gone
is not "still not set out", and no fort's soldiers wait for ever for a first messenger.

    python tests/test_118v_offence_home.py
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

need_lua()
import test_106_missions as T  # noqa: E402
import test_112_errands_outcomes as TO  # noqa: E402
import planner_mission_outcomes as OC  # noqa: E402
import planner_missions_follow as PF  # noqa: E402
import planner_missions_way as PW  # noqa: E402
from planner import PLANNER_CONFIG as CFG, TICKS_PER_DAY as DAY, abs_tick  # noqa: E402

fort, mem, raid, later, A = T.fort, T.mem, T.raid, TO.later, TO.A


def home_with(gone, dead=0, **rep):
    """A raid of ten home by DF's report, `gone` of them on the roll and not on the map."""
    s, m = fort([A]), mem()
    PF.note_missions(s, m)                                   # (at home: nobody gone)
    sq = s["missions"]["squads"][0]
    s["missions"]["controllers"] = [{"id": 9, "goal": "SITE_INVASION", "site_id": 4, "site": "Site4", "intent": "RAID", "squads": [sq["id"]], "away": 0}]
    sq.update(away=sq["members"], controller=9)
    PF.note_missions(s, m)
    home = later(s, 9)
    home["missions"].update(controllers=[], reports={"n": 1, "recent": [{**TO.rep("Raid Site4", dead, WAR_PLUNDERED_SITE=1), **rep}]})
    home["missions"]["squads"][0].update(away=0, controller=None, gone=gone)
    notes = PF.note_missions(home, m)
    return home, m, [x for x in m.missions_seen["journal"] if x["event"] == "back"][-1], notes


@test("nine of ten not on the map yet as DF ends the raid (its report: nobody fell): no loss, the site not \"too dear\"; in later: nothing said")
def _():
    home, m, e, notes = home_with(9)
    assert (e["went"], e["lost"], e["late"]) == (10, 0, 9), e
    assert not any("did not come home" in n or "too dear" in n for n in notes), notes
    b = OC.book(m)
    assert not b["hard"] and not b.get("dead") and OC.need_factor(home, 4, m) == 1.0
    in_ = later(home, 5)
    in_["missions"]["squads"][0]["gone"] = 0
    n = PF.note_missions(in_, m)
    assert not OC.book(m)["late"] and not OC.book(m)["hard"] and not any("never came home" in x for x in n), n


@test("still nowhere two weeks on: lost, told once, the site rests")
def _():
    home, m, _e, _n = home_with(4, dead=1)
    assert OC.book(m)["dead"] == 1 and not OC.book(m)["hard"]
    assert not any("never came home" in n for n in PF.note_missions(later(home, 10), m))
    n = PF.note_missions(later(home, 15), m)
    assert any("4 of the 10 sent to raid" in x and "too dear" in x for x in n), n
    assert OC.book(m)["dead"] == 4 and OC.book(m)["hard"]["4"][0] == 1
    assert not any("never came home" in x for x in PF.note_missions(later(home, 16), m))


@test("DF's list full: a late one struck off the squad's roll since is lost all the same; with a whole list saying nobody fell he isn't")
def _():
    for full in (True, False):
        home, m, e, _n = home_with(3, full=full)
        assert (e["lost"], e["late"]) == (0, 3), e
        s = later(home, 15)
        q = s["missions"]["squads"][0]
        q.update(gone=0, members=q["members"] - 3)
        n = PF.note_missions(s, m)
        assert any("3 of the 10 sent to raid" in x and "never came home" in x for x in n) is full, (full, n)
        assert (OC.book(m).get("dead") or 0) == (3 if full else 0)
    home, m, _e, _n = home_with(3, full=True)                 # all walked in: nothing
    s = later(home, 15)
    s["missions"]["squads"][0]["gone"] = 0
    assert not any("never came home" in x for x in PF.note_missions(s, m)) and not OC.book(m)["late"]


@test("an army gone again before its mission ends has been and gone: not \"still hasn't set out\", and no gate opened for it")
def _():
    s, m = fort([A]), mem()
    c = {"id": 9, "goal": "SITE_INVASION", "site_id": 4, "site": "Site4", "intent": "RAID", "squads": [s["missions"]["squads"][0]["id"]],
         "away": 1, "departed": True, "since": {"year": s["date"]["year"], "tick": s["date"]["tick"]}}
    s["missions"]["controllers"] = [c]
    PF.note_missions(s, m)
    PF.note_missions(later(s, 1), m)
    s2 = later(s, 20)
    s2["missions"]["controllers"][0].update(departed=False, way_blocked=3)
    s2["missions"]["way_out"] = {"known": True, "shut": [{"id": 1, "kind": "gate", "x": 1, "y": 2, "z": 3}]}
    fresh = copy.deepcopy(s2)
    n = PF.note_missions(s2, m)
    assert not any("still hasn't set out" in x for x in n), n
    assert PW.departure_words(s2, s2["missions"]["controllers"][0], CFG) == ""
    p, notes = [], []
    PW._mission_way_rule(s2, CFG, p, notes, m)
    assert not p and not notes, (p, notes)
    PW._mission_way_rule(fresh, CFG, p, notes, mem())         # one that never left is still looked after
    assert p or notes


@test("no messenger home a year after the first look, or the messenger switched off: the squads wait no longer")
def _():
    s = fort([A])
    m = mem(False)
    m.world_seen["contacts"]["first_look"] = abs_tick(s) - 300 * DAY
    p, notes = raid(s, m)
    assert not p and any("one messenger must first go out" in n for n in notes), notes
    m.world_seen["contacts"]["first_look"] = abs_tick(s) - 340 * DAY
    assert raid(s, m)[0], raid(s, m)[1]
    off = copy.deepcopy(s)
    off["settings"] = {**off.get("settings", {}), "send_messenger": False}
    assert raid(off, mem(False))[0], raid(off, mem(False))[1]


if __name__ == "__main__":
    finish()
