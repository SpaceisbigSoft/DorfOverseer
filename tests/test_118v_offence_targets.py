"""(0.118v) A mission's way out is judged by every man of its squads; a site the squads who really go can't beat, or one
DF refuses, holds up no other; a refusal isn't kept for ever by the sender's last run.

    python tests/test_118v_offence_targets.py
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
import planner_missions as PM  # noqa: E402
import planner_missions_stops as PS  # noqa: E402
import planner_raids as PR  # noqa: E402
import test_106_missions as T  # noqa: E402
import test_r47_raids as TR  # noqa: E402
from planner import PLANNER_CONFIG as CFG, TICKS_PER_YEAR as YEAR, abs_tick  # noqa: E402

ns: dict = {"__file__": str(ROOT / "tests" / "test_missions.py"), "__name__": "missions"}
_src = (ROOT / "tests" / "test_missions.py").read_text(encoding="utf-8")
exec(compile(_src[:_src.index("@test(")], "missions", "exec"), ns)


@test("lua: three of a squad off the map and two on it: not set out, and the two are looked at; the report names three")
def _():
    def ctl(off):
        env = ns["LuaRuntime"](unpack_returned_tuples=True).execute(ns["FAKE"], ns["SRC"], f"""
            for i = 1, 5 do B.dwarf(i, 10 + i, {{inactive = i <= {off}}}) end
            B.squad(1, 'Pale Shieldbearers', {{1, 2, 3, 4, 5}}, 7)
            B.controller{{id = 7, entity_id = 200, goal = B.G.MOVE_TO_SITE, site_id = 10, assigned_squads = {{}}, assigned_epp_epp_id = {{}}}}""")
        c = env.report().controllers[1]
        assert env.WAIT_PEOPLE == 3
        return c
    c = ctl(3)
    assert c.departed is False and len(list(c.waiting.values())) == 3, dict(c)
    c = ctl(5)
    assert c.departed is True and c.departed_by == "off the map", dict(c)


def two(**kw):
    """The rich site needs all the free squads, the recruits too; the poor one doesn't."""
    s = T.fort([TR.site(4, 26, 9, pop=70, relation="TotalWar"), TR.site(6, 26, 12, pop=5, relation="TotalWar")], greed=100, **kw)
    return s


@test("the policy's best site is beaten only with recruits, who don't go: the next site, not the same one refused every day")
def _():
    s, m = two(power=100.0), T.mem()
    cands = PR.raid_candidates(s, CFG, m, PM.sendable_squads(s, CFG)[0])[0]
    assert len(cands) == 2, cands
    big = cands[0]
    from planner_missions_party import party
    q = [dict(x, power=dict(x["power"], skill=1.0)) for x in PM.sendable_squads(s, CFG)[0]]
    weak = dict(q[0], id=99, power={"power": big["need"] * 1.5, "armed": 10, "skill": 9.0}, members=10)
    green = dict(q[0], power={"power": big["need"] * 1.5, "armed": 10, "skill": 1.0}, members=10)
    free = [weak, green]
    assert not party(s, CFG, big, free, m)
    t = PM.mission_target(s, CFG, m, squads=free)[0]
    assert t and t["site_id"] != big["site_id"], t
    only = copy.deepcopy(s)
    only["missions"]["raid_sites"]["rows"] = [r for r in only["missions"]["raid_sites"]["rows"] if r["site_id"] == big["site_id"]]
    assert PM.mission_target(only, CFG, m, squads=free)[0]["site_id"] == big["site_id"]        # (named still, with why it waits)


@test("an attacker's nearest site refused by DF: his next one")
def _():
    world = {"civs": [{"id": 30, "relation": "TotalWar"}], "sieges": [{"id": 30, "n": 2, "last_year": 147, "last_siege": True, "name": "G"}]}
    s = TR.fort([TR.site(4, 30, 20, relation="TotalWar"), TR.site(6, 30, 25, relation="TotalWar")], world=world, third_squad=True)
    m = T.mem()
    c, words, stance = PR.raid_candidates(s, CFG, m)
    assert stance == "reactive" and [x["site_id"] for x in c] == [4, 6], (stance, c, words)
    assert PM.mission_target(s, CFG, m)[0]["site_id"] == 4
    m.missions_seen["unavailable"] = {f"{g}:4": abs_tick(s) for g in PM.OFFENSIVE_GOALS}
    assert PM.mission_target(s, CFG, m)[0]["site_id"] == 6


@test("DF's refusal in the sender's last run counts three years, like the remembered ones, not for ever")
def _():
    s = T.fort([T.TR.site(4, 26, 12, pop=5, relation="TotalWar")])
    for age, there in ((1, True), (4, False)):
        t = abs_tick(s) - age * YEAR
        s["missions"]["send"]["last_by_goal"] = {"raid": {"goal": "raid", "result": "stopped", "reason": "unavailable", "site_id": 4, "tick": t},
                                                 "explore": {"goal": "explore", "result": "stopped", "reason": "inaccessible", "site_id": 5, "tick": t}}
        assert (4 in PS.unavailable_sites(s, "raid", None, CFG)) is there
        assert (5 in PS.unreachable_sites(s, None, CFG)) is there


if __name__ == "__main__":
    finish()
