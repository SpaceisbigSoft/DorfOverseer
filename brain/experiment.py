"""Fork-and-compare experiments: one change tested on identical forts (the
offline rule-writer's harness, 29 Nov 2026).

    python brain/experiment.py check <spec.json>            validate a spec
    python brain/experiment.py plan  <spec.json>            the steps per slot (dry run, nothing done)
    python brain/experiment.py noise <spec.json> A=<dir> ... the A/A noise floor from six identical forts (F6)
    python brain/experiment.py read  <spec.json> A=<dir> ... measures per fort and the verdict (markdown)

The player's rules (handoff, 26 Nov 20:32 and 20:40): a setting is judged on
identical forts, three with it against three without, all from one save and
one preset, with the rule for reading it written beforehand; the LLM proposes
changes, each tested on forked saves before it is kept. Deaths are read as
counts by class, never as one total.

The reading rule (23 Dec 2026; W9: "outside the F6 range" alone called a
difference between identical forts 13-24% of the time): a side is better or
worse only when the exact permutation test in that direction gives p <= 0.05
(3 against 3: every fort of one arm beyond every fort of the other) AND the
difference is outside the F6 range for the same measure at the same mark. So
a change that does nothing reads KEEP at most 1 time in 20. KEEP also needs
every guard measured and its harm within `max_harm`; anything missing (a
journal, the end of a run, a noise range) gives INCONCLUSIVE with its reasons,
never zero deaths. For yes/no scenarios repeated many times: scenario_stats.py.

A spec (JSON):
    {"id": "drink-25", "written": "2026-11-29 19:30", "base": "region4", "preset": "War-hold",
     "hypothesis": "more drink stock cuts insane deaths",
     "arms": {"control": {}, "drink25": {"adjust": {"drink_per_dwarf": 25}}},
     "seed": 7, "slots": null,                        # null: assigned by the seed, 3 and 3
     "marks_h": [6, 12, 24],
     "primary": {"measure": "deaths_insane_brawl", "mark_h": 24, "better": "lower", "min_effect": 2},
     "guards": [{"measure": "deaths_thirst", "better": "lower"}, {"measure": "tps", "better": "higher"}],
     "noise": "f6-noise.json",                         # or the dict itself; from `noise`
     "death_class_version": 3}                         # optional: default the noise's (its stamp; none: 1), else the current
A guard may name "max_harm": how much worse (in the measure's own unit, mean a
fort) still passes; default the F6 range, for deaths at least 0.5 a fort.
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
import math
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import death_ledger as DL  # noqa: E402
import run_evidence as RE  # noqa: E402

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
SEED_KEY = "fort_seed"                # config.json: 0 = identical forts (brain/fort_seed.py)
# what makes forts differ (tools/six_forts.py), off in both arms
TWINS = {SEED_KEY: 0, "stairsite_seed": 0, "ruler_mode": "off"}

CLASSES_BY_VERSION = {1: ("thirst", "great_beast", "were", "insane_brawl", "other")}
CLASSES_BY_VERSION[2] = CLASSES_BY_VERSION[1]
CLASSES_BY_VERSION[3] = DL.CLASSES
DEATH_CLASSES = CLASSES_BY_VERSION[3]      # the current version's
OTHER_MEASURES = {
    "episodes_all": "episodes of citizen deaths (deaths under a game month apart are one)",
    "pop": "citizens at the mark (perf.jsonl pop)",
    "unhappy_pct": "mean unhappy % over the window (timeline.csv)",
    "idle_pct": "mean idle % over the window (timeline.csv)",
    "tps": "new game ticks per real second over the window, stalls included, replayed stretches not",
}


def measures_for(version: int) -> dict:
    """{measure: what it is} of one death_class version."""
    out = {"deaths_all": "citizen deaths, all classes (read the classes, not this)"}
    out.update({f"deaths_{c}": f"citizen deaths: {c.replace('_', ' ')}" for c in CLASSES_BY_VERSION[version]})
    out.setdefault("deaths_thirst", "citizen deaths by thirst, whatever led to it (also in their own class)")
    return {**out, **OTHER_MEASURES}


MEASURES = measures_for(3)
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


def _size(v) -> bool:
    """A real number, 0 or more (a negative minimum effect let any change pass)."""
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0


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
    version = spec_death_version(spec)
    known = measures_for(version if version in DEATH_CLASS_VERSIONS else DEATH_CLASS_VERSION)
    p = spec.get("primary") or {}
    marks = spec.get("marks_h") or []
    if p:
        if p.get("measure") not in known:
            errs.append(f"primary measure {p.get('measure')!r} unknown ({', '.join(known)})")
        if p.get("better") not in DIRECTIONS:
            errs.append("primary 'better' is lower or higher")
        if p.get("mark_h") not in marks:
            errs.append("primary mark_h must be one of marks_h")
        if not _size(p.get("min_effect", 0)):
            errs.append("primary min_effect must be a number, 0 or more")
    for g in spec.get("guards") or []:
        if g.get("measure") not in known or g.get("better") not in DIRECTIONS:
            errs.append(f"guard {g}: a known measure and lower/higher")
        if g.get("max_harm") is not None and not _size(g["max_harm"]):
            errs.append(f"guard {g}: max_harm must be a number, 0 or more")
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
            # (0.109) twins: one seed, one stair, no charter of its own; what stood there is kept for after_run
            {"do": "write_config", "args": {"path": ai + r"\config.json", "remember": sorted(TWINS), "set": {
                CONFIG_KEY: dict(a.get("adjust") or {}), **TWINS}}},
        ]
        if a.get("commit"):
            s.append({"do": "BLOCKED", "why": f"rule-code arm (commit {a['commit']}): release delivers to all six; "
                                             "a per-slot delivery is needed first"})
        s.append({"do": "start_keeper", "args": {"fort": fort, "preset": spec["preset"], "ai": False}})
        # (verifier 141) after the last mark: the arm's numbers taken out again, the fort's own keys as they
        # were (one that was not there is taken out)
        s.append({"do": "after_run", "args": {"path": ai + r"\config.json", "remove": [CONFIG_KEY], "restore": sorted(TWINS),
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
#   3  (23 Dec 2026) death_ledger.py: the were's chain, failed moods apart from
#      stress, those shut outside, drowned, semi-megabeasts and unknown each
#      their own; it reads the journal around the death (beast_sightings
#      carries it). v2 had C's Cyclops as "other" and Kol, killed by a dwarf
#      changing into a were, as "insane_brawl".
DEATH_CLASS_VERSION = 3
DEATH_CLASS_VERSIONS = (1, 2, 3)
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


class Sightings(list):
    """The great beasts seen, with what else the same journals say (ctx: v3)."""
    ctx = None


def beast_sightings(rows) -> list[dict]:
    """The great beasts' arrival and death events from journal rows (dicts with
    "time" and "event"): where and when one was about, for death_class v2+."""
    rows = list(rows)
    out = Sightings()
    out.ctx = DL.Context(rows)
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
    were, insane/brawl, other (v3: death_ledger.CLASSES). `beasts`:
    beast_sightings() of the run's rows (v2; v3 reads the rest of the journal
    from it too); `at`: the death's journal time (the fallback when a tick is
    missing); `version`: DEATH_CLASS_VERSIONS (1 reads as it did on 29 Nov)."""
    if version not in DEATH_CLASS_VERSIONS:
        raise ValueError(f"death_class version {version!r} unknown ({DEATH_CLASS_VERSIONS})")
    if version >= 3:
        return DL.classify(ev, beasts, at)["class"]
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


