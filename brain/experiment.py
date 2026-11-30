"""Fork-and-compare experiments: one change tested on identical forts (the
offline rule-writer's harness, 29 Nov 2026).

    python brain/experiment.py check <spec.json>            validate a spec
    python brain/experiment.py plan  <spec.json>            the steps per slot (dry run, nothing done)
    python brain/experiment.py noise <spec.json> A=<dir> ... the A/A noise floor from six identical forts (F6)
    python brain/experiment.py read  <spec.json> A=<dir> ... measures per fort and the verdict (markdown)

The player's rules (handoff, 26 Nov 20:32 and 20:40): a setting is judged on
identical forts, three with it against three without, all from one save and
one preset, with the rule for reading it written beforehand; the LLM proposes
changes, each tested on forked saves before it is kept. The Gap Checklist's
F6 reading rule: a 3-vs-3 difference is real only if it lies outside the F6
range for the same measure at the same mark; deaths are read as counts by
class, never as one total.

A spec (JSON):
    {"id": "drink-25", "written": "2026-11-29 19:30", "base": "region4", "preset": "War-hold",
     "hypothesis": "more drink stock cuts insane deaths",
     "arms": {"control": {}, "drink25": {"adjust": {"drink_per_dwarf": 25}}},
     "seed": 7, "slots": null,                        # null: assigned by the seed, 3 and 3
     "marks_h": [6, 12, 24],
     "primary": {"measure": "deaths_insane_brawl", "mark_h": 24, "better": "lower", "min_effect": 2},
     "guards": [{"measure": "deaths_thirst", "better": "lower"}, {"measure": "tps", "better": "higher"}],
     "noise": "f6-noise.json",                         # or the dict itself; from `noise`
     "death_class_version": 2}                         # optional: default the noise's (its stamp; none: 1), else the current
An arm is {"adjust": {...}} (numbers only, inside ADJUST_BOUNDS) or
{"commit": "<sha>"} (rule code: needs a per-slot delivery, which the PC's
release can't do yet). `control` is the arm with nothing changed.

Nothing here touches a game: `plan` writes the step list a chat carries out
with Claude Helper (keepers stop, close_game, fresh_fort, the config write,
the keeper started with its preset).
"""

from __future__ import annotations

import argparse
import itertools
import json
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

SLOTS = ("A", "B", "C", "D", "E", "F")
# per slot: the game folder, the DF-AI folder, the DFHack port (handoff, "The forts")
SLOT_LAYOUT = {
    "A": (r"D:\SteamLibrary\steamapps\common\Dwarf Fortress", r"C:\Users\skulr\Documents\DF-AI", 5000),
    "B": (r"D:\DF-B", r"C:\Users\skulr\Documents\DF-AI-B", 5001),
    "C": (r"D:\DF-C", r"C:\Users\skulr\Documents\DF-AI-C", 5002),
    "D": (r"D:\DF-D", r"C:\Users\skulr\Documents\DF-AI-D", 5003),
    "E": (r"D:\DF-E", r"C:\Users\skulr\Documents\DF-AI-E", 5004),
    "F": (r"D:\DF-F", r"C:\Users\skulr\Documents\DF-AI-F", 5005),
}
CONFIG_KEY = "experiment_adjust"      # config.json: the arm's numbers, read by the overseer each cycle

DEATH_CLASSES = ("thirst", "great_beast", "were", "insane_brawl", "other")
MEASURES = {
    "deaths_all": "citizen deaths, all classes (read the classes, not this)",
    **{f"deaths_{c}": f"citizen deaths: {c.replace('_', ' ')}" for c in DEATH_CLASSES},
    "pop": "citizens at the mark (perf.jsonl pop)",
    "unhappy_pct": "mean unhappy % over the window (timeline.csv)",
    "idle_pct": "mean idle % over the window (timeline.csv)",
    "tps": "game ticks per real second over the window, stalls included (perf.jsonl)",
}
DIRECTIONS = ("lower", "higher")


class SpecError(ValueError):
    pass


# ----------------------------------------------------------------- the spec

def load_spec(path) -> dict:
    p = Path(path)
    spec = json.loads(p.read_text(encoding="utf-8"))
    spec["_dir"] = str(p.parent)
    return spec


def _bounds():
    from planner_core_base import ADJUST_BOUNDS
    return ADJUST_BOUNDS


