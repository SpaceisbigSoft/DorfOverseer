"""The whole ruler over saved reports: six scripted forts, one for each example charter, against the same
fort without a ruler. What leases open, which survival or defence steps the fort loses, what time it takes.

    python tools/ruler_charters.py --reports <folder with */states/*.json> [--jobs 2] [--out x.json] [--every 1]

Unlike tools/ruler_replay.py (one lease at a time, the catalogue alone) this runs the real road: the
feature's bookkeeping, its council, the charter's look, order and taboo, the push, select and record.
Four cycles a report (ruler_gate.STEPS), every step answered yes. Reads only; exit 1 when a step is lost.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import random
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tools")]


def life(report, own, charter):
    """One report through the four cycles: (the steps let go, rows a cycle; what the ruler did; seconds of CPU)."""
    import customs
    import planner
    import ruler_gate as gate
    import ruler_loop as loop
    from planner_core_base import effective_config
    base = planner.PLANNER_CONFIG
    was = {k: base[k] for k in ("ruler_mode", "ruler_gap_days")}
    # (the last cycle comes 28 days after the one before: that gap is the replay's, not a ruler switched off)
    base.update(ruler_mode="scripted" if charter else "off", ruler_gap_days=60)
    out, events, cpu, went, dangers = [], [], 0.0, Counter(), 0
    loop.reset()
    customs.set_taboo(None)
    try:
        with gate._clock() as clock:
            random.seed(0)
            m, days = gate._memory(own), 0
            m.fort_run = "replay-0000"
            if charter:
                m.ext["ruler"] = {"charter": copy.deepcopy(charter)}
            for dd, ds in gate.STEPS:
                days, clock[0] = days + dd, clock[0] + ds
                s = gate.later(copy.deepcopy(report), days)
                t = time.process_time()
                planner.note_cycle(s, m)
                cfg = effective_config(m.adjust, base)
                props, _notes = loop.planned(planner.plan, s, m, cfg)
                allowed, _held = planner.select(props, s, m, cfg)
                planner.record([(p, {"ok": True}) for p in allowed], s, m)
                cpu += time.process_time() - t
                out.append(Counter(gate._row(p) for p in allowed if p.rule not in ("ruler", "ruler_step")))
                went.update(p.rule for p in allowed if p.rule in ("ruler", "ruler_step"))
                events += loop.drain()
                dangers += bool(charter) and loop.danger(s, m)
    finally:
        base.update(was)
        customs.set_taboo(None)
        loop.reset()
    return out, events, cpu, went, dangers


def work(listing, out):
    import ruler_charter
    import ruler_gate as gate
    from ruler_levers import own_culture
    rows = []
    for path in json.loads(Path(listing).read_text()):
        report, own = json.loads(Path(path).read_text(encoding="utf-8")), own_culture(path)
        base, _e, t0, _w, _d = life(report, own, None)
        for name, charter in ruler_charter.EXAMPLES.items():
            steps, events, t1, went, dangers = life(report, own, charter)
            # (0.117) a step that went a cycle sooner beside the ruler is not lost (26 Dec: cheese, "lost" for coming first)
            lost, a_sum, b_sum, told = [], Counter(), Counter(), Counter()
            for c, (a, b) in enumerate(zip(base, steps)):
                a_sum, b_sum = a_sum + a, b_sum + b
                for k in a:
                    n = min(a[k] - b[k], a_sum[k] - b_sum[k] - told[k])
                    if k[2] in gate.LOUD and n > 0:
                        told[k] += n
                        lost += [[c, *k]] * n
            rows.append({"path": path, "charter": name, "lost": lost, "cpu": t1 - t0, "base": t0, "went": sum(went.values()),
                         "opened": [e["row"] for e in events if e["what"] == "opened"], "danger": dangers})
    Path(out).write_text(json.dumps(rows, default=str))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reports")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--every", type=int, default=1, help="each n-th report only")
    ap.add_argument("--out")
    ap.add_argument("--worker", nargs=2)
    a = ap.parse_args()
    if a.worker:
        return work(*a.worker)
    files = sorted(str(p) for p in Path(a.reports).rglob("states/*.json"))[::a.every]
    tmp, procs, rows = Path(tempfile.mkdtemp(prefix="ruler-charters-")), [], []
    for i in range(a.jobs):
        (tmp / f"l{i}").write_text(json.dumps(files[i::a.jobs]))
        (tmp / f"logs{i}").mkdir()
        env = dict(os.environ, PYTHONHASHSEED="0", DFAI_LOG_DIR=str(tmp / f"logs{i}"), DFAI_STRATEGIST_SHADOW="0")
        procs.append(subprocess.Popen([sys.executable, __file__, "--worker", str(tmp / f"l{i}"), str(tmp / f"o{i}")],
                                      env=env, cwd=tmp))
    if any([p.wait() for p in procs]):
        raise SystemExit("a worker failed")
    for i in range(a.jobs):
        rows += json.loads((tmp / f"o{i}").read_text())
    if a.out:
        Path(a.out).write_text(json.dumps(rows))
    print(f"{len(files)} reports, {len(rows) * 4} cycles with a ruler")
    print("charter | leases opened, by kind | its steps gone | steps lost | reports with a step lost")
    kind = lambda row: "craft" if row.startswith("craft") else row.split(":")[1]  # noqa: E731
    for name in dict.fromkeys(r["charter"] for r in rows):
        mine = [r for r in rows if r["charter"] == name]
        kinds = Counter(kind(x) for r in mine for x in r["opened"])
        print(f"{name} | {sum(kinds.values())}: {', '.join(f'{k} {n}' for k, n in kinds.most_common())} | "
              f"{sum(r['went'] for r in mine)} | {sum(len(r['lost']) for r in mine)} | {sum(bool(r['lost']) for r in mine)}")
    lost = Counter((r["charter"], *x[1:3]) for r in rows for x in r["lost"])
    for (name, rule, typ), n in lost.most_common(25):
        print(f"      lost: {name}: {rule} {typ} x{n}")
    cycles = 4 * len(rows)
    print(f"danger in {sum(r['danger'] for r in rows)} of {cycles} cycles; CPU a cycle: "
          f"{1000 * sum(r['base'] for r in rows) / cycles:.1f} ms without, {1000 * sum(r['cpu'] for r in rows) / cycles:+.1f} ms with")
    return 1 if lost else 0


if __name__ == "__main__":
    raise SystemExit(main())
