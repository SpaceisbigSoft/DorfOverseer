"""(0.114 armycap) At least 45% of the adults at work, those off work counted (brain/planner_workforce.py).

    python tests/test_114_armycap_workforce.py
"""
from __future__ import annotations

import copy
import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import planner  # noqa: E402,F401
import features  # noqa: E402

features.load()
import planner_army_size as AS  # noqa: E402
import planner_workforce as W  # noqa: E402
from features import f_friends as FF  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory, Proposal  # noqa: E402
from planner_military_squads import civilian_cap, soldiers_wanted  # noqa: E402
import test_110_army_size as T  # noqa: E402

CFG = dict(PLANNER_CONFIG, gear_afford_on=True, gear_floor_by_type_on=False)     # 45% for every fort; by type: test_114_workfloor_types
DAY = 1200


def fort(adults=95, soldiers=47, off=None, day=0, friends=0, **kw):
    """No section of the bridge but those the count reads."""
    return {"date": {"year": 250, "tick": day * DAY}, "dwarves": {"total": adults + 4, "adults": adults, "in_squads": soldiers, "stress": {},
                                                                  **({"off_work": off} if off is not None else {})},
            "military": {"soldiers": soldiers, "soldiers_all": soldiers}, "others_on_map": {"threats_that_can_reach_dwarves": 0},
            "society": {"recreation": {"members": 0, "for_friends": friends}}, "needs": {"needs": {}, "stressed": []}, "civ_alert": False, **kw}


def settle(s, *acts, **cfg):
    ps, notes = [Proposal(a["type"], dict(a), "r", 4) for a in acts], []
    W.settle(s, {**CFG, **cfg}, ps, notes)
    return {p.action["type"]: p.action for p in ps}, notes


@test("one count: each off work once, a soldier never a worker, on duty or off; an older bridge reckoned")
def _():
    s = fort(95, 50, {"burrow": 5, "study": 2, "hospital": 3, "unfit": 1}, friends=2, freetime={"out": [{}, {}]})
    s["military"]["squads"] = [{"id": 1, "members": 10, "routine": "Off duty"}, {"id": 2, "members": 40, "routine": "Constant training"}]
    c = W.count(s, CFG)
    assert (c["working"], c["off_duty"], c["free_days"], c["friends"], c["need"]) == (34, 10, 2, 2, 43), c
    # game 3, summer: 20 in the burrow, 15 of them soldiers, 2 at study
    s = fort(95, 54, society={"recreation": {"members": 20, "for_friends": 4, "for_soldiers": 15}}, taverns={"study": {"n": 2}})
    s["dwarves"]["work_capable"] = 34
    assert W.count(s, CFG)["off"] == {"burrow": 5, "study": 2, "hospital": 0, "unfit": 0} and W.count(s, CFG)["working"] == 34
    s["dwarves"]["work_capable"] = 38                  # the sections are older than the adults: never more than are off
    assert sum(W.count(s, CFG)["off"].values()) == 3
    s = fort(78, 50, {}, dwarves={"total": 82, "adults": 78, "in_squads": 33, "away": 17, "off_work": {}})
    assert (W.count(s, CFG)["adults"], W.count(s, CFG)["working"]) == (95, 45)
    assert W.count({}, CFG) is None and W.line({}) == ""


@test("the army's cap falls by the cure, the hospital and the unfit, not by friends or scholars; off: as before")
def _():
    s = fort(95, 40, {"burrow": 5, "study": 2, "hospital": 3, "unfit": 1}, friends=2)
    assert civilian_cap(fort(), CFG) == 52 and civilian_cap(s, CFG) == 45
    assert civilian_cap(s, {**CFG, "gear_workforce_on": False}) == 52
    assert AS.volunteers_room(s, CFG) == 1 and AS.volunteers_room(s, {**CFG, "gear_workforce_on": False}) == 12


@test("the wounded of a week send nobody home; those off work for weeks do")
def _():
    s, m = T.fort_a(), Memory()
    q = s["dwarves"]
    q["off_work"] = {}
    got = []
    for week in range(11):
        s["date"] = dict(s["date"], year=258, tick=week * 7 * DAY)
        q["off_work"] = {"hospital": 8} if week >= 3 else {}
        cap = civilian_cap(s, CFG)
        got.append(AS.held_numbers(s, m, CFG, min(55, cap), {}, cap))
    assert got[2] == (55, 55) and got[3] == (47, 55) and got[6] == (47, 55), got
    assert got[7] == (47, 47), got                      # the wounded of four weeks
    m, first = Memory(), T.fort_a()                    # nothing known yet: no more go than before
    first["dwarves"]["off_work"] = {"hospital": 8}
    assert AS.held_numbers(first, m, CFG, 47, {}, 47) == (47, 55)


