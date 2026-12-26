"""(0.113 needs, 3.9) A raid where DF has only "Explore". B y257 (0.111, 279 days): 10 of 19 missions stopped at a monastery
with "No civilized population", the squads chosen and the World screen open. The bridge's count of who lives there was
missing for all ten, and 0 for Amusedtalk, which was raided 60 times: it can't tell. So the same squads explore it.

    python tests/test_113_needs_errands.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import test_110_errands_send as L  # noqa: E402
import test_112_errands_outcomes as O  # noqa: E402
import effects  # noqa: E402
import planner_errands as PE  # noqa: E402
import planner_raids as PR  # noqa: E402
from planner import PLANNER_CONFIG as CFG, abs_tick  # noqa: E402

ONLY = "G.explore_only = true; G.intent0 = G.INTENT.EXPLORE"


@test("lua: DF's own choice there is kept, the squads go, told as an exploration in place of the raid; nobody was attacked")
def _():
    env, G = L.world(ONLY)
    last = L.send(env, G, goal="raid", site_id=73, squad_ids=[4], or_explore=True, attacks=L.MS.LUA.table_from([26]))[1]
    assert (last.result, last.goal, last.instead) == ("sent", "explore", "raid"), dict(last)
    ac = G.controllers[0]
    assert ac.data.goal_site_invasion.invasion_intent == G.INTENT.EXPLORE and ac.assigned_squads[0] == 4
    by = env.status().last_by_goal
    assert by.explore.instead == "raid" and by.raid is None
    env, G = L.world()                                                   # where DF has "Raid": a raid
    assert L.send(env, G, goal="raid", site_id=73, squad_ids=[4], or_explore=True)[1].goal == "raid"


@test("the raid asks for it, the switch takes it away; afterwards the site is explored, never asked for a raid again")
def _():
    far = {**O.CAMP, "folk": None}
    s, m = O.fort([far]), O.mem()
    p = O.raid(s, m)[0][0].action
    assert p["goal"] == "raid" and p["or_explore"] is True, p
    assert "or_explore" not in O.raid(s, m, {**CFG, "missions_or_explore_on": False})[0][0].action
    now = O.later(s, 1)
    now["missions"]["send"]["last_by_goal"] = {"explore": {"goal": "explore", "instead": "raid", "result": "sent", "site_id": 7,
                                                             "sent_ac": 4, "tick": abs_tick(s) + 5}}
    PE.note_turns(now, m, CFG)
    assert PE.refused_here(now, 7, m, "raid") and not PE.refused_here(now, 7, m, "explore")
    chk = next(e for q in effects.load() if q["file"] == "errands_4_3.py" for e in q["effects"] if e["action"] == "send_mission")["check"]
    assert chk(s, now, p, {}) is True and chk(s, now, {**p, "site_id": 8}, {}) is False


@test("a site somebody was counted at is raided before one nobody was: Amusedtalk (0) was, ten without a count were not")
def _():
    rows = [{**O.B, "site_id": 9, "pop": 1, "folk": None}, {**O.B, "site_id": 674, "folk": 0}]
    got = PR.raid_candidates(O.fort(rows), CFG, O.mem())[0]
    assert [t["site_id"] for t in got][:1] == [674] and {t["site_id"] for t in got} == {9, 674}, [t["site_id"] for t in got]


if __name__ == "__main__":
    finish()
