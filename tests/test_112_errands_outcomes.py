"""(0.112 4.3, 4.2) What a mission came to, how strong an errand goes, and what the peoples think of the fort since.

    python tests/test_112_errands_outcomes.py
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
import test_missions as TM  # noqa: E402
import test_r47_raids as TR  # noqa: E402
import planner_errands as PE  # noqa: E402
import planner_messenger as ME  # noqa: E402
import planner_mission_outcomes as OC  # noqa: E402
import planner_missions as PM  # noqa: E402
import planner_missions_follow as PF  # noqa: E402
import planner_raids as PR  # noqa: E402
from planner import PLANNER_CONFIG as CFG, TICKS_PER_DAY as DAY, TICKS_PER_YEAR, abs_tick  # noqa: E402

fort, mem, raid = T.fort, T.mem, T.raid
A, B = TR.site(4, 26, 12, pop=5, relation="TotalWar"), TR.site(5, 26, 14, pop=6, relation="TotalWar")
CAMP = TR.site(7, 41, 10, pop=4, typ="Fortress", relation="NoContact", folk=0)       # Findkiss


def later(s, days):
    s = copy.deepcopy(s)
    t = abs_tick(s) + int(days * DAY)
    s["date"].update(year=t // TICKS_PER_YEAR, tick=t % TICKS_PER_YEAR)
    return s


def goes(s, m, cfg=CFG):
    return PM.mission_target(s, cfg, m)[0]


def held(sid, hf=100, **kw):
    return {"goal": "rescue", "site_id": sid, "site": f"Site{sid}", "dist": sid, "hostile": True, "at_war": True, "civ_id": 26, "hf_id": hf, **kw}


def trip(goal, sid, m, back, days=20, rows=(A, B, CAMP), men=0, target=None):
    """A mission of the first squad out and home; `back`: what the later report says besides."""
    s = fort(list(rows), targets=[target] if target else [])
    sq = s["missions"]["squads"][0]
    s["missions"]["controllers"] = [{"id": 9, "goal": "RESCUE_HF" if goal == "rescue" else "SITE_INVASION", "site_id": sid, "site": f"Site{sid}",
                                     "intent": {"tribute": "DEMAND_TRIBUTE"}.get(goal, goal.upper()), "squads": [sq["id"]], "away": 0}]
    sq.update(away=sq["members"], controller=9)
    PF.note_missions(s, m)
    home = later(s, days)
    home["missions"]["controllers"] = []
    home["missions"]["squads"][0].update(away=0, controller=None, members=sq["members"] - men)
    for k, v in back.items():
        home[k] = {**home.get(k, {}), **v}
    notes = PF.note_missions(home, m)
    e = [x for x in m.missions_seen["journal"] if x["event"] == "back"][-1]
    return home, e, notes


def rep(title, dead=0, **events):
    return {"title": f"Mission Report: {title} (Set out Summer 257)", "year": 257, "dead": dead, "events": events}


# --- how strong ------------------------------------------------------------------------------------------

@test("a citizen held where the squads don't clearly win is not gone for, it is said, and he holds up nothing else")
def _():
    s, m = fort([], targets=[held(3, 100, pop=200, type="DarkFortress"), held(9, 200, pop=4, type="Camp")]), mem()
    assert goes(s, m)["hf_id"] == 200 and goes(s, m, {**CFG, "missions_need_on": False})["hf_id"] == 100
    s["missions"]["targets"].pop()
    p, notes = raid(s, m)
    assert not p and any("don't clearly beat those who live there" in n for n in notes), notes


@test("an exploration: the least strong squad that beats who lives there, no weaker one, and nobody against too many")
def _():
    from planner_missions_party import party
    s = fort([])
    sq = [{"id": i, "members": 8, "power": {"power": p, "skill": 9.0, "armed": 8}} for i, p in ((1, 90.0), (2, 50.0), (3, 12.0))]

    def ids(pop):
        return [q["id"] for q in party(s, CFG, {"goal": "explore", "site_id": 99, "pop": pop, "type": "Fortress"}, sq)]
    assert ids(None) == [3] and ids(4) == [2] and ids(80) == [1, 2, 3] and ids(200) == [], [ids(x) for x in (None, 4, 80, 200)]


# --- explored without a refused raid first ------------------------------------------------------------------

@test("Findkiss: nobody who can speak lives there: explored at once; not when the count is unknown, at peace or too far")
def _():
    s, m, on = fort([CAMP]), mem(), {**CFG, "missions_explore_folk_on": True}
    p, notes = raid(s, m, on)
    assert p and (p[0].action["goal"], p[0].action["site_id"]) == ("explore", 7), notes
    for kw in ({"folk": None}, {"folk": 3}, {"relation": "Peace", "civ_id": 20, "owner_id": 20}, {"dist": 41}):
        assert PE.explore_targets(fort([{**CAMP, **kw}]), m, on) == [], kw
    assert PE.explore_targets(s, m, CFG) == []                      # (0.113) off: the count says nothing of what DF offers


@test("a site without \"Explore\" is passed over for good; the next one is explored, the goal waits for nothing")
def _():
    s, m = fort([CAMP, {**CAMP, "site_id": 8, "dist": 20}]), mem()
    s["missions"]["send"]["last_by_goal"] = {"explore": {"goal": "explore", "result": "stopped", "step": "intent", "reason": "not_offered",
                                                         "site_id": 7, "tick": abs_tick(s)}}
    PE.note_turns(s, m, CFG)
    on = {**CFG, "missions_explore_folk_on": True}
    assert goes(s, m, on)["site_id"] == 8 and goes(later(s, 900), m, on)["site_id"] == 8
    assert not PE.refused_here(s, 7, m, "raid")


@test("the messenger's errand goes first: no squad's mission in the same cycle (25 Dec: 'a mission is being sent already')")
def _():
    from planner import Proposal
    props = [Proposal("envoy", {"type": "send_envoy", "goal": "improve_trade", "site_id": 9}, "x", 6)]
    PM._mission_rule(fort([A]), CFG, props, [], mem())
    assert len([p for p in props if p.action["type"] == "send_mission"]) == 0


# --- home --------------------------------------------------------------------------------------------------

@test("the fallen are counted; a dear site rests a year, and then half as many again must be beaten")
def _():
    m = mem()
    home, e, notes = trip("raid", 4, m, {}, men=3, rows=(A, B))
    assert e["lost"] == 3 and "did not come home" in " ".join(notes), (e, notes)
    assert [goes(later(home, d), m)["site_id"] for d in (90, 180)] == [5, 5]
    assert goes(later(home, 90), m, {**CFG, "missions_outcomes_on": False})["site_id"] == 4
    assert OC.need_factor(home, 4, m) == 1.5 and OC.need_factor(later(home, 1100), 4, m) == 1.0
    need = {r["site_id"]: r["need"] for r in PR.raid_candidates(later(home, 400), CFG, m)[0]}
    assert abs(need[4] - 1.5 * PR.site_strength(A)) < 1e-6 and need[5] == PR.site_strength(B), need


@test("DF's own report is this mission's, not the messenger's that came in after it; its own count of the dead goes first")
def _():
    m = mem()
    reps = {"n": 5, "last": {"title": "Mission Report: Improve trade at Bakerpaths"},
            "recent": [rep("Improve trade at Bakerpaths"), rep("Raid Site4", 1, HIST_FIGURE_DIED=3), rep("Raid Site5")]}
    _h, e, _n = trip("raid", 4, m, {"missions": {**fort([A])["missions"], "reports": reps}})
    assert e["lost"] == 1 and "Raid Site4" in e["report"], e
    s = fort([A])
    s["missions"]["reports"] = reps
    assert "Raid Site4" in OC.report_of(s, "raid", '"Site4"')["title"] and OC.report_of(s, "raid", '"Site99"') == {}


@test("tribute: paid is told as tribute; refused is told too, and not asked there again for a year (it is raided meanwhile)")
def _():
    def run(events):
        m, s = mem(), fort([A])
        t = {"goal": "tribute", "site_id": 4, "site": '"Site4"', "men": {}, "stand": {}}
        s["missions"]["reports"] = {"recent": [rep("Demand tribute from Site4", 0, **events)]}
        e = {}
        return s, m, e, OC.came_home(s, m, t, e)
    s, m, e, w = run({"WAR_SITE_TRIBUTE_FORCED": 1})
    assert e["outcome"] == "tribute" and "they pay tribute" in w and not OC.rests(s, {"goal": "tribute", "site_id": 4}, m, CFG)
    s, m, e, w = run({"HF_CONFRONTED": 1})
    assert e["outcome"] == "refused" and OC.rests(s, {"goal": "tribute", "site_id": 4}, m, CFG)
    m.missions_seen["turns"] = {"hits": {"4": [[abs_tick(s) - 200 * DAY, "raid"]]}}
    assert goes(s, m)["goal"] == "pillage" and goes(s, m, {**CFG, "missions_outcomes_on": False})["goal"] == "tribute"


@test("a fort that only strikes back asks tribute in its turn")
def _():
    s, m = fort([{**A, "dist": 5, "hostile": True}], militarism=0), mem()
    m.missions_seen["turns"] = {"hits": {"4": [[abs_tick(s) - 200 * DAY, "raid"]]}}
    assert goes(s, m)["goal"] == "tribute" and goes(s, m, {**CFG, "missions_outcomes_on": False})["goal"] == "raid"


@test("not brought home: he comes behind the others and rests a season")
def _():
    m = mem()
    PE.note_turns(fort([]), m, CFG)
    home, e, _n = trip("rescue", 3, m, {}, rows=(), target=held(3))
    home["missions"]["status_of"] = {"hf": {"100": "held"}}
    w = OC.came_home(home, m, {"goal": "rescue", "site_id": 3, "hf_id": 100}, {"outcome": "held"})
    assert PE.times_failed(home, held(3), m)[0] == 1 and goes(home, m) is None and goes(later(home, 85), m)["hf_id"] == 100, w


# --- the peoples' feelings ------------------------------------------------------------------------------------

def feelings(m):
    return [x for x in m.missions_seen["journal"] if x["event"] == "feelings"]


@test("a people that turns after a mission is told once, in 112 days; those who went for peace leave it alone a year")
def _():
    m = mem()
    home, _e, _n = trip("explore", 7, m, {})
    PF.note_missions(later(home, 1), m)
    assert feelings(m) == []
    worse = later(home, 30)
    worse["missions"]["raid_sites"]["rows"][2]["relation"] = "TotalWar"
    notes = PF.note_missions(worse, m)
    f = feelings(m)
    assert len(f) == 1 and (f[0]["before"], f[0]["now"], f[0]["goal"]) == ("NoContact", "TotalWar", "explore"), f
    assert any("at war with us now, no contact before, since the fort's mission to explore" in n and "(worse)" in n for n in notes), notes
    PF.note_missions(later(worse, 1), m)
    assert len(feelings(m)) == 1
    assert OC.rests(worse, {"goal": "explore", "site_id": 99, "civ_id": 41}, m, CFG)
    assert not OC.rests(later(worse, 340), {"goal": "explore", "site_id": 99, "civ_id": 41}, m, CFG)
    late = later(home, 150)
    PF.note_missions(late, m)
    late["missions"]["raid_sites"]["rows"][2]["relation"] = "Peace"
    PF.note_missions(later(late, 1), m)
    assert len(feelings(m)) == 1, "long after: nothing of the mission's"


@test("the trade feeling of the people gone to is told; a report that failed tells nothing and forgets nothing")
def _():
    m, s = mem(), fort([A])
    m.ext = {"tradewide": {"feel": {"26": ["fair", 257]}}}
    t = {"goal": "improve_trade", "site_id": 4, "site": "Site4"}
    OC.set_out(s, m, t, [])
    assert t["civ"] == 26 and t["feel"] == "fair"
    OC.envoy_home(s, m, t, {})
    m.ext["tradewide"]["feel"]["26"] = ["terrible", 258]
    bad = {**later(s, 9), "_errors": {"world": "x"}}
    assert OC.note_watch(bad, m) == [] and len(OC.book(m)["watch"]) == 1
    (line, e), = OC.note_watch(later(s, 10), m)
    assert "word on trade with the fort is terrible now, fair before, since the fort's mission to ask for more trade" in line, line
    assert e["trade_now"] == "terrible"


@test("the messenger's trips are told by what he went for, not all as 'make contact'")
def _():
    m, s = mem(), fort([])
    s["missions"]["send"]["last_by_goal"] = {"improve_trade": {"goal": "improve_trade", "result": "sent", "sent_ac": 77, "site_id": 4, "tick": abs_tick(s)}}
    s["missions"]["controllers"] = [{"id": 77, "goal": "DIPLOMACY", "site_id": 4, "site": "Bakerpaths", "epp": 1, "departed": True, "squads": []}]
    PF.note_missions(s, m)
    home = later(s, 10)
    home["missions"]["controllers"] = []
    PF.note_missions(home, m)
    got = [(x["event"], x["goal"]) for x in m.missions_seen["journal"] if x.get("messenger")]
    assert got == [("out", "improve_trade"), ("back", "improve_trade")], got


@test("the peace envoy: off as shipped; on, an enemy's camp in reach is found, and the bench's scene sends him from any fort")
def _():
    camp = {**A, "owner_kind": "NomadicGroup"}
    s = fort([camp], militarism=0)
    on_ = {**CFG, "missions_peace_envoy": True}
    assert ME.envoy_plan(s, mem(), CFG) is None and ME.envoy_plan(s, mem(), on_)["goal"] == "request_peace"
    war = fort([camp], militarism=150)
    assert ME.envoy_plan(war, mem(), on_) is None
    scene = {**on_, "missions_peace_any": True}
    assert ME.envoy_plan(war, mem(), scene)["site"]["id"] == 4
    war["missions"]["send"]["last_by_goal"] = {"request_peace": {"goal": "request_peace", "result": "sent", "tick": abs_tick(war), "site_id": 4}}
    assert ME.envoy_plan(later(war, 20), mem(), scene) is None
    import scenario_firsts as F
    assert set(F.SCENARIOS["first_peace"]["config"]) <= set(CFG) and CFG["missions_peace_any"] is False


@test("switched off (or a config from before them): nothing is written down, told or rested")
def _():
    old = {"missions_on": True}
    assert not any(ME.on(k, old) for k in ("missions_outcomes_on", "missions_need_on", "missions_explore_folk_on", "missions_peace_any"))
    CFG["missions_outcomes_on"] = False
    try:
        m = mem()
        _h, e, _n = trip("raid", 4, m, {}, men=3)
        assert "lost" not in e and "outcomes" not in m.missions_seen, e
    finally:
        CFG["missions_outcomes_on"] = True


@test("the bench's peace scene: void without an enemy in reach, a pass once he is home, played only when asked for by name")
def _():
    import scenario_firsts as F
    s = fort([{**A, "owner_kind": "NomadicGroup"}])
    row = F.READ["peace"](s, mem())
    assert row["enemies"] == {"4": "TotalWar"} and F.lacks("peace", {"f": row, "pop": 90}) is None
    assert F.lacks("peace", {"f": {**row, "enemies": {}}, "pop": 90}) and F.lacks("peace", {"f": {**row, "proven": None}, "pop": 90})
    r = F.fake_read("first_peace", True, False, now=99)["good"]
    a, b = r[0]["f"], r[-1]["f"]
    assert "home again" in F.shown("peace", a, b, None) and F.shown("peace", a, {**b, "back": 1}, None) is None
    assert "did not come home" in F.short_of("peace", a, {**b, "back": 1}, None)
    assert "first_peace" in F.SCENARIOS and "first_peace" not in F.GROUP


# --- the bridge -------------------------------------------------------------------------------------------------

@test("the bridge: DF's flag is `spoils`: a delivery that isn't is tribute; the last reports' events and the fort's own dead")
def _():
    env = TM.world(r"""
