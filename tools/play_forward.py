"""An old fort made of a real report: played on for years without a game (0.112, 3.11 and 10.1).

    python tools/play_forward.py --state <report.json[.gz]> [--memory memory.json] [--journal journal.jsonl]
                                 [--years 12] [--every 2] [--out rows.json] [--tree <checkout>]

The whole cycle of the overseer runs (overseer.one_cycle, autopilot on, a stand-in for the bridge), one every
--every game days. The fort ages: every unit, order, building, item, zone and project gets a new id (and a unit a
new name) once in LIFE_SEASONS seasons, each in a season of its own, one citizen in fifty dies a year, the
journal's own events come round again with new ids, stocks and wealth swing with the season, actions are taken
three times in four. So whatever is kept by id and never dropped grows a line a new id, as in a fort of that age,
only faster. What it can't show: what the game does with an action, walking, frame rate.

Printed a game year: bytes of each kind of memory, the biggest fields, the files on disk, ms a cycle, what failed.
`grown(rows)` names what still grows in the second half (tests/test_112_old_years.py asks it).
"""

from __future__ import annotations

import argparse
import copy
import gzip
import json
import os
import sys
import tempfile
import time
import zlib
from pathlib import Path

DAY, YEAR = 1200, 336 * 1200
LIFE_SEASONS = 10
ID_KEYS = {"id", "unit_id", "target_id", "item_id", "shop_id", "pile_id", "zone_id", "building_id", "project_id", "squad_id",
           "landmark_id", "location_id", "lever_id", "job_id", "killer_id", "victim_id", "at_id", "first_id"}
UNIT_PARTS = ("dead", "saga_people", "nobles", "health", "infection", "minds", "insane", "werewatch", "threats", "hunt",
              "others_on_map", "needs", "syndromes", "thirst", "citizens_taste", "arrivals", "military", "bodies")
MONTHS = ["Granite", "Slate", "Felsite", "Hematite", "Malachite", "Galena", "Limestone", "Sandstone", "Timber",
          "Moonstone", "Opal", "Obsidian"]


def read(path) -> dict:
    p = Path(path)
    raw = gzip.decompress(p.read_bytes()) if p.suffix == ".gz" else p.read_bytes()
    return json.loads(raw.decode("utf-8"))


