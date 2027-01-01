"""brain/features: one file per feature, f_<name>.py, each with a FEATURE dict; this
loader merges them into the planner, so a feature needs no edit in a shared file.

    FEATURE = {
      "name": "weres",                          # the file's name; the only key that must be there
      "config": {"weres_on": True, ...},        # new keys, each starting with "weres_"
      "rules": [("safety", fn), ...],           # fn(s, ctx, proposals, notes); stages below
      "classes": {rule or action type: "survival" | "defence" | "expansion"},
      "sections": {report section: default},    # digest.SECTION_DEFAULTS
      "words": {action type: "short words"},    # overseer_words.SHORT_WORDS
      "themes": {rule: "theme"},                # AGENDA_THEMES
      "emergency": [], "no_cooldown": [], "limit_exempt": [],     # rules
      "note_cycle": fn(s, memory, cfg),         # before planning; may return notes (a list of str)
      "record": fn(action, reply, memory, now), # after each action answered (reply["ok"] True/False/None)
      "journal": fn(s, memory),                 # -> list of dicts, the journal's lines
      "off": fn(s, ctx, proposals, notes),      # in the safety stage while <name>_on is False, instead of all the rest
    }

ctx: memory, cfg, traits, citizens, rules (the Rules tab), now (the absolute tick).

Stages, where plan() runs them:
  safety  with the hazards and threats, before the alarm's governor
  needs   after food, water, care, society, military; before the idle hands
  works   after the building projects, before the passes over new levels
  late    after every other rule, before the customs, the filters, crisis and recovery
  filter  edits `proposals` in place, just before the final sort

What the loader does:
  * the names are a fixed list (NAMES); a missing file is fine, a file not on the
    list is an error (it would never run);
  * a feature is taken whole or not at all. A file that doesn't import, a bad
    FEATURE or a name already taken (by the base or by an earlier feature) leaves
    it out: printed once, and a "rule feature_<name> failed" note every cycle (the
    health check's standing lines). The others and the base go on;
  * `<name>_on` False in the config: none of the feature's functions is called but `off`,
    which stops what the game's side goes on with by itself (a watcher, a survey, an armed
    trap). It gets a list of its own (it can only add) and must not write to memory;
  * every function runs guarded: a failure is a note, never fatal. A filter that
    fails is undone, and a rule of another stage that fails keeps only the steps it
    had added (as a base rule's do): the others' steps are put back as they were. A
    proposal that isn't a good Proposal is dropped and said.

State: memory.ext["<name>"], a dict made by the loader, JSON-safe, under EXT_WARN
bytes of text (said each cycle when over; it is still saved whole). A function that
leaves it over EXT_BYTES or not JSON-safe has its update refused: the memory is as it was
before the call, live and in the save alike, and that is said ("rule feature_<name>_memory
failed").

A feature file must not `import planner` at its top (planner loads the features):
import planner_core and the like, or import planner inside a function.
"""

from __future__ import annotations

import importlib
import json
import sys
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

NAMES = ("upkeep", "squadown", "alarm", "beastgate", "beastbelow", "weres", "gates", "caverns", "seal", "arrivals", "gear", "parley", "muster", "moods", "safety", "mood_guard",
         "trade", "benches", "wood", "built", "homes", "missions", "speed", "farms", "saga", "sixpage", "seasons",
         "artifacts", "drop", "fps", "scenario", "firstyear", "siege", "years", "buildtime", "bait", "stairsite",
         "renewal", "depot", "ambush", "grandplan", "orders", "tree", "marks", "smooth", "decor", "showhalls", "showpieces", "mansions", "fightrec", "health", "defence", "water", "stores", "crafts", "bees", "potash", "cartline", "zoo", "mandates", "tradewide", "court", "dig_crew", "finished", "idle", "works_finish", "floors_last", "taverns", "reuse", "asdug",
         "peoples", "agreements", "trademore", "tradefeel", "heirs", "homeland", "lurkers", "dryland", "barren", "friends", "freetime", "repairs", "lone_builder", "ownworks", "warway", "quarryway", "stages", "water_safe", "stairs", "links",
         "quiet_beds", "cottage_court", "sheltered_hives", "ore_budget", "bays", "giveway", "work_places", "nofarm", "dig_budget", "habits", "wonder", "inner_bridge", "receiving", "wagon_way", "guest_way", "inner_core", "alarm_test", "halls_forms", "dorm_reuse", "seats", "library", "cells",
         "wards", "ruler", "shrine", "prayer_access", "charter", "memorial_row", "fire_deck", "walled_yards", "flush_roof",
         "apron_canopy", "ore_monument", "dry_front", "slow_years", "counter_kit")
