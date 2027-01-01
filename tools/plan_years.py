"""(0.120, package 0) A fort drawn on for five years to a hundred dwarves, without a game: the planner and the bridge's own Lua on one land.

    python tools/plan_years.py <land> [<land> ...] [--type NAME ...] [--slider Name=60 ...] [--seed 1 2 ...] [--years 5] [--jobs 2] [--out folder]

<land>: a made-up embark of tests/embark_world.py, or a real save's (tools/pack_ground.py: x.embark.json.gz).
tools/ground_years.py asks whether a young fort lives; this asks what it LOOKS like when it is grown, so
  * migrants come every season until PEOPLE stand there (DF's cap by the Growth slider is not modelled)
  * food, drink, wood and stone never run out from the second spring on (STORES): no layout is held up by the stock model's hunger
  * (0.120, mends) ore comes in and is smelted (Fort._ore): without it no bar was ever made and the vein rule dug all five years
  * sliders, rules and the site's seed are given, and every land is played with each of them
Written per fort: <out>/<land>-<type or mix>-<seed>.json = what ground_years tells, and "drawing" (tools/paint_plans.py paints it).
What it can't show: walking, digging time, enemies, whether a room is ever used.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for _p in (ROOT / "tests", ROOT / "tools"):
    if str(_p) not in sys.path:
        sys.path.append(str(_p))
import first_years as FY  # noqa: E402
import ground_years as GY  # noqa: E402
import preset_replay as PR  # noqa: E402

YEAR = FY.YEAR
PEOPLE = ((15, 7), (110, 11), (195, 16), (360, 24), (450, 32), (540, 40), (700, 50), (870, 60), (1050, 70), (1220, 80), (1400, 90), (1560, 100))
STORES = {"drink": 10, "prepared_meals": 6, "plants": 3, "meat": 2, "wood": 1, "boulders": 1}      # (a head)
FAR = 60                       # tiles round the stair in the usual drawing box
_n = FY._n


KINDS = {"b": "Bed", "c": "Chair", "t": "Table", "s": "Statue", "d": "Door", "H": "Hatch", "n": "Coffin", "h": "Box", "f": "Cabinet", "S": "Slab", "l": "Well",
         "D": "TradeDepot", "p": "FarmPlot", "x": "Floodgate"}


def cell_marks(cells, x: int, y: int, z: int, pile: bool = False) -> list:
    """A level's furniture as drawn by the builder (cells "key" or "key(WxH)", from its anchor)."""
    out = []
    for c in cells or []:
        m = re.match(r"([A-Za-z~]+)[^(]*(?:\((\d+)x(\d+)\))?", str(c.get("text")))
        if not m or type(c.get("x")) is not int or type(c.get("y")) is not int:
            continue
        key, w, h = m[1], int(m[2] or 1), int(m[3] or 1)
        kind = "Stockpile" if pile else KINDS.get(key) or ("Workshop" if key[0] == "w" else "Furnace" if key[0] == "e" else "Trap" if key[0] == "T" else None)
        if not kind:
            continue
        x0, y0 = x + c["x"], y + c["y"]
        if kind in ("Workshop", "Furnace") and not m[2]:
            w = h = 3
            x0, y0 = x0 - 1, y0 - 1
        out.append({"kind": kind, "x1": x0, "y1": y0, "x2": x0 + w - 1, "y2": y0 + h - 1, "z": z})
    return out


