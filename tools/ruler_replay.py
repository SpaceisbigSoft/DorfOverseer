"""The ruler's gate over saved reports: for each kind of lease and each stance, how often it is on
offer, how often its step goes, and which survival or defence steps the fort loses by it.

    python tools/ruler_replay.py --reports <folder with */states/*.json> [--only temple,stance:arm] [--jobs 2] [--out x.json]

Reads only; no game. Exit 1 when a step is lost.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tools")]


def work(listing, only, out, cfg):
    import ruler_gate as gate
    from planner_core_base import PLANNER_CONFIG  # noqa: F401
    from ruler_catalog import ROW_KINDS, STANCE_BUNDLES
    from ruler_levers import own_culture
    rows = []
    for path in json.loads(Path(listing).read_text()):
        report = json.loads(Path(path).read_text(encoding="utf-8"))
        own = own_culture(path)
        base = {}

        for what in [*ROW_KINDS, *(f"stance:{x}" for x in STANCE_BUNDLES)]:
            if only and what not in only:
                continue
            lease = {"stance": what[7:]} if what.startswith("stance:") else gate.lease_for(report, what, own)
            r = {"path": path, "what": what, "offered": lease is not None}
            rows.append(r)
            if lease is None:
                continue
            acts, fort_same = Counter(), [True]

            def seen(props, allowed, held, c, L):
                names = [json.dumps([p.rule, p.action], sort_keys=True, default=str) for p in allowed if p.rule != "ruler"]
                if L is None:
                    base[c] = names
                    return
                fort_same[0] &= base[c] == names
                for p in props:
                    if p.rule == "ruler":
                        acts["pushed"] += 1
                acts["went"] += sum(p.rule == "ruler" or bool(getattr(p, "own_slot", False)) for p in allowed)
                for h in held:
                    if h.startswith("ruler:"):
                        acts[h[:70]] += 1
            ok, lost = gate.check(gate.real_plan(own, seen=seen, cfg_=cfg), [(path, report)], copy.deepcopy(lease))
            r.update(ok=ok, lost=lost, acts=dict(acts), same=fort_same[0])
    Path(out).write_text(json.dumps(rows))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reports")
    ap.add_argument("--only", default="")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--out")
    ap.add_argument("--sliders", action="store_true", help="the arm and grow stances with their slider bundles")
    ap.add_argument("--worker", nargs=2)
    a = ap.parse_args()
    only = [x for x in a.only.split(",") if x]
    if a.worker:
        return work(a.worker[0], only, a.worker[1], {"ruler_stance_sliders": True} if a.sliders else {})
    files = sorted(str(p) for p in Path(a.reports).rglob("states/*.json"))
    tmp, procs, rows = Path(tempfile.mkdtemp(prefix="ruler-replay-")), [], []
    for i in range(a.jobs):
        (tmp / f"l{i}").write_text(json.dumps(files[i::a.jobs]))
        (tmp / f"logs{i}").mkdir()
        env = dict(os.environ, PYTHONHASHSEED="0", DFAI_LOG_DIR=str(tmp / f"logs{i}"), DFAI_STRATEGIST_SHADOW="0")
        procs.append(subprocess.Popen([sys.executable, __file__, "--only", a.only, *(["--sliders"] if a.sliders else []), "--worker", str(tmp / f"l{i}"),
                                       str(tmp / f"o{i}")], env=env, cwd=tmp))
    if any(p.wait() for p in procs):
        raise SystemExit("a worker failed")
    for i in range(a.jobs):
        rows += json.loads((tmp / f"o{i}").read_text())
    if a.out:
        Path(a.out).write_text(json.dumps(rows))
    print(f"{len(files)} reports, 4 cycles each\nwhat | on offer | its step went in | steps gone | fort's own steps "
          "the very same | reports with a survival or defence step lost")
    bad = 0
    for what in dict.fromkeys(r["what"] for r in rows):
        mine = [r for r in rows if r["what"] == what and r["offered"]]
        lost = [r for r in mine if r["lost"]]
        bad += len(lost)
        print(f"{what} | {len(mine)} | {sum(r['acts'].get('went', 0) > 0 for r in mine)} | "
              f"{sum(r['acts'].get('went', 0) for r in mine)} | {sum(r['same'] for r in mine)} | {len(lost)}")
        for (rule, typ), n in Counter((x["rule"], x["type"]) for r in lost for x in r["lost"]).most_common(6):
            print(f"      lost: {rule} {typ} x{n}")
        why = Counter()
        for r in mine:
            why.update({k: v for k, v in r["acts"].items() if k.startswith("ruler:")})
        for k, n in why.most_common(4):
            print(f"      waited: {k[7:]} x{n}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