def _protected():
    try:
        import planner_core
        return set(planner_core.STEER_PROTECTED)
    except Exception:  # noqa: BLE001  (the planner unimportable: refuse every hold)
        return None


def check(spec: dict) -> list[str]:
    """The spec's problems (empty: it may run). The reading rule must be whole
    before the run: a primary measure, its mark, its direction; guards named."""
    errs = []
    for k in ("id", "written", "base", "preset", "arms", "primary"):
        if not spec.get(k):
            errs.append(f"missing {k!r} (the rule is written before the run)")
    arms = spec.get("arms") or {}
    if not isinstance(arms, dict) or len(arms) != 2:
        errs.append("two arms, three forts each (a 3-vs-3 test)")
        arms = arms if isinstance(arms, dict) else {}
    if arms and "control" not in arms:
        errs.append("one arm must be 'control' (nothing changed)")
    bounds = _bounds()
    protected = _protected()
    for name, arm in arms.items():
        if not isinstance(arm, dict):
            errs.append(f"arm {name}: not an object")
            continue
        extra = set(arm) - {"adjust", "commit", "hold", "note"}
        if extra:
            errs.append(f"arm {name}: unknown keys {sorted(extra)}")
        if name == "control" and (arm.get("adjust") or arm.get("commit") or arm.get("hold")):
            errs.append("arm control changes nothing")
        for k, v in (arm.get("adjust") or {}).items():
            if k not in bounds:
                errs.append(f"arm {name}: {k} is not a tunable number (ADJUST_BOUNDS: {', '.join(sorted(bounds))})")
            elif not isinstance(v, (int, float)) or isinstance(v, bool):
                errs.append(f"arm {name}: {k} must be a number")
            elif not bounds[k][0] <= v <= bounds[k][1]:
                errs.append(f"arm {name}: {k}={v} outside its bounds {bounds[k]}")
        if arm.get("hold"):
            # (verifier 141) the plan has no way to apply a hold yet: such an arm would
            # run as a second control and read "no effect"
            errs.append(f"arm {name}: holds can't be run yet (no step applies them): use adjust or commit")
        for rule in arm.get("hold") or []:
            if protected is None or rule in protected:
                errs.append(f"arm {name}: {rule} keeps dwarves alive (STEER_PROTECTED): never held")
        if arm.get("commit") and arm.get("adjust"):
            errs.append(f"arm {name}: one change at a time (commit or adjust, not both)")
    p = spec.get("primary") or {}
    marks = spec.get("marks_h") or []
    if p:
        if p.get("measure") not in MEASURES:
            errs.append(f"primary measure {p.get('measure')!r} unknown ({', '.join(MEASURES)})")
        if p.get("better") not in DIRECTIONS:
            errs.append("primary 'better' is lower or higher")
        if p.get("mark_h") not in marks:
            errs.append("primary mark_h must be one of marks_h")
        if not isinstance(p.get("min_effect", 0), (int, float)):
            errs.append("primary min_effect must be a number")
    for g in spec.get("guards") or []:
        if g.get("measure") not in MEASURES or g.get("better") not in DIRECTIONS:
            errs.append(f"guard {g}: a known measure and lower/higher")
    if not spec.get("guards"):
        errs.append("guards: at least the thirst deaths and tps (what must not get worse)")
    if spec.get("slots") is not None:
        s = spec["slots"]
        if sorted(s) != sorted(SLOTS) or sorted(list(s.values()).count(a) for a in arms) != [3, 3]:
            errs.append("slots: every fort A-F, three to each arm")
    if not spec.get("noise"):
        errs.append("noise: the F6 range (from `experiment.py noise`): without it no verdict can be given")
    if spec_death_version(spec) not in DEATH_CLASS_VERSIONS:
        errs.append(f"death_class_version: one of {DEATH_CLASS_VERSIONS}")
    else:
        nv = _noise_version(spec)
        if nv is not None and nv != spec_death_version(spec):
            errs.append(f"death_class_version {spec_death_version(spec)} but the noise was read with {nv}: "
                        "read both with one (set the spec's death_class_version or measure the noise again)")
    return errs


def assign(spec: dict) -> dict:
    """Fort -> arm: the spec's own, else shuffled by the seed, three and three."""
    if spec.get("slots"):
        return dict(spec["slots"])
    names = sorted(spec["arms"])
    order = list(SLOTS)
    random.Random(spec.get("seed", 0)).shuffle(order)
    return {f: (names[0] if i < 3 else names[1]) for i, f in enumerate(order)}


