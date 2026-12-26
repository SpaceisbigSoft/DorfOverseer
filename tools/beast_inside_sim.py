"""(0.113) A small sum, not a game: a beast whose breath kills is inside the fort. What does each answer cost?

    python tools/beast_inside_sim.py [--draws 4000] [--runs 40]

What is known (fort B, 28 Slate 258: 99 dwarves, 51 of them soldiers, one stair, five squads): the fight took some
1,700 ticks, 33 died, 28 of them bled some 300-500 ticks after the dust touched them (nobody touched lived, five of
them cleaned), 5 by blows, and ONE blow killed the beast with 9% of its blood gone. And of the 38 bursts of 28-29
November (Work/fb-round/forensics.md) nearly all ended so: one lucky blow by whoever stood there.
What is not known is drawn at random (how often it breathes, how many it catches, how long a sick soldier strikes,
what a civilian's blow is worth), and only the draws that give B's stair back are kept. The answers are then played
with those. So the spread is honest about what one fight can teach; it can't tell what no fight has shown.
"""
from __future__ import annotations

import argparse
import random
import statistics as st

STEP = 20            # ticks


def draw(r: random.Random) -> dict:
    return {"breath": r.uniform(50, 400),        # ticks between breaths
            "catch": r.uniform(0.1, 0.9),        # share of those near it that one breath touches
            "stair_adj": r.uniform(1.5, 4), "stair_near": r.uniform(3, 12),
            "open_near": r.uniform(10, 40),      # how many crowd within its breath in a hall, when that many come
            "strike": r.uniform(80, 400),        # ticks a touched soldier still strikes
            "bleed": r.uniform(280, 520),        # ticks from the touch to his death
            "blow": r.uniform(200, 500),         # ticks between deaths by its blows
            "kill": 10 ** r.uniform(-4.3, -3.0),  # chance a tick that one good soldier beside it kills it
            "civ": r.uniform(0.05, 0.5),         # a civilian's blow against a soldier's
            "slow": r.uniform(0.2, 1.0),         # how fast a new squad closes the gap (1 = in 250 ticks)
            "find": r.uniform(100, 600)}         # ticks it takes from one knot of civilians to the next


def fight(p: dict, r: random.Random, n: int, adj: float, near: float, worth: float, limit: float) -> tuple:
    """n people meet it, `near` at most in its breath at once. (dead, ticks, killed)"""
    well, sick, dead, t = n, [], 0, 0.0
    while t < limit:
        up = sum(1 for a in sick if t - a < p["strike"])
        close = min(near, well + up)
        if close < 1:
            break
        beside = min(adj, close)
        if r.random() < 1 - (1 - p["kill"] * worth) ** (beside * STEP):
            return dead + len(sick), t, True          # everyone it touched dies of it all the same
        if r.random() < STEP / p["breath"]:
            fresh = min(well, round(close * well / max(1, well + up)))
            hit = sum(1 for _ in range(fresh) if r.random() < p["catch"])
            well -= hit
            sick += [t] * hit
        if well and r.random() < STEP / p["blow"]:
            well -= 1
            dead += 1
        gone = [a for a in sick if t - a >= p["bleed"]]
        dead += len(gone)
        sick = [a for a in sick if t - a < p["bleed"]]
        t += STEP
    return dead + len(sick), t, False


def fits(p: dict, r: random.Random, tries: int = 6) -> bool:
    """Does this draw give B's stair back? (41 of the 51 had a melee weapon; all came up or down one stair.)"""
    rows = [fight(p, r, 51, p["stair_adj"], p["stair_near"], 1.0, 8000) for _ in range(tries)]
    return any(k and 26 <= d <= 40 and 1100 <= t <= 2400 for d, t, k in rows) \
        and 18 <= st.mean(d for d, _t, _k in rows) <= 46


DAYS = 3               # how long a beast nobody goes at is followed (--days): alive after that, it has only begun
BEST_FIRST = True      # the waves' first squads are the better ones (--flat: all alike)


def civilians_alone(p: dict, r: random.Random, civs: int, soldiers: int, away: float) -> tuple:
    """Nobody is sent: it goes from knot to knot. `away`: the share of the civilians it can't get at in time.
    Soldiers waiting far off are met too, squad by squad, when it comes to them. (civilians dead, soldiers dead, killed)"""
    left, men, cd, sd = round(civs * (1 - away)), soldiers, 0, 0
    t = 0.0
    while (left > 0 or men > 0) and t < DAYS * 1200:
        t += p["find"]
        if r.random() < left / max(1, left + men):
            n = min(left, r.randint(2, 6))
            d, dt, k = fight(p, r, n, 8, p["open_near"], p["civ"], 600)
            left, cd = left - d, cd + d
        else:
            n = min(men, 10)
            d, dt, k = fight(p, r, n, 8, p["open_near"], 1.0, 1500)
            men, sd = men - d, sd + d
        t += dt
        if k:
            return cd, sd, True
    return cd, sd, False


