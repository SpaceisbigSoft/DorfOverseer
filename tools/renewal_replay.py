"""(0.109 renewal) How often an old fort would renew something: brain/planner_renewal.py walked, day by
day, through the season reports of real forts, and on for `--years` more with the last year's four
reports over and over (nothing repeats, nothing comes back: the point of it).

    python tools/renewal_replay.py <folder with DF-AI*/.../states/*.json> [--years 15] [--assume]

The old reports have no `renewal` section, so its candidates are read from what they do have:
  fields    MEASURED: plots listed `dead` with no crop in every report for a year (farms.plot_list)
  workshop  MEASURED once a season: the oldest of three or more craft shops or stills with no job in two
            reports running, and another of them with none (pile_links, benches: those that have a pile)
  furniture, hall  NOT in the reports (no material, no size of a hall): left out, or with --assume taken
            as there in every dining hall from the third year on: the most the pace would let through
The work is taken to last 28 days. What dwarves would do in the game is not shown.
"""

from __future__ import annotations

import argparse
import copy
import glob
import json
import os
import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "brain"))
import features  # noqa: E402
import planner_renewal as rn  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402

DAY, YEAR, WORK = 1200, 336, 28
SEASONS = {"spring": 0, "summer": 1, "autumn": 2, "winter": 3}


def order(path: str) -> tuple:
    y, season = os.path.basename(path)[:-5].split("-")
    return int(y), SEASONS[season]


def day_of(s: dict) -> int:
    return s["date"]["year"] * YEAR + s["date"]["tick"] // DAY


