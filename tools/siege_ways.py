#!/usr/bin/env python3
"""(0.114 siegeway) Where does an army of DF 53 go: all ways shut, or one left open that ends at a raised bridge?

    python tools/siege_ways.py            the table
    python tools/siege_ways.py --json     the rows

A model, no game. The weights are DF's own (difficulty, Normal and Hard alike; the wiki's Difficulty page, the same names in
df-structures' `difficultyst`): a step 1, rock to be cut 50 a tile, a building or a built wall to be broken 20. Three things DF
does not tell us are swept, not guessed: what a place where one of theirs died or was caught costs from then on
(`invader_death_path_weight`: read by the bench since 0.114, `staged.was.dig.deaths`), whether a raised bridge can be broken
at all (rams and trolls: players say so) and who has come (diggers, breakers, both, neither).

The map: a hillside with two ways in, 1 wide, 24 tiles apart, to one hall 12 tiles in. Each has a hatch 2 tiles in and, where a
second line stands, a bridge 8 tiles in with three traps before it. The army comes nearer to the second way than to the first.
One after another walks the cheapest way; a trap takes one and is then spent; the rest think again.
"""
from __future__ import annotations

import argparse
import heapq
import json

DIG, BREAK, STEP = 50, 20, 1
WAYS = {"a": 10, "b": 34}           # y of each way in
HILL, HALL, DEEP = 10, 22, 26       # x of the slope, of the hall, of the map's end
HATCH, BRIDGE, TRAPS = 12, 18, (14, 15, 16)
HIGH = 44
START = (0, 28)

# what each defence makes of the two ways: hatch, bridge (None: none there), traps before the bridge, traps behind the hatch only
PLANS = {
    "one gate each, all shut": {"a": dict(hatch="shut", bridge=None), "b": dict(hatch="shut", bridge=None)},
    "two gates each, all shut": {"a": dict(hatch="shut", bridge="up"), "b": dict(hatch="shut", bridge="up")},
    "way a open to a raised bridge, b one gate": {"a": dict(hatch="open", bridge="up"), "b": dict(hatch="shut", bridge=None)},
    "way a open to a raised bridge, b two gates": {"a": dict(hatch="open", bridge="up"), "b": dict(hatch="shut", bridge="up")},
    "way a open into the fort (never ours)": {"a": dict(hatch="open", bridge="down"), "b": dict(hatch="shut", bridge="up")},
}
ARMIES = {"diggers and breakers": (True, True), "diggers": (True, False), "breakers": (False, True), "neither": (False, False)}


def fort(plan: dict) -> tuple[dict, set]:
    """({tile: 'rock' | 'gate' | 'floor'}, trap tiles)"""
    g, traps = {}, set()
    for x in range(DEEP):
        for y in range(HIGH):
            g[x, y] = "floor" if x < HILL or x >= HALL else "rock"
    for w, y in WAYS.items():
        for x in range(HILL, HALL):
            g[x, y] = "floor"
        if plan[w]["hatch"] == "shut":
            g[HATCH, y] = "gate"
        if plan[w]["bridge"] == "up":
            g[BRIDGE, y] = "gate"
        traps |= {(x, y) for x in TRAPS}
    return g, traps


def cheapest(g: dict, digs: bool, breaks: bool, known: dict) -> tuple[int | None, list]:
    """(cost, the tiles) of the cheapest way from START to the hall; (None, []) when there is none for them."""
    q, seen, came = [(0, START)], {START: 0}, {}
    while q:
        c, p = heapq.heappop(q)
        if c > seen[p]:
            continue
        if p[0] >= HALL:
            path = [p]
            while path[-1] in came:
                path.append(came[path[-1]])
            return c, path[::-1]
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                n = (p[0] + dx, p[1] + dy)
                if n == p or n not in g:
                    continue
                kind = g[n]
                if kind == "rock" and not digs or kind == "gate" and not breaks:
                    continue
                d = c + STEP + (DIG if kind == "rock" else BREAK if kind == "gate" else 0) + known.get(n, 0)
                if d < seen.get(n, 1 << 30):
                    seen[n], came[n] = d, p
                    heapq.heappush(q, (d, n))
    return None, []