STAGES = ("safety", "needs", "works", "late", "filter")
KEYS = {"name": str, "config": dict, "rules": (list, tuple), "classes": dict, "sections": dict, "words": dict,
        "themes": dict, "emergency": (list, tuple, set, frozenset), "no_cooldown": (list, tuple, set, frozenset),
        "limit_exempt": (list, tuple, set, frozenset), "note_cycle": None, "record": None, "journal": None,
        "off": None}
EXT_WARN = 4096                  # the contract: a feature's memory stays under this (said when over)
EXT_BYTES = 32768                # the cap, for a runaway only: past it an update is refused (_settle)

FEATURES: dict[str, dict] = {}   # name -> FEATURE, as loaded
ERRORS: dict[str, str] = {}      # name -> why it was left out
ADDED: dict[str, dict] = {}      # table ("config", "classes", ...) -> {key: feature}: what the features added
_STATE = {"done": False, "busy": False, "names": NAMES, "unlisted": True}
_UNDO: list = []                 # the merges, to take back (reset, for the tests)


# --- loading ------------------------------------------------------------------------

def _file(name: str) -> Path | None:
    for d in __path__:
        p = Path(d) / f"f_{name}.py"
        if p.is_file():
            return p
    return None


def _fail(name: str, why: str) -> None:
    ERRORS[name] = why
    print(f"feature {name} not loaded: {why}", file=sys.stderr, flush=True)


def load() -> None:
    """Import and merge the feature files not yet taken (cheap once done). A file still
    being imported (it, or something it imports, imported planner) is taken at the next call."""
    if _STATE["done"] or _STATE["busy"]:
        return
    _STATE["busy"] = True
    try:
        waiting = False
        for name in _STATE["names"]:
            if name in FEATURES or name in ERRORS or _file(name) is None:
                continue
            try:
                mod = importlib.import_module(f"{__name__}.f_{name}")
                if getattr(getattr(mod, "__spec__", None), "_initializing", False):
                    waiting = True
                    continue
                f = getattr(mod, "FEATURE", None)
                bad = check(name, f)
                if bad:
                    _fail(name, "; ".join(bad))
                    continue
                _merge(name, f)
            except Exception as e:  # noqa: BLE001  (a broken file never stops the planner)
                _fail(name, f"{type(e).__name__}: {str(e)[:200]}")
        for d in __path__ if _STATE["unlisted"] else ():
            for p in sorted(Path(d).glob("f_*.py")):
                n = p.stem[2:]
                if n not in _STATE["names"] and n not in ERRORS:
                    _fail(n, f"{p.name} is not on the list in brain/features/__init__.py (NAMES)")
        _STATE["done"] = not waiting
    finally:
        _STATE["busy"] = False


def _tables() -> dict:
    import digest
    import hold_classes
    import overseer_words
    import planner_core
    import planner_core_base as base
    return {"config": planner_core.PLANNER_CONFIG, "rule_class": hold_classes.RULE_CLASS,
            "action_class": hold_classes.ACTION_CLASS, "sections": digest.SECTION_DEFAULTS,
            "words": overseer_words.SHORT_WORDS, "themes": planner_core.AGENDA_THEMES,
            "emergency": base.EMERGENCY, "no_cooldown": base.NO_COOLDOWN, "limit_exempt": base.LIMIT_EXEMPT,
            "steer": base.STEER_PROTECTED}