class Fort(GY.Fort):
    def __init__(self, *a, **k):
        self.drawn, self.furniture = set(), []
        self.dining_plans = {}
        self.ore, self.bars = 0.0, 0.0
        super().__init__(*a, **k)

    def _finish(self) -> None:
        """The bench closes a level as soon as it is dug: what was to stand in it is read off its drawing first."""
        from embark_world import plain
        for q in self.E.mod("ai-builder").load_projects().list.values():
            if q.id in self.drawn or not q.cells or not q.anchor:
                continue
            self.drawn.add(q.id)
            if q.kind == "dining" and (self.w.get("seats") or {}).get("mode") is True:
                self.dining_plans[q.id] = (q.z, q.anchor.x, q.anchor.y, plain(q.cells.build), plain(q.cells.zone))
            for name in ("place", "build"):
                marks = cell_marks(plain(q.cells[name] or {}) or [], q.anchor.x, q.anchor.y, q.z, name == "place")
                if q.kind == "jail":
                    for mark in marks:
                        if mark["kind"] == "Bed":
                            mark["use"] = "jail"
                self.furniture.extend(marks)
        super()._finish()

    def did(self, a: dict, r: dict) -> None:
        super().did(a, r)
        project_id = r.pop("_embark_project", None)
        if project_id is not None:
            self.w["projects"]["open"][-1]["_embark_project"] = project_id

    def _stands(self, q: dict) -> None:
        super()._stands(q)
        plan = self.dining_plans.pop(q.get("_embark_project"), None)
        if plan is None:
            return
        # The stock model counts the hall at this point. Put the same hall on the map for the Lua seat audit.
        z, x, y, build, zone = plan
        builder = self.E.mod("ai-builder")
        for mode, cells in (("build", build), ("zone", zone)):
            if cells:
                self.E.call(builder.quickfort_apply, mode, cells, z, x, y)
        self.E.work()
        audit = self.E.call(self.E.mod("ai-bridge").SECTIONS.seats, {"tier": "daily"})
        self.w["seats"] = audit[0] if isinstance(audit, tuple) else audit

    @contextmanager
    def at_the_stair(self):
        """(0.120) The bridge looks for the main stair where the dwarves live (find_stairs: 10 tiles round them). The bench's few stand
        in one far corner of a level: for the stairs' report and works they are set down at the stair, and back again. Without it no
        fort ever cut the side steps of a stair planned three wide (the night of 29 Dec drew 72 forts so)."""
        E = self.E
        f = E.mod("ai-util").site_get("ai-overseer/founded", E.lua.table_from({}))
        us = list(E.W.units.values())[3:7]
        was = [u.pos for u in us]
        if f and f.x:
            near = sorted((abs(t.x - f.x) + abs(t.y - f.y), -t.z, t.y, t.x) for t in E.W.idx.values()
                          if t.x is not None and abs(t.x - f.x) <= 8 and abs(t.y - f.y) <= 8 and t.shape == "FLOOR" and t.sub is not False
                          and not t.fg and (t.bocc or 0) == 0 and E.W.group(t.x, t.y, t.z) == E.W.home())
            for u, (_, nz, y, x) in zip(us, near):
                u.pos = E.lua.table_from({"x": x, "y": y, "z": -nz})
        try:
            yield
        finally:
            for u, p in zip(us, was):
                u.pos = p

    def sections(self, names=None) -> None:
        if names is not None:
            with self.at_the_stair():
                super().sections(names)
            return
        import bench_goods
        bench_goods.join(self)                               # (what stands and lies on this side of a bridge: the bench's map has no items)
        with self.at_the_stair():
            super().sections(name for name in GY.SECTIONS if name != "inner_depot")
        # The depot's safety check must see the same people as the action does.
        super().sections(("inner_depot",))

    def laid_out(self) -> None:
        """(0.120 p3) What the overseer does round the planner each day and first_years leaves out: the fort's seed, the survey, the
        master plan. Without them no level had a floor hint: every fort was laid out by the builder's own default."""
        m = self.memory
        if m is None:
            return
        import atlas
        import masterplan
        from culture import new_history, profile_from
        if not m.culture:
            m.culture = new_history()
        m.culture.setdefault("seed", f"{Path(self.name).name.split('.')[0]}#{GY.SEED}")
        self.w["floors"] = self.E.call(self.E.mod("ai-bridge").SECTIONS.floors)
        atlas.survey({k: v for k, v in self.w.items() if k != "entrances"}, m)       # (the report's entrances are another fort's)
        if not masterplan.has_plan(m):
            site, sv = self.E.call(self.E.mod("ai-builder").survey), m.atlas.setdefault("survey", {})
            if isinstance(site, dict) and site.get("ok"):
                sv["site"] = {**site, "tick": sv.get("tick")}
                traits = (self.w.get("settings") or {}).get("traits") or {}
                masterplan.ensure(self.w, m, sv["site"], traits, profile_from(traits, m.culture))
        elif self.day - getattr(self, "surveyed", 0) >= 84:      # (the game surveys again each season; counted once on day 15, a fort had "0 stairwells" for ever)
            self.surveyed = self.day
            with self.at_the_stair():
                site = self.E.call(self.E.mod("ai-builder").survey)
            old = (m.atlas.get("survey") or {}).get("site")
            if isinstance(site, dict) and isinstance(old, dict) and isinstance(site.get("stairwells"), int):
                old["stairwells"] = site["stairwells"]

    def answer(self, a: dict, p) -> dict | None:
        """A level as the overseer sends it: with its floor hint, and its answer noted in the master plan."""
        if a.get("type") in ("stair_sides", "second_stair", "dig_stairwell", "widen_hall", "hall_link"):
            with self.at_the_stair():
                return super().answer(a, p)
        if a.get("type") != "start_project" or self.memory is None:
            r = super().answer(a, p)
            if a.get("type") == "mine_ore" and a.get("metal") != "GEM" and (r or {}).get("ok"):
                self.ore += _n(r.get("tiles")) / 3                # (a vein tile leaves a boulder about every third time: a guess)
            return r
        import masterplan
        from planner_floors import floor_action
        self.laid_out()
        sent = floor_action(a, self.w, self.memory)
        r = super().answer(sent, p)
        masterplan.note_result(self.memory, a, r, self.w)
        if r and r.get("project_id") in self.dining_plans:
            # The replay writer gives its project a different id from the one on the map.
            r["_embark_project"] = r["project_id"]
        if os.environ.get("DFAI_PLAN_SAY"):
            print("LEVEL", self.day, a.get("kind"), sent.get("floor"), (r or {}).get("elevation"), (r or {}).get("floor") or (r or {}).get("floor_why") or (r or {}).get("error"), flush=True)
        return r

    def _ore(self) -> None:
        """Ore dug, smelted a boulder a day once a smelter stands (four bars each) and used up, about two bars a head and year."""
        n, stands = _n(self.w["dwarves"].get("total")), (self.w.get("buildings") or {}).get("furnaces")
        if isinstance(stands, dict) and (stands.get("Smelter") or stands.get("MagmaSmelter")):
            melt = min(self.ore, FY.STEP)
            self.ore, self.bars = self.ore - melt, self.bars + 4 * melt
        self.bars = max(0.0, self.bars - 2 * n * FY.STEP / YEAR)
        if isinstance(self.w.get("industry"), dict):
            self.w["industry"]["ore_stock"] = int(self.ore)
        gear = (self.w.get("military") or {}).get("gear")
        if isinstance(gear, dict):
            gear["bars"] = {"IRON": int(self.bars)} if self.bars >= 1 else {}

    def on(self) -> None:
        self.laid_out()
        super().on()
        self._ore()
        if self.day > YEAR + 80:
            st, n = self.w["stocks"], _n(self.w["dwarves"].get("total"))
            for k, v in STORES.items():
                st[k] = max(_n(st.get(k)), v * n)

    def told(self) -> dict:
        return {**super().told(), "drawing": drawing(self.E, self.name, _n(self.w["dwarves"].get("total")), (self.day - 1) // YEAR + 1, self.furniture)}


def hall_links(E) -> list:
    """(0.120 p6) The links between halls on record: {z, id, a, b, state, wide, bridge, tiles on the map, dug = how many are no wall}."""
    from embark_world import plain
    got = E.mod("ai-builder").load_floors()
    out = []
    for f in (plain(got[0] if isinstance(got, tuple) else got) or {}).get("floors") or []:
        for k in f.get("links") or []:
            tiles = [[f["stair"]["x"] + t[0], f["stair"]["y"] + t[1]] for t in k["tiles"]]
            dug = sum(E.W.peek(x, y, f["z"]).shape != "WALL" for x, y in tiles)
            out.append({"z": f["z"], **{n: k.get(n) for n in ("id", "a", "b", "state", "wide", "bridge")}, "tiles": tiles, "dug": dug})
    return out


def planned(E) -> dict[int, list]:
    """Return the floor records' ground as inclusive map row runs."""
    got = E.mod("ai-builder").load_floors()
    store = got[0] if isinstance(got, tuple) else got
    floors = store.floors if store is not None and store is not False else None
    if floors is None:
        return {}

    rows = {}
    for floor in floors.values():
        try:
            z, stair = floor.z, floor.stair
            if z is None or stair is None:
                continue
            sx, sy = stair.x, stair.y
            if type(z) is not int or type(sx) is not int or type(sy) is not int:
                continue
            tiles = E.mod("ai-floorplan").claims(floor)
            points = {(sx + x, sy + y) for x, col in tiles.items() for y, claimed in col.items() if claimed is True}
            points.add((sx, sy))
            if floor.steps is not None:
                points.update((sx + step[1], sy + step[2]) for step in floor.steps.values())
        except Exception:
            continue
        for x, y in points:
            rows.setdefault(z, {}).setdefault(y, set()).add(x)

    out = {}
    for z, by_y in rows.items():
        runs = out[z] = []
        for y, xs in sorted(by_y.items()):
            for x in sorted(xs):
                if runs and runs[-1][0] == y and runs[-1][2] + 1 == x:
                    runs[-1][2] = x
                else:
                    runs.append([y, x, x])
    return out


def _outlying_beds(W, marks, dug, top, bounds):
    """Yield dug bed tiles outside the usual drawing box."""
    x1, y1, x2, y2 = bounds
    for mark in marks:
        if not isinstance(mark, dict) or mark.get("kind") != "Bed":
            continue
        z, left, north, right, south = (mark.get(key) for key in ("z", "x1", "y1", "x2", "y2"))
        if not all(type(n) is int for n in (z, left, north, right, south)):
            continue
        if not (0 <= z < top and z in dug and 0 <= left <= right < W.X and 0 <= north <= south < W.Y):
            continue
        if x1 <= left <= right <= x2 and y1 <= north <= south <= y2:
            continue
        floor = dug[z]
        for y in range(north, south + 1):
            for x in range(left, right + 1):
                if (x, y) in floor and not (x1 <= x <= x2 and y1 <= y <= y2):
                    tile = W.peek(x, y, z)
                    if tile.shape == "FLOOR" and not tile.magma and not tile.aq:
                        yield x, y


def drawing(E, name: str, people: int = 0, year: int = 0, more=()) -> dict:
    """The fort as it stands on the bench's map: every level the dwarves dug on, one box, and the buildings."""
    W = E.W
    f = E.mod("ai-util").site_get("ai-overseer/founded", E.lua.table_from({}))
    first = [f.x, f.y] if f and f.x else None
    dug: dict[int, set[tuple[int, int]]] = {}
    for t in W.idx.values():
        if t.sub is not False and not t.fg and t.shape not in ("WALL", "BRANCH") and not (t.water or 0) and t.x is not None:
            dug.setdefault(t.z, set()).add((t.x, t.y))
    if not dug:
        return {"name": name, "people": people, "year": year, "stair": first or [0, 0], "levels": [], "marks": []}
    if not first:
        xs, ys = zip(*(p for v in dug.values() for p in v))
        first = [sorted(xs)[len(xs) // 2], sorted(ys)[len(ys) // 2]]
    sx, sy = first
    near = [(x, y) for v in dug.values() for x, y in v if abs(x - sx) <= FAR and abs(y - sy) <= FAR]
    x1, x2 = max(0, min(x for x, _ in near) - 3), min(W.X - 1, max(x for x, _ in near) + 3)
    y1, y2 = max(0, min(y for _, y in near) - 3), min(W.Y - 1, max(y for _, y in near) + 3)
    top = max([*dug, f.z or 0] if f else dug)
    marks = [{"kind": b.kind_, "x1": b.x1, "y1": b.y1, "x2": b.x2, "y2": b.y2, "z": b.z} for b in W.buildings.values() if b.kind_ != "Wagon"]
    marks = [*more, *marks]
    bounds = x1, y1, x2, y2
    for x, y in _outlying_beds(W, marks, dug, top, bounds):
        x1, x2 = min(x1, max(0, x - 3)), max(x2, min(W.X - 1, x + 3))
        y1, y2 = min(y1, max(0, y - 3)), max(y2, min(W.Y - 1, y + 3))
    off = _n(E.mod("ai-builder").OFFSET)
    levels = [{"z": z, "elev": z + off, "x": x1, "y": y1, "rows": E.look(z, x1, y1, x2, y2).split("\n"), "outside": z >= top}
              for z in sorted({*dug, top}, reverse=True)]
    try:
        footprint = planned(E)
    except Exception:
        footprint = None
    # When planned runs are absent, plan_noise uses its shape rule.
    for lv in levels:                                          # (open ground nobody dug, [y, x1, x2]: plan_noise took a hillside's for ore)
        mine, land = dug.get(lv["z"], set()), []
        for y, row in enumerate(lv["rows"], lv["y"]):
            for run in re.finditer(r"[^#a]+", row):
                x = run.start()
                while x < run.end():
                    if (lv["x"] + x, y) in mine:
                        x += 1
                        continue
                    at = x
                    while x < run.end() and (lv["x"] + x, y) not in mine:
                        x += 1
                    land.append([y, lv["x"] + at, lv["x"] + x - 1])
        lv["land"] = land
        if footprint is not None:
            lv["planned"] = [[y, max(a, x1), min(b, x2)] for y, a, b in footprint.get(lv["z"], ())
                             if y1 <= y <= y2 and a <= x2 and b >= x1]
    links = hall_links(E) if footprint is not None else []
    return {"name": name, "people": people, "year": year, "stair": [sx, sy], "levels": levels, "marks": marks, "links": links}


def mixed(sliders: list) -> dict:
    """{"Name": value} of --slider Name=60."""
    out = {}
    for s in sliders or []:
        k, eq, v = s.partition("=")
        if not eq:
            raise SystemExit(f"--slider wants Name=number, not {s!r}")
        out[k.strip()] = int(v)
    return out


def dressed(report: dict, kind: str | None, sliders: dict) -> dict:
    cast = PR.presets()
    if kind:
        if kind not in cast:
            raise SystemExit(f"no type called {kind!r}; there are: {', '.join(cast)}")
        PR.dressed(report, cast[kind])
        report["settings"]["preset"] = kind
    if sliders:
        have = report.setdefault("settings", {}).setdefault("traits", {})
        known = {k for p in cast.values() for k in p["traits"]} | set(have)
        wrong = sorted(set(sliders) - known)
        if wrong:
            raise SystemExit(f"no slider called {', '.join(wrong)}; there are: {', '.join(sorted(known))}")
        have.update(sliders)
        report["settings"]["extreme"] = sorted(k for k, v in have.items() if abs(v) > 100)
    return report


def _play(job: dict) -> int:
    """One fort, in a process of its own."""
    sys.path.insert(0, str(ROOT / "brain"))
    import planner_core
    FY.WAVES = tuple(tuple(w) for w in job["people"])
    GY.SEED = job["seed"]

    def make(report):
        make.fort = Fort(dressed(report, job["type"], job["sliders"]), job["land"])
        return make.fort
    real = planner_core.Memory.__init__

    def init(self, *a, **k):                                 # (as ground_years: the deal reads the planner's memory)
        real(self, *a, **k)
        if getattr(make, "fort", None) and make.fort.memory is None:
            make.fort.memory = self
    planner_core.Memory.__init__ = init
    return FY.play(str(ROOT), str(GY.FIRST), job["days"], job["out"], False, make)


def job_of(land: str, kind: str | None = None, sliders: dict | None = None, seed: int = 1, days: int = 5 * YEAR, people=PEOPLE) -> dict:
    p = Path(land)
    short = p.name.split(".")[0] if p.suffix else land
    name = "-".join([short, (kind or ("mix" if sliders else "plain")).replace(" ", "_"), str(seed)])
    return {"name": name, "land": str(p.resolve()) if p.suffix else land, "type": kind, "sliders": sliders or {}, "seed": seed, "days": days,
            "people": [list(x) for x in people]}


def run(jobs: list, at_once: int = 2, say=None) -> dict:
    """{name: what the play told}, or {"failed": words}."""
    got, going, todo = {}, [], list(jobs)
    env = {k: v for k, v in os.environ.items() if not k.startswith("DFAI_") and k not in ("APPDATA", "PYTHONPATH")}
    env.update(PYTHONHASHSEED="0", PYTHONUTF8="1", DFAI_STRATEGIST_SHADOW="0", DFAI_PLAY_OFF=os.environ.get("DFAI_PLAY_OFF", ""))
    with tempfile.TemporaryDirectory(prefix="dfai-plan-") as tmp:
        try:
            while todo or going:
                while todo and len(going) < max(1, at_once):
                    j = todo.pop(0)
                    work = Path(tmp) / f"{len(got) + len(going)}-{len(todo)}"
                    work.mkdir()
                    (work / "job.json").write_text(json.dumps({**j, "out": str(work / "out.json")}), encoding="utf-8")
                    log = open(work / "log.txt", "w", encoding="utf-8")
                    going.append((j["name"], work, log, subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--play", str(work / "job.json")],
                                                                          cwd=work, env={**env, "DFAI_LOG_DIR": str(work)}, stdout=log, stderr=subprocess.STDOUT)))
                name, work, log, proc = going.pop(0)
                try:
                    proc.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    going.append((name, work, log, proc))
                    continue
                log.close()
                out = work / "out.json"
                if proc.returncode or not out.is_file():
                    got[name] = {"failed": (work / "log.txt").read_text(encoding="utf-8", errors="replace")[-3000:]}
                else:
                    got[name] = json.loads(out.read_text(encoding="utf-8"))
                if say:
                    say(name, got[name])
        finally:
            for *_, log, proc in going:
                proc.kill()
                log.close()
    return got


def show(name: str, got: dict) -> str:
    if "failed" in got:
        return f"== {name}: FAILED\n{got['failed'][-800:]}"
    d, end = got["drawing"], got["days"][-1]
    out = [f"== {name}: year {d['year']}, {d['people']} dwarves, {end['beds']} beds, {len(got['levels'])} levels built, {len(d['levels'])} drawn"]
    out += [f"   CRASH day {x[0]}: {x[1]}" for x in got["crashes"][:5]] + [f"   LUA {k} x{v}" for k, v in list(got["lua"].items())[:8]]
    no = [(q[1], k) for k, q in got["land"].items() if k.startswith("start_project") and not k.endswith(": yes")]
    out += [f"   refused x{n}: {k}" for n, k in sorted(no, reverse=True)[:6]]
    out += [f"   {q[2][:200]}" for q in got["land"].values() if "DANGER" in str(q[2])][:5]
    return "\n".join(out)


def main(argv: list[str]) -> int:
    if argv[:1] == ["--play"]:
        return _play(json.loads(Path(argv[1]).read_text(encoding="utf-8")))
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("land", nargs="+")
    ap.add_argument("--type", action="append", help="a preset's name (again for more)")
    ap.add_argument("--slider", action="append", help="Name=number, on top of the type")
    ap.add_argument("--seed", type=int, nargs="+", default=[1])
    ap.add_argument("--years", type=float, default=5)
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    jobs = [job_of(land, t, mixed(a.slider), s, round(a.years * YEAR)) for land in a.land for t in (a.type or [None]) for s in a.seed]
    out = Path(a.out) if a.out else None
    if out:
        out.mkdir(parents=True, exist_ok=True)

    def say(name, got):
        print(show(name, got), flush=True)
        if out:
            (out / f"{name}.json").write_text(json.dumps(got, ensure_ascii=False), encoding="utf-8")
    got = run(jobs, a.jobs, say)
    if out:
        good = [{**g["drawing"], "name": n} for n, g in got.items() if "drawing" in g]
        (out / "drawings.json").write_text(json.dumps(good), encoding="utf-8")
    return 1 if any("failed" in g or g["crashes"] for g in got.values()) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