local S, W, df = B.S, B.W, B.env.df
B.ENTS[200].histfig_ids = {1001, 1002}
df.history_event_type = {[1] = 'HIST_FIGURE_DIED', [2] = 'WAR_SITE_TRIBUTE_FORCED'}
local EV = {}
local function ev(id, t, victim) EV[id] = S{getType = function() return t end, victim_hf = victim} end
ev(5, 1, 1001); ev(6, 1, 4444); ev(7, 2)
df.history_event = {find = function(id) return EV[id] end}
for i = 1, 6 do table.insert(W.status.mission_reports, S{title = 'Raid ' .. i, year = 100 + i, flags = S{viewed = true}, campaigns = {}}) end
W.status.mission_reports[6].campaigns = {S{events_count = 3, event_id = {[0] = 5, [1] = 6, [2] = 7}}}
table.insert(W.status.spoils_reports, S{title = 'Tribute from Pits', flags = S{viewed = false, spoils = false}, item_counts = {3, 4}, creature_counts = {2, 1}})
""")
    r = env.report()
    new = r.reports.recent[1]
    assert len(r.reports.recent) == 4 and new.title == "Raid 6" and new.dead == 1, dict(new)
    assert new.events.HIST_FIGURE_DIED == 2 and new.events.WAR_SITE_TRIBUTE_FORCED == 1
    assert r.spoils.last.kind == "tribute" and r.spoils.last["items"] == 7 and r.spoils.last.livestock == 3
    assert len(r.unknown) == 0, TM.lst(r.unknown)


if __name__ == "__main__":
    finish()