# ----------------------------------------------------------------- the plan

def plan(spec: dict) -> list[dict]:
    """The steps per slot, as data (no step is run here). A commit arm needs a
    per-slot delivery that the PC's release can't do yet: flagged, not planned."""
    slots = assign(spec)
    steps = []
    for fort in SLOTS:
        arm = slots[fort]
        game, ai, port = SLOT_LAYOUT[fort]
        a = spec["arms"][arm]
        s = [
            {"do": "keepers", "args": {"action": "stop", "forts": [fort], "apply": True}},
            {"do": "close_game", "args": {"fort": fort}},
            {"do": "fresh_fort", "args": {"fort": fort, "from": spec["base"], "preview_then_apply": True}},
            {"do": "write_config", "args": {"path": ai + r"\config.json", "set": {CONFIG_KEY: dict(a.get("adjust") or {})}}},
        ]
        if a.get("commit"):
            s.append({"do": "BLOCKED", "why": f"rule-code arm (commit {a['commit']}): release delivers to all six; "
                                             "a per-slot delivery is needed first"})
        s.append({"do": "start_keeper", "args": {"fort": fort, "preset": spec["preset"], "ai": False}})
        # (verifier 141) after the last mark: the arm's numbers taken out again
        s.append({"do": "after_run", "args": {"path": ai + r"\config.json", "remove": [CONFIG_KEY],
                                              "after_h": max(spec.get("marks_h") or [0])}})
        steps.append({"fort": fort, "arm": arm, "game": game, "ai_folder": ai, "port": port, "steps": s})
    return steps


def plan_text(spec: dict) -> str:
    out = [f"Experiment {spec['id']} (written {spec['written']}): {spec.get('hypothesis', '')}".rstrip(": "),
           f"base {spec['base']}, preset {spec['preset']}, marks {spec.get('marks_h')} h, DRY RUN: nothing done"]
    for row in plan(spec):
        out.append(f"  {row['fort']} [{row['arm']}] {row['ai_folder']} port {row['port']}")
        for st in row["steps"]:
            out.append(f"     - {st['do']} {json.dumps(st.get('args', st.get('why')), ensure_ascii=False)}")
    return "\n".join(out)