def answer(p: dict, r: random.Random, how: str, civs: int = 48, soldiers: int = 51) -> tuple:
    if how == "0.112":                      # soldiers 25 tiles off, civilians get no word
        return civilians_alone(p, r, civs, soldiers, 0.0)
    if how == "away only":
        return civilians_alone(p, r, civs, soldiers, 0.7)
    if how == "stair (0.111)":
        d, _t, k = fight(p, r, soldiers, p["stair_adj"], p["stair_near"], 1.0, 8000)
        return 0, d, k
    if how == "all at once":                # everybody, the hall, civilians no word: some are met on its way first
        first = fight(p, r, r.randint(2, 6), 8, p["open_near"], p["civ"], 300)
        if first[2]:
            return first[0], 0, True
        d, _t, k = fight(p, r, soldiers, 8, p["open_near"], 1.0, 8000)
        return first[0], d, k
    size = int(how.split()[1])              # "waves N": the best N, the next N when half of them are down
    best = [1.4, 1.2, 1.0, 0.8, 0.6, 0.4]   # best armed and skilled first
    cd = sd = 0
    left, i = soldiers, 0
    stay = round(civs * 0.3)                # those with no safe level to go to
    while left > 0:
        n = min(size, left)
        w = best[min(len(best) - 1, int(i * size / 10))] if BEST_FIRST else 1.0
        d, _t, k = fight(p, r, n, 8, p["open_near"], w, 8000)
        left, sd, i = left - n, sd + min(n, d), i + 1
        if k:
            return cd, sd, True
        if stay and r.random() < 1 - p["slow"]:    # the gap till the next squad: it finds somebody
            m = min(stay, r.randint(1, 4))
            d, _t, k = fight(p, r, m, 8, p["open_near"], p["civ"], 250)
            stay, cd = stay - d, cd + d
            if k:
                return cd, sd, True
    return cd, sd, False


HOWS = ("0.112", "away only", "stair (0.111)", "all at once", "waves 5", "waves 10", "waves 20")


def play(draws: int = 4000, runs: int = 40, seed: int = 113, civs: int = 48, soldiers: int = 51) -> dict:
    r = random.Random(seed)
    kept = [p for p in (draw(r) for _ in range(draws)) if fits(p, r)]
    out = {"kept": len(kept), "draws": draws, "rows": {}, "best": {}}
    means = {h: [] for h in HOWS}
    for h in HOWS:
        rows = []
        for p in kept:
            mine = [answer(p, r, h, civs, soldiers) for _ in range(runs)]
            means[h].append(st.mean(c + s for c, s, _k in mine))
            rows += mine
        tot = sorted(c + s for c, s, _k in rows)
        if not tot:
            continue
        out["rows"][h] = {"dead": st.mean(tot), "median": tot[len(tot) // 2], "bad": tot[int(len(tot) * 0.9)],
                          "civ": st.mean(c for c, _s, _k in rows), "killed": st.mean(1.0 if k else 0.0 for _c, _s, k in rows)}
    for i in range(len(kept)):
        b = min(HOWS, key=lambda h: means[h][i])
        out["best"][b] = out["best"].get(b, 0) + 1
    return out


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--draws", type=int, default=4000)
    a.add_argument("--runs", type=int, default=40)
    a.add_argument("--soldiers", type=int, default=51)
    a.add_argument("--civilians", type=int, default=48)
    a.add_argument("--days", type=float, default=DAYS)
    a.add_argument("--flat", action="store_true")
    o = a.parse_args()
    globals().update(DAYS=o.days, BEST_FIRST=not o.flat)
    out = play(o.draws, o.runs, civs=o.civilians, soldiers=o.soldiers)
    print(f"{out['kept']} of {out['draws']} draws give fort B's stair back")
    print(f"{'answer':16}{'dead':>7}{'median':>8}{'1 in 10':>9}{'civilians':>11}{'beast dead':>12}{'best in':>9}")
    for h, x in out["rows"].items():
        print(f"{h:16}{x['dead']:7.1f}{x['median']:8}{x['bad']:9}{x['civ']:11.1f}{x['killed']:12.0%}"
              f"{out['best'].get(h, 0) / max(1, out['kept']):9.0%}")


if __name__ == "__main__":
    main()
