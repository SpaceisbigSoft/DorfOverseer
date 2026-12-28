"""(0.110) brain/effects: what each package promises, as plain data. One file a package,
<lane>_<package>.py, read by the effect ledger (effect_ledger.py), the morning report
(tools/morning.py) and the switch plans (tools/switch_sets.py).

    PACKAGE = "1.8"; SWITCH = "gear_afford_on"; TITLE = "An army the fort can afford"
    EFFECTS = [{"action": "squad_trim", "what": "the man is out of his squad", "within_days": 3, "check": fn}]
                     # fn(before, now, action, result) -> True seen | False not (yet) | None can't tell
    MEASURES = [{"name": "soldiers over the wanted number", "read": fn2, "good": "<= 5"}]
                     # fn2(report) -> number | None, read once a game day
    DONE = "the milestone sentence from the plan, in numbers"

May also be there:
    BASE = True           its effects stand where no package's own check can tell (and a package that gives
                          an action no class of its own keeps the base's)
    SURVIVAL = True       never off in the same fort as every other survival package (switch_sets)
    NEEDS = ["1.7"]       off together with those (switch_sets)
    an effect's "when"    fn(action, result) -> bool: which answers are worth watching
    an effect's "rule"    "mandate" or a list: only when that rule asked
                          (which variants of an action a check is for belongs in these two. A check that answers None
                          for the others is borne: its "unknown" is not written once another check of the action told)
    an effect's "say"         (0.118q) the same call as "check": a few words for the verdict's line ("why"), or None
    an effect's "hold_days"   how long after "seen" a way back is "undone" (3; 0: not looked at)
    an effect's "adds"    True: each ask adds to it (men sent home): `count` in the action the check gets is the sum of
                          what was asked since `before`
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
# they look, count or say: nothing in the fort can show that they were done
LOOKS = frozenset(("scan_entrances", "survey_water", "dismiss_alerts", "census", "blueprint_sites", "thirst_probe", "stock_look", "cavern_garden_plan",
                   "report_status", "save_memory", "save_game", "unpause"))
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
    if e.get("say") is not None and not callable(e["say"]):
        raise ValueError("`say` is no function")
    if e.get("when") is not None and not callable(e["when"]):
        raise ValueError("`when` is no function")
    if e.get("rule") is not None and not (isinstance(e["rule"], str) or (isinstance(e["rule"], (list, tuple, set)) and all(isinstance(x, str) for x in e["rule"]))):
        raise ValueError("`rule` is no name and no list of names")
    cls, rule = e.get("class"), e.get("rule")
    return {"rule": None if rule is None else frozenset([rule] if isinstance(rule, str) else rule), "action": e["action"], "what": str(e.get("what") or e["action"]), "check": e["check"], "when": e.get("when"), "say": e.get("say"),
            "within_days": max(1.0, _days(e.get("within_days"), WITHIN_DAYS)), "hold_days": _days(e.get("hold_days"), HOLD_DAYS),
            "adds": e.get("adds") is True, "class": cls if cls in CLASSES else None}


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
    known = {e["action"]: e["class"] for q in out if q["base"] for e in q["effects"] if e["class"]}
    for q in out:
        for e in q["effects"]:
            e["class"] = e["class"] or known.get(e["action"], "works")
    out.sort(key=lambda q: (number_key(q["package"]), q["file"]))
    _LOADED[here] = out
    BROKEN.clear()
    BROKEN.update(broken)
    return out


def number_key(text) -> tuple:
    return tuple(int(n) for n in re.findall(r"\d+", str(text))) or (999,)


def applies(e: dict, action: dict, result: dict, rule=None) -> bool:
    """Is this effect meant for this action, asked by this rule and answered so?"""
    if e.get("rule") is not None and rule not in e["rule"]:
        return False
    try:
        return e.get("when") is None or bool(e["when"](action, result))
    except Exception:  # noqa: BLE001  (a bad filter filters nothing)
        return True


def chosen(rows, action: dict, result: dict, rule=None) -> list:
    """[(package, effect, spare)] to follow for one action done: the packages' own that apply. The base's too, unless
    a package says outright (`when`, `rule`) that its check is for this one; beside a package's it is spare: only
    heard if the package's check can't tell."""
    fit = [(q, e) for q, e in rows if applies(e, action, result, rule)]
    own = [(q, e) for q, e in fit if not q["base"]]
    if any(e.get("when") is not None or e.get("rule") is not None for _, e in own):
        return [(q, e, False) for q, e in own]
    return [(q, e, False) for q, e in own] + [(q, e, bool(own)) for q, e in fit if q["base"]]


def by_action(packages) -> dict:
    """{action type: [(package, effect)]}"""
    out: dict = {}
    for q in packages:
        for e in q["effects"]:
            out.setdefault(e["action"], []).append((q, e))
    return out
