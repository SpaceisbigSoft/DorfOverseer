"""(0.110) brain/effects: what each package promises, as plain data. One file a package,
<lane>_<package>.py, read by the effect ledger (effect_ledger.py), the morning report
(tools/morning.py) and the switch plans (tools/switch_sets.py).

    PACKAGE = "1.8"; SWITCH = "army_afford_on"; TITLE = "An army the fort can afford"
    EFFECTS = [{"action": "squad_trim", "what": "the man is out of his squad", "within_days": 3, "check": fn}]
                     # fn(before, now, action, result) -> True seen | False not (yet) | None can't tell
    MEASURES = [{"name": "soldiers over the wanted number", "read": fn2, "good": "<= 5"}]
                     # fn2(report) -> number | None, read once a game day
    DONE = "the milestone sentence from the plan, in numbers"

May also be there:
    BASE = True           its effects stand only for actions no other file speaks for (and a package that gives
                          such an action no class of its own keeps the base's)
    SURVIVAL = True       never off in the same fort as every other survival package (switch_sets)
    NEEDS = ["1.7"]       off together with those (switch_sets)
    an effect's "when"    fn(action, result) -> bool: which answers are worth watching
    an effect's "hold_days"   how long after "seen" a way back is "undone" (3; 0: not looked at)
    an effect's "class"   "survival" | "defence" | "works": how much a "never" weighs (works)
    a measure's "over"    what of the season is held against `good`: "median" (the default), "last", "mean", "max", "min", "sum"
SWITCH may be a list, or None (nothing to compare). Files that begin with _ are helpers.

The reports a check gets lack the sections that failed in that cycle.
A broken file, or a broken entry in a good one, is left out and named in BROKEN; nothing here raises.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BROKEN: dict[str, str] = {}           # file, or file:entry -> why it was left out
_LOADED: dict = {}                    # folder -> the packages of it
CLASSES = ("survival", "defence", "works")
OVER = ("median", "last", "mean", "max", "min", "sum")
WITHIN_DAYS = 7
HOLD_DAYS = 3
_GOOD = re.compile(r"^\s*(<=|>=|==|=|<|>)?\s*(-?\d+(?:\.\d+)?)\s*(%?)")


def good_test(text):
    """"<= 5", ">= 45%", "0" -> fn(number) -> bool; None when it can't be read as a number."""
    if isinstance(text, (int, float)) and not isinstance(text, bool):
        text = f"== {text}"
    m = _GOOD.match(str(text or ""))
    if not m:
        return None
    op, n = m.group(1) or "==", float(m.group(2))
    return {"<=": lambda v: v <= n, ">=": lambda v: v >= n, "<": lambda v: v < n, ">": lambda v: v > n,
            "==": lambda v: v == n, "=": lambda v: v == n}[op]


def _days(v, default):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 else float(default)


def _effect(e) -> dict:
    if not isinstance(e, dict):
        raise ValueError("no dict")
    if not isinstance(e.get("action"), str) or not e["action"]:
        raise ValueError("no action type")
    if not callable(e.get("check")):
        raise ValueError("no check function")
    if e.get("when") is not None and not callable(e["when"]):
        raise ValueError("`when` is no function")
    cls = e.get("class")
    return {"action": e["action"], "what": str(e.get("what") or e["action"]), "check": e["check"], "when": e.get("when"),
            "within_days": max(1.0, _days(e.get("within_days"), WITHIN_DAYS)), "hold_days": _days(e.get("hold_days"), HOLD_DAYS),
            "class": cls if cls in CLASSES else None}


def _measure(m) -> dict:
    if not isinstance(m, dict):
        raise ValueError("no dict")
    if not isinstance(m.get("name"), str) or not m["name"]:
        raise ValueError("no name")
    if not callable(m.get("read")):
        raise ValueError("no read function")
    return {"name": m["name"], "read": m["read"], "good": m.get("good"), "over": m.get("over") if m.get("over") in OVER else "median"}


def _import(path: Path):
    name = f"effects.{path.stem}"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return mod


def _package(path: Path, broken: dict) -> dict:
    mod = _import(path)
    number = getattr(mod, "PACKAGE", None)
    if not isinstance(number, (str, int, float)) or isinstance(number, bool) or not str(number).strip():
        raise ValueError("no PACKAGE number")
    sw = getattr(mod, "SWITCH", None)
    sw = [sw] if isinstance(sw, str) else list(sw) if isinstance(sw, (list, tuple)) else []
    needs = getattr(mod, "NEEDS", None)
    needs = [needs] if isinstance(needs, (str, float)) else list(needs) if isinstance(needs, (list, tuple, set)) else []
    out = {"file": path.name, "package": str(number).strip(), "switches": [s for s in sw if isinstance(s, str) and s],
           "title": str(getattr(mod, "TITLE", "") or path.stem), "done": str(getattr(mod, "DONE", "") or ""),
           "base": bool(getattr(mod, "BASE", False)), "survival": getattr(mod, "SURVIVAL", None),
           "needs": [str(n) for n in needs], "effects": [], "measures": []}
    for key, table, read in (("effects", "EFFECTS", _effect), ("measures", "MEASURES", _measure)):
        rows = getattr(mod, table, None) or []
        if not isinstance(rows, (list, tuple)):
            broken[f"{path.name}:{table}"] = "no list"
            continue
        for i, row in enumerate(rows):
            try:
                out[key].append(read(row))
            except Exception as e:  # noqa: BLE001
                broken[f"{path.name}:{table}[{i}]"] = f"{type(e).__name__}: {str(e)[:160]}"
    return out


def load(folder=None, again: bool = False) -> list[dict]:
    """The packages, by number. Read once; what is broken stands in BROKEN."""
    here = Path(folder) if folder else HERE
    if here in _LOADED and not again:
        return _LOADED[here]
    out, broken = [], {}
    try:
        files = sorted(p for p in here.glob("*.py") if not p.name.startswith("_"))
    except OSError as e:
        files, broken["(folder)"] = [], str(e)
    for p in files:
        try:
            out.append(_package(p, broken))
        except KeyboardInterrupt:
            raise
        except BaseException as e:  # noqa: BLE001  (a file that calls exit() at its top, too)
            broken[p.name] = f"{type(e).__name__}: {str(e)[:200]}"
    spoken = {e["action"] for q in out if not q["base"] for e in q["effects"]}
    known = {e["action"]: e["class"] for q in out if q["base"] for e in q["effects"] if e["class"]}
    for q in out:
        for e in q["effects"]:
            e["class"] = e["class"] or known.get(e["action"], "works")
        if q["base"]:
            q["classes"] = {e["action"]: e["class"] for e in q["effects"]}         # of the spoken for, too
            q["effects"] = [e for e in q["effects"] if e["action"] not in spoken]
    out.sort(key=lambda q: (number_key(q["package"]), q["file"]))
    _LOADED[here] = out
    BROKEN.clear()
    BROKEN.update(broken)
    return out


def number_key(text) -> tuple:
    return tuple(int(n) for n in re.findall(r"\d+", str(text))) or (999,)


def by_action(packages) -> dict:
    """{action type: [(package, effect)]}"""
    out: dict = {}
    for q in packages:
        for e in q["effects"]:
            out.setdefault(e["action"], []).append((q, e))
    return out
