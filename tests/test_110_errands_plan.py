"""(0.110 1.13, 4.3) The squads' trips by turns, the errands beyond pillage, and the squads out
counted as the fort's own.

    python tests/test_110_errands_plan.py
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
import test_r47_raids as TR  # noqa: E402
import effects  # noqa: E402
import planner_errands as PE  # noqa: E402
import planner_messenger as ME  # noqa: E402
import planner_missions as PM  # noqa: E402
import planner_missions_follow as PF  # noqa: E402
import planner_raids as PR  # noqa: E402
from fort_people import fort_people  # noqa: E402
from planner import PLANNER_CONFIG as CFG, TICKS_PER_DAY as DAY, TICKS_PER_YEAR, abs_tick  # noqa: E402

fort, mem, raid = T.fort, T.mem, T.raid
NO_TURNS = {**CFG, "missions_turns_on": False}
NO_ERRANDS = {**CFG, "missions_errands_on": False}
A, B = TR.site(4, 26, 12, pop=5, relation="TotalWar"), TR.site(5, 26, 14, pop=6, relation="TotalWar")
FIND = {"result": "stopped", "step": "intent", "site_id": 4, "site": "Findkiss"}


def book(m) -> dict:
    return m.missions_seen["turns"]


def after(s, m, **runs):
    """The report with these last runs, read and booked."""
    s = copy.deepcopy(s)
    s["missions"]["send"]["last_by_goal"] = {g: {"goal": g, **o} for g, o in runs.items()}
    PE.note_turns(s, m, CFG)
    return s


def later(s, days):
    s = copy.deepcopy(s)
    t = abs_tick(s) + int(days * DAY)
    s["date"].update(year=t // TICKS_PER_YEAR, tick=t % TICKS_PER_YEAR)
    return s


def goes(s, m, cfg=CFG):
    return PM.mission_target(s, cfg, m)[0]


# --- 1.13: by turns ------------------------------------------------------------------------

@test("Findkiss (24 Dec, 66 raids asked): one 'not_offered' and the site is never asked again, the next one goes the "
      "same day; switched off, it would be asked again")
def _():
    s, m = fort([A, B]), mem()
    s1 = after(s, m, raid=dict(FIND, reason="not_offered", offers="EXPLORE", tick=abs_tick(s)))
    assert goes(s1, m, NO_ERRANDS)["site_id"] == 5 and PM._stopped(s1, "raid", CFG) is None
    s2 = later(s1, 900)
    assert goes(s2, m, NO_ERRANDS)["site_id"] == 5 and PE.refused_here(s2, 4, m)
    assert 4 in {r["site_id"] for r in PR.raid_candidates(s2, NO_TURNS, m)[0]}


@test("a word merely not read is no proof: 28 days, 84, 252, then a year; never for good, never 'explore'")
def _():
    m, s, waits = mem(), fort([A]), []
    for _n in range(5):
        s = after(s, m, raid=dict(FIND, reason="not_found", tick=abs_tick(s)))
        d = next(d for d in range(0, 400, 7) if not PE.refused_here(later(s, d), 4, m))
        waits.append(d)
        s = later(s, d)
    assert waits == [28, 84, 252, 336, 336], waits
    assert not book(m)["never"] and PE.explore_targets(s, m, CFG) == []


@test("taken over: the site may be asked again, and the old refusal still in the report isn't told to the new owner")
def _():
    m, s = mem(), fort([A])
    s = after(s, m, raid=dict(FIND, reason="not_offered", offers="EXPLORE", tick=abs_tick(s)))
    assert book(m)["never"]["4"]["owner"] == 26
    s["missions"]["raid_sites"]["rows"][0]["owner_id"] = 31
    for _n in range(3):
        PE.note_turns(s, m, CFG)
        assert book(m)["never"] == {} and not PE.refused_here(s, 4, m)


@test("nobody's site refused, then settled: asked again; a site merely missing from one report isn't")
def _():
    m, s = mem(), fort([TR.site(4, None, 12, pop=5, relation=None, bandit=True)])
    s = after(s, m, raid=dict(FIND, reason="not_offered", tick=abs_tick(s)))
    rows = s["missions"]["raid_sites"]["rows"]
    s["missions"]["raid_sites"]["rows"] = []
    PE.note_turns(s, m, CFG)
    assert "4" in book(m)["never"]
    s["missions"]["raid_sites"]["rows"] = [{**rows[0], "owner_id": 42}]
    PE.note_turns(s, m, CFG)
    assert book(m)["never"] == {}


@test("no tribute row there: only tribute is passed over, the site is still raided")
def _():
    m, s = mem(), fort([A])
    s = after(s, m, tribute=dict(FIND, reason="not_offered", tick=abs_tick(s)))
    assert PE.refused_here(s, 4, m, "tribute") and not PE.refused_here(s, 4, m, "raid")
    assert goes(later(s, 90), m)["goal"] == "raid"


@test("the site gone to least first, two trips a year each; the goals go round for ever: raid, tribute, pillage")
def _():
    m, s, trips = mem(), fort([A, B]), []
    for _n in range(16):
        t = goes(s, m)
        if t:
            trips.append((t["site_id"], t["goal"], abs_tick(s)))
            s = after(s, m, **{t["goal"]: {"result": "sent", "site_id": t["site_id"], "tick": abs_tick(s)}})
        s = later(s, 85)
    for sid in (4, 5):
        mine = [x for x in trips if x[0] == sid]
        assert [g for _s, g, _t in mine] == (["raid", "tribute", "pillage"] * 9)[:len(mine)] and len(mine) >= 6, trips
        for _s, _g, t in mine:
            assert sum(1 for x in mine if 0 <= t - x[2] < TICKS_PER_YEAR) <= 2, trips
    assert abs(sum(1 if x[0] == 4 else -1 for x in trips)) <= 1, trips


@test("a town of a people not met yet is left alone (they may send caravans); bandits and enemies aren't")
def _():
    town = TR.site(6, 40, 3, pop=5, typ="Town", relation="NoContact")
    camp = TR.site(7, 41, 3, pop=5, typ="Camp", relation="NoContact", bandit=True)

    def ids(cfg):
        return {r["site_id"] for r in PR.raid_candidates(fort([town, camp, A]), cfg, mem())[0]}
    assert 6 not in ids(CFG) and 4 in ids(CFG) and 6 in ids(NO_TURNS), (ids(CFG), ids(NO_TURNS))


# --- 4.3: the errands ------------------------------------------------------------------------

def target(goal, sid, who, **kw):
    return {"goal": goal, "site_id": sid, "site": f"Site{sid}", "dist": sid, "hostile": True, "at_war": True, "civ_id": 26,
            ("hf_id" if goal == "rescue" else "artifact_id"): who, "relation": "TotalWar", **kw}


@test("explore: only where DF showed it offers nothing else, and it goes through the rule with its squads")
def _():
    s, m = fort([A]), mem()
    s = after(s, m, raid=dict(FIND, reason="not_offered", offers="EXPLORE", tick=abs_tick(s)))
    p, notes = raid(s, m)
    assert p and p[0].action["goal"] == "explore" and p[0].action["site_id"] == 4, notes
    assert goes(s, m, NO_ERRANDS) is None


@test("a trip counts once somebody set out for it: one set up and never left costs neither the year's two nor the ten "
      "years of an exploration, and nothing else goes there meanwhile")
def _():
    s, m = fort([A]), mem()
    s = after(s, m, raid=dict(FIND, reason="not_offered", offers="EXPLORE", tick=abs_tick(s)))
    s = after(s, m, explore={"result": "sent", "site_id": 4, "tick": abs_tick(s), "sent_ac": 7})
    assert book(m)["explored"] == {} and not book(m)["hits"].get("4") and goes(s, m) is None
    dead = later(s, 29)
    m2 = copy.deepcopy(m)
    PE.note_turns(dead, m2, CFG)
    assert goes(dead, m2)["goal"] == "explore", "gone, and nobody ever left"
    s["missions"]["controllers"] = [{"id": 7, "goal": "SITE_INVASION", "intent": "EXPLORE", "site_id": 4, "departed": True}]
    PE.note_turns(s, m, CFG)
    s["missions"]["controllers"] = []
    PE.note_turns(s, m, CFG)
    assert len(book(m)["hits"]["4"]) == 1 and book(m)["setup"] == {}
    assert goes(later(s, 3000), m) is None and goes(later(s, 3400), m)["goal"] == "explore"


@test("a citizen DF doesn't list, or has elsewhere, holds up neither the other citizen nor the goal; he rests a season")
def _():
    for why in ("not_listed", "other_site"):
        s, m = fort([], targets=[target("rescue", 3, 100), target("rescue", 9, 200)]), mem()
        assert goes(s, m)["hf_id"] == 100
        s = after(s, m, rescue={"result": "stopped", "step": "pick", "reason": why, "site_id": 3, "hf_id": 100,
                                "tick": abs_tick(s)})
        assert goes(s, m)["hf_id"] == 200, why
        s["missions"]["targets"].pop()
        assert goes(later(s, 83), m) is None and goes(later(s, 85), m)["hf_id"] == 100


@test("a row that made no mission: the goal waits its day, then the other citizen comes first")
def _():
    s, m = fort([], targets=[target("rescue", 3, 100), target("rescue", 9, 200)]), mem()
    s = after(s, m, rescue={"result": "stopped", "step": "pick", "reason": "unexpected", "site_id": 3, "hf_id": 100,
                            "tick": abs_tick(s), "stops": 1})
    assert goes(s, m) is None and goes(later(s, 1.1), m)["hf_id"] == 200 and goes(later(s, 90), m)["hf_id"] == 200


@test("an artifact: never from a people at peace, one such errand a season; nothing the errands do gives one away")
def _():
    s, m = fort([], targets=[target("recover_artifact", 3, 31)]), mem()
    p, notes = raid(s, m)
    assert p and p[0].action["artifact_id"] == 31, notes
    peace = fort([], targets=[target("recover_artifact", 3, 31, hostile=False, at_war=False, civ_id=20, relation="Peace")])
    assert goes(peace, m) is None and goes(peace, m, NO_ERRANDS) is not None
    s = after(s, m, recover_artifact={"result": "sent", "site_id": 8, "artifact_id": 9, "tick": abs_tick(s)})
    assert goes(later(s, 80), m) is None and goes(later(s, 85), m)["artifact_id"] == 31
    assert set(ME.ENVOY_GOALS) == {"improve_trade", "open_trade", "request_peace"}
    assert set(p[0].action) == {"type", "goal", "site_id", "squad_ids", "artifact_id"}


@test("no squad leaves while a danger is near or unread, or a siege is on")
def _():
    base = fort([], targets=[target("rescue", 3, 100)])
    assert raid(base, mem())[0]
    for bad in ({"civ_alert": True}, {"world": {"sieges": [{"active": True}]}}, {"_errors": {"others_on_map": "x"}}):
        s = copy.deepcopy(base)
        s.update(bad)
        p, notes = raid(s, mem())
        assert not p, (bad, notes)


@test("three with weapons stay: never the last armed squad (six recruits without arms are no guard), nor when those on "
      "the roll are gone from the map or set up for another mission")
def _():
    def nine(armed=3, **row):
        s = fort([], targets=[target("rescue", 3, 100)])
        a, b = s["military"]["squads"][:2]
        a.update(members=3, power={"power": 90.0, "armed": 3})
        b.update(members=6, power={"power": 20.0, "armed": armed})
        s["military"].update(squads=[a, b], soldiers=9)
        s["missions"]["squads"] = [{"id": a["id"], "members": 3, "away": 0}, {"id": b["id"], "members": 6, "away": 0, **row}]
        return s
    assert PM.sendable_squads(nine(), CFG)[1] == 3
    assert PM.sendable_squads(nine(armed=0), CFG)[1] == 0 and not raid(nine(armed=0), mem())[0]
    assert PM.sendable_squads(nine(armed=2), CFG)[1] == 0
    s = nine(armed=6, gone=4)                 # five are there: the strong three stay, two at most go
    assert s["military"]["squads"][0]["id"] not in [q["id"] for q in PM.sendable_squads(s, CFG)[0]]
    assert PM.sendable_squads(nine(armed=6, controller=77), CFG)[1] == 0


@test("a missions report that failed, or a list cut at ten, brings nobody home: the return is told once, when he is home")
def _():
    s, m = fort([]), mem()
    c = {"id": 9, "goal": "RESCUE_HF", "site_id": 3, "squads": [s["missions"]["squads"][0]["id"]], "away": 0}
    s["missions"]["controllers"] = [c]
    s["missions"]["squads"][0].update(away=4, controller=9)
    PF.note_missions(s, m)
    assert list(m.missions_seen["out"]) == ["9"]
    for how in ("_errors", "none", "unknown", "cut"):
        bad = later(s, 1)
        if how == "_errors":
            bad["_errors"] = {"missions": "x"}
            bad["missions"] = {}
        elif how == "none":
            del bad["missions"]["controllers"]
        elif how == "unknown":
            bad["missions"].update(controllers=[], unknown=["world.army_controllers.all"])
        else:
            bad["missions"]["controllers"] = [{"id": 100 + i, "goal": "DIPLOMACY", "squads": []} for i in range(10)]
        PF.note_missions(bad, m)
        assert m.missions_seen["missions_back"] == 0 and list(m.missions_seen["out"]) == ["9"], how
    home = later(s, 9)
    home["missions"]["controllers"] = []
    home["missions"]["squads"][0].update(away=0, controller=None)
    PF.note_missions(home, m)
    assert m.missions_seen["missions_back"] == 1 and not m.missions_seen["out"]


@test("trade: the messenger asks a people at peace, once proven, one try a month; an offer of peace has its own switch")
def _():
    s = fort([], militarism=0)
    s["missions"]["sites"] = {"nearest": [{"id": 9, "name": "P", "dist": 5, "relation": "Peace", "owner_civ": 20, "type": "Town"}]}
    assert ME.envoy_plan(s, mem(), CFG)["goal"] == "open_trade" and ME.envoy_plan(s, mem(False), CFG) is None
    assert ME.envoy_plan(s, mem(), NO_ERRANDS) is None
    s["missions"]["send"]["last_by_goal"] = {"open_trade": {"result": "stopped", "reason": "unavailable", "site_id": 8,
                                                            "tick": abs_tick(s)}}
    assert ME.envoy_plan(later(s, 27), mem(), CFG) is None and ME.envoy_plan(later(s, 29), mem(), CFG)
    s["missions"]["sites"]["nearest"][0].update(relation="TotalWar", owner_civ=26)
    assert ME.envoy_plan(later(s, 29), mem(), CFG) is None
    old = {"missions_on": True, "missions_other_goals": False}     # a config from before these switches
    assert not any(ME.on(k, old) for k in ME.OPT_IN) and ME.on("missions_peace", old)


@test("the errands on and the turns off: three 'not_offered' and the old book passes the site over too")
def _():
    s, m = fort([A, B]), mem()
    for _n in range(3):
        s = later(s, 100)
        s["missions"]["send"]["last_by_goal"] = {"raid": dict(FIND, goal="raid", reason="not_offered", tick=abs_tick(s))}
        PM.note_unreachable(s, m, NO_TURNS)
    assert 4 in PM.unavailable_sites(s, "raid", m, NO_TURNS)


@test("two missions to one site keep their own names: by the run that made each, then by DF's goal")
def _():
    send = {"last_by_goal": {"raid": {"goal": "raid", "result": "sent", "site_id": 42, "sent_ac": 5},
                             "rescue": {"goal": "rescue", "result": "sent", "site_id": 42, "sent_ac": 9}}}
    assert PF._goal_of({"id": 9, "goal": "RESCUE_HF", "site_id": 42}, send) == "rescue"
    assert PF._goal_of({"id": 12, "goal": "RECOVER_ARTIFACT", "site_id": 42}, send) == "recover_artifact"
    assert PF._goal_of({"id": 12, "goal": "SITE_INVASION", "intent": "PILLAGE", "site_id": 42}, send) == "pillage"
    assert PF._goal_of({"id": 12, "goal": "SITE_INVASION", "site_id": 42}, send) == "raid"


# --- 1.13: the squads out are the fort's ------------------------------------------------------

def _away(total, away):
    s = fort([])
    s["dwarves"].update(total=total, away=away)
    return s


def _off(fn):
    CFG["missions_away_ours_on"] = False
    try:
        return fn()
    finally:
        CFG["missions_away_ours_on"] = True


@test("20 of 100 out: 100 people; no 'migrants' while they are out nor as they come home, no shrunken fort, no fall")
def _():
    import fallen
    import report
    import timeline
    from review import snapshot
    from strategist import detect
    home, out = _away(100, 0), _away(80, 20)
    assert fort_people(out) == 100 and _off(lambda: fort_people(out)) == 80
    assert "migrants" not in detect(snapshot(out), out, []) and "migrants" not in detect(snapshot(out), home, [])
    assert "migrants" in detect(snapshot(out), _away(85, 20), [])
    assert "migrants" in _off(lambda: detect(snapshot(out), home, []))
    m, days = mem(), timeline.days
    timeline.days = lambda _m: [{"pop": 100, "deaths": 0}] * 20
    try:
        assert not any("shrank" in x for x in report.trouble(out, m)), report.trouble(out, m)
        assert any("shrank" in x for x in _off(lambda: report.trouble(_away(70, 30), m)))
        assert "fallen" not in " ".join(report.trouble(_away(0, 5), m))
        assert "fallen" in report.trouble(_away(0, 0), m)[0]
    finally:
        timeline.days = days
    assert fallen.falls(_away(0, 5)) is None and fallen.falls(_away(0, 0))


# --- the effects files ------------------------------------------------------------------------

@test("the effects files load; the switches are on; a mission reads sent only by its own run")
def _():
    packs = {k: p for p in effects.load() for k in p["switches"]}
    for k in ("missions_turns_on", "missions_away_ours_on", "missions_errands_on"):
        assert k in packs and CFG[k] is True, sorted(packs)
    assert CFG["missions_peace_envoy"] is False
    assert not [b for b in effects.BROKEN if "errands" in b], effects.BROKEN
    chk = packs["missions_errands_on"]["effects"][0]["check"]
    act = {"type": "send_mission", "goal": "rescue", "site_id": 3, "hf_id": 100, "squad_ids": [1]}
    before, now = fort([]), fort([])
    assert chk(before, now, act, {}) in (False, None)
    run = {"goal": "rescue", "result": "sent", "site_id": 3, "sent_ac": 4, "tick": abs_tick(before) + 10}
    now["missions"]["send"]["last_by_goal"] = {"rescue": run}
    assert chk(before, now, act, {}) is True
    run["tick"] = abs_tick(before) - 10                                # an earlier one
    assert chk(before, now, act, {}) is False and chk(before, {}, act, {}) is None
    for p in ("missions_turns_on", "missions_away_ours_on", "missions_errands_on"):
        for q in packs[p]["measures"]:
            q["read"](now), q["read"]({})


if __name__ == "__main__":
    finish()
