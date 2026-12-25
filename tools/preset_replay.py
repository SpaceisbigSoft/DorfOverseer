"""How far two presets part on the same fort (0.112, 7.1): every built-in preset plans the same saved reports.

    python tools/preset_replay.py [--states <file or folder>...] [--cycles 5] [--json out.json] [--why]

The presets' sliders and rules are read from lua/ai-overseer-settings.lua. Each report is planned for some game weeks
with an empty memory (tools/slider_replay.py's steps), every action answered "ok". Two presets are compared on what
they ask (kinds of order, and the orders with their numbers) and on the style. 0 = the same, 1 = nothing in common.
What it can't show: what the fort does next (it stands still), months of calm, what the game makes of it.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
YOUNG = 40                    # dwarves: under this survival decides
KIND = ("type", "recipe", "kind", "what", "zone_type", "tool", "name", "job")


def _table(text: str, name: str) -> str:
    at = text.index("{", text.index(f"\n{name} = "))
    deep = 0
    for i in range(at, len(text)):
        deep += {"{": 1, "}": -1}.get(text[i], 0)
        if not deep:
            return text[at:i + 1]
    raise ValueError(name)


def presets(lua: str | None = None) -> dict:
    """{name: {"traits": {...}, "rules": {...}}} as load_preset applies them (over 100: Extreme, half the number)."""
    text = lua or (ROOT / "lua/ai-overseer-settings.lua").read_text(encoding="utf-8")
    text = re.sub(r"--[^\n]*", "", text)

    def read(name):
        t = re.sub(r"\['([^']+)'\]\s*=", r'"\1":', _table(text, name))
        t = re.sub(r"\b(\w+)\s*=", r'"\1":', t).replace("'", '"')
        return json.loads(re.sub(r",\s*}", "}", t))
    traits, rules = read("BUILTIN_PRESETS"), read("BUILTIN_PRESET_RULES")
    return {n: {"traits": traits[n], "rules": rules.get(n, {})} for n in traits}


def dressed(s: dict, p: dict) -> dict:
    """The report with this preset's sliders and rules on it."""
    st = s.setdefault("settings", {})
    st["traits"] = dict(p["traits"])
    st["extreme"] = sorted(k for k, v in p["traits"].items() if abs(v) > 100)
    for k, v in p["rules"].items():
        st[k] = {**(st.get(k) if isinstance(st.get(k), dict) else {}), **v} if k == "levels" else v
    return s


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
    cast, rows = presets(), {}
    for path in job["states"]:
        raw = json.dumps(R.read_state(path))
        mine = rows[Path(path).name.split(".json")[0]] = {"citizens": None}
        for name, p in [(n, cast[n]) for n in cast if n in job["presets"]]:
            random.seed(0)
            clock[0] = 1_800_000_000.0
            m, days, asked, went, failed = Memory(), 0, {}, set(), []
            for c in range(job["cycles"]):
                add_days, add_s = R.STEPS[c % len(R.STEPS)] if c else (0, 0)
                days, clock[0] = days + add_days, clock[0] + add_s
                s = dressed(R.later(json.loads(raw), days), p)
                n = (s.get("population") or {}).get("citizens") if isinstance(s.get("population"), dict) else None
                mine["citizens"] = n if n is not None else (s.get("dwarves") or {}).get("adults")
                try:
                    planner.note_cycle(s, m)
                    props, _notes = planner.plan(s, m)
                    allowed, _held = planner.select(props, s, m)
                    went |= {json.dumps(x.action, sort_keys=True, default=str) for x in allowed}
                    for x in props:
                        asked[json.dumps(x.action, sort_keys=True, default=str)] = x.rule
                    planner.record([(x, {"ok": True}) for x in allowed], s, m)
                except Exception as e:  # noqa: BLE001  (a crash is a result here)
                    failed.append(f"{type(e).__name__}: {e}"[:200])
            mine[name] = {"asked": asked, "went": sorted(went), "failed": failed}
    Path(out).write_text(json.dumps(rows), encoding="utf-8")
    return 0


