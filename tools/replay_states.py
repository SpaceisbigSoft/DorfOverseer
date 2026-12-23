"""The replay gate (P0-7): saved fort reports through note_cycle + plan +
select (+ the never gate + record) of one source tree or two, and what differs.

    python tools/replay_states.py --base <tree> --new <tree> --states <glob> [<glob>...] [--json out.json]
    python tools/replay_states.py --new <tree> --states <glob> --reach     # rules never proposed over all states

A tree is a checkout (the folder with brain/). --states takes globs (** too),
files or folders, of .json and .json.gz reports; without it the 30 reports of this
tool's own checkout (tests/fixtures/f106/states) are used. Each tree runs in its own subprocess (both at
once), so neither sees the other's modules, with a fake clock, a fixed hash
seed and an empty logs folder: the same tree gives the same answer each time.

Each state starts with an empty Memory and runs --cycles cycles (default 6): the
report as saved, then a game day and 15 s later twice, a week and 400 s later, a
day, a month (STEPS: the holds in game days and in real seconds both begin and
end, and rules low in the order get their turn). The fort does not change in
between. Every allowed action is answered: ok, or refused for about
one action type in four (--answers ok|refused|mixed), so cooldowns, claims and
refusal waits are exercised.

Printed: crashes; the LOUD list (survival and defence steps the base proposed
or let go in a state and the new tree does in none of that state's cycles; or
fewer of them in the first cycle, where no memory can explain it); a row a rule (cycle-proposals added, gone, changed = same rule and action type
with other details, moved = other priority, held = went and now waits, waits and
now goes, or waits for another reason).

"squeezed" is a survival step that only lost its slot to the cycle's action cap
or a cooldown: said, not failed on (each added rule does that to the chores low
in the order). A defence step that waits, for whatever reason, does fail.

Exit: 0 nothing loud; 1 a new crash or a loud disappearance (--expect
rule,rule: ones the change means to remove are shown but don't fail;
--strict: any difference fails); 2 a tree or the states could not be run.

What it can't show: events, the strategist, learned memory and what the game
does with an action. A clean diff means "these reports are planned the same".
"""

from __future__ import annotations

import argparse
import ast
import glob
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path

STEPS = [(0, 0), (1, 15), (1, 15), (7, 400), (1, 15), (28, 400)]   # (game days, real seconds) added before each cycle
DAY, YEAR = 1200, 336 * 1200
MONTHS = ["Granite", "Slate", "Felsite", "Hematite", "Malachite", "Galena", "Limestone", "Sandstone", "Timber",
          "Moonstone", "Opal", "Obsidian"]
# "rule x failed (KeyError: ...)", also "rule feature_x failed (config: y is taken ...)": a feature left out
FAILED = re.compile(r"^((?:hazard )?(?:rule|bookkeeping) \S+|.{1,80}?) failed \((\w+)")
LOUD = ("survival", "defence")
QUEUE = re.compile("action limit|cooldown|already acted this cycle")


# ---- the worker: one tree, all states --------------------------------------------------------

def read_state(path) -> dict:
    p = Path(path)
    raw = gzip.decompress(p.read_bytes()) if p.suffix == ".gz" else p.read_bytes()
    return json.loads(raw.decode("utf-8"))


