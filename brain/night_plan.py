"""(0.117) What the night queue (tools/night_queue.py) asks of a plan before anything starts, beyond its form: what would
be found out only at night, by a job that ends at once or plays a fort nobody asked for.

job_wrong(slot, job)    a key nobody reads (`switches_on` beside `config`, not in it), a switch that slot's code does not know
                        (the overseer only passes it over), a fort type that is none
slot_wrong(slot, spec)  a slot whose every run would be void: no port, a STOP file, another folder's lua, no portable copy
ports(rows)             two slots on one DFHack port: whoever starts second finds "another game answers"
length(jobs, minutes)   about how long the jobs take, and which of them the night no longer reaches
days(job)               a job's game days: "days", or its "years"
"""

from __future__ import annotations

import re
from pathlib import Path

LONG = ("long", "fort", "drill")
KEYS = {"kind", "name", "look", "save"}                # name and look: for the morning page (brain/morning_night.py)
# (a fort's "config" and "drill": brain/night_long.py says why it takes none)
OWN = {"long": {"years", "days", "preset", "config"}, "drill": {"years", "days", "preset", "config", "faults"}, "fort": {"years", "days", "preset", "config", "drill"},
       "batch": {"scenarios", "days", "args"}, "gauntlet": {"args"}, "ground": {"args"}, "command": {"command"}}
YEAR_DAYS = 336
MIN_A_DAY, MIN_A_JOB = 0.31, 7          # four grown forts side by side, 24 Dec: 0.27 to 0.32 real minutes a game day; a load, a save, a close


def _text(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def trial(slot: Path) -> set:
    """The packages on trial in this slot's code (this one's where it has none)."""
    m = re.search(r"^TRIAL = \((.*?)\)", _text(slot / "brain" / "switches_off.py"), re.M | re.S)
    if m:
        return set(re.findall(r'"(\w+)"', m[1]))
    import switches_off
    return set(switches_off.TRIAL)


def known(slot: Path, name: str) -> bool:
    """Does any file of the slot's brain hold this switch? (Read as text: loading the planner takes seconds, and is not the slot's.)"""
    base = slot / "brain" if (slot / "brain").is_dir() else Path(__file__).resolve().parent       # (no code there yet: this one's)
    files = [f for f in base.rglob("*.py") if f.name != Path(__file__).name]
    return any(re.search(rf'"{re.escape(name)}"\]?\s*[:,=]\s*(True|False|")', _text(f)) for f in files)


def job_wrong(slot, job: dict) -> str | None:
    slot, kind = Path(slot), job["kind"]
    odd = sorted(set(job) - KEYS - OWN.get(kind, set()))
    if odd:
        inside = [k for k in odd if k.startswith("switches_")]
        return f"a {kind} job reads no {', '.join(odd)}" + (f" ({', '.join(inside)}: inside \"config\")" if inside and kind == "long" else "")
    if job.get("name") is not None and not isinstance(job["name"], str):
        return "name: a few words"
    if job.get("look") is not None and not (isinstance(job["look"], dict) and all(isinstance(v, str) for v in job["look"].values())):
        return 'look: {"what the journal calls it": "what it would show"}'
    if kind in LONG and job.get("days") is not None:
        d = job["days"]
        if job.get("years") is not None or isinstance(d, bool) or not isinstance(d, (int, float)) or d <= 0:
            return "days: a number over 0, and not together with years"
    preset = job.get("preset")
    if preset is not None:
        from design_rules import PRESET_SLIDERS
        if preset not in PRESET_SLIDERS:
            return f"no fort type is called {preset!r}: {', '.join(PRESET_SLIDERS)}"
    cfg = job.get("config")
    if not isinstance(cfg, dict):
        return None
    lists = {}
    for key in ("switches_on", "switches_off"):
        v = cfg.get(key)
        if v is not None and not (isinstance(v, list) and all(isinstance(x, str) for x in v)):
            return f"{key}: a list of names"
        lists[key] = v or []
    both = sorted(set(lists["switches_on"]) & set(lists["switches_off"]))
    if both:
        return f"on and off at once: {', '.join(both)}"
    bad = sorted(set(lists["switches_on"]) - trial(slot))
    if bad:
        return f"no package on trial in {slot}: {', '.join(bad)}"
    bad = sorted(n for n in set(lists["switches_off"]) if not n.endswith("_on") or not known(slot, n))
    return f"the AI has no such switch: {', '.join(bad)}" if bad else None


def slot_wrong(cfg: dict, spec: dict) -> list[str]:
    """`cfg`: the slot's config.json. Only what brain/scenario_bench.py's Slot would refuse in every one of its jobs."""
    if all(isinstance(j, dict) and j.get("kind") == "command" for j in spec["jobs"]):
        return []
    import scenario_slot
    from util import same_path
    slot, game, out = Path(spec["slot_dir"]), Path(spec["game_dir"]), []
    port = cfg.get("dfhack_port")
    if isinstance(port, bool) or not isinstance(port, int) or not 0 < port < 65536:
        out.append('its config.json has no "dfhack_port": its game can\'t be told from the others')
    if (slot / "STOP").exists():
        out.append(f"a STOP file stands in {slot}: the AI would only watch")
    if not (game / "prefs" / "portable.txt").is_file():
        out.append(f"{game} is no portable copy (prefs/portable.txt): its saves may be another game's too")
    fort = scenario_slot.fort_folder(game)
    if scenario_slot.is_slot(cfg):
        if any(isinstance(j, dict) and j.get("kind") == "fort" for j in spec["jobs"]):
            out.append("a test slot has no fort of its own: a \"fort\" job needs a DF-AI folder")
        if fort is None or same_path(fort, slot) or not (fort / "logs").is_dir():
            out.append(f"a test slot borrows a fort's game, and {game}'s script-paths.txt names none ({fort})")
    elif fort is not None and not same_path(fort, slot):
        out.append(f"{game} loads the lua of {fort}, not of this slot: python tools\\night_slots.py makes it one")
    return out


def ports(rows) -> list[str]:
    """rows: (slot's name, its config.json)."""
    out, seen = [], {}
    for name, cfg in rows:
        p = cfg.get("dfhack_port")
        if p is not None and p in seen:
            out.append(f"slot {name}: the same dfhack_port ({p}) as slot {seen[p]}: only one of them could play")
        seen.setdefault(p, name)
    return out


def days(job: dict) -> float | None:
    if job.get("kind") not in LONG:
        return None
    if job.get("days") is not None:
        return float(job["days"])
    return None if job.get("years") is None else float(job["years"]) * YEAR_DAYS


def length(jobs: list, minutes: float) -> str | None:
    """One line for `check`; None: a job among them whose length nobody can tell."""
    at, late = 0.0, []
    for i, j in enumerate(jobs, 1):
        if j.get("kind") not in LONG:
            return None
        if at >= minutes - 25:                         # (night_queue.SHORT_S and END_BEFORE_S)
            late.append(str(i))
        d = days(j)
        if d is None:
            if i < len(jobs):
                return f"job {i} has no days and no years: it plays until the night ends, what comes after it is not played"
            break
        at += MIN_A_JOB + d * MIN_A_DAY
    said = f"about {at / 60:.1f} of {minutes / 60:.1f} hours at {MIN_A_DAY:g} minutes a game day"
    if late:
        return said + f"; job {', '.join(late)} would not begin"
    if at > minutes:
        return said + f"; job {len(jobs)} is cut short"
    return said + ("" if days(jobs[-1]) is None else "; then this slot stands still")
