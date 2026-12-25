#!/usr/bin/env python3
"""From ore to a dressed soldier, out of a fort's journals: where does each piece wait?

    python tools/dress_ledger.py RUN_FOLDER [RUN_FOLDER ...] [--json]

A run folder holds journal*.jsonl (and, for the reasons, unattended*.log). No report is replayed: the counts are those
the rules wrote down ("N soldiers, G of M places given X (H held now, S spare)", and `army_gear` once a month).
One row a kind of piece, in soldier-days bare, split by the step the place stood at that day:
  metal/turn   nothing on order for it: no bars, or another kind's turn at them ("no bars": the days the log says so)
  forge        on order and not made (an order counts until the pieces it asked for have come, or it is cancelled)
  spare        a free piece lies in the fort (too far, the wrong size, or not handed out)
  given        handed out, and not worn yet
days/piece = soldier-days bare by the pieces that came; median, slowest tenth: days a place waited (FIFO, dress_book).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "brain"))
from dress_book import GOAL, KINDS, step  # noqa: E402

YEAR, DAY, ORDER_LIFE = 336, 1200, 84
WORDS = {"weapons": "weapons", "body armour": "body", "helms": "helms", "shields": "shields", "metal boots": "boots",
         "gauntlets": "gloves", "greaves": "pants"}
RECIPES = {"metal_battle_axe": "weapons", "metal_short_sword": "weapons", "metal_mace": "weapons", "metal_spear": "weapons",
           "metal_war_hammer": "weapons", "metal_mail_shirt": "body", "metal_breastplate": "body", "metal_helm": "helms",
           "metal_shield": "shields", "metal_high_boots": "boots", "metal_gauntlets": "gloves", "metal_greaves": "pants"}
SAID = re.compile(r"(\d+) soldiers, (\d+) of (\d+) places given ([a-z ]+?) \((\d+) held now, (\d+) spare\)")
DATED = re.compile(r"\] (\d+) ([A-Z][a-z]+) y(\d+): \d+ proposal")
WAITS = re.compile(r"note: soldiers lack ([a-z ]+): waiting for (\d+) bars")
MONTHS = ("Granite Slate Felsite Hematite Malachite Galena Limestone Sandstone Timber Moonstone Opal Obsidian").split()


def rows_of(folder: Path) -> list:
    out = []
    for p in sorted(folder.glob("journal*.jsonl")):
        for line in p.open(encoding="utf-8", errors="replace"):
            try:
                d = json.loads(line)
            except ValueError:
                continue
            at = d.get("date") if isinstance(d, dict) else None
            if isinstance(at, dict) and isinstance(at.get("tick"), int) and isinstance(at.get("year"), int):
                d["day"] = at["year"] * YEAR + at["tick"] / DAY
                out.append(d)
    out.sort(key=lambda d: str(d.get("time") or ""))
    good = []                                    # a save loaded again: the later play of those days stands
    for d in out:
        while good and good[-1]["day"] > d["day"] + 1:
            good.pop()
        good.append(d)
    return good


def bar_waits(folder: Path) -> dict:
    """{kind: the days a log says "waiting for N bars"} (the logs reach back only so far)."""
    out, day, first = {}, None, None
    for p in (folder / "unattended.old.log", folder / "unattended.log"):
        if not p.exists():
            continue
        for line in p.open(encoding="utf-8", errors="replace"):
            m = DATED.search(line)
            if m and m[2] in MONTHS:
                day = int(m[3]) * YEAR + MONTHS.index(m[2]) * 28 + int(m[1]) - 1
                first = day if first is None else first
            m = WAITS.search(line)
            if m and day is not None and m[1] in WORDS:
                out.setdefault(WORDS[m[1]], set()).add(day)
    return {"since": first, "days": out}


class Kind:
    def __init__(self):
        self.places = self.given = self.held = self.spare = self.had = 0
        self.orders, self.queue, self.done, self.waits = [], [], [], []
        self.days = dict.fromkeys(("turn", "forge", "spare", "given"), 0.0)
        self.asked = self.lost = self.came = 0
        self.lives = []

    def bare(self):
        return max(0, self.places - self.held)

    def pass_time(self, days, now):
        self.orders = [o for o in self.orders if now - o[0] <= ORDER_LIFE and o[1] > 0]
        left = max(0, self.places - max(self.given, self.held))
        self.days["given"] += (self.bare() - left) * days
        n = min(left, self.spare)
        self.days["spare"] += n * days
        left -= n
        n = min(left, sum(o[1] for o in self.orders))
        self.days["forge"] += n * days
        self.days["turn"] += (left - n) * days

    def seen(self, now, places, given, held, spare=None):
        self.places, self.given, self.held = places, min(given, places), held
        if spare is not None:
            self.spare = spare
        have = given + self.spare
        new = max(0, have - self.had)
        self.had = have
        self.came += new
        while new > 0 and self.orders:
            o = self.orders[0]
            n = min(new, o[1])
            o[1], new = o[1] - n, new - n
            self.lives += [now - o[0]] * n
            if o[1] <= 0:
                self.orders.pop(0)
        done = []
        step(self.queue, done, self.bare(), now)
        self.waits += done


def pick(rows, share):
    rows = sorted(rows)
    return rows[min(len(rows) - 1, int(share * len(rows)))] if rows else None


def ledger(folder: Path) -> dict:
    kinds, all_, day, ids = {k: Kind() for k in KINDS}, Kind(), None, {}
    rows = rows_of(folder)
    for d in rows:
        now = d["day"]
        if day is not None and now > day:
            for k in [*kinds.values(), all_]:
                k.pass_time(now - day, now)
        day = now
        if d.get("kind") == "army_gear" and isinstance(d.get("held"), dict):
            n = int(d.get("soldiers") or 0)
            for k, x in kinds.items():
                h, g = d["held"].get(k), (d.get("given") or {}).get(k)
                if isinstance(h, int):
                    x.seen(now, n, max(h, g or 0), h)
            low = min(kinds.values(), key=lambda x: x.held)
            all_.seen(now, n, low.given, low.held)
        if d.get("kind") != "decision":
            continue
        a, r = d.get("action") or {}, d.get("result") or {}
        m = SAID.search(str(d.get("reason") or ""))
        if m and m[4] in WORDS:
            x = kinds[WORDS[m[4]]]
            x.seen(now, int(m[3]) if WORDS[m[4]] != "weapons" else x.places, int(m[2]) if WORDS[m[4]] != "weapons" else x.given,
                   int(m[5]) if WORDS[m[4]] != "weapons" else x.held, int(m[6]))
        kind = RECIPES.get(a.get("recipe"))
        if a.get("type") == "work_order" and kind and r.get("ok"):
            n = int(r.get("amount") or a.get("amount") or 0)
            o = [now, n]
            kinds[kind].orders.append(o)
            kinds[kind].asked += n
            ids[r.get("order_id")] = (kind, o)
        if a.get("type") == "cancel_work_order" and a.get("order_id") in ids and r.get("ok"):
            kind, o = ids[a["order_id"]]
            kinds[kind].lost += o[1]
            o[1] = 0
    said = bar_waits(folder)
    out = {"fort": folder.name, "years": round((rows[-1]["day"] - rows[0]["day"]) / YEAR, 1) if rows else 0, "kinds": {}}
    for k, x in [*kinds.items(), ("whole", all_)]:
        area = sum(x.days.values())
        waited = x.waits + [day - t for t in x.queue]
        out["kinds"][k] = {
            "bare_days": round(area), **{s: round(v) for s, v in x.days.items()}, "asked": x.asked, "lost": x.lost,
            "days_each": round(area / len(x.waits), 1) if x.waits else None, "came": len(x.waits), "still": len(x.queue),
            "median": pick(waited, .5), "slow": pick(waited, .9), "in_time": round(sum(w <= GOAL for w in waited) / len(waited), 2) if waited else None,
            "forge_median": pick(x.lives, .5), "forge_slow": pick(x.lives, .9), "said_no_bars": len(said["days"].get(k, ()))}
    return out


def table(led: dict) -> str:
    def n(v):
        return "-" if v is None else f"{v:.0f}"
    lines = [f"{led['fort']} ({led['years']} years): soldier-days bare by the step the place stood at",
             f"{'piece':9}{'bare':>7}{'turn':>7}{'forge':>7}{'spare':>7}{'given':>7}{'asked':>7}{'lost':>6}{'came':>6}{'still':>6}"
             f"{'median':>8}{'slow':>6}{'<=56':>6}{'order: median':>15}{'slow':>6}{'no bars':>9}"]
    for k, r in led["kinds"].items():
        lines.append(f"{k:9}{r['bare_days']:>7}{r['turn']:>7}{r['forge']:>7}{r['spare']:>7}{r['given']:>7}{r['asked']:>7}{r['lost']:>6}"
                     f"{r['came']:>6}{r['still']:>6}{n(r['median']):>8}{n(r['slow']):>6}"
                     f"{'-' if r['in_time'] is None else format(r['in_time'], '.0%'):>6}{n(r['forge_median']):>15}{n(r['forge_slow']):>6}{r['said_no_bars']:>9}")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folders", nargs="+", type=Path)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    got = [ledger(f) for f in a.folders]
    print(json.dumps(got, indent=1) if a.json else "\n\n".join(table(g) for g in got))
    return 0


if __name__ == "__main__":
    sys.exit(main())
