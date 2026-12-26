"""A fort's season reports carried on to a year nobody has played (0.118, 3.11 and 10.1).

    python tools/grow_state.py --states <folder of 250-spring.json ...> [--year 270] [--from 254] [--out aged.json]
                               [--tree <checkout>] [--plan]

Every number of the last report that grew or shrank in a straight line since --from (r2 over FIT, six reports or more)
is carried on to --year; a list or a table of rows whose length did gets more of its own rows with new ids, or loses some.
Ticks, dates, ids and places are not trends: a tick is moved with the date. A number that never fell under nought stays there; a share
stays under 100. --plan: the planner on the last report and on the aged one (tools/replay_states.py's worker), and which
rules came, went, or were held in only one of the two.

What it can't show: a trend that bends (a stock the present rules hold, a trend of the version that wrote the reports),
and what the game does with an action. A thing found here is a question to the code, not a proof.
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
import tempfile
from pathlib import Path

YEAR, FIT = 336 * 1200, 0.6
ORDER = ("spring", "summer", "autumn", "winter")
MONTH = {"spring": "Granite", "summer": "Hematite", "autumn": "Limestone", "winter": "Moonstone"}
NOT = re.compile(r"(^|_)(id|ids|x|y|z|x1|x2|y1|y2|z1|z2|w|h|tick|year|day|elevation|seq|version|sig|dir)$|^_|_id$|_tick$")
SHARE = re.compile(r"pct|share|percent|chance|ratio")
SKIP = {"date", "fort", "map", "_meta", "_run", "_timing", "perf", "speed", "settings", "bridge_version", "features", "tools"}
ROWS_MAX = 400


def season(path) -> tuple[int, int]:
    y, s = Path(path).name.split(".")[0].split("-")[:2]
    return int(y), ORDER.index(s)


def reports(folder, first: int) -> list[tuple[float, dict]]:
    """[(years, report)], oldest first, from the year `first` on."""
    out = []
    for p in sorted((q for q in Path(folder).glob("*-*.json")), key=season):
        y, s = season(p)
        if y >= first:
            out.append((y + s / 4, json.loads(p.read_text(encoding="utf-8"))))
    return out


def line(points: list[tuple[float, float]], at: float) -> float | None:
    """What a straight line through the points says for `at`; None: no line in them."""
    n = len(points)
    if n < 6:
        return None
    mx, my = sum(t for t, _ in points) / n, sum(v for _, v in points) / n
    sx, sy = sum((t - mx) ** 2 for t, _ in points), sum((v - my) ** 2 for _, v in points)
    if not sx or not sy:
        return None
    b = sum((t - mx) * (v - my) for t, v in points) / sx
    if b * b * sx / sy < FIT:
        return None
    return points[-1][1] + b * (at - points[-1][0])


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _more(rows: list, n: int) -> list:
    """`rows` made n long: its own rows again, with ids of their own."""
    n, had = min(n, ROWS_MAX), len(rows)
    out = rows[:n]
    for i in range(had, n):
        r = copy.deepcopy(rows[i % had])
        if isinstance(r, dict):
            for k in ("id", "unit_id", "item_id"):
                if isinstance(r.get(k), int):
                    r[k] += 1_000_000 * (i // had)
        elif isinstance(r, int) and not isinstance(r, bool):
            r += 1_000_000 * (i // had)
        out.append(r)
    return out


def grow(series: list[tuple[float, dict]], at: float) -> tuple[dict, list]:
    """(the last report as it would read at `at`, [(path, was, is)])."""
    last_t, last = series[-1]
    now = last["date"]["year"] * YEAR + last["date"]["tick"]
    shift = int(round((at - last_t) * 4)) * (YEAR // 4)
    changed = []

    def go(o, past, path):
        if isinstance(o, dict):
            out = {}
            for k, v in o.items():
                before = [(t, p[k]) for t, p in past if isinstance(p, dict) and k in p]
                out[k] = v if path == "" and k in SKIP else go(v, before, f"{path}.{k}" if path else str(k))
            return out
        if isinstance(o, list):
            rows = [go(x, [], path + "[]") for x in o]
            want = line([(t, len(p)) for t, p in past if isinstance(p, list)], at) if o else None
            if want is not None and int(want) != len(o) and not all(isinstance(x, str) for x in o):
                rows = _more(rows, max(0, int(want)))
                changed.append((path + "#", len(o), len(rows)))
            return rows
        if not _num(o):
            return o
        if isinstance(o, int) and now - 12 * YEAR < o < now + YEAR and o > 50 * YEAR:
            return o + shift                                     # a tick: as long ago as it was
        name = path.rsplit(".", 1)[-1].rstrip("[]")
        if NOT.search(name) or name.lstrip("-").isdigit():
            return o
        nums = [(t, p) for t, p in past if _num(p)]
        want = line(nums, at)
        if want is None:
            return o
        if min(v for _, v in nums) >= 0:
            want = max(0, want)
        if SHARE.search(path):
            want = min(100, want) if o > 1 else min(1, want)
        want = int(want) if isinstance(o, int) else round(want, 2)
        if want != o:
            changed.append((path, o, want))
        return want

    out = go(last, series, "")
    y, s = int(at), int(round((at % 1) * 4))
    day = last["date"]["tick"] // 1200 % 84
    out["date"] = dict(last["date"], year=y, tick=s * 84 * 1200 + last["date"]["tick"] % (84 * 1200), season=ORDER[s],
                       month=last["date"]["month"] if ORDER[s] == last["date"].get("season") else MONTH[ORDER[s]], day=day % 28 + 1)
    return out, changed


def plans(tree, was: dict, aged: dict, cycles: int = 6) -> dict:
    """{rule: (times it went on the last report, on the aged one, held on each, a reason)}, crashes under ""."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import replay_states as R
    with tempfile.TemporaryDirectory(prefix="dfai-grow-") as d:
        files = []
        for n, s in (("was", was), ("aged", aged)):
            f = Path(d) / f"{n}.json"
            f.write_text(json.dumps(s), encoding="utf-8")
            files.append((n, str(f)))
        got = R.run_trees([tree], files, cycles)[0]
    out: dict = {"": got["crashes"]}
    for i, n in enumerate(("was", "aged")):
        for cyc in got["rows"][n]:
            for row in cyc:
                r = out.setdefault(row[0], [0, 0, 0, 0, ""])
                r[(2 if row[5] else 0) + i] += 1
                r[4] = f"{row[1]}: {row[6]}" + (f" [held: {row[5]}]" if row[5] else "") if i or not r[4] else r[4]
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--states", required=True)
    ap.add_argument("--year", type=float, default=270)
    ap.add_argument("--from", dest="first", type=int, default=254)
    ap.add_argument("--tree", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--out")
    ap.add_argument("--plan", action="store_true")
    a = ap.parse_args()
    series = reports(a.states, a.first)
    if len(series) < 6:
        print(f"{a.states}: {len(series)} season reports from {a.first} on; six are needed")
        return 2
    aged, changed = grow(series, a.year)
    if a.out:
        Path(a.out).write_text(json.dumps(aged), encoding="utf-8")
    print(f"{len(changed)} numbers and lists carried from {series[-1][0]} to {a.year}")
    if not a.plan:
        for p, x, y in sorted(changed, key=lambda c: -abs(c[2] - c[1]) / max(1, abs(c[1])))[:80]:
            print(f"  {p}: {x} -> {y}")
        return 0
    got = plans(a.tree, series[-1][1], aged)
    for c in got.pop("")[:20]:
        print("  crash:", c)
    for rule, (x, y, hx, hy, why) in sorted(got.items()):
        if bool(x) != bool(y) or bool(x + hx) != bool(y + hy):
            print(f"  {rule}: went {x} -> {y}, held {hx} -> {hy} | {why[:300]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