class Fort:
    """The game's side of the pace: what is there, what was tried, one at a time."""

    def __init__(self, assume: bool):
        self.assume, self.bare, self.idle = assume, {}, {}
        self.tried, self.past, self.now, self.n, self.gone = set(), [], None, 0, set()

    def look(self, s: dict, day: int) -> dict:
        can = {}
        plots = [p for p in (s.get("farms") or {}).get("plot_list") or [] if p.get("id") not in self.gone]
        dead = {p["id"]: p for p in plots if p.get("dead") and not any(p.get("crops") or [])}
        self.bare = {i: self.bare.get(i, day) for i in dead}
        ripe = {i for i, d in self.bare.items() if day - d >= YEAR and f"fields:{i}" not in self.tried}
        live = [p for p in plots if not p.get("dead")]
        if (ripe and sum(p["tiles"] for p in live) >= sum(dead[i]["tiles"] for i in ripe)
                and (all(dead[i]["underground"] for i in ripe) or any(not p["underground"] for p in live))):
            can["fields"] = {"key": f"fields:{min(ripe)}", "n": len(ripe), "what": f"{len(ripe)} bare fields", "ids": ripe}
        jobs = {}
        for r in (s.get("pile_links") or {}).get("feeders") or []:
            jobs.setdefault(r.get("kind"), {})[r.get("shop_id")] = r.get("jobs") or 0
        for kind, k in ((s.get("benches") or {}).get("kinds") or {}).items():
            for r in k.get("shops") or []:
                jobs.setdefault(kind, {})[r["id"]] = r.get("jobs") or 0
        for kind, what in (("Craftsdwarfs", "the first craft shop"), ("Still", "the first brewery")):
            shops = jobs.get(kind) or {}
            if len(shops) >= 3 and f"workshop:{kind}" not in self.tried:
                first = min(shops)
                if shops[first]:
                    self.idle.pop(first, None)
                    continue
                since = self.idle.setdefault(first, day)
                if day - since >= 28 and any(not n for i, n in shops.items() if i != first):
                    can.setdefault("workshop", {"key": f"workshop:{kind}", "n": len(shops), "what": what})
        if self.assume:
            for i in range((s["buildings"].get("dining") or {}).get("halls") or 0):
                if f"furniture:{i}" not in self.tried:
                    can.setdefault("furniture", {"key": f"furniture:{i}", "n": 6, "what": "6 old tables and chairs"})
            if s["dwarves"]["total"] >= 40 and "hall:0" not in self.tried:
                can["hall"] = {"key": "hall:0", "n": 30, "what": "the great dining hall"}
        return can

    def begin(self, kind: str, can: dict, day: int) -> dict:
        w = can[kind]
        assert self.now is None and w["key"] not in self.tried
        self.tried |= {f"fields:{i}" for i in w["ids"]} if kind == "fields" else {w["key"]}
        self.now = dict(w, kind=kind, since=day)
        return {"ok": True, "what": w["what"], "n": w["n"]}

    def step(self, day: int) -> None:
        w = self.now
        if w and day - w["since"] >= WORK:
            self.n += 1
            self.gone |= w.get("ids") or set()
            self.past.append({"n": self.n, "kind": w["kind"], "key": w["key"], "what": w["what"], "ok": True,
                              "became": "", "at": day * DAY, "begun": w["since"] // YEAR})
            self.now = None


def walk(states: list, more: int = 0, assume: bool = False, cfg: dict | None = None) -> dict:
    features.load()
    cfg = {**PLANNER_CONFIG, **(cfg or {})}
    fort, mem = Fort(assume), Memory()
    mem.ext = {"renewal": {}}
    first, holds, began = states[0]["date"]["year"], Counter(), []
    mem.chronicle = {"entries": [{"y": first, "d": "", "k": "founded", "t": "founded"}], "years": {}}
    walkers = [(day_of(s), s) for s in states]
    tail = walkers[-4:]
    for y in range(1, more + 1):
        walkers += [(d + y * YEAR, s) for d, s in tail]
    for i, (start, s) in enumerate(walkers):
        s = {**copy.copy(s), "date": dict(s["date"])}
        end = walkers[i + 1][0] if i + 1 < len(walkers) else start + 1
        for day in range(start, end):
            fort.step(day)
            s["date"]["year"], s["date"]["tick"] = day // YEAR, day % YEAR * DAY
            can = fort.look(s, day)
            s["renewal"] = {"n": fort.n, "past": fort.past, "can": {} if fort.now else can,
                            **({"now": {"what": fort.now["what"], "days": day - fort.now["since"]}} if fort.now else {})}
            rn.note(s, mem, cfg)
            ctx, out = SimpleNamespace(memory=mem, cfg=cfg, traits={}, citizens=0, rules={}, now=day * DAY), []
            rn.rule(s, ctx, out, [])
            if out:
                began.append((day, out[0].action["kind"], can[out[0].action["kind"]]["key"]))
                rn.record(out[0].action, fort.begin(out[0].action["kind"], can, day), mem, day * DAY)
            elif not fort.now and rn.pick(s["renewal"], rn.due(s["renewal"], s, mem, cfg)):
                holds[rn.hold(s, mem, cfg)] += 1
    return {"began": began, "holds": holds, "mem": mem, "fort": fort, "first": first}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("folder")
    ap.add_argument("--years", type=int, default=0)
    ap.add_argument("--assume", action="store_true")
    a = ap.parse_args()
    forts: dict = {}
    for f in glob.glob(f"{a.folder}/**/states/*.json", recursive=True):
        forts.setdefault(str(Path(f).parent), []).append(f)
    for folder, files in sorted(forts.items()):
        r = walk([json.loads(Path(f).read_text(encoding="utf-8")) for f in sorted(files, key=order)], a.years, a.assume)
        keys = [k for _, _, k in r["began"]]
        assert len(keys) == len(set(keys)), keys
        print(os.path.relpath(folder, a.folder).split("/")[0], "began",
              ", ".join(f"{k} y{d // YEAR - r['first'] + 1} d{d % YEAR + 1}" for d, k, _ in r["began"]) or "nothing",
              "| days it waited:", dict(r["holds"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