@test("nobody is sent home while the alarm is on; a danger's soldiers pass the cap")
def _():
    s = T.fort_a()
    assert T.trims(copy.deepcopy(s))[0]
    s["civ_alert"] = True
    assert not T.trims(s)[0]
    s = T.D.at(-100, [], total=30, adults=30)
    s["dwarves"]["off_work"] = {"hospital": 16}
    s["others_on_map"] = {"threats_that_can_reach_dwarves": 3}
    assert soldiers_wanted(s, 30, CFG, floor={"soldiers": 12}) >= 12 > civilian_cap(s, CFG)


@test("recruits before scholars before friends; a draft waits for those already there; the cure is never cut")
def _():
    rec = {"type": "recreation", "max": 8, "days": 28, "friends": 6, "friend_days": 7}
    fill, study = {"type": "squad_fill", "squad_id": 1, "count": 2}, {"type": "study_term", "max": 2, "days": 14}
    a, notes = settle(fort(95, 47, {}), fill, study, rec)
    assert (a["squad_fill"]["count"], a["study_term"]["max"], a["recreation"]["friends"]) == (2, 2, 1) and "45%" in notes[-1], (a, notes)
    a, notes = settle(fort(95, 50, {"burrow": 2}, friends=2), fill, study, rec)
    assert list(a) == [] and any("draft waits" in n for n in notes), (a, notes)
    a, _n = settle(fort(95, 50, {"burrow": 2}, friends=2, civ_alert=True), fill)
    assert a["squad_fill"]["count"] == 2                 # an alarm: at once
    a, _n = settle(fort(95, 2, {"burrow": 60}, friends=60), fill)
    assert a["squad_fill"]["count"] == 2                 # and the guard of 3
    low = fort(95, 52, {}, needs={"needs": {}, "stressed": [{"stress": "miserable"}] * 5})
    low["dwarves"]["stress"] = {"miserable": 5}
    a, _n = settle(low, rec, study)
    assert a == {"recreation": {"type": "recreation", "max": 8, "days": 28}}, a
    a, _n = settle(low, study, gear_workforce_on=False)
    assert a["study_term"]["max"] == 2


@test("Militarism at its top, four off work: the number wanted is four lower")
def _():
    s = T.D.at(200, [], total=98, adults=95)
    s["civ_alert"] = False
    s["dwarves"].update(in_squads=50, off_work={"burrow": 4})
    want = [soldiers_wanted(copy.deepcopy(s), 98, dict(CFG, gear_workforce_on=v)) for v in (False, True)]
    assert want == [52, 48], want


@test("the bridge: each civilian off work once, by why; a patient up at work is at work")
def _():
    lua = need_lua()
    src = (ROOT / "lua" / "ai-bridge-report.lua").read_text(encoding="utf-8")
    body = re.search(r"^function get_dwarves\(.*?^end$", src, re.S | re.M).group(0)
    rt = lua.LuaRuntime(unpack_returned_tuples=True) if hasattr(lua, "LuaRuntime") else __import__("lupa.lua53", fromlist=["x"]).LuaRuntime()
    rt.execute("""
      STRESS_LABELS, CRAFT_SKILLS = {[3] = 'fine'}, {}
      txt, inc = tostring, function(t, k) t[k] = (t[k] or 0) + 1 end
      df = {job_type = {Rest = 1, Dig = 2}, job_skill = {}}
      dfhack = {units = {isChild = function(u) return u.child end, isBaby = function() return false end, getStressCategory = function() return 3 end,
        getProfessionName = function() return 'x' end}}
      local function U(id, sq, job, care, child) return {id = id, child = child, military = {squad_id = sq}, job = {current_job = job and {job_type = job}},
        health = {flags = {needs_healthcare = care or false}}, social_activities = {}, status = {current_soul = {skills = {}}}} end
      FORT = {U(1, -1), U(2, -1), U(3, -1), U(4, -1, 1), U(5, -1, nil, true), U(6, -1, 2, true), U(7, 5, 1, true), U(8, -1, 2), U(9, -1, 1, true, true)}
      report_citizens = function() return FORT end
      reqscript = function(n)
        if n == 'ai-labor' then return {rec_member_ids = function() return {[1] = true, [2] = true} end,
          idle_excuse = function(u, r) return r[u.id] and 'recreation' or u.id == 3 and 'unfit' or nil end} end
        if n == 'ai-society-study' then return {member_ids = function() return {[2] = true} end} end
        error('none') end
    """)
    rt.execute(body)
    d = rt.eval("(get_dwarves())")
    assert dict(d["off_work"]) == {"burrow": 1, "study": 1, "hospital": 2, "unfit": 1} and d["work_capable"] == 4, dict(d["off_work"])


@test("the season's report says it, and the feature's switch is known")
def _():
    s = fort(95, 52, {"burrow": 3, "study": 2}, friends=1)
    t = W.line(s, CFG)
    assert t == "38 of 95 grown dwarves (40%; 5 short of this fort's floor of 45%); 52 soldiers; off work: 3 in the recreation burrow, 2 at study", t
    import report
    assert "- **At work:** 38 of 95" in report.text_for(s, Memory(), [], None)
    assert CFG["gear_workforce_on"] is True


if __name__ == "__main__":
    finish()