def run(states: list, cast: list, cycles: int = 5, parallel: int = 1) -> dict:
    """{report: {"citizens": n, preset: {"asked": {action: rule}, "went": [...], "failed": [...]}}}."""
    with tempfile.TemporaryDirectory(prefix="dfai-presets-") as tmp:
        procs, rows = [], {}
        for i in range(parallel):
            part = [str(p) for p in states[i::parallel]]
            if not part:
                continue
            work = Path(tmp) / str(i)
            (work / "logs").mkdir(parents=True)
            (work / "job.json").write_text(json.dumps({"states": part, "presets": cast, "cycles": cycles}), encoding="utf-8")
            env = {k: v for k, v in os.environ.items() if not k.startswith("DFAI_") and k not in ("APPDATA", "PYTHONPATH")}
            env.update(PYTHONHASHSEED="0", DFAI_LOG_DIR=str(work / "logs"), PYTHONUTF8="1", DFAI_STRATEGIST_SHADOW="0")
            with open(work / "out.txt", "w", encoding="utf-8") as log:
                procs.append((work, subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--worker", str(work / "job.json"),
                                                      str(work / "out.json")], cwd=work, env=env, stdout=log, stderr=subprocess.STDOUT)))
        for work, p in procs:
            if p.wait():
                raise RuntimeError("the replay did not finish\n" + (work / "out.txt").read_text(encoding="utf-8", errors="replace")[-2000:])
            rows.update(json.loads((work / "out.json").read_text(encoding="utf-8")))
        return rows


def kinds(asked: dict) -> set:
    """What sort of things are asked: the action and what it is about, no numbers, no style."""
    return {" ".join(str(a[k]) for k in KIND if isinstance(a.get(k), str) and (k, a["type"]) != ("name", "name_squad"))
            for a in map(json.loads, asked)}


def bare(asked: dict) -> set:
    import slider_replay
    return {slider_replay.bare(json.loads(a)) for a in asked}


def apart(a: set, b: set) -> float:
    return round(1 - len(a & b) / len(a | b), 3) if a | b else 0.0


def pairs(rows: dict, cast: list) -> dict:
    """{(one, other): {"kinds": mean, "asks": mean, "same": [reports where both ask the very same]}}."""
    out = {}
    for x, y in combinations(cast, 2):
        k, q, same = [], [], []
        for name, r in rows.items():
            a, b = r[x]["asked"], r[y]["asked"]
            k.append(apart(kinds(a), kinds(b)))
            q.append(apart(bare(a), bare(b)))
            if not q[-1]:
                same.append(name)
        out[(x, y)] = {"kinds": round(sum(k) / max(1, len(k)), 3), "asks": round(sum(q) / max(1, len(q)), 3), "same": same}
    return out


def alone(rows: dict, cast: list) -> dict:
    """{preset: Counter(kind of order only this preset asks: reports)}: what makes it that fort and no other."""
    out = {n: Counter() for n in cast}
    for r in rows.values():
        k = {n: kinds(r[n]["asked"]) for n in cast}
        for n in cast:
            out[n].update(k[n] - set().union(*(k[o] for o in cast if o != n)))
    return out


def main(argv=None) -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--worker" and argv is None:
        return worker(sys.argv[2], sys.argv[3])
    sys.path.insert(0, str(ROOT / "brain"))
    from replay_states import find_states
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--states", nargs="+", default=[str(ROOT / "tests/fixtures/f106/states"), str(ROOT / "tests/fixtures/f110/states")])
    ap.add_argument("--cycles", type=int, default=5)
    ap.add_argument("--parallel", type=int, default=2)
    ap.add_argument("--json", type=Path)
    ap.add_argument("--why", action="store_true", help="what each preset alone asks")
    a = ap.parse_args(argv)
    cast = list(presets())
    rows = run([p for _l, p in find_states(a.states)], cast, a.cycles, a.parallel)
    if a.json:
        a.json.write_text(json.dumps(rows), encoding="utf-8")
    for title, part in (("grown", {k: r for k, r in rows.items() if (r["citizens"] or 0) >= YOUNG}),
                        ("young", {k: r for k, r in rows.items() if (r["citizens"] or 0) < YOUNG})):
        print(f"\n{title}: {len(part)} reports, {a.cycles} looks. 0 = the same, 1 = nothing in common")
        for (x, y), v in sorted(pairs(part, cast).items(), key=lambda t: t[1]["asks"]):
            print(f"  {x:14}{y:14} kinds {v['kinds']:.2f}  orders {v['asks']:.2f}" + (f"  the very same in {len(v['same'])}" if v["same"] else ""))
        if a.why:
            for n, c in alone(part, cast).items():
                print(f"  only {n}: " + ("; ".join(f"{k} ({v})" for k, v in c.most_common(14)) or "nothing"))
    bad = sorted({f"{k} {n}: {f}" for k, r in rows.items() for n in cast for f in r[n]["failed"]})
    print("\n".join(bad[:20]))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
