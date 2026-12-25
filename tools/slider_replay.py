"""What each slider changes in saved reports (0.110, 7.2): every one at -100, 0 and +100, the others at 0.

    python tools/slider_replay.py [--states <file or folder>...] [--sliders justice,piety] [--cycles 5] [--json out.json] [--why]

Each report is planned for some game weeks with an empty memory (the steps of tools/replay_states.py),
every action answered "ok". What the plan asks at an end is compared with what it asks at 0:

    acts    another action, or an action's own numbers (rooms, piles, amounts): it adds or it withholds
    style   the same action in another style or at another place
    went    of "acts", those where what differs was also sent within these few cycles (a busy fort sends a few
            small things a cycle, the urgent ones first; the rest comes in a quieter hour)

--why prints the actions. What it can't show: what the fort does next (it stands still), months of calm,
what the game makes of it. Used by tests/test_110_story_sliders.py and docs/sliders-hollow.md.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENDS = (-100, 100)
STYLE = {"style", "hint", "reason", "why", "note", "plan", "place", "drawn", "grand", "customs"}


def bare(action: dict) -> str:
    """The action without its style and place: what is asked, not how it looks."""
    out = STYLE | {"name"} if action.get("type") == "name_squad" else STYLE      # (0.112: a squad's name follows the sliders)
    return json.dumps({k: v for k, v in action.items() if k not in out}, sort_keys=True, default=str)


def worker(listing: str, out: str) -> int:
    import time
    clock = [1_800_000_000.0]
    time.time = lambda: clock[0]
    time.monotonic = time.perf_counter = lambda: clock[0] - 1_799_000_000.0
    time.sleep = lambda s=0: None
    sys.path.insert(0, str(ROOT / "brain"))
    import random
    import replay_states as R
    import planner
    from planner_core import Memory
    job = json.loads(Path(listing).read_text(encoding="utf-8"))
    rows: dict = {}
    for path in job["states"]:
        raw = json.dumps(R.read_state(path))
        name = Path(path).name.split(".json")[0]
        mine = rows[name if name not in rows else str(path)] = {}
        for name, v in [("", 0)] + [(n, e) for n in job["sliders"] for e in ENDS]:
            random.seed(0)
            clock[0] = 1_800_000_000.0
            m, days, asked, went, styled, failed = Memory(), 0, set(), set(), set(), []
            for c in range(job["cycles"]):
                add_days, add_s = R.STEPS[c % len(R.STEPS)] if c else (0, 0)
                days, clock[0] = days + add_days, clock[0] + add_s
                s = R.later(json.loads(raw), days)
                s.setdefault("settings", {})["traits"] = {name: v} if name else {}
                try:
                    planner.note_cycle(s, m)
                    props, _notes = planner.plan(s, m)
                    allowed, _held = planner.select(props, s, m)
                    went |= {bare(p.action) for p in allowed}
                    for p in props:
                        asked.add(bare(p.action))
                        styled.add(R.canon(p.action))
                    planner.record([(p, {"ok": True}) for p in allowed], s, m)
                except Exception as e:  # noqa: BLE001  (a crash is a result here)
                    failed.append(f"{type(e).__name__}: {e}"[:200])
            mine[f"{name}{v:+d}" if name else "0"] = {"asked": sorted(asked), "went": sorted(went), "styled": sorted(styled), "failed": failed}
    Path(out).write_text(json.dumps(rows), encoding="utf-8")
    return 0


def run(states: list, sliders: list, cycles: int = 5, parallel: int = 1) -> dict:
    """{report: {"0" | "piety+100": {"asked", "styled", "failed"}}}."""
    with tempfile.TemporaryDirectory(prefix="dfai-sliders-") as tmp:
        procs = []
        for i in range(parallel):
            part = [str(p) for p in states[i::parallel]]
            if not part:
                continue
            work = Path(tmp) / str(i)
            (work / "logs").mkdir(parents=True)
            (work / "job.json").write_text(json.dumps({"states": part, "sliders": sliders, "cycles": cycles}), encoding="utf-8")
            env = {k: v for k, v in os.environ.items() if not k.startswith("DFAI_") and k not in ("APPDATA", "PYTHONPATH")}
            env.update(PYTHONHASHSEED="0", DFAI_LOG_DIR=str(work / "logs"), PYTHONUTF8="1", DFAI_STRATEGIST_SHADOW="0")
            log = open(work / "out.txt", "w+", encoding="utf-8", errors="replace")
            procs.append((work, log, subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--worker", str(work / "job.json"),
                                                       str(work / "out.json")], cwd=work, env=env, stdout=log, stderr=subprocess.STDOUT)))
        rows: dict = {}
        for work, log, p in procs:
            code = p.wait()
            log.seek(0)
            text = log.read()
            log.close()
            if code:
                raise RuntimeError(f"the replay did not finish (exit {code})\n{text[-2000:]}")
            rows.update(json.loads((work / "out.json").read_text(encoding="utf-8")))
        return rows


def difference(at0: dict, end: dict) -> tuple[list, list, bool]:
    """(asked only at the end, asked only at 0, the style differs)."""
    a, b = set(at0["asked"]), set(end["asked"])
    return sorted(b - a), sorted(a - b), at0["styled"] != end["styled"]


def table(rows: dict, sliders: list) -> dict:
    """{slider: {"-100": {"acts": reports, "adds": reports, "withholds": reports, "went": reports, "style": reports}, "+100": ..., "of": reports}}"""
    out = {}
    for n in sliders:
        out[n] = {"of": len(rows)}
        for e in ENDS:
            c = Counter()
            for r in rows.values():
                new, gone, style = difference(r["0"], r[f"{n}{e:+d}"])
                c.update(acts=bool(new or gone), went=set(r["0"]["went"]) != set(r[f"{n}{e:+d}"]["went"]), adds=bool(new), withholds=bool(gone), style=bool(style and not (new or gone)))
            out[n][f"{e:+d}"] = {k: c[k] for k in ("acts", "went", "adds", "withholds", "style")}
    return out


def main(argv=None) -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--worker" and argv is None:
        return worker(sys.argv[2], sys.argv[3])
    sys.path.insert(0, str(ROOT / "brain"))
    from replay_states import find_states
    from weights import TRAIT_NAMES
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--states", nargs="+", default=[str(ROOT / "tests/fixtures/f106/states"), str(ROOT / "tests/fixtures/f110/states")])
    ap.add_argument("--sliders", default=",".join(TRAIT_NAMES))
    ap.add_argument("--cycles", type=int, default=5)
    ap.add_argument("--parallel", type=int, default=2)
    ap.add_argument("--json", type=Path)
    ap.add_argument("--why", action="store_true")
    a = ap.parse_args(argv)
    sliders = [x for x in a.sliders.split(",") if x in TRAIT_NAMES]
    rows = run([p for _l, p in find_states(a.states)], sliders, a.cycles, a.parallel)
    if a.json:
        a.json.write_text(json.dumps(rows), encoding="utf-8")
    print(f"{len(rows)} reports, {a.cycles} cycles: in how many the slider acts (adds/withholds), +style only")
    for n, t in table(rows, sliders).items():
        print(f"{TRAIT_NAMES[n]:16}" + "   ".join(
            f"{e}: {t[e]['acts']:2} ({t[e]['adds']}/{t[e]['withholds']}, went {t[e]['went']}) +{t[e]['style']}" for e in ("-100", "+100")))
    bad = sorted({f"{k} {x}: {f}" for k, r in rows.items() for x, v in r.items() for f in v["failed"]})
    print("\n".join(bad[:20]))
    if a.why:
        for n in sliders:
            for e in ENDS:
                for k, r in rows.items():
                    new, gone, _s = difference(r["0"], r[f"{n}{e:+d}"])
                    for sign, xs in (("+", new), ("-", gone)):
                        for x in xs[:4]:
                            print(f"{n}{e:+d} {k} {sign} {x[:170]}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
