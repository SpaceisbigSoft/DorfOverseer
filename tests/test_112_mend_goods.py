"""(0.112, the reader's findings on goods, missions, zoo and saga) What was wrong in the merged branches, a test each.

    python tests/test_112_mend_goods.py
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
import test_112_craft_zoo as Z  # noqa: E402
import test_112_errands_outcomes as E  # noqa: E402
import test_112_trade_more as TM  # noqa: E402
import planner_mission_outcomes as OC  # noqa: E402
import planner_missions_follow as PF  # noqa: E402
import planner_trade_wide as W  # noqa: E402
import saga  # noqa: E402
import saga_words  # noqa: E402
from planner import Memory, note_cycle  # noqa: E402

CFG = E.CFG
OLD_REP = E.rep("Raid Site4", 3, HIST_FIGURE_DIED=3)


def journey(goal, reports_out, reports_home, m=None, gone0=None, gone1=0):
    """The first squad's mission to Site4, from the day before it left (`gone0`: off the map already) to its return."""
    m, s = m or E.mem(), E.fort([E.A])
    sq = s["missions"]["squads"][0]
    s["missions"]["reports"] = reports_out
    if gone0 is not None:
        sq["gone"] = gone0
        PF.note_missions(s, m)
        s = E.later(s, 1)
        sq = s["missions"]["squads"][0]
        sq.pop("gone")                       # (the bridge: a squad with a controller has nobody `gone`)
    s["missions"]["controllers"] = [{"id": 9, "goal": "SITE_INVASION", "site_id": 4, "site": "Site4", "squads": [sq["id"]], "away": 0,
                                     "intent": {"tribute": "DEMAND_TRIBUTE"}.get(goal, goal.upper())}]
    sq.update(away=sq["members"], controller=9)
    PF.note_missions(s, m)
    home = E.later(s, 20)
    home["missions"].update(controllers=[], reports=reports_home)
    home["missions"]["squads"][0].update(away=0, controller=None, gone=gone1)
    PF.note_missions(home, m)
    return m, [x for x in m.missions_seen["journal"] if x["event"] == "back"][-1]


@test("an earlier mission's report is not this one's: its dead aren't counted again, no tribute is 'refused' by it")
def _():
    was = {"n": 3, "recent": [OLD_REP]}
    m, e = journey("raid", was, was)
    assert e["lost"] == 0 and not OC.book(m)["hard"], e
    m, e = journey("tribute", was, was)
    assert "outcome" not in e and not OC.book(m)["empty"], e
    m, e = journey("raid", was, {"n": 4, "recent": [E.rep("Raid Site4", 1, HIST_FIGURE_DIED=1), OLD_REP]})
    assert e["lost"] == 1, e
    m, e = journey("raid", was, {"n": 4, "recent": [E.rep("Improve trade at Bakerpaths"), OLD_REP]})
    assert e["lost"] == 0, e


@test("the messenger's second visit does not tell the first one's outcome")
def _():
    m, s = E.mem(), E.fort([])
    s["missions"]["reports"] = {"n": 2, "recent": [E.rep("Make contact with Bakerpaths", 0, TOPICAGREEMENT_REJECTED=1)]}
    s["missions"]["controllers"] = [{"id": 77, "goal": "DIPLOMACY", "site_id": 4, "site": "Bakerpaths", "epp": 1, "departed": True, "squads": []}]
    PF.note_missions(s, m)
    home = E.later(s, 10)
    home["missions"]["controllers"] = []
    PF.note_missions(home, m)
    e = [x for x in m.missions_seen["journal"] if x["event"] == "back"][-1]
    assert "outcome" not in e and "events" not in e, e


# (0.118v, a meant change) at the mission's end he is late, not lost: DF ends it days before the men have walked in (15 of 45
# were told as losses). He is still never called home, and is lost two weeks on: tests/test_118v_offence_home.py
@test("a soldier still on the roll and nowhere on the map since is not 'home', though nobody fell; one gone before is no loss")
def _():
    none, new = {"n": 0}, {"n": 1, "recent": [E.rep("Raid Site4", 0, HF_CONFRONTED=2)]}
    m, e = journey("raid", none, new, gone0=0, gone1=3)
    assert (e["lost"], e["late"]) == (0, 3) and len(OC.book(m)["late"]) == 1 and not OC.book(m)["hard"], e
    m, e = journey("raid", none, new, gone0=1, gone1=1)
    assert e["lost"] == 0 and "late" not in e, e
    m, e = journey("raid", none, none, gone0=1, gone1=1)
    assert e["lost"] == 0 and "late" not in e, ("no report at all", e)


@test("DF lists 64 events a battle: a full list is not the last word on the dead")
def _():
    m = E.mem()
    _h, e, _n = E.trip("raid", 4, m, {"missions": {**E.fort([E.A])["missions"], "reports": {"n": 1, "recent": [
        {**E.rep("Raid Site4"), "full": True}]}}}, men=0)
    assert e["lost"] == 0
    s = E.fort([E.A])
    sq = s["missions"]["squads"][0]
    t = {"men": {str(sq["id"]): sq["members"] + 2}}
    # (0.118v: _lost says (the fallen, off the roll, late); the two missing from a full list's squad count as before)
    assert OC._lost(s, t, {"dead": 0, "full": True}) == (2, 2, 0) and OC._lost(s, t, {"dead": 0}) == (0, 0, 0)
    env = E.TM.world(r"""
local S, W, df = B.S, B.W, B.env.df
df.history_event = {find = function() return nil end}
table.insert(W.status.mission_reports, S{title = 'Long', year = 1, flags = S{viewed = true}, campaigns = {S{events_count = 64, event_id = {}}}})
table.insert(W.status.mission_reports, S{title = 'Short', year = 2, flags = S{viewed = true}, campaigns = {S{events_count = 3, event_id = {}}}})
""")
    r = env.report().reports.recent
    assert r[1].full is None and r[2].full is True