def fort_journal(folder) -> tuple[list, list]:
    """(rows, problems) of a fort's journals: a missing file or a line that
    can't be read is said, never skipped in silence."""
    return RE.journal(folder, _journal_files(Path(folder)))


def _perf(folder: Path) -> list[dict]:
    """perf.jsonl's rows with the rotated file's before them."""
    return [d for n in ("perf.old.jsonl", "perf.jsonl") if (folder / n).exists()
            for d in RE.read_lines(folder / n)[0]]


def read_fort(folder, start: datetime, marks_h, version: int = DEATH_CLASS_VERSION) -> dict:
    """Measures per mark ({mark_h: {measure: value}}) for one fort's log
    folder (logs/forts/<site>), counting from `start` (the run's start);
    deaths classed by death_class `version`. A measure whose evidence is not
    whole is None, with the reason in the row's "problems": never zero."""
    folder = Path(folder)
    classes = CLASSES_BY_VERSION[version]
    rows, broken = fort_journal(folder)
    dead = DL.deaths(rows, start)
    if version < 3:
        beasts = beast_sightings(rows) if version >= 2 else None
        for d in dead:
            d["class"] = death_class(d["event"], beasts, d["time"], version)
    perf = [(t, d) for d in _perf(folder) if (t := _time(d.get("time"))) and t >= start]
    perf.sort(key=lambda x: x[0])
    clock = [(t, k) for t, k in RE.clock([d for _, d in perf], rows, DL.tick_of) if t >= start]
    timeline = _timeline(folder / "timeline.csv")
    out = {}
    for m in marks_h:
        end = start + timedelta(hours=m)
        win = [(t, k) for t, k in clock if t <= end]
        mine = [d for d in dead if d["time"] <= end]
        done = RE.progress(win)
        late = RE.window_problems([t for t, _ in win], start, end, "game clock") + RE.reload_problem(done)
        lost = broken + (RE.window_problems([_time(d.get("time")) for d in rows], start, end, "journal") if rows else [])
        days = (win[0][1] // 1200, win[-1][1] // 1200) if win else (0, -1)
        table = [r for r in timeline if days[0] <= r["day"] <= days[1]]
        told = sum({r["day"]: r["deaths"] or 0 for r in table if r["day"] < days[1]}.values())
        if told > len(mine):
            lost.append(f"timeline.csv has {told:g} deaths, the journal {len(mine)}")
        whole, on_time = not (lost or late), not late
        row = {f"deaths_{c}": sum(1 for d in mine if d["class"] == c) if whole else None for c in classes}
        row["deaths_all"] = len(mine) if whole else None
        row["deaths_thirst"] = (sum(1 for d in mine if str(d["event"].get("cause") or "").upper() in DL.THIRST)
                                if whole else None)
        row["episodes_all"] = DL.episodes(mine) if whole else None
        secs = (end - start).total_seconds()
        row["tps"] = round(done["ticks"] / secs, 1) if on_time and secs > 0 else None
        pops = [d.get("pop") for t, d in perf if t <= end]
        near = [t for t, _ in perf if t <= end]
        fresh = near and not RE.window_problems([start, *near], start, end, "perf") if on_time else False
        row["pop"] = pops[-1] if fresh else None
        for k in ("unhappy_pct", "idle_pct"):
            vals = [r[k] for r in table if r.get(k) is not None]
            row[k] = round(sum(vals) / len(vals), 2) if vals and on_time else None
        row["covered_h"] = round((win[-1][0] - start).total_seconds() / 3600, 2) if win else 0
        row["reloads"], row["replayed_days"] = done["reloads"], done["replayed"] // 1200
        row["seen_deaths"] = len(mine)          # what the journal does show, whole or not
        row["problems"] = list(dict.fromkeys(lost + late))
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
                for k in ("unhappy_pct", "idle_pct", "pop", "deaths"):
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
    ordered splits (two-sided; with 3 and 3 it can't go below 0.1). p_lower and
    p_higher are the one-sided chances of a difference this far down or up
    between identical forts (the smallest: 0.05)."""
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
    lower = sum(1 for d in null if d <= obs + 1e-9) / len(null)
    higher = sum(1 for d in null if d >= obs - 1e-9) / len(null)
    return {"diff": round(obs, 3), "p": round(p, 3), "p_lower": round(lower, 3), "p_higher": round(higher, 3),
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


P_CALL = 0.05               # one-sided, each call: with 3 and 3, one split of the 20
DEATH_HARM = 0.5            # deaths a fort a guard may read worse by, when the F6 range is smaller
RULE = ("A call needs both: the exact one-sided permutation test at p <= 0.05 (3 against 3: every fort of one arm "
        "beyond every fort of the other) and a difference outside the F6 range. So a change that does nothing reads "
        "KEEP at most 1 time in 20; a false REJECT is at most 1 in 20 for each measure read. A guard passes only when "
        "measured and not worse by more than its margin; anything missing gives INCONCLUSIVE.")


def _call(c: dict, better: str, floor, min_effect=0) -> str:
    """The primary's call from its compare() row."""
    if c["diff"] is None:
        return f"no verdict ({c['why']})"
    if floor is None:
        return "no verdict (no F6 range for this measure and mark)"
    good = c["diff"] < 0 if better == "lower" else c["diff"] > 0
    p = c["p_lower"] if c["diff"] < 0 else c["p_higher"]
    if p > P_CALL + 1e-9:
        return "no effect seen (the arms overlap)"
    if abs(c["diff"]) <= floor:
        return "no effect seen (inside the F6 range)"
    if good and abs(c["diff"]) < min_effect:
        return "no effect seen (below the minimum effect)"
    return "better" if good else "worse"


def _guard_call(c: dict, measure: str, better: str, floor, max_harm) -> str:
    """A guard's call: worse, held, or no verdict (unmeasured, or a harm that
    three forts can't tell from chance: neither shown nor excluded)."""
    if c["diff"] is None:
        return f"no verdict ({c['why']})"
    if max_harm is None:
        if floor is None:
            return "no verdict (no F6 range for this measure and mark, and no max_harm)"
        max_harm = max(floor, DEATH_HARM) if measure.startswith(("deaths_", "episodes_")) else floor
    c["max_harm"] = max_harm
    harm = c["diff"] if better == "lower" else -c["diff"]
    if harm <= max_harm:
        return "held"
    if (c["p_higher"] if c["diff"] > 0 else c["p_lower"]) <= P_CALL + 1e-9:
        return "worse"
    return f"no verdict (worse by {harm:g}, over the {max_harm:g} allowed, but the arms overlap)"


def judge(spec: dict, per_fort: dict) -> dict:
    """The verdict by the spec's pre-written rule. per_fort: {fort: read_fort()}.
    keep: the primary better and every guard measured and held; reject: the
    primary or a guard worse; inconclusive: something needed for either was not
    measured (`reasons`); no effect seen: all measured, the primary not moved."""
    slots = assign(spec)
    arm = next(a for a in spec["arms"] if a != "control")
    p = spec["primary"]
    mark = p["mark_h"]
    rows = {f: (per_fort.get(f) or {}).get(mark) or {} for f in SLOTS}
    problems = {f: list(r.get("problems") or ()) if r else ["no data for this fort"] for f, r in rows.items()}
    lost = sorted(f for f, ps in problems.items() if ps)

    def one(measure, better):
        c = compare({f: rows[f].get(measure) for f in SLOTS}, slots, arm)
        c["noise"] = _noise_for(spec, measure, mark)
        return c

    primary = one(p["measure"], p["better"])
    primary["call"] = _call(primary, p["better"], primary["noise"], p.get("min_effect", 0))
    guards = {}
    for g in spec.get("guards") or []:
        c = guards[g["measure"]] = one(g["measure"], g["better"])
        c["call"] = _guard_call(c, g["measure"], g["better"], c["noise"], g.get("max_harm"))
    broken = [m for m, g in guards.items() if g["call"] == "worse"]
    reasons = [f"{role} {m}: {c['call']}" for role, m, c in
               [("primary", p["measure"], primary)] + [("guard", m, g) for m, g in guards.items()]
               if c["call"].startswith("no verdict")]
    if not guards:
        reasons.append("no guard: nothing shows what must not get worse")
    if not _size(p.get("min_effect", 0)):
        reasons.append("primary min_effect must be a number, 0 or more")
    if broken or primary["call"] == "worse":
        verdict = "reject"
    elif reasons:
        verdict = "inconclusive"
        reasons += [f"fort {f}: {x}" for f in lost for x in problems[f]]
    elif primary["call"] == "better":
        verdict = "keep"
    else:
        verdict = "no effect seen"
    return {"arm": arm, "mark_h": mark, "slots": slots, "lost": lost, "problems": problems, "primary": primary,
            "guards": guards, "broken_guards": broken, "verdict": verdict, "reasons": reasons}


def verdict_md(spec: dict, per_fort: dict, j: dict | None = None) -> str:
    j = j or judge(spec, per_fort)
    mark = j["mark_h"]
    version = spec_death_version(spec)
    lines = [f"# Experiment {spec['id']}: {j['verdict'].upper()}", "",
             f"Rule written {spec['written']}. {spec.get('hypothesis', '')}".strip(), "",
             f"Arm **{j['arm']}** ({json.dumps(spec['arms'][j['arm']])}) against control, three forts each, "
             f"read at {mark} h.", RULE,
             f"Deaths classed by death_class version {version}.", ""]
    if j["reasons"]:
        lines += ["Not measured:" if j["verdict"] == "reject" else "Why no verdict:"]
        lines += [f"- {x}" for x in j["reasons"]] + [""]
    if j["lost"]:
        lines += ["Forts whose evidence is not whole (their unknown measures are left out, never read as 0):"]
        lines += [f"- {f}: {'; '.join(j['problems'][f])}" for f in j["lost"]] + [""]
    lines += ["| measure | role | arm mean | control mean | diff | F6 range | p (one-sided, down / up) | call |",
              "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    names = list(measures_for(version))
    rows = [(spec["primary"]["measure"], "primary", j["primary"])] + [(m, "guard", g) for m, g in j["guards"].items()]
    for m, role, c in rows:
        lines.append(f"| {m} | {role} | {c.get('arm_mean', '-')} | {c.get('control_mean', '-')} | {c.get('diff', '-')} | "
                     f"{c.get('noise', '-')} | {c.get('p_lower', '-')} / {c.get('p_higher', '-')} | {c['call']} |")
    lines += ["", "Per fort at the mark:", "",
              "| fort | arm | " + " | ".join(names) + " |", "| --- | --- | " + " | ".join("---" for _ in names) + " |"]
    for f in SLOTS:
        r = per_fort.get(f, {}).get(mark) or {}
        lines.append(f"| {f} | {j['slots'][f]} | " + " | ".join(str(r[m]) if r.get(m) is not None else "unknown" for m in names) + " |")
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
            out["_problems"] = {f: {str(k): r["problems"] for k, r in marks.items() if r["problems"]}
                                for f, marks in per_fort.items()}
            for m in measures_for(version):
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