def config_adjust(cfg: dict | None = None) -> dict:
    """The arm's numbers as the overseer reads them from config.json (clamped
    later by effective_config; only ADJUST_BOUNDS keys pass)."""
    if cfg is None:
        try:
            from dfhack import CONFIG_PATH
            cfg = json.loads(Path(CONFIG_PATH).read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001  (no config, no experiment)
            return {}
    v = (cfg or {}).get(CONFIG_KEY)
    if not isinstance(v, dict):
        return {}
    b = _bounds()
    return {k: x for k, x in v.items() if k in b and isinstance(x, (int, float)) and not isinstance(x, bool)}


# ----------------------------------------------------------------- reading the logs

def _jsonl(path: Path):
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    try:
                        yield json.loads(line)
                    except ValueError:
                        pass
    except OSError:
        return


def _journal_files(folder: Path) -> list[Path]:
    rot = sorted(folder.glob("journal.*.jsonl"), key=lambda p: -int(p.name.split(".")[1]) if p.name.split(".")[1].isdigit() else 0)
    return rot + ([folder / "journal.jsonl"] if (folder / "journal.jsonl").exists() else [])


def _time(s):
    try:
        return datetime.fromisoformat(str(s)[:19])
    except (TypeError, ValueError):
        return None


# (item4, 30 Nov) The classifier's version. The F6 rule reads a 3-vs-3
# difference against a noise range measured with the same classifier, so a
# reading names its version and the old one stays reproducible:
#   1  (frozen 29 Nov 2026) the death event alone
#   2  (30 Nov 2026) also the great beasts about: a citizen dead with no
#      killer, of a cause a beast's breath, extract or syndrome gives
#      (BEAST_CAUSES), within BEAST_WINDOW_TICKS of a great beast's arrival
#      or death event BEAST_NEAR_XY / BEAST_NEAR_Z tiles from it (or the beast
#      the citizen killed); a killer DF calls a great danger (killer_kind) or
#      a great beast's unit id. Fort C, 29 Nov: Kulet killed "The Acrid
#      Beaches" in a brawl at x134 y160 z165 and 34 s later SUFFOCATEd in its
#      gas with no killer recorded: v1 read "other".
DEATH_CLASS_VERSION = 2
DEATH_CLASS_VERSIONS = (1, 2)
BEAST_CAUSES = frozenset((
    "SUFFOCATE", "INFECTION", "BLEED", "DRAGONFIRE", "FIRE", "BURN_ALIVE", "HEAT", "COLD", "SCALD",
    "MELT", "BOIL", "CONDENSE", "SOLIDIFY", "ENCASE_ICE", "DRAIN_BLOOD"))
BEAST_WINDOW_TICKS = 1200      # one game day
BEAST_WINDOW_REAL_S = 300      # when either event has no game tick: the journal's real time
BEAST_NEAR_XY = 15
BEAST_NEAR_Z = 2
YEAR_TICKS = 403200
_BEAST_WORDS = ("forgotten beast", "titan", "colossus", "dragon", "hydra", "roc")


def _abs_tick(ev: dict):
    y, t = ev.get("year"), ev.get("tick")
    if isinstance(y, int) and isinstance(t, int) and not isinstance(y, bool):
        return y * YEAR_TICKS + t
    return None


def beast_sightings(rows) -> list[dict]:
    """The great beasts' arrival and death events from journal rows (dicts with
    "time" and "event"): where and when one was about, for death_class v2."""
    out = []
    for d in rows:
        if not isinstance(d, dict) or d.get("kind") != "event":
            continue
        ev = d.get("event") or {}
        if not isinstance(ev, dict) or ev.get("kind") not in ("arrival", "death"):
            continue
        if not ev.get("great") or ev.get("own_civ"):
            continue
        out.append({"tick": _abs_tick(ev), "time": _time(d.get("time")), "x": ev.get("x"), "y": ev.get("y"),
                    "z": ev.get("z"), "unit_id": ev.get("unit_id"), "killer_id": ev.get("killer_id"),
                    "name": ev.get("name"), "kind": ev.get("kind")})
    return out


def _beast_near(ev: dict, at, beasts) -> bool:
    t = _abs_tick(ev)
    for b in beasts or ():
        if t is not None and b.get("tick") is not None:
            if abs(t - b["tick"]) > BEAST_WINDOW_TICKS:
                continue
        elif at is not None and b.get("time") is not None:
            if abs((at - b["time"]).total_seconds()) > BEAST_WINDOW_REAL_S:
                continue
        else:
            continue
        uid = ev.get("unit_id")
        if uid is not None and b.get("killer_id") == uid:
            return True                     # the beast it killed (and its gas)
        try:
            if (abs(ev["x"] - b["x"]) <= BEAST_NEAR_XY and abs(ev["y"] - b["y"]) <= BEAST_NEAR_XY
                    and abs(ev["z"] - b["z"]) <= BEAST_NEAR_Z):
                return True
        except (KeyError, TypeError):
            continue
    return False


def death_class(ev: dict, beasts=None, at=None, version: int = DEATH_CLASS_VERSION) -> str:
    """One class per citizen death, in a fixed order: thirst, great beast,
    were, insane/brawl, other. `beasts`: beast_sightings() of the run (v2);
    `at`: the death's journal time (the fallback when a tick is missing);
    `version`: DEATH_CLASS_VERSIONS (1 reads as it did on 29 Nov)."""
    if version not in DEATH_CLASS_VERSIONS:
        raise ValueError(f"death_class version {version!r} unknown ({DEATH_CLASS_VERSIONS})")
    cause = str(ev.get("cause") or "").upper()
    killer = str(ev.get("killer") or "").lower()
    name = str(ev.get("name") or "").lower()
    if cause in ("THIRST", "DEHYDRATION"):
        return "thirst"
    if ev.get("great") or any(w in killer for w in _BEAST_WORDS):
        return "great_beast"
    if version >= 2:
        beast_ids = {b.get("unit_id") for b in beasts or () if b.get("unit_id") is not None}
        if ev.get("killer_kind") == "great beast" or (ev.get("killer_id") is not None
                                                      and ev.get("killer_id") in beast_ids):
            return "great_beast"
        if not killer and ev.get("killer_id") is None and cause in BEAST_CAUSES and _beast_near(ev, at, beasts):
            return "great_beast"
    if "were" in killer.split(",")[-1] or "were" in name.split(",")[-1]:
        return "were"
    if ev.get("kill_kind") == "brawl" or str(ev.get("mood") or "") in ("Berserk", "Raving", "Melancholy", "Stark raving mad") \
            or ev.get("killer_kind") == "citizen":
        return "insane_brawl"
    return "other"


def journal_rows(folder) -> list[dict]:
    """Every row of a fort's journals, oldest file first."""
    return [d for f in _journal_files(Path(folder)) for d in _jsonl(f)]


def _citizen_death(ev) -> bool:
    return (isinstance(ev, dict) and ev.get("kind") == "death" and bool(ev.get("own_civ"))
            and not ev.get("animal") and not ev.get("again") and not ev.get("rest"))


def read_fort(folder, start: datetime, marks_h, version: int = DEATH_CLASS_VERSION) -> dict:
    """Measures per mark ({mark_h: {measure: value}}) for one fort's log
    folder (logs/forts/<site>), counting from `start` (the run's start);
    deaths classed by death_class `version`."""
    folder = Path(folder)
    ends = {m: start + timedelta(hours=m) for m in marks_h}
    deaths = []           # (time, class), each unit once (the death count's double rows)
    seen = set()
    rows = journal_rows(folder)
    beasts = beast_sightings(rows) if version >= 2 else None
    for d in rows:
        if d.get("kind") != "event":
            continue
        ev = d.get("event") or {}
        t = _time(d.get("time"))
        if t is None or t < start or not _citizen_death(ev):
            continue
        uid = ev.get("unit_id")
        if uid is not None and uid in seen:
            continue
        seen.add(uid)
        deaths.append((t, death_class(ev, beasts, t, version)))
    perf = [(t, d) for d in _jsonl(folder / "perf.jsonl") if (t := _time(d.get("time"))) and t >= start]
    perf.sort(key=lambda x: x[0])
    timeline = _timeline(folder / "timeline.csv")
    out = {}
    for m, end in ends.items():
        row = {f"deaths_{c}": 0 for c in DEATH_CLASSES}
        for t, c in deaths:
            if t <= end:
                row[f"deaths_{c}"] += 1
        row["deaths_all"] = sum(row[f"deaths_{c}"] for c in DEATH_CLASSES)
        win = [d for t, d in perf if t <= end]
        if win and _time(win[-1].get("time")) and win[-1].get("tick") is not None:
            t0, t1 = _time(win[0]["time"]), _time(win[-1]["time"])
            secs = (t1 - t0).total_seconds()
            # forward steps only: a reload of an older save (the 3-hour fresh start, a revive) moves the tick back
            ticks = [d.get("tick") for d in win if isinstance(d.get("tick"), int)]
            gained = sum(b - a for a, b in zip(ticks, ticks[1:]) if b > a)
            row["tps"] = round(gained / secs, 1) if secs > 0 else None
            row["pop"] = win[-1].get("pop")
            lo_day, hi_day = win[0]["tick"] // 1200, win[-1]["tick"] // 1200
            rows = [r for r in timeline if lo_day <= r["day"] <= hi_day]
            for k in ("unhappy_pct", "idle_pct"):
                vals = [r[k] for r in rows if r.get(k) is not None]
                row[k] = round(sum(vals) / len(vals), 2) if vals else None
        else:
            row.update({"tps": None, "pop": None, "unhappy_pct": None, "idle_pct": None})
        row["covered_h"] = round(((_time(win[-1]["time"]) - start).total_seconds() / 3600), 2) if win else 0
        out[m] = row
    return out


def _timeline(path: Path) -> list[dict]:
    import csv
    rows = []
    try:
        with open(path, encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                try:
                    row = {"day": int(r["day"])}
                except (KeyError, ValueError):
                    continue
                for k in ("unhappy_pct", "idle_pct", "pop"):
                    try:
                        row[k] = float(r[k])
                    except (KeyError, ValueError, TypeError):
                        row[k] = None
                rows.append(row)
    except OSError:
        pass
    return rows


# ----------------------------------------------------------------- the statistics

def _mean(xs):
    return sum(xs) / len(xs)


def splits(forts) -> list[tuple[tuple, tuple]]:
    """The 10 ways to split six forts into two threes (each once: A always in the first)."""
    forts = sorted(forts)
    out = []
    for c in itertools.combinations(forts, 3):
        if forts[0] in c:
            out.append((c, tuple(f for f in forts if f not in c)))
    return out


def noise_floor(values: dict) -> dict:
    """From six identical forts' values of one measure ({fort: value}): the
    spread (min, max, cv) and the 3-vs-3 null range (the largest |difference
    of three-fort means| over the 10 splits)."""
    vals = {f: v for f, v in values.items() if v is not None}
    if len(vals) != 6:
        return {"n": len(vals), "range": None}
    diffs = [_mean([vals[f] for f in a]) - _mean([vals[f] for f in b]) for a, b in splits(vals)]
    xs = list(vals.values())
    m = _mean(xs)
    sd = (sum((x - m) ** 2 for x in xs) / (len(xs) - 1)) ** 0.5
    return {"n": 6, "min": min(xs), "max": max(xs), "cv": round(sd / m, 3) if m else None,
            "range": round(max(abs(d) for d in diffs), 3)}


def compare(values: dict, slots: dict, arm: str) -> dict:
    """The arm's mean minus control's, and its exact permutation p over the 20
    ordered splits (two-sided; with 3 and 3 it can't go below 0.1)."""
    vals = {f: v for f, v in values.items() if v is not None}
    ga = [f for f in vals if slots[f] == arm]
    gc = [f for f in vals if slots[f] == "control"]
    if len(ga) != 3 or len(gc) != 3:
        return {"diff": None, "p": None, "why": f"{len(ga)} and {len(gc)} forts with data (3 and 3 needed)"}
    obs = _mean([vals[f] for f in ga]) - _mean([vals[f] for f in gc])
    null = []
    for a, b in splits(vals):
        d = _mean([vals[f] for f in a]) - _mean([vals[f] for f in b])
        null += [d, -d]
    p = sum(1 for d in null if abs(d) >= abs(obs) - 1e-9) / len(null)
    return {"diff": round(obs, 3), "p": round(p, 3),
            "arm_mean": round(_mean([vals[f] for f in ga]), 3), "control_mean": round(_mean([vals[f] for f in gc]), 3)}


def spec_death_version(spec: dict) -> int:
    """The death_class version a spec reads with: its own death_class_version,
    else its noise's (an F6 range is only good for the classifier it was read
    with: an old spec and its old noise read as they did), else the current."""
    if "death_class_version" in spec:
        return spec["death_class_version"]
    nv = _noise_version(spec)
    return nv if nv is not None else DEATH_CLASS_VERSION


def _noise_doc(spec: dict):
    n = spec.get("noise")
    if isinstance(n, str):
        p = Path(n) if Path(n).is_absolute() else Path(spec.get("_dir", ".")) / n
        try:
            n = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
    return n if isinstance(n, dict) else None


def _noise_version(spec: dict):
    """The death_class version the noise was read with: its stamp; a noise
    without one was read before the stamp, by version 1."""
    n = _noise_doc(spec)
    if n is None:
        return None
    return n.get("_death_class_version", 1)


def _noise_for(spec: dict, measure: str, mark) -> float | None:
    n = _noise_doc(spec)
    v = ((n or {}).get(measure) or {}).get(str(mark))
    return v.get("range") if isinstance(v, dict) else v


def judge(spec: dict, per_fort: dict) -> dict:
    """The verdict by the spec's pre-written rule. per_fort: {fort: read_fort()}."""
    slots = assign(spec)
    arm = next(a for a in spec["arms"] if a != "control")
    p = spec["primary"]
    mark = p["mark_h"]
    lost = sorted(f for f, r in per_fort.items() if (r.get(mark) or {}).get("covered_h", 0) < mark * 0.9)

    def one(measure, better, min_effect=0):
        vals = {f: (per_fort.get(f, {}).get(mark) or {}).get(measure) for f in SLOTS if f not in lost}
        c = compare(vals, slots, arm)
        floor = _noise_for(spec, measure, mark)
        c["noise"] = floor
        if c["diff"] is None:
            c["call"] = "no verdict"
        elif floor is None:
            c["call"] = "no verdict (no F6 range for this measure and mark)"
        elif abs(c["diff"]) <= floor:
            c["call"] = "no effect seen"
        else:
            good = c["diff"] < 0 if better == "lower" else c["diff"] > 0
            if good and abs(c["diff"]) < min_effect:
                c["call"] = "no effect seen (below the minimum effect)"
            else:
                c["call"] = "better" if good else "worse"
        return c

    primary = one(p["measure"], p["better"], p.get("min_effect", 0))
    guards = {g["measure"]: one(g["measure"], g["better"]) for g in spec.get("guards") or []}
    broken = [m for m, g in guards.items() if g["call"] == "worse"]
    if primary["call"] == "better" and not broken:
        verdict = "keep"
    elif broken or primary["call"] == "worse":
        verdict = "reject"
    else:
        verdict = "no effect seen"
    return {"arm": arm, "mark_h": mark, "slots": slots, "lost": lost, "primary": primary,
            "guards": guards, "broken_guards": broken, "verdict": verdict}


def verdict_md(spec: dict, per_fort: dict, j: dict | None = None) -> str:
    j = j or judge(spec, per_fort)
    mark = j["mark_h"]
    lines = [f"# Experiment {spec['id']}: {j['verdict'].upper()}", "",
             f"Rule written {spec['written']}. {spec.get('hypothesis', '')}".strip(), "",
             f"Arm **{j['arm']}** ({json.dumps(spec['arms'][j['arm']])}) against control, three forts each, "
             f"read at {mark} h. A difference counts only outside the F6 range for the same measure and mark.",
             f"Deaths classed by death_class version {spec_death_version(spec)}.", ""]
    if j["lost"]:
        lines += [f"Forts whose series ended early (counted, not chased): {', '.join(j['lost'])}.", ""]
    lines += ["| measure | role | arm mean | control mean | diff | F6 range | p (exact, 20 splits) | call |",
              "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    rows = [(spec["primary"]["measure"], "primary", j["primary"])] + [(m, "guard", g) for m, g in j["guards"].items()]
    for m, role, c in rows:
        lines.append(f"| {m} | {role} | {c.get('arm_mean', '-')} | {c.get('control_mean', '-')} | {c.get('diff', '-')} | "
                     f"{c.get('noise', '-')} | {c.get('p', '-')} | {c['call']} |")
    lines += ["", "Per fort at the mark:", "",
              "| fort | arm | " + " | ".join(MEASURES) + " |", "| --- | --- | " + " | ".join("---" for _ in MEASURES) + " |"]
    for f in SLOTS:
        r = per_fort.get(f, {}).get(mark) or {}
        lines.append(f"| {f} | {j['slots'][f]} | " + " | ".join(str(r.get(m, "-")) for m in MEASURES) + " |")
    lines += ["", "3 against 3 can't reach p below 0.1: the F6 range, not p, decides."]
    return "\n".join(lines) + "\n"


# ----------------------------------------------------------------- the command line

def _folders(pairs) -> dict:
    out = {}
    for s in pairs:
        f, _, path = s.partition("=")
        if f.upper() not in SLOTS or not path:
            raise SystemExit(f"fort folders as A=<path> ... ({s!r})")
        out[f.upper()] = path
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=("check", "plan", "noise", "read"))
    ap.add_argument("spec")
    ap.add_argument("folders", nargs="*", help="A=<logs/forts/site folder> ... (noise, read)")
    ap.add_argument("--start", help="the run's start, YYYY-MM-DDTHH:MM (default: the spec's 'started')")
    ap.add_argument("--out", help="write the result here")
    a = ap.parse_args(argv)
    spec = load_spec(a.spec)
    errs = check(spec)
    if a.cmd == "check":
        print("ok" if not errs else "\n".join(errs))
        return 1 if errs else 0
    if a.cmd == "plan":
        if errs:
            print("\n".join(errs))
            return 1
        text = plan_text(spec)
    else:
        start = _time(a.start or spec.get("started"))
        if start is None:
            raise SystemExit("--start or the spec's 'started' (the run's start time)")
        version = spec_death_version(spec)
        if version not in DEATH_CLASS_VERSIONS:
            raise SystemExit(f"death_class_version: one of {DEATH_CLASS_VERSIONS}")
        per_fort = {f: read_fort(p, start, spec.get("marks_h") or [], version)
                    for f, p in _folders(a.folders).items()}
        if a.cmd == "noise":
            out = {"_death_class_version": version}
            for m in MEASURES:
                out[m] = {str(k): noise_floor({f: (r.get(k) or {}).get(m) for f, r in per_fort.items()})
                          for k in spec.get("marks_h") or []}
            text = json.dumps(out, indent=1)
        else:
            if errs:
                print("\n".join(errs))
                return 1
            text = verdict_md(spec, per_fort)
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