@test("a fort whose own config has the outcomes off books none, its messenger's neither")
def _():
    s = E.fort([E.A])
    sq = s["missions"]["squads"][0]
    s["missions"]["controllers"] = [{"id": 77, "goal": "DIPLOMACY", "site_id": 4, "site": "X", "epp": 1, "departed": True, "squads": []},
                                    {"id": 9, "goal": "SITE_INVASION", "intent": "RAID", "site_id": 4, "site": "Site4", "squads": [sq["id"]], "away": 1}]
    m = E.mem()
    note_cycle(s, m, {**CFG, "missions_outcomes_on": False})
    seen = m.missions_seen
    assert seen["trips"] and seen["out"] and not any("stand" in t for t in [*seen["trips"].values(), *seen["out"].values()]), seen
    m = E.mem()
    note_cycle(s, m, CFG)
    assert all("stand" in t for t in [*m.missions_seen["trips"].values(), *m.missions_seen["out"].values()])


@test("the party's switch off: an errand is still judged by who lives there")
def _():
    sq = [{"id": i, "members": 8, "power": {"power": 30.0, "skill": 9.0, "armed": 8}} for i in (1, 2)]
    for on_ in (True, False):
        cfg = {**CFG, "missions_party_on": on_}
        got = [OC.beats(E.fort([]), {"goal": "rescue", "site_id": 99, "pop": p, "type": "Camp"}, sq, cfg) for p in (3, 400)]
        assert got == [True, False], (on_, got)


@test("animals only one trainer can take are not shared: three war dogs and one that may hunt")
def _():
    s = Z.dogs(1)
    s["society"]["animals"]["war_candidates"] = 3
    got = {p.rule: p.action["max"] for p in Z.asked(s, before=Z.both(3, 1))}
    assert got == {"war_animals": 3}, got                              # (the hunters have one, the war none)
    s["society"]["animals"]["war_candidates"], s["herd"]["hunt_candidates"] = 1, 5
    got = {p.rule: p.action["max"] for p in Z.asked(s, before=Z.both(1, 2))}
    assert got == {"train_hunt": 2, "war_animals": 1}, got


def export(s, memory=None):
    class Ctx:
        cfg = TM.CFG
    Ctx.memory = memory or Memory()
    out = []
    W.export_rule(s, Ctx, out, [])
    return [p.action["recipe"] for p in out if p.rule == "export_stock"]


@test("gold to spare goes into the goods to sell though an agreement pays for rock; not the court's gold, and a forge is shop enough")
def _():
    s = TM.fort()
    s["military"]["gear"].update(all_bars={"PLATINUM": 40}, forges=2)
    s["supplies"]["fuel"] = 60
    s["buildings"]["workshops"] = {**s["buildings"]["workshops"], "MetalsmithsForge": 2, "Craftsdwarfs": 1}
    keep = W.best_export
    W.best_export = lambda *a: ("FIGURINE", "stone_figurine", 180, "The Moral Wire")
    try:
        assert export(s) == ["metal_crafts"]
        s["court"] = {"best": 0}
        m = Memory()
        m.ext = {"court": {"zone": 5}}
        assert export(s, m) == ["stone_figurine"], export(s, m)
        bare = copy.deepcopy(s)
        bare["buildings"]["workshops"].pop("Craftsdwarfs")
        assert export(bare) == ["metal_crafts"] and export(bare, m) == []
        s["trade"]["goods_value"] = 9000
        assert export(s) == ["stone_figurine"]
        W.best_export = lambda *a: None
        s["trade"]["goods_value"] = 1400
        assert "metal_crafts" not in export(s, m)
    finally:
        W.best_export = keep


@test("a were-creature's dead are its own, though the first word of it had only half its name")
def _():
    s, t = saga.Saga(rows=[], tales=True), 256 * 403200
    b = {"part": "beast", "name": "Gospo Taramshasttol", "call": "the weregiraffe Gospo", "role": "weregiraffe child", "side": "enemy", "known": []}
    k = dict(b, part="killer", name="Gospo Taramshasttol Inspuzothla Oñir", unit=2)
    d = {"part": "dead", "name": "Urist Letmoskab", "call": "Urist", "role": "miner", "side": "ours", "unit": 1, "known": []}
    s.add("curse:g", "curse", t + 155720, [b], "the weregiraffe Gospo came to the fort", 22, "curse:weregiraffe", tags=["curse"])
    s.add("death:1", "death", t + 155800, [k, d], "Gospo killed Urist", 40, "curse:weregiraffe", tags=["curse"])
    import saga_tales
    text = saga_tales.season_tale(s.rows, 256, "summer")
    assert text.count("Gospo") == 1 and "killed" in text and "Urist" in text, text


if __name__ == "__main__":
    finish()
