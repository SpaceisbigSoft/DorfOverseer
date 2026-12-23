"""FB fix 2 (the 0.105.141 re-verification's 1 and 8): the no-answer all-out
and the loss call-off have one owner (no squads walked in and out of a
forgotten beast's line), a call-off for losses holds its full wait, K
call-offs hold for good; the small-fort shelter fallback keeps the shelter
when the levels left hold too little drink or food.

    python tests/test_fb_fix2melee.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import test, finish  # noqa: E402

from planner import plan  # noqa: E402
from planner_core import Memory, TICKS_PER_DAY, abs_tick  # noqa: E402
import planner_beast_posture as PBP  # noqa: E402
from test_fb_fixmelee import FB, fort, later, melee_at, shelter_fort, cand  # noqa: E402


def run(s, m, cfg=None):
    r = plan(s, m) if cfg is None else plan(s, m, cfg)
    return r[0], [n for n in (r[1] if len(r) > 1 else []) if isinstance(n, str)]


def apply(props, s):
    """What the game does with the orders: kill orders set, recalls and
    stations clear them (the next report shows it)."""
    sq = {q.get("id"): q for q in s["military"]["squads"]}
    for p in props:
        a = p.action
        t = a.get("type")
        if t == "squad_orders" and a.get("squad_id") in sq:
            q = sq[a["squad_id"]]
            if a.get("clear"):
                q.update(ai_orders=0, orders=0, kill_ids=[])
            if a.get("kill"):
                q.update(ai_orders=1, orders=1, kill_ids=list(a["kill"]), sheltering=False)
        elif t == "squad_station" and a.get("squad_id") in sq:
            sq[a["squad_id"]].update(ai_orders=1, orders=1, kill_ids=[], sheltering=False,
                                     stationed={k: a.get(k) for k in ("x", "y", "z")})
        elif t == "shelter_squads":
            for i in a.get("squads") or []:
                if i in sq:
                    sq[i].update(ai_orders=1, orders=1, kill_ids=[], sheltering=True)


def on_beast(s, i=900):
    from planner_matchup import shoots
    return {q["id"] for q in s["military"]["squads"]
            if i in (q.get("kill_ids") or []) and not shoots(q)}


LAST = {}


def cycles(s0, m, start_d, end_d, step_d=0.25, losses_at=None, cfg=None, carry=None):
    """Cycles every step_d game days (from s0's tick); the squads' state carried
    over (from `carry`, the last state of an earlier call, when given). Returns
    [(day, squads on the beast after the cycle, sent, recalled, notes)]."""
    s = copy.deepcopy(carry if carry is not None else s0)
    out = []
    d = start_d
    base = abs_tick(s0)
    while d <= end_d + 1e-9:
        cur = copy.deepcopy(s)
        cur["date"] = copy.deepcopy(s0["date"])
        cur["date"]["tick"] = int(s0["date"]["tick"]) + int(d * TICKS_PER_DAY)
        if losses_at is not None and d >= losses_at:
            cur["military"]["soldiers"] = 10            # half the 20 who went: the fight is called off
            for q in cur["military"]["squads"]:
                q["members"] = 5                        # (0.106) the losses are the squads' own
        props, notes = run(cur, m, cfg)
        sent = {p.action["squad_id"] for p in melee_at(props, cur)}
        rec = {p.action.get("squad_id") for p in props if p.rule == "squad_recall" and p.action.get("squad_id")}
        for p in props:
            if p.rule == "squad_recall":
                rec |= set(p.action.get("squads") or [])
        apply(props, cur)
        out.append((round(d, 2), on_beast(cur), sent, rec, notes))
        s = cur
        d += step_d
    _ = base
    LAST["s"] = s
    return out


def transitions(rows):
    seq = [bool(r[1]) for r in rows]
    return sum(1 for a, b in zip(seq, seq[1:]) if a != b)


@test("(re-verification 1) called off for its losses: hold 2 days, then one all-out that stays: no alternation over 10 days")
def _():
    m = Memory()
    s = fort(FB, 0.8)                         # below fight_or_hide's own bar: the call-off mark stays
    m.called_off = {"900": abs_tick(s)}
    rows = cycles(s, m, 0.0, 10.0)
    before = [r for r in rows if r[0] < 2.0]
    assert not any(r[1] or r[2] for r in before), [(r[0], r[1], r[2]) for r in before if r[1] or r[2]]
    after = [r for r in rows if r[0] >= 2.25]
    assert all(r[1] for r in after), [(r[0], r[1], r[3], r[4][-2:]) for r in after if not r[1]]
    assert transitions(rows) == 1, [(r[0], sorted(r[1])) for r in rows]
    # never sent and recalled in one cycle
    assert not any(r[2] & r[3] for r in rows), [(r[0], r[2], r[3]) for r in rows if r[2] & r[3]]
    # the resumed all-out is a new fight: off the called-off list, its soldiers counted from now
    assert "900" not in (m.called_off or {}), m.called_off
    assert m.fight.get("melee") is True and m.fight.get("soldiers") == 20, m.fight
    assert m.beast_offs["900"]["n"] == 1, m.beast_offs


@test("a call-off after losses in the resumed all-out really holds: squads back at once, no melee for the full wait")
def _():
    m = Memory()
    s = fort(FB, 0.8)
    m.called_off = {"900": abs_tick(s)}
    cfg = None
    from planner_config import PLANNER_CONFIG
    cfg = dict(PLANNER_CONFIG, beast_no_answer_call_offs=3)        # K 3: the second call-off is waited out
    rows = cycles(s, m, 0.0, 3.0, cfg=cfg)
    assert rows[-1][1], "the all-out is on by day 3"
    lost = cycles(s, m, 3.25, 9.0, losses_at=3.25, cfg=cfg, carry=LAST["s"])
    first = lost[0]
    assert not first[1] and first[3], (first[0], first[1], first[3], first[4][-3:])    # recalled at once
    quiet = [r for r in lost if r[0] < 3.25 + 2.0]
    assert not any(r[2] for r in quiet), [(r[0], r[2]) for r in quiet if r[2]]
    assert m.beast_offs["900"]["n"] == 2, m.beast_offs
    # K 3: the wait over, the third all-out goes (a fresh fight record each time)
    assert any(r[1] for r in lost if r[0] >= 3.25 + 2.25), [(r[0], r[1]) for r in lost]


@test("K call-offs (NO_ANSWER_CALL_OFFS 2): the melee squads hold the choke for good while it lives")
def _():
    assert PBP.NO_ANSWER_CALL_OFFS == 2
    m = Memory()
    s = fort(FB, 0.8)
    m.called_off = {"900": abs_tick(s)}
    rows = cycles(s, m, 0.0, 3.0)
    assert rows[-1][1]
    rows = cycles(s, m, 3.25, 15.0, losses_at=3.25, carry=LAST["s"])
    assert not any(r[1] for r in rows[1:]), [(r[0], r[1]) for r in rows if r[1]]
    assert not any(r[2] for r in rows), [(r[0], r[2]) for r in rows if r[2]]
    assert any("no more all-outs" in n for n in rows[-1][4]), rows[-1][4][-4:]
    assert m.line_beast["stage"]["900"] == "hold"
    assert "no longer face" in (m.ranged_need or {}).get("why", ""), m.ranged_need   # (lead) crossbows wanted
    # taken off the called-off list some other way (fight_or_hide's own "goes again"): still held
    m.called_off = {}
    rows = cycles(s, m, 15.25, 18.0, carry=LAST["s"])
    assert not any(r[2] for r in rows), [(r[0], r[2]) for r in rows if r[2]]
    # the beast gone: its count goes with it
    gone = later(s, 15.5)
    gone["others_on_map"]["threats"] = []
    gone["others_on_map"]["threats_that_can_reach_dwarves"] = 0
    run(gone, m)
    from planner_military import called_off_ids
    called_off_ids(gone, m)
    assert "900" not in (m.called_off or {})


@test("no call-off: the ordinary hold, then all-out after 2 days, steady (unchanged)")
def _():
    m = Memory()
    s = fort(FB, 1.2)
    rows = cycles(s, m, 0.0, 6.0)
    assert transitions(rows) == 1, [(r[0], sorted(r[1])) for r in rows]
    assert not m.beast_offs, m.beast_offs


# --- 8: the small-fort shelter fallback ---------------------------------------------

@test("(re-verification 8) the levels left hold no drink or food: the shelter stays as it is, said why")
def _():
    from planner_shelter import _shelter_pick_rule
    s = shelter_fort([cand(155)], [155, 160])
    s["shelter_plan"]["other_levels"] = [dict(cand(160), drink=0, wells=0, food=0)]
    props, notes = [], []
    _shelter_pick_rule(s, {}, props, notes, Memory())
    assert not [p for p in props if p.action.get("type") == "shelter_pick"], [p.action for p in props]
    assert any("hold too little" in n for n in notes), notes


@test("the levels left hold enough: the beast's level is dropped (as before)")
def _():
    from planner_shelter import _shelter_pick_rule
    s = shelter_fort([cand(155)], [155, 160])
    s["shelter_plan"]["other_levels"] = [cand(160)]
    props, notes = [], []
    _shelter_pick_rule(s, {}, props, notes, Memory())
    picks = [p for p in props if p.action.get("type") == "shelter_pick"]
    assert picks and picks[0].action.get("levels") == [160], ([p.action for p in props], notes)


if __name__ == "__main__":
    finish()
