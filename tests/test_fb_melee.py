"""(FB round, the player 29 Nov) No melee into a forgotten beast's line.

Since F6 began the squads sent at a forgotten beast died in its line: F lost 25
soldiers at Baitinsects, B 8 Axe Lords at Crawledace (webs, a latching
crippling bite), sent at 2.6x by 0.105.138's inside rule. Now a forgotten beast,
titan or demon (planner_beast_posture.line_beast) keeps its cuts (webs, dust,
breath, fire, a body of flame) inside the fort too, is met in melee only at
clearly favourable odds (2x), and meanwhile the crossbows stand at a choke
ahead of it (squad_station) and the melee squads go back to the shelter.

The rows carry the bridge's own kind names (`ForgottenBeast`: lua
ai-bridge-report-world.lua). test_r138_g1's rows say "Forgotten Beast", which
no kind test matches: they cover the other great dangers inside.

    python tests/test_fb_melee.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

from planner import Memory, plan  # noqa: E402
import planner_beast_posture as PBP  # noqa: E402
import planner_military_threats as PMT  # noqa: E402
from planner_matchup import beast_plan, judge, melee_bar  # noqa: E402

FB = {"id": 900, "name": "Crawledace", "can_reach_dwarves": True, "great_danger": True,
      "kinds": ["ForgottenBeast"], "size": 1_000_000, "facts": True, "pos": {"x": 123, "y": 154, "z": 155}}
INSIDE = {"inside": True}
WEBS = dict(FB, webs=True, attacks={"latch": 1, "venom": "disable"})
CLEAN = dict(FB, name="Ozothnu")
FLAME = dict(FB, name="Ithel", flame_body=True, immune_fire=True)
DUST = dict(FB, name="Baitinsects", breath=["dust"], layer="upper_levels")

CHOKE = {"x": 120, "y": 160, "z": 156, "to_shelter": 30, "width": 1, "from_src": 6}
CAND = {"z": 140, "civ_reached": 194, "d_threat": 80, "civ_p90": 10, "tiles": 900, "drink": 900, "wells": 2,
        "food": 900, "chokes": [CHOKE], "way_in": {"kind": "stair", "x": 123, "y": 154, "z": 155}}
PLAN = {"danger": True, "current": {"levels": []}, "candidates": [CAND],
        "dangers": [{"id": 900, "name": "x", "inside": True, "to_shelter": 80}]}


def squads_for(row: dict, ratio: float) -> float:
    sq = [{"power": {"power": 1.0, "melee_power": 1.0, "ranged_power": 0.0}} for _ in range(2)]
    j = judge([row], sq)
    return ratio / j["ratio"] if j["ratio"] else 1.0


def fort(threat: dict, ratio: float, kill=None, crossbows: bool = False, shelter=None):
    from test_k48_squad_orders import fort as kfort
    s = kfort()
    s["others_on_map"]["threats"] = [dict(threat)]
    s["others_on_map"]["threats_that_can_reach_dwarves"] = 1
    p = squads_for(dict(threat), ratio)
    for q in s["military"]["squads"]:
        q["power"] = {"power": p, "melee_power": p, "ranged_power": 0.0, "armored": 10, "skill": 10}
    if crossbows:
        q = s["military"]["squads"][-1]
        q["power"] = {"power": 50.0 * p, "melee_power": 0.0, "ranged_power": 50.0 * p, "ranged": 20,
                      "armored": 10, "skill": 10}
        q["uniform"] = "crossbow"
    if kill:
        q = s["military"]["squads"][0]
        q.update(ai_orders=1, orders=1, kill_ids=list(kill))
    s["military"]["soldiers"] = 20
    s["civ_alert_ready"] = True
    s["settings"]["attack_policy"] = "all"
    if shelter is not None:
        s["shelter_plan"] = shelter
    return s


def run(s):
    r = plan(s, Memory())
    return r[0], [n for n in (r[1] if len(r) > 1 else []) if isinstance(n, str)]


def melee_at(props, s, i=900):
    from planner_matchup import shoots
    sq = {q.get("id"): q for q in s["military"]["squads"]}
    return [p for p in props if p.action.get("type") == "squad_orders" and i in (p.action.get("kill") or [])
            and not shoots(sq.get(p.action.get("squad_id")) or {})]


@test("line_beast: forgotten beasts; a titan, a megabeast or a row with no great danger is not")
def _():
    assert PBP.line_beast(FB) and not PBP.line_beast(dict(FB, kinds=["Titan"]))
    assert not PBP.line_beast(dict(FB, kinds=["Megabeast"]))
    assert not PBP.line_beast(dict(FB, great_danger=False))
    assert PBP.clear_bar({}) == 2.0 and PBP.clear_bar({"beast_melee_clear_bar": 3}) == 3.0


@test("melee_bar: a body of flame (FIREIMMUNE_SUPER) is no melee squad's target")
def _():
    assert melee_bar(FLAME)
    assert not melee_bar(dict(CLEAN, immune_fire=True))     # fire-immune alone: no cut


@test("B Crawledace inside, webs and a latching bite, the squads at 2.6x: no melee order")
def _():
    s = fort(dict(WEBS, **INSIDE), 2.6)
    props, notes = run(s)
    assert not melee_at(props, s), [(p.rule, p.reason) for p in melee_at(props, s)]


@test("B Crawledace inside, a melee squad already on it: it goes back to the shelter, not to the choke")
def _():
    s = fort(dict(WEBS, **INSIDE), 2.6, kill=[900], shelter=PLAN)
    props, notes = run(s)
    back = [p for p in props if p.rule == "squad_recall"]
    assert back, notes
    assert any(p.action.get("type") == "shelter_squads" and not p.action.get("station") for p in back), \
        [p.action for p in back]
    assert not melee_at(props, s)


@test("B Crawledace inside with a crossbow squad and a choke ahead: the crossbows are stationed there")
def _():
    s = fort(dict(WEBS, **INSIDE), 2.6, crossbows=True, shelter=PLAN)
    props, notes = run(s)
    st = [p for p in props if p.action.get("type") == "squad_station" and p.rule == "squad_attack"]
    assert st, (notes, [(p.rule, p.action) for p in props if "squad" in p.action.get("type", "")])
    assert {st[0].action[k] for k in ("x", "y", "z")} == {120, 160, 156}
    assert not melee_at(props, s)


@test("F Baitinsects (dust) on the upper levels: no melee; inside: no melee either")
def _():
    for row in (DUST, dict(DUST, **INSIDE)):
        s = fort(row, 3.0)
        props, notes = run(s)
        assert not melee_at(props, s), (row.get("inside"), [(p.rule, p.reason) for p in melee_at(props, s)])


@test("a clean forgotten beast inside: melee at clearly favourable odds (3x), none at about even (1.2x)")
def _():
    s = fort(dict(CLEAN, **INSIDE), 3.0)
    props, notes = run(s)
    assert melee_at(props, s), notes
    s = fort(dict(CLEAN, **INSIDE), 1.2)
    props, notes = run(s)
    assert not melee_at(props, s), [(p.rule, p.reason) for p in melee_at(props, s)]
    assert any("clearly favourable" in n for n in notes), notes


@test("a flame beast: no melee ever, inside or out, whatever the odds or the shelter")
def _():
    WHOLE = {"danger": True, "current": {"levels": []}, "dangers": [{"id": 900, "inside": True, "to_shelter": 0}],
             "candidates": []}
    for row in (FLAME, dict(FLAME, **INSIDE)):
        for sh in (None, WHOLE):
            s = fort(row, 10.0, shelter=sh)
            props, notes = run(s)
            assert not melee_at(props, s), (row.get("inside"), sh is not None)


@test("beast_plan (the cavern hunt): a clean forgotten beast at 1.5x waits (no melee), at 2.5x melee; a giant at 1.5x melee")
def _():
    sq = [{"power": {"power": 1.0, "melee_power": 1.0, "ranged_power": 0.0}} for _ in range(2)]
    need = judge([CLEAN], sq)
    k = 1.5 / need["ratio"]
    sq15 = [{"power": {"power": k, "melee_power": k, "ranged_power": 0.0}} for _ in range(2)]
    assert beast_plan(CLEAN, sq15, 1.0)["tactic"] != "melee"
    k = 2.5 / need["ratio"]
    sq25 = [{"power": {"power": k, "melee_power": k, "ranged_power": 0.0}} for _ in range(2)]
    assert beast_plan(CLEAN, sq25, 1.0)["tactic"] == "melee"
    giant = dict(CLEAN, kinds=["Megabeast"])
    g = judge([giant], sq)
    k = 1.5 / g["ratio"]
    sqg = [{"power": {"power": k, "melee_power": k, "ranged_power": 0.0}} for _ in range(2)]
    assert beast_plan(giant, sqg, 1.0)["tactic"] == "melee"


@test("the all-out attack (war hold): a melee squad never goes at a forgotten beast; a crossbow squad may")
def _():
    from planner_war_hold import _can_go
    melee = {"power": {"power": 5.0, "melee_power": 5.0, "ranged_power": 0.0}}
    xbow = {"power": {"power": 5.0, "melee_power": 0.0, "ranged_power": 5.0}, "uniform": "crossbow"}
    assert not _can_go(melee, CLEAN)
    assert _can_go(xbow, CLEAN)
    assert _can_go(melee, {"id": 1, "name": "goblin"})


@test("the shelter leaves out a forgotten beast's level inside and the ones next to it")
def _():
    from test_k48_squad_orders import fort as kfort
    s = kfort()
    s["others_on_map"]["threats"] = [dict(CLEAN, **INSIDE)]
    assert PBP.line_levels(s) == {154, 155, 156}
    s["others_on_map"]["threats"] = [dict(CLEAN, layer="Cavern1")]
    assert PBP.line_levels(s) == set()


@test("a giant cave spider (no line beast) inside keeps 0.105.138's inside rule (webs lifted)")
def _():
    spider = dict(WEBS, kinds=["Megabeast"], name="giant cave spider")
    s = fort(dict(spider, **INSIDE), 1.2)
    threats = {900: s["others_on_map"]["threats"][0]}
    import planner_inside_beast as PIB
    fire, cloud, ins = PIB.safety_cuts(s, {}, Memory(), threats, [900], "all")
    assert 900 in ins and 900 not in cloud
    s = fort(dict(WEBS, **INSIDE), 1.2)
    threats = {900: s["others_on_map"]["threats"][0]}
    fire, cloud, ins = PIB.safety_cuts(s, {}, Memory(), threats, [900], "all")
    assert 900 not in ins and 900 in cloud


@test("no chattering: a fight with a clean forgotten beast begun at 2x goes on at 1.6x (fight_or_hide's own hold)")
def _():
    m = Memory()
    s = fort(dict(CLEAN, **INSIDE), 2.5)
    props, notes = plan(s, m)[:2]
    assert melee_at(props, s), notes
    assert PBP.fight_on(s, m, {"fight_freeze_days": 3}) or m.fight, m.fight
    s2 = fort(dict(CLEAN, **INSIDE), 1.6, kill=[900])
    s2["date"] = s["date"]
    ok, why = PBP.clear_odds({"ratio": 1.6}, {}, going=PBP.fight_on(s2, m, {"fight_freeze_days": 3}))
    assert ok, why
    assert not PBP.clear_odds({"ratio": 1.6}, {})[0]


if __name__ == "__main__":
    finish()
