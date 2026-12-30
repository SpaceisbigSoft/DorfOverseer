"""(0.119 mix) A fort between two types is a mix of both, not a copy of the nearer one (brain/blend.py, design_rules.mix_of).

    python tests/test_119_mix.py

The owner, 29 Dec 2026, 16:59: "make sure that when the sliders mix and match between for styles the actual fort style follows the mix
not just one or the other". Before: of 75 forts (15 pairs, five steps) 75 took base, motif, stone, names and favoured rooms whole from
one type, and 57 kept no custom of either."""
from __future__ import annotations

import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import planner  # noqa: E402,F401
import features  # noqa: E402

features.load()
import customs  # noqa: E402
import design  # noqa: E402
import design_rules as D  # noqa: E402
import masterplan  # noqa: E402
import planner_ownworks as O  # noqa: E402
import planner_type_first as T  # noqa: E402
from culture import new_history  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG as C  # noqa: E402

P = D.PRESET_SLIDERS
PAIRS = list(combinations(P, 2))
KINDS = [k for k in design.LEVEL_KINDS if k != "farms"]


def between(a: str, b: str, t: float) -> dict:
    return {k: round(P[a].get(k, 0) * (1 - t) + P[b].get(k, 0) * t) for k in {*P[a], *P[b]}}


def lang(tr: dict, seed="Usnus~a#1") -> dict:
    return D.rule_language(tr, dict(new_history(), seed=seed), {})


@test("the six types themselves are written as before: no mix, their own base whole")
def _():
    for n, tr in P.items():
        assert D.mix_of(tr) == [] and "mix" not in lang(tr) and customs.mixed(tr) == []
        got = lang(tr)
        assert got["hall"] == D.PRESET_BASE[n]["hall"] and got["emphasis"] == D.PRESET_BASE[n]["emphasis"][:3], (n, got)
    assert D.mix_of({}) == [] and D.mix_of({"piety": 20}) == [] and D.mix_of(None) == []


@test("a fort between two types is told as that: both, with their shares")
def _():
    for a, b in PAIRS:
        for t in (.3, .5, .7):
            got = dict(D.mix_of(between(a, b, t)))
            assert set(got) == {a, b} and abs(got[b] - t) < .02, (a, b, t, got)


@test("one slider alone is no mix (Militarism 80 was a quarter Merchant city); a second one that speaks makes it one")
def _():
    for k in sorted(set().union(*P.values())):
        for v in (-100, -80, 80, 100):
            assert D.mix_of({k: v}) == [] == D.mix_of({k: v, "piety" if k != "piety" else "trade": 10}), (k, v)
    assert len(D.mix_of({"militarism": 60, "piety": 60})) == 2


@test("its language has something of both: favoured rooms, words, customs; its numbers lie between")
def _():
    for a, b in PAIRS:
        for t in (.3, .5, .7):
            got, A, B = lang(between(a, b, t)), D.PRESET_BASE[a], D.PRESET_BASE[b]
            assert set(got["emphasis"]) & set(A["emphasis"]) and set(got["emphasis"]) & set(B["emphasis"]), (a, b, t, got["emphasis"])
            assert set(got["naming"]["words"]) & set(A["naming"]["words"]) and set(got["naming"]["words"]) & set(B["naming"]["words"]), (a, b, t)
            lo, hi = sorted((A["scale"], B["scale"]))
            assert lo - 15 <= got["scale"] <= hi + 15, (a, b, t, got["scale"])
            mine = customs.active(between(a, b, t))
            owners = {customs.CUSTOMS[c][1] for c in mine}
            assert owners & {a, b}, (a, b, t, mine)
            if t == .5 and "Hermit hold" not in (a, b):          # (its two customs are defence: the sliders' alone)
                assert owners == {a, b}, (a, b, mine)


@test("its levels: each type's own rooms in its own manner, the others by turns, by the shares; the same after a reload")
def _():
    for a, b in PAIRS:
        for t in (.3, .5):
            tr = between(a, b, t)
            m = Memory()
            m.culture = dict(new_history(), seed="Usnus~a#1", design={"mode": "guided", "lang": lang(tr)})
            m.atlas = {"registry": {}}
            who = Counter()
            for n in range(4):
                for k in KINDS:
                    v = masterplan.variety(m, k)
                    assert v == masterplan.variety(m, k)
                    who[v["manner"]] += 1
                    base = D.PRESET_BASE[v["manner"]]
                    assert (v["hall"], v["arms"]) == (base["hall"], base["arms"])
                    if k in D.OWN_ROOMS[a]:
                        assert v["manner"] == a
                m.atlas["registry"].update({f"p{n}{k}": {"kind": k} for k in KINDS})
            assert set(who) == {a, b} and abs(who[b] / sum(who.values()) - t) < .2, (a, b, t, who)


@test("the first level of its own and the works of a grown fort: some for every mix that has one, both types' where both have")
def _():
    for a, b in PAIRS:
        for t in (.3, .5, .7):
            tr = between(a, b, t)
            rows = {k: sign for k, sign, _kind, _shops in T.OWN}
            if any(rows[T.OF_TYPE[n]] * tr.get(T.OF_TYPE[n], 0) > 0 for n in {a, b} & set(T.OF_TYPE)):      # (a mostly peaceful fort digs no barracks first)
                assert T.own(tr, C), (a, b, t)
            if {a, b} <= set(O.OF_TYPE):
                got = O.row(tr)
                assert set(got) & set(O.WORKS[O.OF_TYPE[a]]) and set(got) & set(O.WORKS[O.OF_TYPE[b]]), (a, b, t, got)


@test("the rules' language of a mix passes the language's own check, and stays small")
def _():
    for a, b in PAIRS:
        got = lang(between(a, b, .4))
        kept, no = design.check_language(got, {"kinds": set(design.LEVEL_KINDS)})
        assert kept.get("mix") == got["mix"] and not [r for r in no if "mix" in r], no
        assert len(str(got)) < 1800
    assert design.check_language({"mix": [["War-hold", 2]]})[0] == {} and design.check_language({"mix": 3})[0] == {}


@test("three types: all three have a say")
def _():
    tr = {k: round(sum(w * P[n].get(k, 0) for n, w in (("War-hold", .4), ("Garden fort", .3), ("Merchant city", .3)))) for k in set().union(*P.values())}
    got = D.mix_of(tr)
    assert {n for n, _ in got} == {"War-hold", "Garden fort", "Merchant city"}, got


finish()