def _taken(key, cur, new, table: str) -> str | None:
    if key in cur and cur[key] != new:
        who = ADDED.get(table, {}).get(key)
        return f"{table}: {key} is taken by " + (f"the feature {who}" if who else "the base") + f" ({cur[key]!r})"
    return None


def check(name: str, f) -> list[str]:
    """What is wrong with a FEATURE (its shape, a name already taken); [] when it can be merged."""
    if not isinstance(f, dict):
        return ["no FEATURE dict"]
    bad = [f"unknown key {k!r}" for k in f if k not in KEYS]
    if f.get("name") != name:
        bad.append(f"its name is {f.get('name')!r}, the file's is {name!r}")
    for k, typ in KEYS.items():
        v = f.get(k)
        if v is None:
            continue
        if (typ is None and not callable(v)) or (typ is not None and not isinstance(v, typ)):
            bad.append(f"{k} is a {type(v).__name__}")
    if bad:
        return bad
    t = _tables()
    classes = f.get("classes") or {}
    for r in f.get("rules") or ():
        if not (isinstance(r, (list, tuple)) and len(r) == 2 and r[0] in STAGES and callable(r[1])):
            bad.append(f"rules: {r!r} is not (stage, function), a stage of {', '.join(STAGES)}")
    for k in f.get("config") or {}:
        own_cooldown = str(k).endswith("_cooldown_ticks") and str(k)[:-len("_cooldown_ticks")] in classes
        if not isinstance(k, str) or not (k.startswith(name + "_") or own_cooldown):
            bad.append(f"config: {k} doesn't start with {name}_")
        elif k in t["config"]:
            who = ADDED.get("config", {}).get(k)
            bad.append(f"config: {k} is taken by " + (f"the feature {who}" if who else "the base"))
    for k, c in classes.items():
        if c not in ("survival", "defence", "expansion"):
            bad.append(f"classes: {k} is {c!r}, not survival, defence or expansion")
        elif k in t["rule_class"] and k in t["action_class"]:
            if c not in (t["rule_class"][k], t["action_class"][k]):
                bad.append(_taken(k, t["rule_class"], c, "classes"))
        # a name the base has only as a rule (or only as an action) can still be the other here;
        # a feature's own names are in both tables
    for k, v in (f.get("sections") or {}).items():
        try:
            json.dumps(v)
        except (TypeError, ValueError):
            bad.append(f"sections: {k}'s default is not JSON-safe")
        bad.append(_taken(k, t["sections"], v, "sections"))
    for table in ("words", "themes"):
        for k, v in (f.get(table) or {}).items():
            if not isinstance(v, str) or not v:
                bad.append(f"{table}: {k} has no text")
            bad.append(_taken(k, t[table], v, table))
    for table in ("emergency", "no_cooldown", "limit_exempt"):
        for r in f.get(table) or ():
            if r in t[table]:
                continue
            if r in t["rule_class"] and ADDED.get("classes", {}).get(r) is None:
                bad.append(f"{table}: {r} is a base rule")      # whatever its class here: never exempted by a feature
            elif r not in classes:
                bad.append(f"{table}: {r} is in no class")
            elif table == "emergency" and classes[r] == "expansion":
                bad.append(f"emergency: {r} is classed expansion")
    return [b for b in bad if b]