def siege(plan: dict, digs: bool, breaks: bool, death: int, n: int = 40) -> dict:
    """The army one by one. {way, caught, first (what they open first: 'gate', 'rock', None), cut, broken, inside, camps}"""
    g, traps = fort(plan)
    known, armed, caught, out = {}, set(traps), 0, {}
    for _ in range(n):
        cost, path = cheapest(g, digs, breaks, known)
        if not path:
            return {**out, "caught": caught, "camps": True}
        first = next((p for p in path if g[p] != "floor"), None)
        hit = next((p for p in path[:path.index(first)] if p in armed) if first else (p for p in path if p in armed), None)
        if hit:
            armed.discard(hit)
            known[hit] = known.get(hit, 0) + death
            caught += 1
            continue
        y = path[next(i for i, p in enumerate(path) if p[0] >= HILL)][1]
        out = {"way": min(WAYS, key=lambda w: abs(WAYS[w] - y)), "cost": cost, "first": g[first] if first else None,
               "cut": sum(1 for p in path if g[p] == "rock"), "broken": sum(1 for p in path if g[p] == "gate")}
        if first is None:
            return {**out, "caught": caught, "inside": True}
        # the first of them opens it, and the rest come after him
        g[first] = "floor"
        out.setdefault("opened", first)
    return {**out, "caught": caught}


def story(plan: dict, digs: bool, breaks: bool, death: int) -> dict:
    """What they open, in order, till they are in or can't; and how many the traps took."""
    g, traps = fort(plan)
    known, armed, caught, opened, first_cost, first_way, before = {}, set(traps), 0, [], None, None, 0
    for _ in range(200):
        cost, path = cheapest(g, digs, breaks, known)
        if not path:
            return {"way": first_way, "cost": first_cost, "opened": opened, "caught": caught, "before": before, "end": "camps outside"}
        if first_cost is None:
            y = next(p for p in path if p[0] >= HILL)[1]
            first_cost, first_way = cost, min(WAYS, key=lambda w: abs(WAYS[w] - y))
        for p in path:
            if p in armed:
                armed.discard(p)
                known[p] = known.get(p, 0) + death
                caught += 1
                before += not opened
                break
            if g[p] != "floor":
                opened.append((g[p], p))
                g[p] = "floor"
                break
        else:
            return {"way": first_way, "cost": first_cost, "opened": opened, "caught": caught, "before": before, "end": "inside"}
    raise AssertionError("no end")


def rows() -> list:
    out = []
    for name, plan in PLANS.items():
        for army, (digs, breaks) in ARMIES.items():
            for death in (0, 10, 100):
                s = story(plan, digs, breaks, death)
                out.append({"plan": name, "army": army, "death": death, "way": s["way"], "cost": s["cost"], "caught": s["caught"], "before": s["before"],
                            "gates": sum(1 for k, _ in s["opened"] if k == "gate"), "rock": sum(1 for k, _ in s["opened"] if k == "rock"),
                            "end": s["end"]})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.json:
        print(json.dumps(rows(), indent=1))
        return 0
    last = None
    for r in rows():
        if r["plan"] != last:
            last = r["plan"]
            print(f"\n{last}\n  {'army':22}{'a death costs':>14}{'way':>5}{'cost':>6}{'caught':>8}{'before':>8}{'gates':>7}{'rock':>6}  end")
        print(f"  {r['army']:22}{r['death']:>14}{r['way'] or '-':>5}{r['cost'] or '-':>6}{r['caught']:>8}{r['before']:>8}{r['gates']:>7}{r['rock']:>6}  {r['end']}")
    print("\ncaught: by the traps in all; before: of those, before they opened anything; gates, rock: tiles they had to break or cut")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
