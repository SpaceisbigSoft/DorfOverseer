#!/usr/bin/env python3
"""Which rules were refused, held or repeated the same thing, over any run folders.

    python tools/log_loops.py RUN_FOLDER [RUN_FOLDER ...] [--top 30] [--since-version 0.105.152]
                              [--rule farm_crops] [--csv]

A run folder is searched for unattended.log files (journal.jsonl stands in where there is none).
One row per rule and action type:
  done      answers that weren't refusals          refused   answers that were
  same      done again with the very same action (nothing in it changed: often no effect)
  crowded   asked in a cycle where another rule was held for the action limit: such an action, if
            it did nothing, cost another rule its turn
  held      held lines (the log prints a held line once until it changes, so this is a floor)
  score     refused + same + crowded refusals: the rows are sorted by it
  why       the commonest refusal, numbers left out
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ACT = re.compile(r"^\s*\[[\d:]+\]\s{2,}([a-z_]\w*): (.*?) -> (\{.*)$")
HELD = re.compile(r"^\s*\[[\d:]+\]\s+held: ([a-z_]\w*): (.*)$")
CYCLE = re.compile(r"^\s*\[[\d:]+\] \d+ [A-Z][a-z]+ y\d+: \d+ proposal")
VERSION = re.compile(r"Connected: bridge ([\d.]+)")
STAMP = re.compile(r"^\[\d{4}-\d\d-\d\d [\d:]+\] ?")
LIMIT = "action limit for this cycle"


def number(version: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", version or ""))


def plain(text: str) -> str:
    return re.sub(r"\d+", "#", str(text or "")).strip()


class Row:
    def __init__(self):
        self.done = self.refused = self.same = self.crowded = self.crowded_refused = 0
        self.last = None
        self.why, self.runs = Counter(), set()

    def score(self) -> int:
        return self.refused + self.same + self.crowded_refused


class Table:
    def __init__(self, since: str = ""):
        self.rows, self.held, self.limited = defaultdict(Row), defaultdict(Counter), Counter()
        self.since, self.cycles, self.versions = number(since), 0, Counter()

    def act(self, run: str, rule: str, action: dict, refused: bool, why: str, crowded: bool) -> None:
        kind = str(action.get("type") or "?")
        if kind == "start_project":
            kind += ":" + str(action.get("kind") or "")
        row = self.rows[(rule, kind)]
        row.runs.add(run)
        if crowded:
            row.crowded += 1
        if refused:
            row.refused += 1
            row.crowded_refused += bool(crowded)
            row.why[plain(why)[:110]] += 1
            return
        row.done += 1
        text = (run, json.dumps(action, sort_keys=True))
        row.same += text == row.last
        row.last = text

    def cycle(self, run: str, acts: list, holds: list) -> None:
        crowded = any(LIMIT in why for _, why in holds)
        for rule, why in holds:
            self.held[rule][plain(why)[:80]] += 1
            self.limited[rule] += LIMIT in why
        for one in acts:
            self.act(run, *one, crowded)

    def read_log(self, path: Path) -> None:
        version, acts, holds, run = "", [], [], str(path)

        def close():
            if acts or holds:
                if number(version) >= self.since:
                    self.cycles += 1
                    self.versions[version or "?"] += 1
                    self.cycle(run, acts, holds)
                acts.clear()
                holds.clear()
        with open(path, encoding="utf-8", errors="replace") as lines:
            for line in lines:
                line = STAMP.sub("", line.rstrip("\n"))
                found = VERSION.search(line)
                if found:
                    close()
                    version = found.group(1)
                elif CYCLE.match(line):
                    close()
                elif (found := HELD.match(line)):
                    holds.append(found.groups())
                elif (found := ACT.match(line)):
                    try:
                        action, end = json.JSONDecoder().raw_decode(found.group(3))
                    except ValueError:
                        continue
                    said = found.group(3)[end:].strip()
                    refused = said.startswith("[refused")
                    acts.append((found.group(1), action, refused, said[10:-1] if refused else ""))
        close()

    def read_journal(self, path: Path) -> None:
        with open(path, encoding="utf-8", errors="replace") as lines:
            for line in lines:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(d, dict) or d.get("kind") != "decision" or not isinstance(d.get("action"), dict):
                    continue
                r = d.get("result") if isinstance(d.get("result"), dict) else {}
                self.act(str(path), str(d.get("rule") or "?"), d["action"], r.get("ok") is False,
                         str(r.get("error") or r.get("err") or ""), False)

    def table(self) -> list[dict]:
        out = []
        for (rule, kind), r in self.rows.items():
            why = r.why.most_common(1)
            out.append({"rule": rule, "action": kind, "runs": len(r.runs), "done": r.done, "refused": r.refused,
                        "same": r.same, "crowded": r.crowded, "held": sum(self.held[rule].values()),
                        "score": r.score(), "why": f"{why[0][1]}x {why[0][0]}" if why else ""})
        return sorted(out, key=lambda d: (-d["score"], -d["done"], d["rule"], d["action"]))


def read(folders, since: str = "") -> Table:
    table = Table(since)
    for folder in folders:
        folder = Path(folder)
        logs = [folder] if folder.is_file() else sorted(folder.rglob("unattended.log"))
        for path in logs:
            table.read_log(path)
        if not logs:
            for path in sorted(folder.rglob("journal.jsonl")):
                table.read_journal(path)
    return table


def show(table: Table, top: int, rule: str = "") -> str:
    rows = [r for r in table.table() if not rule or r["rule"] == rule]
    done, refused = sum(r["done"] for r in rows), sum(r["refused"] for r in rows)
    out = [f"{table.cycles} cycles with something in them; {done + refused} actions: {done} done, {refused} refused, "
           f"{sum(r['same'] for r in rows)} the very same as the time before",
           "versions: " + ", ".join(f"{v} ({n})" for v, n in sorted(table.versions.items(), key=lambda x: number(x[0]))),
           "", f"{'rule':<22}{'action':<28}{'runs':>4}{'done':>6}{'refused':>8}{'same':>6}{'crowded':>8}{'held':>6}"
           f"{'score':>6}  why"]
    for r in rows[:top]:
        out.append(f"{r['rule'][:21]:<22}{r['action'][:27]:<28}{r['runs']:>4}{r['done']:>6}{r['refused']:>8}"
                   f"{r['same']:>6}{r['crowded']:>8}{r['held']:>6}{r['score']:>6}  {r['why'][:120]}")
    out += ["", "held for the action limit most often (these waited for the others):"]
    out += [f"  {name:<22}{n:>5}" for name, n in table.limited.most_common(12) if n and rule in ("", name)]
    out += ["", "held for another reason most often:"]
    others = Counter({(name, why): n for name, c in table.held.items() for why, n in c.items()
                      if LIMIT not in why and "cooldown" not in why and rule in ("", name)})
    out += [f"  {name:<22}{n:>5}  {why}" for (name, why), n in others.most_common(12)]
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folders", nargs="+")
    ap.add_argument("--top", type=int, default=30)
    ap.add_argument("--since-version", default="", help="only cycles of this version or newer")
    ap.add_argument("--rule", default="")
    ap.add_argument("--csv", action="store_true")
    a = ap.parse_args(argv)
    table = read(a.folders, a.since_version)
    if not table.rows and not table.held:
        print("no actions found in " + ", ".join(a.folders), file=sys.stderr)
        return 1
    if a.csv:
        rows = table.table()
        w = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]) if rows else ["rule"])
        w.writeheader()
        w.writerows(rows)
    else:
        print(show(table, a.top, a.rule))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