def _merge(name: str, f: dict) -> None:
    t = _tables()
    wrapped = [(st, _rule(name, st, fn)) for st, fn in f.get("rules") or ()]     # before any table changes: it can fail

    def put(table, key, value, added):
        d = t[table]
        if key in d:
            return
        d[key] = value
        ADDED.setdefault(added, {})[key] = name
        _UNDO.append(lambda: d.pop(key, None))

    def add(table, rule):
        st = t[table]
        if rule not in st:
            st.add(rule)
            _UNDO.append(lambda: st.discard(rule))

    for k, v in (f.get("config") or {}).items():
        put("config", k, v, "config")
    for k, v in (f.get("classes") or {}).items():
        put("rule_class", k, v, "classes")
        put("action_class", k, v, "classes")
    for table in ("sections", "words", "themes"):
        for k, v in (f.get(table) or {}).items():
            put(table, k, v, table)
    for r in f.get("emergency") or ():                  # as planner_core_base.emergency()
        for table in ("emergency", "limit_exempt", "steer"):
            add(table, r)
    for table in ("no_cooldown", "limit_exempt"):
        for r in f.get(table) or ():
            add(table, r)
    FEATURES[name] = dict(f, _run=wrapped)


def reset(names=None, folder=None) -> None:
    """For the tests: every merge taken back, then other names (and a folder of f_*.py) to load.
    Names without a folder pick from the real files: the ones not named aren't "unlisted"."""
    while _UNDO:
        _UNDO.pop()()
    FEATURES.clear()
    ERRORS.clear()
    ADDED.clear()
    here = str(Path(__file__).resolve().parent)
    __path__[:] = [str(folder)] if folder else [here]
    for m in [m for m in sys.modules if m.startswith(__name__ + ".f_")]:
        if folder or not str(getattr(sys.modules[m], "__file__", "")).startswith(here):
            del sys.modules[m]
    importlib.invalidate_caches()
    _STATE.update(done=False, busy=False, names=tuple(names) if names is not None else NAMES,
                  unlisted=names is None or folder is not None)


# --- running ------------------------------------------------------------------------

def _on(name: str, cfg) -> bool:
    k = f"{name}_on"
    if isinstance(cfg, dict) and k in cfg:
        return bool(cfg[k])
    return bool((FEATURES[name].get("config") or {}).get(k, True))


def active(cfg) -> list[str]:
    """The loaded features that are switched on, in the list's order."""
    load()
    return [n for n in _STATE["names"] if n in FEATURES and _on(n, cfg)] if FEATURES else []


def _own(memory, name: str) -> None:
    """memory.ext[name] is there and a dict."""
    e = getattr(memory, "ext", None)
    if not isinstance(e, dict):
        e = memory.ext = {}
    if not isinstance(e.get(name), dict):
        e[name] = {}


def _held(memory, name: str) -> str | None:
    """The feature's memory as text before one of its functions runs (what _settle goes back to)."""
    _own(memory, name)
    return _text(memory.ext[name])[0]


def _settle(memory, name: str, old: str | None, now) -> None:
    """The live memory is always one the save can hold: an update past the cap (or not JSON-safe)
    is refused at once, rather than used on and lost at the next start."""
    e = getattr(memory, "ext", None)
    text, why = _text(e.get(name)) if isinstance(e, dict) else (None, "memory.ext is no dict")
    if text is not None:
        return
    from planner_guards import guard_fail
    if not isinstance(e, dict):
        e = memory.ext = {}
    old = old if old is not None else (getattr(memory, "_ext_good", None) or {}).get(name)
    e[name] = json.loads(old or "{}")
    guard_fail(memory, f"feature_{name}_memory", ValueError(f"{why}: the update is refused"), now)


def _snap(p, snaps: dict) -> dict:
    """(0.112) What a proposal holds, copied; the copy of the rule before where nothing changed since. 60% of a plan's
    time was these copies: every proposal, whole, before each of some hundred rules that nearly never fail."""
    kept = snaps.get(id(p))
    if kept is None or kept[0] is not p or kept[1] != vars(p):
        kept = snaps[id(p)] = (p, deepcopy(vars(p)))
    return kept[1]


