"""Verdicts on repeated yes/no runs of one scenario (23 Dec 2026, W9): each
run of a staged danger is a success or not by a rule written before it. Void
runs (the injection refused, the game crashed) are left out by the caller and
told apart, never counted as a success.

    scenario_verdict(6, 6)                 -> "good"     one rule: good (90%) or poor (50%)?
    scenario_verdict(4, 6)                 -> "go on"
    two_arm_verdict(12, 12, 4, 12)         -> "better"   the new code against the old
    two_arm_verdict(strata=[(6, 6, 1, 6), (5, 6, 3, 6)])   the same, by base save

One rule: Wald's sequential test (SPRT). Looked at after every 6 runs, capped
at 60, it calls a 50% rule good 2.1% of the time and a 90% rule poor 1.9%,
in about 9 and 11 runs (exact, checked in tests/test_106_verdicts.py).

Two arms: Fisher's exact test, one-sided each way, at 3% on each look. With
looks after every 3+3 runs up to 30+30 that calls a difference one way when
there is none at most 4.7% of the time, whatever the common success rate;
50% against 90% is found 95% of the time, in about 31 runs altogether.
"""

from __future__ import annotations

import math

ALPHA = BETA = 0.05
CAP = 60
LOOK_ALPHA = 0.03           # per look and direction: see above
GOOD, POOR, GO_ON = "good", "poor", "go on"


def _count(name, v):
    if not isinstance(v, int) or isinstance(v, bool) or v < 0:
        raise ValueError(f"{name}: a whole number of runs, 0 or more ({v!r})")
    return v


def _counts(s, n, what=""):
    if _count(what + "successes", s) > _count(what + "runs", n):
        raise ValueError(f"{what}{s} successes in {n} runs")


def scenario_report(successes: int, runs: int, good: float = 0.9, poor: float = 0.5,
                    alpha: float = ALPHA, beta: float = BETA, cap: int = CAP) -> dict:
    """{answer, successes, runs, llr, bounds, capped, why}. `capped`: the cap
    is reached with no answer: stop, the rule is neither shown good nor poor."""
    _counts(successes, runs)
    if not 0 < poor < good < 1:
        raise ValueError(f"0 < poor < good < 1 (poor {poor}, good {good})")
    if not (0 < alpha < 0.5 and 0 < beta < 0.5):
        raise ValueError("alpha and beta between 0 and 0.5")
    llr = successes * math.log(good / poor) + (runs - successes) * math.log((1 - good) / (1 - poor))
    hi, lo = math.log((1 - beta) / alpha), math.log(beta / (1 - alpha))
    answer = GOOD if llr >= hi - 1e-9 else POOR if llr <= lo + 1e-9 else GO_ON
    capped = answer == GO_ON and runs >= cap
    why = f"{successes} of {runs}: log ratio {llr:.2f}, good from {hi:.2f}, poor from {lo:.2f}"
    if capped:
        why += f"; {cap} runs reached with no answer: stop, not shown good"
    return {"answer": answer, "successes": successes, "runs": runs, "good": good, "poor": poor,
            "llr": round(llr, 3), "bounds": (round(lo, 3), round(hi, 3)), "capped": capped, "why": why}


def scenario_verdict(successes: int, runs: int, good: float = 0.9, poor: float = 0.5, **kw) -> str:
    """"good", "poor" or "go on" (details: scenario_report)."""
    return scenario_report(successes, runs, good, poor, **kw)["answer"]


def _ways(new_n: int, old_n: int, k: int) -> dict:
    """{successes in the new arm: chance} with k successes in all and no difference."""
    d = math.comb(new_n + old_n, k)
    return {i: math.comb(new_n, i) * math.comb(old_n, k - i) / d for i in range(max(0, k - old_n), min(new_n, k) + 1)}


def exact_p(strata) -> tuple[float, float]:
    """(p that the new arm does this well or better by chance, the same for
    this badly or worse), given each stratum's totals; strata [(new successes,
    new runs, old successes, old runs)], one per base save."""
    dist, seen = {0: 1.0}, 0
    for a, n, b, m in strata:
        seen += a
        ways = _ways(n, m, a + b)
        nxt: dict = {}
        for s, p in dist.items():
            for i, q in ways.items():
                nxt[s + i] = nxt.get(s + i, 0.0) + p * q
        dist = nxt
    return (min(1.0, sum(p for s, p in dist.items() if s >= seen)),
            min(1.0, sum(p for s, p in dist.items() if s <= seen)))


def two_arm_report(new_successes: int = 0, new_runs: int = 0, old_successes: int = 0, old_runs: int = 0,
                   strata=None, look_alpha: float = LOOK_ALPHA, cap: int = CAP) -> dict:
    """{answer: "better" | "worse" | "go on", p_better, p_worse, runs, capped, why}."""
    strata = [tuple(x) for x in strata] if strata else [(new_successes, new_runs, old_successes, old_runs)]
    for a, n, b, m in strata:
        _counts(a, n, "new ")
        _counts(b, m, "old ")
    up, down = exact_p(strata)
    a, n, b, m = (sum(x[i] for x in strata) for i in range(4))
    answer = "better" if up <= look_alpha else "worse" if down <= look_alpha else GO_ON
    capped = answer == GO_ON and n + m >= cap
    why = (f"new {a} of {n}, old {b} of {m}: chance of this with no difference {up:.3f} (better), {down:.3f} (worse); "
           f"called at {look_alpha}")
    if n + m > cap:
        why += f"; past {cap} runs the 5% limit on false calls no longer holds"
    if capped:
        why += f"; {cap} runs reached: stop, no difference shown"
    return {"answer": answer, "p_better": round(up, 4), "p_worse": round(down, 4), "runs": n + m,
            "capped": capped, "why": why}


def two_arm_verdict(new_successes: int = 0, new_runs: int = 0, old_successes: int = 0, old_runs: int = 0,
                    strata=None, **kw) -> str:
    """"better", "worse" or "go on" for the new arm against the old."""
    return two_arm_report(new_successes, new_runs, old_successes, old_runs, strata, **kw)["answer"]