def fresh(i: int, season: int) -> int:
    """The id this one has become by now."""
    return i + 100_000 * ((season + zlib.crc32(str(i).encode()) % LIFE_SEASONS) // LIFE_SEASONS)


def age(o, season: int, unit: bool = False):
    if isinstance(o, dict):
        out = {}
        for k, v in o.items():
            if type(v) is int and v >= 0 and k in ID_KEYS:
                out[k] = fresh(v, season)
            elif isinstance(v, list) and k.endswith("ids") and all(type(x) is int for x in v):
                out[k] = [fresh(x, season) for x in v]
            else:
                out[k] = age(v, season, unit)
        i = o.get("id", o.get("unit_id"))
        if unit and type(i) is int and isinstance(o.get("name"), str) and out.get("id", out.get("unit_id")) != i:
            out["name"] = f"{o['name']} {(out.get('id', out.get('unit_id')) - i) // 100_000}"
        return out
    if isinstance(o, list):
        return [age(x, season, unit) for x in o]
    return o


class Fort:
    """The stand-in for the bridge: the report `days` later, the journal's events again."""

    def __init__(self, state: dict, events: list):
        for k in [k for k in state if k.startswith("_") or k in ("unattended", "urgent_pace", "tier")]:
            state.pop(k)
        self.first, self.rows, self.days, self.n = state, events, 0, 0
        self.aged, self.season, self.saved, self.asked = None, None, {}, 0
        self.version = {"recipes": [], "tools": [], "bridge_version": None}
        self.births = 0

    @property
    def start(self) -> int:
        return self.first["date"]["year"] * YEAR + self.first["date"]["tick"]

    def state(self, include_units=True, tier=None) -> dict:
        t = self.start + self.days * DAY
        season = t // (84 * DAY) - self.start // (84 * DAY)
        if season != self.season:
            self.season = season
            self.aged = {k: v if k in ("date", "fort") else age(v, season, k in UNIT_PARTS) for k, v in self.first.items()}
        s = copy.deepcopy(self.aged)
        year, tick = divmod(t, YEAR)
        d = tick // DAY
        s["date"].update(year=year, tick=tick, day=d % 28 + 1, month=MONTHS[d // 28],
                         season=("spring", "summer", "autumn", "winter")[d // 84])
        wave = ((self.days * 7) % 100) / 100                  # a swing of its own length
        st = s.get("stocks")
        if isinstance(st, dict):
            for k, v in st.items():
                if type(v) is int:
                    st[k] = int(v * (0.4 + 1.2 * wave))
        return s

    def events(self) -> list:
        out = []
        if self.rows:
            for _ in range(2):
                e = copy.deepcopy(self.rows[self.n % len(self.rows)])
                self.n += 1
                out.append(dict(age(e, self.season or 0, True), tick=self.start + self.days * DAY))
        return out

    def act(self, a):
        self.asked += 1
        return {"ok": True} if zlib.crc32(json.dumps(a, sort_keys=True, default=str).encode()) % 4 else {"ok": False, "error": "no path"}

    def status(self):
        return {"halted": False, "decisions": {}}

    def report(self, *a, **k):
        return {"ok": True}

    def load_memory(self):
        return {"kinds": {k: dict(v) for k, v in self.saved.items()}}

    def save_memory(self, payload):
        for k, t in payload["kinds"].items():
            self.saved[k] = {"fort": payload["fort"], "text": t}
        return True


def sizes_of(o, prefix="", depth=0) -> dict:
    """{path: bytes}, two levels."""
    out = {}
    if isinstance(o, dict):
        for k, v in o.items():
            n = len(json.dumps(v, default=str))
            out[prefix + str(k)] = n
            if depth < 1 and isinstance(v, dict) and n > 300 and len(v) < 60:
                out.update(sizes_of(v, prefix + str(k) + ".", depth + 1))
    return out


def play(state: dict, memory: dict | None = None, events=(), years: float = 12, every: int = 2, say=None, out=None) -> list[dict]:
    """[one row a game year]. The brain must be on sys.path, DFAI_LOG_DIR set to an empty folder."""
    import memstore
    import overseer
    fort = Fort(copy.deepcopy(state), list(events))
    if memory:
        fort.saved = {k: {"fort": memory["fort"], "text": t} for k, t in memory["kinds"].items()}
    said = []
    overseer.say = said.append
    overseer.THROTTLE_MEMORY_SAVE = False         # (long steps read the memory anew each time: every kind must be in the save)
    rows, spent, cycles, fails = [], 0.0, 0, {}
    end, mark = int(years * 336), 336
    start_wall, real = time.time(), time.time
    while fort.days <= end:
        time.time = lambda: start_wall + fort.days * 100         # 100 s a game day, as a slow fort
        t0 = time.process_time()
        try:
            overseer.one_cycle(fort, autopilot=True, controls={"halted": False, "decisions": {}, "unattended": True})
        finally:
            time.time = real
        spent, cycles = spent + time.process_time() - t0, cycles + 1
        for line in said:
            if " failed" in line and ("Error" in line or "Exception" in line):
                fails[line[:160]] = fails.get(line[:160], 0) + 1
        said.clear()
        fort.days += every
        if fort.days >= mark:
            key = next(iter(fort.saved.values()))["fort"]
            folder = memstore.fort_dir(key)
            kinds = {k: json.loads(v["text"])["data"] for k, v in fort.saved.items()}
            rows.append({"year": mark // 336, "ms": round(1000 * spent / cycles, 1), "asked": fort.asked,
                         "kinds": {k: len(v["text"]) for k, v in fort.saved.items()},
                         "parts": {f"{k}.{n}": b for k, d in kinds.items() for n, b in sizes_of(d).items()},
                         "files": {f.name: f.stat().st_size for f in folder.glob("*") if f.is_file()}, "fails": dict(fails)})
            if out:
                Path(out).write_text(json.dumps(rows), encoding="utf-8")
            if say:
                r = rows[-1]
                say(f"year {r['year']}: {r['ms']} ms a cycle; {r['kinds']}; fails {len(fails)}")
            mark, spent, cycles, fort.asked = mark + 336, 0.0, 0, 0
    return rows


def grown(rows: list[dict], share: float = 0.25, least: int = 1500, what: str = "parts") -> dict:
    """{part: (bytes at half time, at the end)}: still growing, judged by the most seen in each quarter of the second half."""
    half = rows[len(rows) // 2:]
    if len(half) < 2:                     # (0.118c) a play of one or two years: nothing to compare, and it broke off here before it said what failed
        return {}
    k = max(1, len(half) // 2)
    out = {}
    for name in {n for r in half for n in r[what]}:
        a, b = (max(r[what].get(name, 0) for r in part) for part in (half[:k], half[k:]))
        if b - a >= least and b > a * (1 + share):
            out[name] = (a, b)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--state", required=True)
    ap.add_argument("--memory")
    ap.add_argument("--journal")
    ap.add_argument("--years", type=float, default=12)
    ap.add_argument("--every", type=int, default=2)
    ap.add_argument("--tree", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--out")
    a = ap.parse_args()
    os.environ["DFAI_LOG_DIR"] = logs = tempfile.mkdtemp(prefix="dfai-old-")
    os.environ.setdefault("DFAI_STRATEGIST_SHADOW", "0")
    sys.path[:0] = [str(Path(a.tree) / "brain")]
    events = []
    if a.journal:
        for line in Path(a.journal).read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("kind") == "event" and isinstance(r.get("event"), dict):
                events.append(r["event"])
    rows = play(read(a.state), read(a.memory) if a.memory else None, events, a.years, a.every, lambda x: print(x, flush=True), a.out)
    print(f"logs: {logs}")
    for what in ("parts", "files"):
        for n, (x, y) in sorted(grown(rows, what=what).items(), key=lambda kv: kv[1][0] - kv[1][1]):
            print(f"still growing: {n}: {x} -> {y}")
    for line, n in sorted((rows[-1]["fails"] if rows else {}).items(), key=lambda kv: -kv[1])[:20]:
        print(f"x{n} {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