def _rule(name: str, stage: str, fn):
    """The rule as plan() runs it: its memory there, its proposals checked, a failure undone."""
    def run_rule(s, ctx, proposals, notes):
        from planner_core import Proposal
        text = _held(ctx.memory, name)
        snaps = getattr(ctx, "snaps", None)
        if not isinstance(snaps, dict):
            snaps = {}
            try:
                ctx.snaps = snaps
            except AttributeError:
                pass
        before = [(p, _snap(p, snaps)) for p in proposals]
        try:
            fn(s, ctx, proposals, notes)
        except Exception:
            snaps.clear()                # (a copy put back is live again)
            # the same objects (read_guard knows them by id), with what they held
            for p, held in before:
                if vars(p) != held:
                    vars(p).clear()
                    vars(p).update(held)
            old = {id(p) for p, _ in before}
            new = [] if stage == "filter" else [p for p in proposals if id(p) not in old]
            proposals[:] = [p for p, _ in before] + new
            raise
        finally:
            _settle(ctx.memory, name, text, ctx.now)
            bad = [p for p in proposals if not (isinstance(p, Proposal) and isinstance(p.rule, str)
                                                and isinstance(p.reason, str) and isinstance(p.action, dict)
                                                and isinstance(p.action.get("type"), str) and p.action["type"]
                                                and isinstance(p.priority, (int, float)))]
            if bad:
                proposals[:] = [p for p in proposals if not any(p is b for b in bad)]
                notes.append(f"rule {run_rule.__name__} failed ({len(bad)} thing(s) that are no good Proposal: "
                             f"{str(bad[0])[:80]}); dropped")
    fname = "".join(c if c.isalnum() else "_" for c in str(getattr(fn, "__name__", None) or "rule")).strip("_")
    run_rule.__name__ = run_rule.__qualname__ = f"feature_{name}_{fname}"
    return run_rule


def _off_rule(name: str, fn):
    """`off` as plan() runs it: the fort's proposals are out of its reach, and no memory is made for it."""
    def run_off(s, ctx, proposals, notes):
        from planner_core import Proposal
        own: list = []
        fn(s, ctx, own, notes)
        proposals += [p for p in own if isinstance(p, Proposal)]
    run_off.__name__ = run_off.__qualname__ = f"feature_{name}_off"
    return run_off


def context(s: dict, memory, cfg: dict, traits: dict, citizens: int, rules) -> SimpleNamespace:
    from planner_core import abs_tick
    return SimpleNamespace(memory=memory, cfg=cfg, traits=traits, citizens=citizens, rules=rules, now=abs_tick(s))


def run(stage: str, s: dict, ctx, proposals: list, notes: list, guard) -> None:
    """One stage of plan(): each feature's rules of it, each through plan()'s _guard."""
    if ctx.memory is None:
        return
    for name in active(ctx.cfg):
        for st, fn in FEATURES[name]["_run"]:
            if st == stage:
                guard(fn, s, ctx, proposals, notes)
    if stage == "safety":
        for name in [n for n in _STATE["names"] if n in FEATURES and FEATURES[n].get("off") and not _on(n, ctx.cfg)]:
            guard(_off_rule(name, FEATURES[name]["off"]), s, ctx, proposals, notes)


def _hooks(hook: str, memory, cfg, now):
    """(name, fn run guarded: its answer, or None when it failed) for each active feature with the hook."""
    from planner_guards import guard_fail, guard_ok
    for name in active(cfg):
        fn = FEATURES[name].get(hook)
        if fn is None:
            continue
        step = f"feature_{name}_{hook}"

        def call(*a, fn=fn, step=step, name=name):
            text = _held(memory, name)
            try:
                out = fn(*a)
            except Exception as e:  # noqa: BLE001
                guard_fail(memory, step, e, now)
                return None
            finally:
                _settle(memory, name, text, now)
            failed = getattr(memory, "guard_fails", None) or {}
            # record runs many times a cycle: one good answer doesn't clear this tick's failure
            if step in failed and (hook != "record" or failed[step].get("tick") != now):
                guard_ok(memory, step)
            return out
        yield name, call