def later(state: dict, days: int) -> dict:
    """The report's date moved on; everything else as it was."""
    d = state.get("date")
    if days and isinstance(d, dict) and isinstance(d.get("tick"), int) and isinstance(d.get("year"), int):
        t = d["year"] * YEAR + d["tick"] + days * DAY
        d["year"], d["tick"] = divmod(t, YEAR)
        day = d["tick"] // DAY
        d.update(day=day % 28 + 1, month=MONTHS[day // 28], season=("spring", "summer", "autumn", "winter")[day // 84])
    return state


def canon(action) -> str:
    return json.dumps(action, sort_keys=True, default=str, ensure_ascii=False)


def act(p) -> dict:
    a = getattr(p, "action", None)
    return a if isinstance(a, dict) else {"type": f"(no action: {type(a).__name__})"}


def answer(action: dict, how: str) -> dict:
    refused = how == "refused" or (how == "mixed" and sum(map(ord, str(action.get("type")))) % 4 == 0)
    return {"ok": False, "error": "refused (replay)"} if refused else {"ok": True}


def worker(tree: str, listing: str, cycles: int, answers: str, out: str) -> int:
    clock = [1_800_000_000.0]
    time.time = lambda: clock[0]
    time.monotonic = time.perf_counter = lambda: clock[0] - 1_799_000_000.0
    time.sleep = lambda s=0: None
    brain = str(Path(tree).resolve() / "brain")
    # not this tool's folder: only the tree's modules
    here = str(Path(__file__).resolve().parent)
    sys.path[:] = [brain] + [p for p in sys.path if p and str(Path(p).resolve()) != here]
    import random
    import planner
    from planner_core import Memory
    if not str(Path(planner.__file__).resolve()).startswith(brain):
        raise SystemExit(f"planner came from {planner.__file__}, not from {brain}")
    try:
        import hold_classes
    except ImportError:
        hold_classes = None
    try:
        from planner_never import gate
    except ImportError:
        gate = None

    def cls(p) -> str:
        try:
            return hold_classes.step_class(p) or "?"
        except Exception:  # noqa: BLE001
            return "?"

    rows, crashes = {}, []
    for label, path in json.loads(Path(listing).read_text(encoding="utf-8")):
        random.seed(0)
        m = Memory()
        state_rows = rows[label] = []
        days = 0
        for c in range(cycles):
            add_days, add_s = STEPS[c % len(STEPS)] if c else (0, 0)
            days += add_days
            clock[0] += add_s
            s = later(read_state(path), days)

            def step(name, fn, default):
                try:
                    return fn()
                except Exception as e:  # noqa: BLE001  (a crash is a result here)
                    crashes.append([label, c + 1, f"{name} (whole)", type(e).__name__, str(e)[:200]])
                    return default

            before = dict(getattr(m, "guard_fails", None) or {})
            notes = list(step("note_cycle", lambda: planner.note_cycle(s, m), None) or [])
            props, more = step("plan", lambda: planner.plan(s, m), ([], []))
            notes += more
            # taken now: select() and record() may stamp the action
            cyc = [[p.rule, act(p).get("type"), canon(act(p)), p.priority, cls(p), "", str(p.reason)[:160]]
                   for p in props]
            allowed, held = step("select", lambda: planner.select(props, s, m), ([], []))
            held = list(held)
            blocked = {}
            if gate is not None:
                errs: list = []
                allowed, stopped = step("never gate", lambda: gate(allowed, s, m, errs), (allowed, []))
                blocked = {id(i): f"never gate: {n}" for i, n, _ in stopped}
                crashes += [[label, c + 1, "never gate", e.split(":")[1].strip() if ":" in e else "?", e[:200]]
                            for e in errs]
            step("record", lambda: planner.record([(p, answer(act(p), answers)) for p in allowed], s, m), None)
            went = {id(p) for p in allowed}
            left = [p for p in allowed if id(p) not in {id(q) for q in props}]     # select() sent an altered copy
            why = defaultdict(list)
            for h in held:
                rule, _, words = str(h).partition(": ")
                why[rule].append(words)
            for p, row in zip(props, cyc):
                if id(p) in went:
                    continue
                twin = next((q for q in left if q.rule == p.rule and act(q).get("type") == row[1]), None)
                if twin is not None:
                    left.remove(twin)
                    continue
                w = why.get(p.rule) or ["held"]
                row[5] = (blocked.get(id(p)) or (w.pop(0) if len(w) > 1 else w[0]) or "held")[:160]
            state_rows.append(cyc)
            for n in notes:
                hit = FAILED.match(n) if isinstance(n, str) else None
                if hit and (re.match(r"(hazard )?(rule|bookkeeping) ", n)
                            or hit[2].endswith(("Error", "Exception", "Iteration"))):
                    crashes.append([label, c + 1, hit[1], hit[2], n[:240]])
            for name, v in (getattr(m, "guard_fails", None) or {}).items():
                if v != before.get(name):
                    crashes.append([label, c + 1, f"cycle step {name}", str(v.get("why") or "?").split(":")[0],
                                    str(v.get("why"))[:240]])
    Path(out).write_text(json.dumps({"rows": rows, "crashes": crashes}, ensure_ascii=False), encoding="utf-8")
    return 0


# ---- the parent: the states, the two runs, the difference ------------------------------------

def find_states(patterns: list[str]) -> list[tuple[str, str]]:
    """[(short label, path)], sorted: the label drops the path parts all of them share."""
    files: set[Path] = set()
    for pat in patterns:
        p = Path(pat)
        hits = [q for q in p.rglob("*")] if p.is_dir() else [Path(x) for x in glob.glob(pat, recursive=True)]
        files |= {q.resolve() for q in hits if q.is_file() and q.name.endswith((".json", ".json.gz"))}
    paths = sorted(files)
    parts = [p.parts for p in paths]
    if len({len(x) for x in parts}) == 1 and len(paths) > 1:
        keep = [i for i in range(len(parts[0])) if len({x[i] for x in parts}) > 1]
        return [("/".join(x[i] for i in keep).split(".json")[0], str(p)) for x, p in zip(parts, paths)]
    root = os.path.commonpath([p.parent for p in paths]) if paths else ""
    return [(str(p.relative_to(root)).split(".json")[0].replace(os.sep, "/"), str(p)) for p in paths]


def run_trees(trees: list, states: list, cycles: int = 6, answers: str = "mixed") -> list[dict]:
    """The worker's answer for each tree (in parallel); RuntimeError when one can't run."""
    tmp = Path(tempfile.mkdtemp(prefix="dfai-replay-"))
    try:
        (tmp / "states.json").write_text(json.dumps(states), encoding="utf-8")
        procs = []
        for i, tree in enumerate(trees):
            if not (Path(tree) / "brain" / "planner.py").is_file():
                raise RuntimeError(f"{tree}: no brain/planner.py there")
            work = tmp / f"run{i}"
            (work / "logs").mkdir(parents=True)
            env = {k: v for k, v in os.environ.items() if not k.startswith("DFAI_") and k not in ("APPDATA", "PYTHONPATH")}
            env.update(PYTHONHASHSEED="0", DFAI_LOG_DIR=str(work / "logs"), PYTHONUTF8="1", DFAI_STRATEGIST_SHADOW="0")
            log = open(work / "out.txt", "w+", encoding="utf-8", errors="replace")
            procs.append((tree, work, log, subprocess.Popen(
                [sys.executable, str(Path(__file__).resolve()), "--worker", str(Path(tree).resolve()),
                 str(tmp / "states.json"), str(cycles), answers, str(work / "out.json")],
                cwd=work, env=env, stdout=log, stderr=subprocess.STDOUT)))
        results, bad = [], []
        for tree, work, log, proc in procs:
            code = proc.wait()
            log.seek(0)
            text = log.read()
            log.close()
            if code or not (work / "out.json").is_file():
                bad.append(f"{tree}: the replay did not finish (exit {code})\n{text[-2500:]}")
            else:
                results.append(json.loads((work / "out.json").read_text(encoding="utf-8")))
        if bad:
            raise RuntimeError("\n".join(bad))
        return results
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def why_kind(why: str) -> str:
    """A held reason without its numbers (a count that ticks is no difference)."""
    return re.sub(r"\d+", "#", why)[:70]


def pair(old: list, new: list):
    """The proposals of one rule and action type in one cycle, matched: the
    same action first, then (as "changed") in order."""
    new = list(new)
    same, rest = [], []
    for o in old:
        n = next((x for x in new if x[2] == o[2]), None)
        if n is None:
            rest.append(o)
        else:
            new.remove(n)
            same.append((o, n))
    k = min(len(rest), len(new))
    return same, list(zip(rest[:k], new[:k])), rest[k:], new[k:]


def compare(base: dict, new: dict) -> dict:
    rules: dict = {}
    loud: dict = {}

    def note(rule, what, label, c, text):
        r = rules.setdefault(rule, {k: 0 for k in ("added", "gone", "changed", "moved", "held")}
                             | {"class": "", "states": [], "examples": {}})
        r[what] += 1
        if label not in r["states"]:
            r["states"].append(label)
        r["examples"].setdefault(what, f"{label} cycle {c}: {text}")

    for label, cycles in base["rows"].items():
        other = new["rows"][label]
        kinds = (defaultdict(Counter), defaultdict(Counter))     # (rule, type) -> {proposed, went} over the cycles
        first, fewer = {}, {}
        for c, (a, b) in enumerate(zip(cycles, other), 1):
            groups: dict = {}
            for i, rows in enumerate((a, b)):
                for row in rows:
                    key = (row[0], row[1])
                    groups.setdefault(key, ([], []))[i].append(row)
                    kinds[i][key].update(proposed=1, went=0 if row[5] else 1)
                    if i == 0 and row[4] in LOUD:
                        # the row that went, if one did: its action is what is lost
                        if key not in first or (first[key][1][5] and not row[5]):
                            first[key] = (c, row)
            for (rule, _), (x, y) in groups.items():
                same, changed, gone, added = pair(x, y)
                if c == 1 and gone and gone[0][4] in LOUD:
                    fewer[(rule, gone[0][1])] = gone[0]
                for r in gone:
                    note(rule, "gone", label, c, f"{r[2][:150]} ({r[6][:80]})")
                for r in added:
                    note(rule, "added", label, c, f"{r[2][:150]} ({r[6][:80]})")
                for o, n in changed:
                    note(rule, "changed", label, c, f"{o[2][:150]} -> {n[2][:150]}")
                for o, n in same:
                    if o[4] != n[4]:
                        note(rule, "changed", label, c, f"{o[1]}: class {o[4]} -> {n[4]}")
                for o, n in same + changed:
                    if o[3] != n[3]:
                        note(rule, "moved", label, c, f"{o[1]}: priority {o[3]} -> {n[3]}")
                    if why_kind(o[5]) != why_kind(n[5]):
                        note(rule, "held", label, c, f"{o[1]}: {o[5] or 'went'} -> {n[5] or 'went'}")
        same_act, now_held = {}, {}
        for r in (r for cyc in other for r in cyc):
            same_act.setdefault(r[2], r[0])
            now_held.setdefault((r[0], r[1]), []).append(r[5])
        for key, (c, row) in first.items():
            got = kinds[1].get(key, Counter())
            what = ("gone" if not got["proposed"] else
                    "waits" if kinds[0][key]["went"] and not got["went"] else
                    "fewer" if key in fewer else None)
            if what:
                if what == "waits":
                    whys = now_held[key]
                    row = row[:6] + [f"now held: {whys[0]}"]
                    if row[4] != "defence" and all(QUEUE.search(w) for w in whys):
                        what = "squeezed"
                if what == "fewer":
                    c, row = 1, fewer[key]
                if what in ("gone", "fewer") and same_act.get(row[2], row[0]) != row[0]:
                    row = row[:6] + [f"{row[6]}; the same action now comes from rule {same_act[row[2]]}"]
                e = loud.setdefault((what, key[0], key[1]), {"what": what, "rule": key[0], "action": key[1],
                                                            "class": row[4], "states": [],
                                                            "example": f"{label} cycle {c}: {row[2][:200]} ({row[6]})"})
                e["states"].append(label)
    for res in (base, new):
        for cycles in res["rows"].values():
            for row in (r for cyc in cycles for r in cyc if r[0] in rules):
                rules[row[0]]["class"] = rules[row[0]]["class"] or row[4]
    known = {(x[2], x[3]) for x in base["crashes"]}
    crashes: dict = {}
    for label, c, who, err, text in new["crashes"]:
        e = crashes.setdefault((who, err), {"who": who, "error": err, "new": (who, err) not in known, "n": 0,
                                            "example": f"{label} cycle {c}: {text}"})
        e["n"] += 1
    return {"rules": rules, "loud": sorted(loud.values(), key=lambda e: (e["what"], -len(e["states"]), e["rule"])),
            "crashes": sorted(crashes.values(), key=lambda e: (not e["new"], -e["n"], e["who"])),
            "crashes_gone": sorted(f"{a} ({b})" for a, b in known - set(crashes))}


def tree_rules(tree) -> set:
    """Every rule name the tree can propose: hold_classes' rule sets and
    every literal Proposal("rule", ...) in brain/ (brain/features/ too)."""
    names: set = set()
    for f in sorted((Path(tree) / "brain").rglob("*.py")):
        try:
            code = ast.parse(f.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError):
            continue
        for n in ast.walk(code):
            if (isinstance(n, ast.Call) and getattr(n.func, "id", getattr(n.func, "attr", None)) == "Proposal"
                    and n.args and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str)):
                names.add(n.args[0].value)
            if (f.name == "hold_classes.py" and isinstance(n, ast.Assign) and isinstance(n.value, ast.Set)
                    and re.fullmatch(r"_[A-Z]+_RULES", getattr(n.targets[0], "id", ""))):
                names |= {e.value for e in n.value.elts if isinstance(e, ast.Constant)}
    return names - {"strategist"}


def reach(tree, res: dict) -> dict:
    proposed, went = Counter(), Counter()
    for label, cycles in res["rows"].items():
        rows = [r for cyc in cycles for r in cyc]
        proposed.update({r[0] for r in rows})
        went.update({r[0] for r in rows if not r[5]})
    every = tree_rules(tree) | set(proposed)
    return {"rules": len(every), "proposed": len(proposed), "never": sorted(every - set(proposed)),
            "never_went": sorted(set(proposed) - set(went)), "states": dict(sorted(proposed.items()))}


def wrap(names: list, width: int = 116) -> str:
    out, line = [], " "
    for n in names:
        if len(line) + len(n) + 2 > width:
            out.append(line)
            line = " "
        line += " " + n + ","
    return "\n".join(out + [line.rstrip(",")])


def show(d: dict, expected: set, examples: bool) -> None:
    fresh = [c for c in d["crashes"] if c["new"]]
    for c in d["crashes"]:
        print(f"{'NEW CRASH' if c['new'] else 'crash (in the base too)'}: {c['who']}: {c['error']} x{c['n']}; "
              f"{c['example']}")
    for c in d["crashes_gone"]:
        print(f"crash gone: {c}")
    print(f"Crashes: {len(fresh)} new, {len(d['crashes']) - len(fresh)} old")
    for e in (e for e in d["loud"] if e["what"] == "squeezed"):
        print(f"squeezed (still proposed, never got a slot): {e['rule']} / {e['action']}: {len(e['states'])} state(s); "
              f"{e['example']}")
    loud = [e for e in d["loud"] if e["what"] != "squeezed"]
    if loud:
        print("\n" + "!" * 100)
        print("!! SURVIVAL AND DEFENCE STEPS THAT DISAPPEARED (gone: proposed in none of the state's cycles;")
        print("!! waits: still proposed, but let go in none of them; fewer: some of them gone in cycle 1)")
        for e in loud:
            mark = " [expected]" if e["rule"] in expected else ""
            print(f"!! {e['what'].upper():5} {e['class']:8} {e['rule']} / {e['action']}: {len(e['states'])} state(s)"
                  f"{mark}; {e['example']}")
        print("!" * 100)
    else:
        print("Survival and defence: nothing disappeared")
    if not d["rules"]:
        print("\nNo differences.")
        return
    print(f"\n{'rule':26}{'class':11}{'added':>7}{'gone':>7}{'changed':>9}{'moved':>7}{'held':>7}{'states':>8}")
    for rule, r in sorted(d["rules"].items(), key=lambda kv: (-(kv[1]["added"] + kv[1]["gone"]), kv[0])):
        print(f"{rule:26}{r['class']:11}{r['added']:7}{r['gone']:7}{r['changed']:9}{r['moved']:7}{r['held']:7}"
              f"{len(r['states']):8}")
        if examples:
            for what, text in r["examples"].items():
                print(f"      {what}: {text}")


def main(argv: list[str]) -> int:
    if argv[:1] == ["--worker"]:
        tree, listing, cycles, answers, out = argv[1:]
        return worker(tree, listing, int(cycles), answers, out)
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--base", help="the tree before")
    ap.add_argument("--new", required=True, help="the tree after (alone: with --reach, or only its crashes)")
    ap.add_argument("--states", nargs="+", help="globs, files or folders of reports")
    ap.add_argument("--cycles", type=int, default=6)
    ap.add_argument("--answers", choices=("mixed", "ok", "refused"), default="mixed")
    ap.add_argument("--reach", action="store_true", help="the rules never proposed over all states")
    ap.add_argument("--expect", default="", help="rule,rule: loud disappearances the change means")
    ap.add_argument("--strict", action="store_true", help="any difference fails")
    ap.add_argument("--brief", action="store_true", help="no examples under the rule rows")
    ap.add_argument("--json", help="write the whole result here")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    t0 = time.perf_counter()
    states = find_states(a.states or [str(Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "f106" / "states")])
    if not states or a.cycles < 1:
        print("no states found" if not states else "--cycles must be 1 or more")
        return 2
    try:
        res = run_trees([a.base, a.new] if a.base else [a.new], states, a.cycles, a.answers)
    except RuntimeError as e:
        print(f"REPLAY FAILED: {e}")
        return 2
    n = sum(len(c) for cycles in res[-1]["rows"].values() for c in cycles)
    print(f"{len(states)} states x {a.cycles} cycles, {n} proposals in {a.new}, "
          f"{time.perf_counter() - t0:.1f} s")
    d = compare(res[0], res[-1]) if a.base else compare({"rows": {}, "crashes": []}, res[0])
    expected = {x.strip() for x in a.expect.split(",") if x.strip()}
    out = dict(d)
    if a.base:
        show(d, expected, not a.brief)
    else:
        for c in d["crashes"]:
            print(f"CRASH: {c['who']}: {c['error']} x{c['n']}; {c['example']}")
        print(f"Crashes: {len(d['crashes'])}")
    if a.reach:
        r = out["reach"] = reach(a.new, res[-1])
        print(f"\nReach: {r['proposed']} of {r['rules']} rules proposed at least once.")
        print(f"Never proposed ({len(r['never'])}):\n{wrap(r['never'])}")
        print(f"Proposed but never let go ({len(r['never_went'])}):\n{wrap(r['never_went'])}")
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    bad = any(c["new"] for c in d["crashes"]) or any(
        e["rule"] not in expected and e["what"] != "squeezed" for e in d["loud"])
    return 1 if bad or (a.strict and a.base and d["rules"]) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