def note_cycle(s: dict, memory, cfg: dict, now: int) -> list[str]:
    """Each feature's bookkeeping before planning, and what is said of their memory's size."""
    if memory is None:
        return []
    notes: list[str] = []
    fails = getattr(memory, "guard_fails", None)
    for k in [k for k in (fails if isinstance(fails, dict) else {})
              if str(k).startswith("feature_") and str(k).endswith("_memory")]:
        notes.append(f"rule {k} failed ({fails.pop(k).get('why')})")       # since the last cycle; counted anew
    for name in list(getattr(memory, "ext", None) or {}):
        _settle(memory, name, None, now)            # written outside the loader's calls (a module's own helper)
    for _name, call in _hooks("note_cycle", memory, cfg, now):
        out = call(s, memory, cfg)
        if isinstance(out, (list, tuple)):
            notes += [str(x) for x in out if x]
    fails = getattr(memory, "guard_fails", None)
    if isinstance(fails, dict) and fails:       # a feature gone or switched off: its failures aren't standing
        on = active(cfg)
        for k in [k for k in fails if str(k).startswith("feature_")
                  and not any(k.startswith(f"feature_{n}_") for n in on)]:
            del fails[k]
    for name in sorted(getattr(memory, "ext", None) or {}):
        text, _why = _text(memory.ext[name])
        if text is not None and len(text) > EXT_WARN:
            notes.append(f"the feature {name}'s memory is {len(text)} bytes (it should stay under {EXT_WARN})")
    return notes


def record(action: dict, reply: dict, memory, now: int, cfg: dict, rule: str | None = None) -> None:
    if memory is None:
        return
    ok = reply.get("ok")
    reply = dict(reply, ok=ok if isinstance(ok, bool) else None)      # always there: None is "unknown"
    if rule:
        reply["_rule"] = str(rule)                                      # (whose action: several rules may use one)
    for _name, call in _hooks("record", memory, cfg, now):
        call(action, reply, memory, now)


def journal(s: dict, memory, cfg: dict) -> list[dict]:
    """The features' journal lines; "kind" is the feature's name unless the line has one."""
    from planner_core import abs_tick
    if memory is None:
        return []
    out = []
    for name, call in _hooks("journal", memory, cfg, abs_tick(s)):
        out += [{"kind": name, **e} for e in call(s, memory) or [] if isinstance(e, dict)]
    return out


def error_notes() -> list[str]:
    """A feature left out, said every cycle (the health check's standing lines)."""
    load()
    return [f"rule feature_{n} failed ({why[:200]}); left out, the others ran" for n, why in sorted(ERRORS.items())]


# --- the features' memory ---------------------------------------------------------------

def _text(v) -> tuple[str | None, str]:
    """A feature's memory as JSON text, or (None, why not)."""
    if not isinstance(v, dict):
        return None, f"its memory is a {type(v).__name__}, not a dict"
    try:
        t = json.dumps(v, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError, RecursionError) as e:
        return None, f"its memory is not JSON-safe: {str(e)[:80]}"
    if len(t) > EXT_BYTES:
        return None, f"its memory is {len(t)} bytes, over {EXT_BYTES}"
    return t, ""


def saved_ext(memory) -> dict:
    """Memory.to_dict: each feature's memory; one over the cap or not JSON-safe as last saved good."""
    good = getattr(memory, "_ext_good", None) or {}
    now = {}
    for name, v in memory.ext.items():
        t, _why = _text(v)
        t = t if t is not None else good.get(name)
        if t is not None:
            now[str(name)] = t
    memory._ext_good = now
    return {k: json.loads(t) for k, t in now.items()}


def loaded_ext(memory) -> None:
    """Memory.from_dict: what a save holds, a bad part dropped (it starts blank)."""
    memory._ext_good = {}
    for name in list(memory.ext):
        t, _why = _text(memory.ext[name])
        if t is None:
            del memory.ext[name]
        else:
            memory._ext_good[name] = t
